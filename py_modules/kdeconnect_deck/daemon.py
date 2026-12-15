"""Supervises the kdeconnectd launched by defaults/run_kde_connect.sh.

The supervisor follows the focused gamescope display (restarting the daemon
when it changes), restarts a daemon that dies with back-off, and backs off
entirely in Desktop Mode, where Plasma owns kdeconnectd. It only ever stops
the process group it started itself.
"""

from __future__ import annotations

import asyncio
import logging
import os
import pwd
import signal
import subprocess
import time
from logging import Logger
from pathlib import Path
from typing import Awaitable, Callable, Literal, Protocol

from .env import system_env

DECK_USER = "deck"
XPROP_ARGV = ["xprop", "-d", ":0", "-root"]
FOCUS_ATOM = "GAMESCOPE_FOCUSED_APP(CARDINAL)"
GAME_MODE_APP = "769"  # focused app id of the Steam UI: kdeconnectd belongs on :0
UPTIME_RESET = 60.0  # seconds of uptime after which the back-off starts over
FOCUS_FALLBACK = 10.0  # seconds of unknown focus after which kdeconnectd starts on :0 anyway

State = Literal["stopped", "running", "desktop"]


def bus_address(uid: int, exists: Callable[[str], bool] = os.path.exists) -> tuple[str, bool]:
    """The bus kdeconnectd should use, and whether it is a private one we must start."""
    user_bus = f"/run/user/{uid}/bus"
    if exists(user_bus):
        return f"unix:path={user_bus}", False
    return f"unix:path=/run/user/{uid}/kdeconnect-decky-bus", True


def focused_display(xprop_output: str) -> str | None:
    """":0" when the Steam UI (app 769) is focused, ":1" for any other app, None if unknown."""
    for line in xprop_output.splitlines():
        if line.startswith(FOCUS_ATOM) and " = " in line:
            app_id = line.split(" = ", 1)[1].strip()
            return ":0" if app_id == GAME_MODE_APP else ":1"
    return None


def _pgrep(name: str) -> bool:
    try:
        res = subprocess.run(["pgrep", "-x", name], capture_output=True, env=system_env(), timeout=5)
    except (OSError, subprocess.SubprocessError):
        return False
    return res.returncode == 0


def kill_stray_daemons(wait: float = 3.0) -> int:
    """Stop every kdeconnectd of the deck user; returns how many there were.

    Only called in Game Mode right before our own start: any kdeconnectd left is
    a stray (from an older plugin version, a crashed run or one that escaped our
    process group) and would keep port 1716 and the pairing state to itself, since
    `--replace` only reaches a daemon on the same bus.
    """
    def pids() -> list[str]:
        try:
            res = subprocess.run(["pgrep", "-x", "-u", DECK_USER, "kdeconnectd"], capture_output=True,
                                 env=system_env(), timeout=5)
        except (OSError, subprocess.SubprocessError):
            return []
        return res.stdout.decode().split()

    found = pids()
    if not found:
        return 0
    for sig in ("TERM", "KILL"):
        try:
            subprocess.run(["pkill", f"-{sig}", "-x", "-u", DECK_USER, "kdeconnectd"], capture_output=True,
                           env=system_env(), timeout=5)
        except (OSError, subprocess.SubprocessError):
            pass
        deadline = time.monotonic() + wait
        while pids() and time.monotonic() < deadline:
            time.sleep(0.1)
        if not pids():
            break
    return len(found)


def desktop_mode(pgrep: Callable[[str], bool] = _pgrep) -> bool:
    """True when Plasma (Desktop Mode) is running."""
    return pgrep("plasmashell")


def run_command(argv: list[str], env: dict[str, str] | None = None) -> str:
    """Run a system binary with a clean environment; returns stdout, then stderr (for diagnostics)."""
    try:
        res = subprocess.run(argv, capture_output=True, env=env or system_env(), timeout=5)
    except (OSError, subprocess.SubprocessError) as e:
        return f"{argv[0]}: {e}"
    return (res.stdout + res.stderr).decode("utf-8", errors="replace")


X_SESSION_APPS = ("steam", "gamescope", "gamescope-session", "Xwayland", "steamwebhelper")


