"""Decky entry point: callables, events and lifecycle.

`Backend` holds the logic with its dependencies injected (tests build it with fakes);
`Plugin` is the thin class Decky loads, delegating to a module-level `Backend` built in `_main`.

Events: `snapshot` (devices and daemon state) and `toast` ({"kind", "title", "body", "device", "app"}).
Every callable catches its errors and returns `{"ok": False, "error": <short text>}` or an empty value.
"""

from __future__ import annotations

import asyncio
import functools
import logging
import pwd
import time
from collections.abc import Awaitable, Callable
from pathlib import Path
from typing import Any

import decky  # type: ignore[import-not-found]

from kdeconnect_deck.daemon import ScriptProcess, Supervisor
from kdeconnect_deck.helper_client import HelperClient, build_helper_argv
from kdeconnect_deck.log import setup_logging, tail
from kdeconnect_deck.settings import DEFAULTS, Settings, read_boot_id

DECK_USER = "deck"
TICK = 2.0  # supervisor check (focused display, Desktop Mode): each runs xprop and pgrep
STARTUP_GRACE = 30.0  # seconds a daemon not (yet) on the bus shows as "starting", not "stopped"
LOG_LINES_DEFAULT = 200
LOG_LINES_MAX = 500
DAEMON_LOG = "kdeconnectd.log"
DAEMON_LOG_MAX = 1_000_000
NAME_MAX = 32
PAIR_ACTIONS = ("request", "accept", "reject", "unpair")
USER_SETTINGS = ("startOnBoot", "callToasts", "fileToasts")
TOAST_SETTING = {"call": "callToasts", "file": "fileToasts"}

OK = {"ok": True, "error": None}
NOT_RUNNING = {"ok": False, "error": "KDE Connect is not running"}

Emit = Callable[[str, Any], Awaitable[None]]
HelperFactory = Callable[[str, Emit, Callable[[str], Awaitable[None]]], Any]


def _fail(error: str) -> dict:
    return {"ok": False, "error": error}


def empty_snapshot(state: str = "stopped", error: str | None = None, restarts: int = 0) -> dict:
    return {"daemon": "desktop" if state == "desktop" else "stopped", "announcedName": "", "error": error,
            "devices": [], "restarts": restarts}


