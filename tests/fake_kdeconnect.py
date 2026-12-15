"""A jeepney-based fake `org.kde.kdeconnect` service and a private dbus-daemon, for integration tests."""

from __future__ import annotations

import contextlib
import shutil
import socket
import subprocess
import threading
import time
from collections.abc import Iterator
from pathlib import Path
from typing import Any

from jeepney import DBusAddress, HeaderFields, MessageType, message_bus, new_error, new_method_return, new_signal
from jeepney.io.blocking import DBusConnection, open_dbus_connection

SERVICE = "org.kde.kdeconnect"
DEVICES = "/modules/kdeconnect/devices"
PROPS = "org.freedesktop.DBus.Properties"
UNKNOWN_METHOD = "org.freedesktop.DBus.Error.UnknownMethod"

# KDE types for the properties the fake serves.
_SIGS = {bool: "b", int: "i", str: "s", list: "as"}


@contextlib.contextmanager
def private_bus(tmp: Path) -> Iterator[str]:
    """Run a private dbus-daemon; yield its address."""
    exe = shutil.which("dbus-daemon")
    assert exe, "dbus-daemon not installed"
    address = f"unix:path={tmp}/bus"
    proc = subprocess.Popen([exe, "--session", f"--address={address}", "--nofork", "--print-address"],
                            stdout=subprocess.PIPE, text=True)
    try:
        assert proc.stdout.readline().strip(), "dbus-daemon gave no address"
        yield address
    finally:
        proc.terminate()
        proc.wait(5)


class FakeKdeConnect:
    """Owns `org.kde.kdeconnect` and serves a daemon with devices `pixel` (paired) and `tab` (asks to pair).

    `calls` records `(member, path_tail)` for every method call on a device or daemon object.
    Only `cancelPairing` exists unless `has_reject_pairing` is set.
    """

    def __init__(self, address: str, *, has_reject_pairing: bool = False) -> None:
        self.has_reject_pairing = has_reject_pairing
        self.calls: list[tuple[str, str]] = []
        self.enabled: dict[tuple[str, str], bool] = {}
        self.announced = "Steam Deck"
        self.devices: dict[str, dict[str, Any]] = {
            "pixel": {"type": "smartphone", "name": "Pixel 8", "isReachable": True, "isPaired": True,
                      "isPairRequested": False, "isPairRequestedByPeer": False, "verificationKey": "AB12",
                      "supportedPlugins": ["kdeconnect_battery", "kdeconnect_connectivity_report"]},
            "tab": {"type": "tablet", "name": "Tab S9", "isReachable": True, "isPaired": False,
                    "isPairRequested": False, "isPairRequestedByPeer": True, "verificationKey": "CD34",
                    "supportedPlugins": []},
        }
        self.plugin_objects: dict[str, tuple[str, dict[str, Any]]] = {
            f"{DEVICES}/pixel/battery": ("org.kde.kdeconnect.device.battery", {"charge": 80, "isCharging": True}),
            f"{DEVICES}/pixel/connectivity_report": (
                "org.kde.kdeconnect.device.connectivity_report",
                {"cellularNetworkType": "5G", "cellularNetworkStrength": 3}),
        }
        self._send_lock = threading.Lock()
        self._conn: DBusConnection = open_dbus_connection(address)
        reply = self._conn.send_and_get_reply(message_bus.RequestName(SERVICE))
        assert reply.body == (1,), reply.body  # primary owner
        self._thread = threading.Thread(target=self._serve, daemon=True)
        self._thread.start()

    def close(self) -> None:
        with contextlib.suppress(OSError):
            self._conn.sock.shutdown(socket.SHUT_RDWR)
        self._thread.join(5)
        self._conn.close()

    def emit(self, path: str, iface: str, member: str, signature: str | None = None, args: tuple = ()) -> None:
        self._send(new_signal(DBusAddress(path, interface=iface), member, signature, args))

    def _send(self, msg) -> None:
        with self._send_lock:
            self._conn.send(msg)

    def _serve(self) -> None:
        while True:
            try:
                msg = self._conn.receive()
            except OSError:
                return
            if msg.header.message_type != MessageType.method_call:
                continue
            try:
                reply = self._handle(msg)
            except LookupError as e:
                reply = new_error(msg, UNKNOWN_METHOD, "s", (str(e),))
            self._send(reply)

    def _handle(self, msg):
        f = msg.header.fields
        path, iface, member = f[HeaderFields.path], f.get(HeaderFields.interface), f[HeaderFields.member]
        if iface == PROPS:
            return self._props(msg, path, member)
        self.calls.append((member, path.rsplit("/", 1)[-1]))
        if path == "/modules/kdeconnect":
            if member == "devices":
                return new_method_return(msg, "as", (list(self.devices),))
            if member == "announcedName":
                return new_method_return(msg, "s", (self.announced,))
            if member == "setAnnouncedName":
                self.announced = msg.body[0]
                return new_method_return(msg)
        elif path.startswith(DEVICES + "/") and path.count("/") == 4:
            dev = path.rsplit("/", 1)[-1]
            if member == "isPluginEnabled":
                return new_method_return(msg, "b", (self.enabled.get((dev, msg.body[0]), False),))
            if member == "setPluginEnabled":
                self.enabled[(dev, msg.body[0])] = msg.body[1]
                return new_method_return(msg)
            if member == "loadedPlugins":
                return new_method_return(msg, "as", (self.devices[dev]["supportedPlugins"],))
            pair_methods = {"requestPairing", "acceptPairing", "cancelPairing", "unpair"}
            if member in pair_methods or (member == "rejectPairing" and self.has_reject_pairing):
                return new_method_return(msg)
        raise LookupError(f"No such method {member} on {path}")

    def _props(self, msg, path: str, member: str):
        if path.startswith(DEVICES + "/") and path.count("/") == 4:
            props = self.devices[path.rsplit("/", 1)[-1]]
        elif path in self.plugin_objects:
            props = self.plugin_objects[path][1]
        else:
            raise LookupError(f"No object {path}")
        if member == "GetAll":
            return new_method_return(msg, "a{sv}", ({k: (_SIGS[type(v)], v) for k, v in props.items()},))
        if member == "Get":
            v = props[msg.body[1]]
            return new_method_return(msg, "v", ((_SIGS[type(v)], v),))
        raise LookupError(member)


def wait_for(cond, timeout: float = 3.0, every: float = 0.02, between=None) -> bool:
    """Poll `cond` until true; call `between()` each round (e.g. to re-emit a signal)."""
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if cond():
            return True
        if between:
            between()
        time.sleep(every)
    return cond()