def xauthority(uid: int, runtime_root: str = "/run/user", proc_root: str = "/proc") -> str | None:
    """The X cookie of the deck user's game session.

    Taken from the XAUTHORITY of a Steam/gamescope process of that user, which is
    where gamescope-session puts it; else the newest /run/user/<uid>/xauth_*.
    """
    found: dict[str, str] = {}
    try:
        entries = list(Path(proc_root).iterdir())
    except OSError:
        entries = []
    for d in entries:
        if not d.name.isdigit():
            continue
        try:
            if d.stat().st_uid != uid:
                continue
            comm = (d / "comm").read_text().strip()
            if comm not in X_SESSION_APPS or comm in found:
                continue
            env = (d / "environ").read_bytes().split(b"\0")
        except OSError:
            continue
        for var in env:
            if var.startswith(b"XAUTHORITY="):
                path = var[len(b"XAUTHORITY="):].decode(errors="replace")
                if path and Path(path).exists():
                    found[comm] = path
                break
    for comm in X_SESSION_APPS:
        if comm in found:
            return found[comm]
    try:
        d = Path(runtime_root) / str(uid)
        cookies = sorted(d.glob("xauth_*"), key=lambda p: p.stat().st_mtime, reverse=True)
    except OSError:
        return None
    return str(cookies[0]) if cookies else None


def run_xprop(argv: list[str]) -> str:
    """run_command with an X cookie: root has none of its own for gamescope's Xwayland."""
    env = system_env()
    if "XAUTHORITY" not in env:
        try:
            cookie = xauthority(_deck_uid())
        except KeyError:
            cookie = None
        if cookie:
            env["XAUTHORITY"] = cookie
    return run_command(argv, env)


class Process(Protocol):
    pid: int

    def poll(self) -> int | None: ...
    def stop(self) -> None: ...


class ScriptProcess:
    """The launch script, in its own process group (kdeconnectd's sudo plus any private dbus-daemon)."""

    def __init__(self, popen: subprocess.Popen):
        self._popen = popen
        self.pid = popen.pid

    @classmethod
    def spawn(cls, argv: list[str], output: Path | None = None) -> "ScriptProcess":
        out = open(output, "ab") if output is not None else subprocess.DEVNULL
        try:
            popen = subprocess.Popen(argv, stdin=subprocess.DEVNULL, stdout=out, stderr=subprocess.STDOUT,
                                     env=system_env(), start_new_session=True)
        finally:
            if output is not None:
                out.close()
        return cls(popen)

    def poll(self) -> int | None:
        return self._popen.poll()

    def stop(self, timeout: float = 3.0) -> None:
        """SIGTERM the process group, then SIGKILL it if the leader is still there after `timeout`."""
        self._killpg(signal.SIGTERM)
        try:
            self._popen.wait(timeout)
        except subprocess.TimeoutExpired:
            self._killpg(signal.SIGKILL)
            self._popen.wait()
        else:
            # The leader is gone; make sure nothing else of the group lingers.
            self._killpg(signal.SIGKILL)

    def _killpg(self, sig: int) -> None:
        try:
            os.killpg(self.pid, sig)
        except (ProcessLookupError, PermissionError):
            pass


def _deck_uid() -> int:
    return pwd.getpwnam(DECK_USER).pw_uid


