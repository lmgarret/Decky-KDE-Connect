"""Root-side client for the helper process (kdeconnect_deck.helper).

Speaks the JSON-lines protocol over the helper's stdin/stdout, restarts the
helper with back-off when it dies, and never lets a request hang or raise.
"""

from __future__ import annotations

import asyncio
import json
import time
from logging import Logger
from pathlib import Path
from typing import Any, Awaitable, Callable

from .env import system_env

UPTIME_RESET = 60.0  # seconds of uptime after which the back-off starts over
STOP_TIMEOUT = 2.0
LINE_LIMIT = 16 * 1024 * 1024  # snapshots can be large; asyncio's default is 64 KiB


def build_helper_argv(plugin_dir: Path, uid: int, user: str, home: str,
                      bus_address: str) -> tuple[list[str], dict[str, str]]:
    """Command line and environment that start the helper as `user`."""
    plugin_dir = Path(plugin_dir)
    argv = [
        "sudo", "-u", user, "env", "-i",
        f"HOME={home}",
        f"USER={user}",
        f"XDG_RUNTIME_DIR=/run/user/{uid}",
        f"DBUS_SESSION_BUS_ADDRESS={bus_address}",
        f"PYTHONPATH={plugin_dir}/py_modules:{plugin_dir}/py_modules/vendor",
        "LD_LIBRARY_PATH=/usr/lib:/usr/lib64",
        "PATH=/usr/bin:/bin",
        "/usr/bin/python3", "-m", "kdeconnect_deck.helper",
    ]
    return argv, system_env()


