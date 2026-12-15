"""The DBus helper: runs as `deck`, talks to kdeconnectd, speaks JSON lines on stdin/stdout.

Requests `{"id", "op", "args"}` get `{"id", "ok", "result"?, "error"?}`. Events are
`{"event": "snapshot", "data": snapshot}` (debounced after any KDE Connect signal) and
`{"event": "toast", "data": {"kind", "title", "body", "device", "app"}}`.

Runs under the system Python (3.9+), so keep the syntax compatible.
"""

from __future__ import annotations

import json
import os
import sys
import threading
import time
from pathlib import Path
from typing import Any, Callable, Dict, Optional, Set, TextIO
from urllib.parse import unquote, urlparse

from kdeconnect_deck import kdeconfig
from kdeconnect_deck.bus import BusError, KdeConnectBus
from kdeconnect_deck.model import build_snapshot

DEBOUNCE = 0.3
MAX_ERROR = 60
DEVICES_PREFIX = "/modules/kdeconnect/devices/"


def _device_of(path: str) -> Optional[str]:
    if not path.startswith(DEVICES_PREFIX):
        return None
    return path[len(DEVICES_PREFIX):].split("/", 1)[0] or None


def _bool(v: Any) -> bool:
    if not isinstance(v, bool):
        raise ValueError("expected a boolean")
    return v


def _str(v: Any) -> str:
    if not isinstance(v, str):
        raise ValueError("expected a string")
    return v


