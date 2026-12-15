"""Builds the UI snapshot of KDE Connect's state from a `KdeConnectBus` (or anything with its methods)."""

from __future__ import annotations

import json
from typing import Any

from .bus import BusError

RELEVANT_PLUGINS: list[str] = [
    "kdeconnect_notifications",
    "kdeconnect_mousepad",
    "kdeconnect_clipboard",
    "kdeconnect_systemvolume",
    "kdeconnect_runcommand",
    "kdeconnect_pausemusic",
    "kdeconnect_battery",
    "kdeconnect_connectivity_report",
    "kdeconnect_share",
    "kdeconnect_telephony",
]

_STATUS = {(True, True): "connected", (False, True): "available", (True, False): "remembered"}


def _strength(value: Any) -> int:
    try:
        return max(-1, min(4, int(value)))
    except (TypeError, ValueError):
        return -1


def _sims(conn: dict[str, Any]) -> list[dict[str, Any]]:
    """SIMs from `subscriptionsJson` (a list, or an object keyed by subscription id, of
    `{name?, networkType, strength}`), else one SIM from the single-network properties."""
    try:
        subs = json.loads(conn.get("subscriptionsJson") or "null")
    except ValueError:
        subs = None
    if isinstance(subs, dict):
        subs = list(subs.values())
    if isinstance(subs, list) and subs:
        return [{"name": s.get("name") or f"SIM {i}", "networkType": s.get("networkType", ""),
                 "strength": _strength(s.get("strength", s.get("signalStrength")))}
                for i, s in enumerate(subs, 1) if isinstance(s, dict)]
    if not conn:
        return []
    return [{"name": "SIM 1", "networkType": conn.get("cellularNetworkType", ""),
             "strength": _strength(conn.get("cellularNetworkStrength"))}]


def _device(bus, dev: str) -> dict[str, Any] | None:
    props = bus.device_props(dev)
    status = _STATUS.get((bool(props.get("isPaired")), bool(props.get("isReachable"))))
    if status is None:
        return None
    supported = list(props.get("supportedPlugins", []))
    loaded = bus.loaded_plugins(dev)
    battery = charging = None
    if "kdeconnect_battery" in loaded:
        b = bus.plugin_props(dev, "battery", "org.kde.kdeconnect.device.battery")
        if b.get("hasBattery") is not False and b.get("charge", -1) >= 0:
            battery, charging = int(b["charge"]), bool(b.get("isCharging"))
    sims = []
    if "kdeconnect_connectivity_report" in loaded:
        sims = _sims(bus.plugin_props(dev, "connectivity_report", "org.kde.kdeconnect.device.connectivity_report"))
    return {
        "id": dev,
        "name": props.get("name", dev),
        "type": props.get("type", ""),
        "status": status,
        "battery": battery,
        "charging": charging,
        "sims": sims,
        "plugins": {p: bus.is_plugin_enabled(dev, p) for p in RELEVANT_PLUGINS if p in supported},
        "supportedPlugins": supported,
        "loadedPlugins": loaded,
        "pairRequestedByPeer": bool(props.get("isPairRequestedByPeer")),
        "pairRequested": bool(props.get("isPairRequested")),
        "verificationKey": props.get("verificationKey", ""),
    }


def build_snapshot(bus) -> dict[str, Any]:
    snap: dict[str, Any] = {"daemon": "stopped", "announcedName": "", "error": None, "devices": []}
    try:
        if not bus.daemon_running():
            return snap
        snap["daemon"] = "running"
        snap["announcedName"] = bus.announced_name()
        ids = bus.devices()
    except BusError as e:
        snap["error"] = str(e)
        return snap
    for dev in ids:
        try:
            d = _device(bus, dev)
        except BusError:
            continue  # the device vanished or misbehaves; list the others
        if d:
            snap["devices"].append(d)
    return snap