class HelperClient:
    def __init__(self, argv: list[str], env: dict[str, str],
                 on_event: Callable[[str, Any], Awaitable[None]], log: Logger,
                 timeout: float = 5.0, backoff: tuple[float, ...] = (1, 2, 5, 10, 30),
                 on_exit: Callable[[str], Awaitable[None]] | None = None):
        """`on_exit(reason)` runs whenever the helper dies or fails to start while it should run."""
        self._argv = list(argv)
        self._on_exit = on_exit
        self.last_error: str | None = None
        self._env = dict(env)
        self._on_event = on_event
        self._log = log
        self._timeout = timeout
        self._backoff = tuple(backoff) or (1,)
        self._proc: asyncio.subprocess.Process | None = None
        self._loop_task: asyncio.Task | None = None
        self._pending: dict[int, asyncio.Future] = {}
        self._next_id = 0
        self._want = False
        self._write_lock = asyncio.Lock()
        self.starts = 0  # number of spawn attempts, for diagnostics and tests

    @property
    def running(self) -> bool:
        return self._proc is not None and self._proc.returncode is None

    @property
    def pid(self) -> int | None:
        return self._proc.pid if self.running else None

    async def start(self) -> None:
        """Start the helper (if not already started). Never raises."""
        if self._want:
            return
        self._want = True
        await self._spawn()
        self._loop_task = asyncio.create_task(self._supervise())

    async def stop(self) -> None:
        """Stop the helper and do not restart it."""
        self._want = False
        task, self._loop_task = self._loop_task, None
        if task is not None:
            task.cancel()
            try:
                await task
            except (asyncio.CancelledError, Exception):
                pass
        await self._terminate()
        self._fail_pending("helper not running")

    async def request(self, op: str, **args) -> dict:
        """Send a request; returns {"ok", "result"?, "error"?}. Never raises."""
        proc = self._proc
        if proc is None or proc.returncode is not None or proc.stdin is None:
            return {"ok": False, "error": "helper not running"}
        self._next_id += 1
        rid = self._next_id
        fut = asyncio.get_running_loop().create_future()
        self._pending[rid] = fut
        try:
            line = json.dumps({"id": rid, "op": op, "args": args}) + "\n"
            async with self._write_lock:
                proc.stdin.write(line.encode())
                await asyncio.wait_for(proc.stdin.drain(), self._timeout)
            return await asyncio.wait_for(fut, self._timeout)
        except asyncio.TimeoutError:
            return {"ok": False, "error": "timeout"}
        except (BrokenPipeError, ConnectionResetError, RuntimeError):
            return {"ok": False, "error": "helper not running"}
        except Exception as e:  # never raise to callers
            self._log.exception("helper request %s failed", op)
            return {"ok": False, "error": str(e)[:60] or type(e).__name__}
        finally:
            self._pending.pop(rid, None)

    # -- internals -----------------------------------------------------------

    async def _spawn(self) -> bool:
        self.starts += 1
        try:
            self._proc = await asyncio.create_subprocess_exec(
                *self._argv,
                stdin=asyncio.subprocess.PIPE,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
                env=self._env,
                limit=LINE_LIMIT,
            )
        except Exception as e:
            self._proc = None
            self._log.error("helper failed to start: %s", e)
            await self._exited(f"helper failed to start: {e}")
            return False
        self._log.info("helper started (pid %s)", self._proc.pid)
        return True

    async def _supervise(self) -> None:
        attempt = 0
        while self._want:
            proc = self._proc
            started = time.monotonic()
            if proc is not None:
                readers = [asyncio.create_task(self._read_stdout(proc)),
                           asyncio.create_task(self._read_stderr(proc))]
                try:
                    await proc.wait()
                    await asyncio.wait(readers, timeout=1.0)
                finally:
                    for r in readers:
                        r.cancel()
                self._fail_pending("helper exited")
                if not self._want:
                    return
                self._log.error("helper exited with status %s", proc.returncode)
                await self._exited(f"helper exited (status {proc.returncode})")
                if time.monotonic() - started >= UPTIME_RESET:
                    attempt = 0
            delay = self._backoff[min(attempt, len(self._backoff) - 1)]
            attempt += 1
            self._log.info("restarting helper in %ss", delay)
            await asyncio.sleep(delay)
            if not self._want:
                return
            await self._spawn()

    async def _exited(self, reason: str) -> None:
        self.last_error = reason
        if self._on_exit is not None:
            try:
                await self._on_exit(reason)
            except Exception:  # noqa: BLE001 - a callback must not stop supervision
                self._log.exception("helper on_exit callback failed")

    async def _read_stdout(self, proc: asyncio.subprocess.Process) -> None:
        assert proc.stdout is not None
        while True:
            try:
                raw = await proc.stdout.readline()
            except ValueError:  # line longer than LINE_LIMIT
                self._log.error("helper sent an oversized line")
                continue
            if not raw:
                return
            try:
                msg = json.loads(raw)
            except ValueError:
                self._log.warning("helper sent invalid JSON: %r", raw[:200])
                continue
            if not isinstance(msg, dict):
                continue
            if "id" in msg:
                fut = self._pending.get(msg["id"])
                if fut is not None and not fut.done():
                    fut.set_result({k: v for k, v in msg.items() if k != "id"})
            elif "event" in msg:
                try:
                    await self._on_event(msg["event"], msg.get("data"))
                except Exception:
                    self._log.exception("event handler failed for %s", msg.get("event"))

    async def _read_stderr(self, proc: asyncio.subprocess.Process) -> None:
        assert proc.stderr is not None
        while True:
            try:
                raw = await proc.stderr.readline()
            except ValueError:
                continue
            if not raw:
                return
            self._log.info("helper: %s", raw.decode(errors="replace").rstrip())

    async def _terminate(self) -> None:
        proc = self._proc
        if proc is None or proc.returncode is not None:
            return
        try:
            proc.terminate()
            try:
                await asyncio.wait_for(proc.wait(), STOP_TIMEOUT)
            except asyncio.TimeoutError:
                proc.kill()
                await proc.wait()
        except ProcessLookupError:
            pass
        self._log.info("helper stopped")

    def _fail_pending(self, error: str) -> None:
        for fut in self._pending.values():
            if not fut.done():
                fut.set_result({"ok": False, "error": error})