class Supervisor:
    def __init__(self, script: Path,
                 spawn: Callable[[list[str]], Process] = ScriptProcess.spawn,
                 run: Callable[[list[str]], str] = run_xprop,
                 log: Logger | None = None,
                 backoff: tuple[float, ...] = (1, 2, 5, 10, 30),
                 *,
                 uid: int | None = None,
                 is_desktop: Callable[[], bool] = desktop_mode,
                 exists: Callable[[str], bool] = os.path.exists,
                 clock: Callable[[], float] = time.monotonic,
                 on_state: Callable[[State], Awaitable[None]] | None = None,
                 kill_strays: Callable[[], int] = kill_stray_daemons):
        self._script = Path(script)
        self._spawn = spawn
        self._run = run
        self._log = log or logging.getLogger(__name__)
        self._backoff = tuple(backoff) or (1,)
        self._uid = uid
        self._is_desktop = is_desktop
        self._exists = exists
        self._clock = clock
        self._on_state = on_state
        self._kill_strays = kill_strays
        self._lock = asyncio.Lock()

        self._enabled = False
        self._proc: Process | None = None
        self._started_at = 0.0
        self._attempt = 0
        self._next_start = 0.0
        self.display: str | None = None  # display of the running daemon, or last one seen
        self.bus: str | None = None  # bus address of the running daemon, None when not running
        self.state: State = "stopped"
        self.restarts = 0  # unexpected exits since the plugin loaded
        self._notified: tuple[State, str | None] = ("stopped", None)
        self._focus_unknown_since: float | None = None

    @property
    def enabled(self) -> bool:
        return self._enabled

    async def set_enabled(self, on: bool) -> None:
        async with self._lock:
            self._enabled = bool(on)
            if not self._enabled:
                await self._stop_proc()
                self._attempt = 0
                self._next_start = 0.0
                await self._set_state("stopped")
                return
        await self.tick()

    async def restart(self) -> None:
        """User-requested restart: start a fresh daemon now, with the back-off reset."""
        async with self._lock:
            if not self._enabled or self.state == "desktop":
                return
            await self._stop_proc()
            self._attempt = 0
            self._next_start = 0.0
            await self._set_state("stopped")
        await self.tick()

    async def tick(self) -> None:
        """Called every 0.5 s by main: Desktop Mode check, display follow and death check."""
        async with self._lock:
            if not self._enabled:
                return
            try:
                await self._tick()
            except Exception:
                self._log.exception("daemon supervisor tick failed")

    # -- internals -----------------------------------------------------------

    async def _tick(self) -> None:
        if await asyncio.to_thread(self._is_desktop):
            if self.state != "desktop":
                self._log.info("Desktop Mode detected: leaving kdeconnectd to Plasma")
                await self._stop_proc()
                self._attempt = 0
                self._next_start = 0.0
                await self._set_state("desktop")
            return

        if self._proc is not None and self._proc.poll() is not None:
            await self._on_unexpected_exit()

        output = await asyncio.to_thread(self._run, XPROP_ARGV)
        display = focused_display(output)
        if display is None:
            display = await self._unknown_focus(output)
            if display is None:
                return  # keep whatever runs, try again next tick
        else:
            self._focus_unknown_since = None

        if self._proc is not None:
            if display != self.display:
                self._log.info("Focused display changed %s -> %s: restarting kdeconnectd", self.display, display)
                await self._stop_proc()
                await self._start(display)
            return

        if self._clock() >= self._next_start:
            await self._start(display)
        elif self.state == "desktop":
            await self._set_state("stopped")

    async def _unknown_focus(self, output: str) -> str | None:
        """Focus unreadable: log why once, then after FOCUS_FALLBACK start on :0 rather than never."""
        now = self._clock()
        if self._focus_unknown_since is None:
            self._focus_unknown_since = now
            self._log.warning("Cannot read the focused app from xprop: %r", output.strip()[:300])
        if self.state == "desktop":
            await self._set_state("stopped")
        if self._proc is not None or now - self._focus_unknown_since < FOCUS_FALLBACK:
            return None
        return self.display or ":0"

    async def _on_unexpected_exit(self) -> None:
        proc = self._proc
        assert proc is not None
        code = proc.poll()
        uptime = self._clock() - self._started_at
        await self._stop_proc()  # clean up the rest of the group (e.g. a private dbus-daemon)
        self.restarts += 1
        if uptime >= UPTIME_RESET:
            self._attempt = 0
        delay = self._backoff[min(self._attempt, len(self._backoff) - 1)]
        self._attempt += 1
        self._next_start = self._clock() + delay
        self._log.error("kdeconnectd exited unexpectedly (status %s); restarting in %ss", code, delay)
        await self._set_state("stopped")

    async def _start(self, display: str) -> None:
        uid = self._uid if self._uid is not None else _deck_uid()
        address, private = bus_address(uid, self._exists)
        argv = ["/bin/bash", str(self._script), display, address, "1" if private else "0"]
        try:
            strays = await asyncio.to_thread(self._kill_strays)
        except Exception:
            self._log.exception("failed to stop stray kdeconnectd")
        else:
            if strays:
                self._log.warning("Stopped %s stray kdeconnectd process(es) before starting", strays)
        self._log.info("Starting kdeconnectd on DISPLAY %s, bus %s", display, address)
        self.display = display
        try:
            self._proc = self._spawn(argv)
        except Exception:
            self._log.exception("failed to start %s", self._script)
            self._proc = None
            self.restarts += 1
            delay = self._backoff[min(self._attempt, len(self._backoff) - 1)]
            self._attempt += 1
            self._next_start = self._clock() + delay
            await self._set_state("stopped")
            return
        self._started_at = self._clock()
        self.bus = address
        await self._set_state("running")

    async def _stop_proc(self) -> None:
        proc, self._proc = self._proc, None
        self.bus = None
        if proc is None:
            return
        try:
            await asyncio.to_thread(proc.stop)
        except Exception:
            self._log.exception("failed to stop kdeconnectd (pid %s)", proc.pid)

    async def _set_state(self, state: State) -> None:
        """Set the state; on_state fires when the state or the bus address changed."""
        self.state = state
        key = (state, self.bus)
        if key == self._notified:
            return
        self._notified = key
        if self._on_state is not None:
            try:
                await self._on_state(state)
            except Exception:
                self._log.exception("on_state callback failed")