class Helper:
    def __init__(self, bus: Any, out: TextIO, home: Path, clock: Callable[[], float] = time.monotonic) -> None:
        self.bus = bus
        self._out = out
        self._home = Path(home)
        self._clock = clock
        self._write_lock = threading.Lock()
        self._state_lock = threading.Lock()
        self._due: Optional[float] = None
        self._names: Dict[str, str] = {}
        self._announced_pairing: Set[str] = set()
        self._ops: Dict[str, Callable[[dict], Any]] = {
            "snapshot": lambda a: self.snapshot(),
            "set_plugin_enabled": lambda a: self._mutate(
                self.bus.set_plugin_enabled, _str(a["dev"]), _str(a["plugin"]), _bool(a["on"])),
            "pair": lambda a: self._mutate(self.bus.pair_action, _str(a["dev"]), _str(a["action"])),
            "set_device_name": lambda a: self._mutate(self.bus.set_announced_name, _str(a["name"])),
            "get_commands": lambda a: kdeconfig.read_commands(self._home, _str(a["dev"])),
            "add_command": lambda a: self._config(
                a, kdeconfig.RUNCOMMAND, kdeconfig.add_command, _str(a["name"]), _str(a["command"])),
            "remove_command": lambda a: self._config(a, kdeconfig.RUNCOMMAND, kdeconfig.remove_command,
                                                     _str(a["key"])),
            "get_incoming_path": lambda a: kdeconfig.read_incoming_path(self._home, _str(a["dev"])),
            "set_incoming_path": lambda a: self._config(a, kdeconfig.SHARE, kdeconfig.write_incoming_path,
                                                        _str(a["path"])),
        }

    # Output

    def _send(self, obj: dict) -> None:
        line = json.dumps(obj, ensure_ascii=False)
        with self._write_lock:
            self._out.write(line + "\n")
            self._out.flush()

    def _event(self, name: str, data: Any) -> None:
        self._send({"event": name, "data": data})

    def _toast(self, kind: str, title: str, body: str, dev: Optional[str], app: Optional[str] = None) -> None:
        self._event("toast", {"kind": kind, "title": title, "body": body,
                              "device": self._device_name(dev) if dev else None, "app": app})

    # Requests

    def handle(self, line: str) -> None:
        try:
            req = json.loads(line)
            rid, op, args = req["id"], req["op"], req.get("args") or {}
        except (ValueError, KeyError, TypeError):
            print(f"bad request: {line[:200]!r}", file=sys.stderr)
            return
        fn = self._ops.get(op)
        if fn is None:
            self._send({"id": rid, "ok": False, "error": f"unknown op: {op}"[:MAX_ERROR]})
            return
        try:
            self._send({"id": rid, "ok": True, "result": fn(args)})
        except (BusError, OSError, ValueError, KeyError, TypeError) as e:
            msg = str(e) or type(e).__name__
            print(f"op {op} failed: {msg}", file=sys.stderr)
            self._send({"id": rid, "ok": False, "error": msg[:MAX_ERROR]})

    def _mutate(self, fn: Callable[..., Any], *args: Any) -> None:
        fn(*args)
        self.schedule()

    def _config(self, a: dict, plugin: str, fn: Callable[..., Any], *args: Any) -> Any:
        dev = _str(a["dev"])
        result = fn(self._home, dev, *args)
        self.bus.emit_config_changed(dev, plugin)
        return result

    # Snapshots

    def snapshot(self) -> dict:
        snap = build_snapshot(self.bus)
        requested = set()
        for d in snap["devices"]:
            self._names[d["id"]] = d["name"]
            if d["pairRequestedByPeer"]:
                requested.add(d["id"])
        with self._state_lock:
            new = requested - self._announced_pairing
            self._announced_pairing = requested
        for dev in sorted(new):
            name = self._names.get(dev, dev)
            self._toast("pairing", "Pairing request", f"{name} wants to pair", dev)
        return snap

    def publish_snapshot(self) -> None:
        self._event("snapshot", self.snapshot())

    def schedule(self) -> None:
        """Publish a snapshot DEBOUNCE seconds after the first of a burst of changes."""
        with self._state_lock:
            if self._due is None:
                self._due = self._clock() + DEBOUNCE

    def flush_due(self) -> None:
        with self._state_lock:
            if self._due is None or self._clock() < self._due:
                return
            self._due = None
        self.publish_snapshot()

    def _device_name(self, dev: str) -> str:
        if dev not in self._names:
            try:
                self._names[dev] = str(self.bus.device_props(dev).get("name") or dev)
            except BusError:
                return dev
        return self._names[dev]

    # Signals (called from the watch thread)

    def on_signal(self, path: str, iface: str, member: str, args: tuple) -> None:
        dev = _device_of(path)
        try:
            if member == "notificationPosted" and dev and args:
                n = self.bus.notification(dev, str(args[0]))
                if not n.get("silent"):
                    app = n.get("appName") or ""
                    self._toast("notification", n.get("title") or app or "Notification", n.get("text") or "",
                                dev, app or None)
            elif member == "callReceived" and len(args) >= 3 and args[0] == "ringing":
                self._toast("call", "Incoming call", str(args[2] or args[1]), dev)
            elif member == "shareReceived" and args:
                p = Path(unquote(urlparse(str(args[0])).path))
                self._toast("file", "File received", f"{p.name} · saved to {p.parent}", dev)
        except BusError as e:
            print(f"signal {member} failed: {e}", file=sys.stderr)
        self.schedule()

    # Process

    def _watch_loop(self, stopping: threading.Event) -> None:
        while not stopping.is_set():
            try:
                self.bus.watch(self.on_signal, on_subscribed=self.schedule)
            except BusError as e:
                print(f"watch failed: {e}", file=sys.stderr)
            if not stopping.wait(1.0):
                self.schedule()

    def _flush_loop(self, stopping: threading.Event) -> None:
        while not stopping.wait(0.05):
            try:
                self.flush_due()
            except Exception as e:  # noqa: BLE001 - keep the helper alive
                print(f"snapshot failed: {e!r}", file=sys.stderr)

    def run(self, stdin: TextIO) -> None:
        stopping = threading.Event()
        threads = [threading.Thread(target=self._watch_loop, args=(stopping,), daemon=True),
                   threading.Thread(target=self._flush_loop, args=(stopping,), daemon=True)]
        for t in threads:
            t.start()
        self.schedule()
        try:
            for line in stdin:
                if line.strip():
                    self.handle(line)
        finally:
            stopping.set()
            self.bus.stop()
            self.bus.close()


def main() -> None:
    sys.stdout.reconfigure(line_buffering=True)  # type: ignore[attr-defined]
    home = Path(os.environ.get("HOME") or Path.home())
    Helper(KdeConnectBus(), sys.stdout, home).run(sys.stdin)


if __name__ == "__main__":
    main()
