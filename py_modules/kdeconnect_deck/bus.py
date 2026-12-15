"""Blocking DBus client for `kdeconnectd` (KDE Connect 23.08 and later), built on jeepney."""

from __future__ import annotations

import os
import socket
import sys
import threading
from collections.abc import Callable
from typing import Any, Literal

try:
    import jeepney  # noqa: F401
except ImportError:  # the helper may run without py_modules/vendor on PYTHONPATH
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "vendor"))

from jeepney import DBusAddress, HeaderFields, MatchRule, MessageType, message_bus, new_method_call, new_signal
from jeepney.io.blocking import DBusConnection, open_dbus_connection
from jeepney.low_level import MessageFlag
from jeepney.wrappers import DBusErrorResponse, unwrap_msg

SERVICE = "org.kde.kdeconnect"
DAEMON_PATH = "/modules/kdeconnect"
DAEMON_IFACE = "org.kde.kdeconnect.daemon"
DEVICE_IFACE = "org.kde.kdeconnect.device"
NOTIFICATION_IFACE = "org.kde.kdeconnect.device.notifications.notification"
PROPS_IFACE = "org.freedesktop.DBus.Properties"
CALL_TIMEOUT = 5.0
_UNKNOWN_METHOD = {"org.freedesktop.DBus.Error.UnknownMethod", "org.freedesktop.DBus.Error.UnknownMember"}
_PAIR_METHODS = {"request": ("requestPairing",), "accept": ("acceptPairing",),
                 "reject": ("rejectPairing", "cancelPairing"), "unpair": ("unpair",)}

SignalCallback = Callable[[str, str, str, tuple], None]


class BusError(Exception):
    """Any failure talking to DBus. `name` is the DBus error name, when there is one."""

    def __init__(self, message: str, name: str | None = None) -> None:
        super().__init__(message)
        self.name = name


def _device_path(dev: str) -> str:
    return f"{DAEMON_PATH}/devices/{dev}"


def _unwrap_props(props: dict[str, tuple[str, Any]]) -> dict[str, Any]:
    return {k: v for k, (_sig, v) in props.items()}