class Backend:
    def __init__(self, settings: Settings, supervisor: Any, helper_factory: HelperFactory, emit: Emit,
                 log: logging.Logger, log_dir: Path, clock: Callable[[], float] = time.monotonic) -> None:
        self.settings = settings
        self.supervisor = supervisor
        self._helper_factory = helper_factory
        self._emit = emit
        self._log = log
        self._log_dir = Path(log_dir)
        self._helper: Any = None
        self._helper_error: str | None = None
        self._helper_lock = asyncio.Lock()
        self._clock = clock
        self._waiting_since: float | None = None  # when the daemon was last expected but not on the bus
        self._last_daemon: str | None = None  # daemon status of the last snapshot handed out

    # Helper lifecycle

    async def on_state(self, state: str) -> None:
        """Supervisor state changed: run a helper on the daemon's bus while it is running."""
        async with self._helper_lock:
            bus = self.supervisor.bus if state == "running" else None
            if self._helper is not None and self._helper.bus != bus:
                await self._helper.stop()
                self._helper = None
            if bus and self._helper is None:
                self._helper_error = None
                self._helper = self._helper_factory(bus, self._on_helper_event, self._on_helper_exit)
                await self._helper.start()
        if state != "running":  # when running, the helper's first snapshot follows shortly
            await self._emit("snapshot", self._empty_snapshot())

    async def _on_helper_exit(self, reason: str) -> None:
        self._helper_error = reason
        if self.supervisor.state == "running":
            await self._emit("snapshot", self._empty_snapshot())

    async def stop(self) -> None:
        await self.supervisor.set_enabled(False)
        async with self._helper_lock:
            if self._helper is not None:
                await self._helper.stop()
                self._helper = None

    async def _on_helper_event(self, name: str, data: Any) -> None:
        if name == "snapshot" and isinstance(data, dict):
            self._helper_error = None
            await self._emit("snapshot", self._decorate(data))
        elif name == "toast" and isinstance(data, dict):
            key = TOAST_SETTING.get(data.get("kind", ""))
            if key is None or self.settings.get()[key]:
                await self._emit("toast", data)

    async def _request(self, op: str, **args: Any) -> dict:
        helper = self._helper
        if helper is None or not helper.running:
            return NOT_RUNNING
        try:
            return await helper.request(op, **args)
        except Exception as e:  # noqa: BLE001 - callables never raise
            self._log.exception("request %s failed", op)
            return _fail(str(e)[:60] or "Failed")

    async def _result(self, op: str, **args: Any) -> dict:
        r = await self._request(op, **args)
        return OK if r.get("ok") else _fail(r.get("error") or "Failed")

    async def _value(self, op: str, default: Any, **args: Any) -> Any:
        r = await self._request(op, **args)
        return r.get("result", default) if r.get("ok") else default

    # Snapshots

    def _empty_snapshot(self) -> dict:
        state = self.supervisor.state
        error = self._helper_error if state == "running" else None
        return self._with_status(empty_snapshot(state, error, self.supervisor.restarts))

    def _decorate(self, snap: dict) -> dict:
        if self.supervisor.state != "running":
            return self._empty_snapshot()
        return self._with_status({**snap, "restarts": self.supervisor.restarts})

    def _with_status(self, snap: dict) -> dict:
        """Report a daemon that is enabled but not on the bus yet as "starting" for STARTUP_GRACE.

        Right after the plugin loads, a restart or a crash, kdeconnectd takes a few
        seconds to come up: that is not worth a red "stopped" warning.
        """
        expected = self.supervisor.enabled and self.supervisor.state != "desktop"
        if snap["daemon"] == "stopped" and expected and not snap.get("error"):
            now = self._clock()
            if self._waiting_since is None:
                self._waiting_since = now
            if now - self._waiting_since < STARTUP_GRACE:
                snap = {**snap, "daemon": "starting"}
        elif snap["daemon"] != "stopped" or not expected:
            self._waiting_since = None
        self._last_daemon = snap["daemon"]
        return snap

    async def tick(self) -> None:
        """Supervise the daemon; once the grace runs out, publish the real state of a daemon still not up."""
        await self.supervisor.tick()
        if (self._last_daemon == "starting" and self._waiting_since is not None
                and self._clock() - self._waiting_since >= STARTUP_GRACE):
            await self._emit("snapshot", await self.get_snapshot())

    async def get_snapshot(self) -> dict:
        r = await self._request("snapshot")
        if r.get("ok") and isinstance(r.get("result"), dict):
            return self._decorate(r["result"])
        return self._empty_snapshot()

    # Callables

    async def is_enabled(self) -> bool:
        return self.settings.get()["enabled"]

    async def set_enabled(self, on: Any) -> dict:
        if not isinstance(on, bool):
            return _fail("Invalid value")
        self.settings.set("enabled", on)
        try:
            await self.supervisor.set_enabled(on)
        except Exception:  # noqa: BLE001
            self._log.exception("set_enabled failed")
            return _fail("Failed")
        return OK

    async def set_plugin_enabled(self, dev: str, plugin: str, on: bool) -> dict:
        return await self._result("set_plugin_enabled", dev=dev, plugin=plugin, on=on)

    async def pair(self, dev: str, action: str) -> dict:
        if action not in PAIR_ACTIONS:
            return _fail("Invalid action")
        return await self._result("pair", dev=dev, action=action)

    async def get_commands(self, dev: str) -> list:
        return await self._value("get_commands", [], dev=dev)

    async def add_command(self, dev: str, name: str, command: str) -> dict:
        if not str(name).strip() or not str(command).strip():
            return _fail("Name and command are required")
        return await self._result("add_command", dev=dev, name=name.strip(), command=command.strip())

    async def remove_command(self, dev: str, key: str) -> dict:
        return await self._result("remove_command", dev=dev, key=key)

    async def get_incoming_path(self, dev: str) -> str | None:
        return await self._value("get_incoming_path", None, dev=dev)

    async def set_incoming_path(self, dev: str, path: str) -> dict:
        if not str(path).strip():
            return _fail("Invalid folder")
        return await self._result("set_incoming_path", dev=dev, path=path.strip())

    async def set_device_name(self, name: Any) -> dict:
        name = name.strip() if isinstance(name, str) else ""
        if not name or len(name) > NAME_MAX:
            return _fail("Invalid name")
        return await self._result("set_device_name", name=name)

    async def get_settings(self) -> dict:
        return self.settings.get()

    async def set_setting(self, key: str, value: Any) -> dict:
        if key not in USER_SETTINGS or not self.settings.set(key, value):
            return _fail("Invalid setting")
        return OK

    async def restart_daemon(self) -> dict:
        self._waiting_since = None  # a fresh start gets a fresh grace
        try:
            await self.supervisor.restart()
        except Exception:  # noqa: BLE001
            self._log.exception("restart failed")
            return _fail("Failed")
        return OK

    async def get_logs(self, lines: Any = LOG_LINES_DEFAULT) -> list[str]:
        if not isinstance(lines, int) or isinstance(lines, bool):
            lines = LOG_LINES_DEFAULT
        lines = max(1, min(lines, LOG_LINES_MAX))
        return (tail(self._log_dir / "plugin.log", lines) + ["--- kdeconnectd ---"]
                + tail(self._log_dir / DAEMON_LOG, lines))


