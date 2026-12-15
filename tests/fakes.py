"""In-memory stand-ins for unit tests."""

from __future__ import annotations

from typing import Any

from kdeconnect_deck.bus import BusError


def device(name: str = "Pixel 8", type: str = "smartphone", *, paired: bool = True, reachable: bool = True,
           pair_requested_by_peer: bool = False, supported: list[str] | None = None,
           loaded: list[str] | None = None, enabled: dict[str, bool] | None = None,
           plugins: dict[str, dict[str, Any]] | None = None,
           notifications: dict[str, dict[str, Any]] | None = None) -> dict[str, Any]:
    """A `FakeBus` device entry. `plugins` maps a path suffix ("battery") to that object's properties."""
    loaded = list(loaded or [])
    return {
        "props": {"type": type, "name": name, "isReachable": reachable, "isPaired": paired,
                  "isPairRequested": False, "isPairRequestedByPeer": pair_requested_by_peer,
                  "verificationKey": "AB12 CD34", "supportedPlugins": list(supported or loaded)},
        "loaded": loaded,
        "enabled": {p: True for p in loaded} | (enabled or {}),
        "plugins": plugins or {},
        "notifications": notifications or {},
    }


class FakeBus:
    """Same public methods as `KdeConnectBus` (minus `watch`/`stop`), backed by plain dicts.

    `calls` records every mutating call as a tuple, e.g. `("set_plugin_enabled", dev, plugin, on)`
    or `("emit_config_changed", dev, plugin)`. Any device id in `failing` raises `BusError`.
    """

    def __init__(self, devices: dict[str, dict[str, Any]] | None = None, *, running: bool = True,
                 announced_name: str = "Steam Deck", pairing_requests: list[str] | None = None) -> None:
        self.device_map = devices if devices is not None else {}
        self.running = running
        self.name = announced_name
        self.requests = pairing_requests or []
        self.failing: set[str] = set()
        self.calls: list[tuple] = []
        self.closed = False

    def _dev(self, dev: str) -> dict[str, Any]:
        if not self.running:
            raise BusError("org.kde.kdeconnect is not running", "org.freedesktop.DBus.Error.ServiceUnknown")
        if dev in self.failing or dev not in self.device_map:
            raise BusError(f"device {dev} failed", "org.freedesktop.DBus.Error.UnknownObject")
        return self.device_map[dev]

    def _daemon(self) -> None:
        if not self.running:
            raise BusError("org.kde.kdeconnect is not running", "org.freedesktop.DBus.Error.ServiceUnknown")

    def close(self) -> None:
        self.closed = True

    def daemon_running(self) -> bool:
        return self.running

    def devices(self) -> list[str]:
        self._daemon()
        return list(self.device_map)

    def announced_name(self) -> str:
        self._daemon()
        return self.name

    def set_announced_name(self, name: str) -> None:
        self._daemon()
        self.calls.append(("set_announced_name", name))
        self.name = name

    def pairing_requests(self) -> list[str]:
        return list(self.requests) if self.running else []

    def device_props(self, dev: str) -> dict[str, Any]:
        return dict(self._dev(dev)["props"])

    def is_plugin_enabled(self, dev: str, plugin: str) -> bool:
        return self._dev(dev)["enabled"].get(plugin, False)

    def set_plugin_enabled(self, dev: str, plugin: str, on: bool) -> None:
        self._dev(dev)["enabled"][plugin] = on
        self.calls.append(("set_plugin_enabled", dev, plugin, on))

    def loaded_plugins(self, dev: str) -> list[str]:
        return list(self._dev(dev)["loaded"])

    def pair_action(self, dev: str, action: str) -> None:
        props = self._dev(dev)["props"]
        self.calls.append(("pair_action", dev, action))
        if action == "accept":
            props.update(isPaired=True, isPairRequestedByPeer=False)
        elif action == "reject":
            props.update(isPairRequestedByPeer=False)
        elif action == "unpair":
            props.update(isPaired=False)
        elif action == "request":
            props.update(isPairRequested=True)

    def plugin_props(self, dev: str, path_suffix: str, iface: str) -> dict[str, Any]:
        try:
            return dict(self._dev(dev)["plugins"].get(path_suffix.strip("/"), {}))
        except BusError:
            return {}

    def notification(self, dev: str, public_id: str) -> dict[str, Any]:
        notifications = self._dev(dev)["notifications"]
        if public_id not in notifications:
            raise BusError(f"no notification {public_id}", "org.freedesktop.DBus.Error.UnknownObject")
        return dict(notifications[public_id])

    def emit_config_changed(self, dev: str, plugin: str) -> None:
        self.calls.append(("emit_config_changed", dev, plugin))