class KdeConnectBus:
    """One blocking connection for method calls (thread-safe via a lock), opened lazily and
    reopened after a failure. `watch()` uses its own connection and is ended by `stop()`."""

    def __init__(self, address: str | None = None) -> None:
        self._address = address or "SESSION"
        self._lock = threading.Lock()
        self._conn: DBusConnection | None = None
        self._watch_conn: DBusConnection | None = None

    def _open(self) -> DBusConnection:
        try:
            return open_dbus_connection(self._address)
        except (OSError, KeyError, RuntimeError, ValueError) as e:  # KeyError: no session bus address
            raise BusError(f"cannot connect to bus: {e!r}") from e

    def close(self) -> None:
        self.stop()
        with self._lock:
            if self._conn:
                self._conn.close()
                self._conn = None

    def _use(self, label: str, fn: Callable[[DBusConnection], Any]) -> Any:
        with self._lock:
            for attempt in (1, 2):
                fresh = self._conn is None
                if fresh:
                    self._conn = self._open()
                try:
                    return fn(self._conn)
                except DBusErrorResponse as e:
                    raise BusError(f"{label}: {e.name}: {' '.join(map(str, e.data))}".strip(), e.name) from e
                except (OSError, TimeoutError) as e:  # broken or stuck connection: reopen
                    self._conn.close()
                    self._conn = None
                    # A cached connection may have died with a restarted bus: retry once on a new one.
                    if fresh or attempt == 2 or isinstance(e, TimeoutError):
                        raise BusError(f"{label}: {e!r}") from e
        raise AssertionError("unreachable")

    def _call(self, path: str, iface: str, member: str, signature: str | None = None, body: tuple = (),
              dest: str = SERVICE) -> tuple:
        msg = new_method_call(DBusAddress(path, dest, iface), member, signature, body)
        if dest == SERVICE:
            # Never let a call DBus-activate an unsupervised kdeconnectd while ours is down.
            msg.header.flags |= MessageFlag.no_auto_start
        return self._use(member, lambda conn: unwrap_msg(conn.send_and_get_reply(msg, timeout=CALL_TIMEOUT)))

    def _get_all(self, path: str, iface: str) -> dict[str, Any]:
        return _unwrap_props(self._call(path, PROPS_IFACE, "GetAll", "s", (iface,))[0])

    # Daemon

    def daemon_running(self) -> bool:
        return bool(self._call("/org/freedesktop/DBus", "org.freedesktop.DBus", "NameHasOwner", "s", (SERVICE,),
                               dest="org.freedesktop.DBus")[0])

    def devices(self) -> list[str]:
        return list(self._call(DAEMON_PATH, DAEMON_IFACE, "devices", "bb", (False, False))[0])

    def announced_name(self) -> str:
        return self._call(DAEMON_PATH, DAEMON_IFACE, "announcedName")[0]

    def set_announced_name(self, name: str) -> None:
        self._call(DAEMON_PATH, DAEMON_IFACE, "setAnnouncedName", "s", (name,))

    def pairing_requests(self) -> list[str]:
        try:
            return list(self._call(DAEMON_PATH, PROPS_IFACE, "Get", "ss", (DAEMON_IFACE, "pairingRequests"))[0][1])
        except BusError:
            return []

    # Devices

    def device_props(self, dev: str) -> dict[str, Any]:
        return self._get_all(_device_path(dev), DEVICE_IFACE)

    def is_plugin_enabled(self, dev: str, plugin: str) -> bool:
        return bool(self._call(_device_path(dev), DEVICE_IFACE, "isPluginEnabled", "s", (plugin,))[0])

    def set_plugin_enabled(self, dev: str, plugin: str, on: bool) -> None:
        self._call(_device_path(dev), DEVICE_IFACE, "setPluginEnabled", "sb", (plugin, on))

    def loaded_plugins(self, dev: str) -> list[str]:
        return list(self._call(_device_path(dev), DEVICE_IFACE, "loadedPlugins")[0])

    def pair_action(self, dev: str, action: Literal["request", "accept", "reject", "unpair"]) -> None:
        *alternatives, last = _PAIR_METHODS[action]
        for member in alternatives:
            try:
                self._call(_device_path(dev), DEVICE_IFACE, member)
                return
            except BusError as e:
                if e.name not in _UNKNOWN_METHOD:
                    raise
        self._call(_device_path(dev), DEVICE_IFACE, last)

    def plugin_props(self, dev: str, path_suffix: str, iface: str) -> dict[str, Any]:
        try:
            return self._get_all(f"{_device_path(dev)}/{path_suffix.strip('/')}", iface)
        except BusError:
            return {}

    def notification(self, dev: str, public_id: str) -> dict[str, Any]:
        return self._get_all(f"{_device_path(dev)}/notifications/{public_id}", NOTIFICATION_IFACE)

    def emit_config_changed(self, dev: str, plugin: str) -> None:
        msg = new_signal(DBusAddress(f"/kdeconnect/{dev}/{plugin}", interface="org.kde.kdeconnect.config"),
                         "configChanged")
        self._use("configChanged", lambda conn: conn.send(msg))

    # Signals

    def watch(self, on_signal: SignalCallback, on_subscribed: Callable[[], None] | None = None) -> None:
        """Block, calling `on_signal(path, interface, member, args)` for every signal from
        org.kde.kdeconnect and for NameOwnerChanged of org.kde.kdeconnect. Returns after `stop()`;
        raises BusError if the connection fails."""
        conn = self._open()
        self._watch_conn = conn
        owner_rule = MatchRule(type="signal", sender="org.freedesktop.DBus", interface="org.freedesktop.DBus",
                               member="NameOwnerChanged", path="/org/freedesktop/DBus")
        owner_rule.add_arg_condition(0, SERVICE)
        try:
            for rule in (MatchRule(type="signal", sender=SERVICE), owner_rule):
                unwrap_msg(conn.send_and_get_reply(message_bus.AddMatch(rule), timeout=CALL_TIMEOUT))
            if on_subscribed is not None:
                on_subscribed()  # changes before this point produced no signal we could see
            while True:
                msg = conn.receive()
                if msg.header.message_type != MessageType.signal:
                    continue
                f = msg.header.fields
                iface, member = f.get(HeaderFields.interface, ""), f.get(HeaderFields.member, "")
                if iface == "org.freedesktop.DBus" and not (member == "NameOwnerChanged" and msg.body[:1] == (SERVICE,)):
                    continue  # NameAcquired and the like, addressed to us
                on_signal(f.get(HeaderFields.path, ""), iface, member, msg.body)
        except (OSError, TimeoutError, DBusErrorResponse) as e:
            if self._watch_conn is conn:
                raise BusError(f"watch: {e!r}") from e
        finally:
            if self._watch_conn is conn:
                self._watch_conn = None
            conn.close()

    def stop(self) -> None:
        """End a running `watch()` from another thread."""
        conn, self._watch_conn = self._watch_conn, None
        if conn:
            try:
                conn.sock.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