def _rotate(path: Path, max_bytes: int) -> None:
    try:
        if path.stat().st_size > max_bytes:
            path.replace(path.with_name(path.name + ".1"))
    except OSError:
        pass


class _BusHelper(HelperClient):
    """A helper client that remembers which bus it serves."""

    def __init__(self, bus: str, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self.bus = bus


def launch_script(plugin_dir: Path) -> Path:
    """`make zip` keeps `defaults/`; Decky's store packaging copies its files into the plugin root.

    defaults/ wins: installing over an older version can leave its root script behind.
    """
    bundled = plugin_dir / "defaults" / "run_kde_connect.sh"
    return bundled if bundled.exists() else plugin_dir / "run_kde_connect.sh"


_backend: Backend | None = None
_tick_task: asyncio.Task | None = None


def _build() -> Backend:
    log_dir = Path(decky.DECKY_PLUGIN_LOG_DIR)
    plugin_dir = Path(decky.DECKY_PLUGIN_DIR)
    log = setup_logging(log_dir)
    _rotate(log_dir / DAEMON_LOG, DAEMON_LOG_MAX)
    deck = pwd.getpwnam(DECK_USER)

    def helper_factory(bus: str, on_event: Emit, on_exit: Callable[[str], Awaitable[None]]) -> HelperClient:
        argv, env = build_helper_argv(plugin_dir, deck.pw_uid, DECK_USER, deck.pw_dir, bus)
        return _BusHelper(bus, argv, env, on_event, log, on_exit=on_exit)

    backend: Backend | None = None

    async def on_state(state: str) -> None:  # the supervisor and the backend each need the other
        if backend is not None:
            await backend.on_state(state)

    supervisor = Supervisor(launch_script(plugin_dir),
                            spawn=functools.partial(ScriptProcess.spawn, output=log_dir / DAEMON_LOG),
                            log=log, uid=deck.pw_uid, on_state=on_state)
    backend = Backend(Settings(Path(decky.DECKY_PLUGIN_SETTINGS_DIR) / "settings.json"), supervisor,
                      helper_factory, decky.emit, log, log_dir)
    return backend


async def _tick_loop(backend: Backend) -> None:
    while True:
        try:
            await backend.tick()
        except Exception:  # noqa: BLE001 - keep supervising
            logging.getLogger("kdeconnect_deck").exception("tick failed")
        await asyncio.sleep(TICK)


def _delegate(name: str, unloaded: Callable[[], Any] = lambda: dict(NOT_RUNNING)) -> Callable[..., Awaitable[Any]]:
    """A callable for Decky; `unloaded()` is its answer when the backend failed to load."""

    async def call(self: Any, *args: Any) -> Any:
        if _backend is None:
            return unloaded()
        return await getattr(_backend, name)(*args)

    call.__name__ = name
    return call


class Plugin:
    get_snapshot = _delegate("get_snapshot", lambda: empty_snapshot(error="KDE Connect plugin failed to load"))
    is_enabled = _delegate("is_enabled", lambda: False)
    set_enabled = _delegate("set_enabled")
    set_plugin_enabled = _delegate("set_plugin_enabled")
    pair = _delegate("pair")
    get_commands = _delegate("get_commands", list)
    add_command = _delegate("add_command")
    remove_command = _delegate("remove_command")
    get_incoming_path = _delegate("get_incoming_path", lambda: None)
    set_incoming_path = _delegate("set_incoming_path")
    set_device_name = _delegate("set_device_name")
    get_settings = _delegate("get_settings", lambda: {k: v for k, v in DEFAULTS.items() if k != "bootId"})
    set_setting = _delegate("set_setting")
    restart_daemon = _delegate("restart_daemon")
    get_logs = _delegate("get_logs", lambda: tail(Path(decky.DECKY_PLUGIN_LOG_DIR) / "plugin.log", LOG_LINES_DEFAULT))

    async def _main(self) -> None:
        global _backend, _tick_task
        try:
            _backend = _build()
            enabled = _backend.settings.resolve_enabled_on_load(read_boot_id())
            _backend._log.info("KDE Connect plugin loaded, enabled=%s", enabled)
            await _backend.supervisor.set_enabled(enabled)
            _tick_task = asyncio.get_event_loop().create_task(_tick_loop(_backend))
        except Exception:  # noqa: BLE001
            decky.logger.exception("KDE Connect plugin failed to start")

    async def _unload(self) -> None:
        global _backend, _tick_task
        if _tick_task is not None:
            _tick_task.cancel()
            _tick_task = None
        if _backend is not None:
            await _backend.stop()
            _backend = None
