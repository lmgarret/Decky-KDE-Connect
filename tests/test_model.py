import json

from fakes import FakeBus, device

from kdeconnect_deck.model import RELEVANT_PLUGINS, build_snapshot

BATTERY = "kdeconnect_battery"
CONN = "kdeconnect_connectivity_report"


def _by_id(snap):
    return {d["id"]: d for d in snap["devices"]}


def test_status_mapping():
    bus = FakeBus({
        "c": device(paired=True, reachable=True),
        "a": device(paired=False, reachable=True),
        "r": device(paired=True, reachable=False),
        "x": device(paired=False, reachable=False),
    })
    snap = build_snapshot(bus)
    assert snap["daemon"] == "running" and snap["announcedName"] == "Steam Deck" and snap["error"] is None
    assert {k: d["status"] for k, d in _by_id(snap).items()} == {"c": "connected", "a": "available", "r": "remembered"}


def test_device_fields():
    bus = FakeBus({"pixel": device("Pixel 8", "smartphone", paired=False, pair_requested_by_peer=True)})
    (d,) = build_snapshot(bus)["devices"]
    assert d["id"] == "pixel" and d["name"] == "Pixel 8" and d["type"] == "smartphone"
    assert d["pairRequestedByPeer"] is True and d["pairRequested"] is False
    assert d["verificationKey"] == "AB12 CD34"


def test_battery_only_when_plugin_loaded():
    battery = {"battery": {"charge": 80, "isCharging": True}}
    bus = FakeBus({
        "on": device(loaded=[BATTERY], plugins=battery),
        "off": device(supported=[BATTERY], plugins=battery),
        "none": device(loaded=[BATTERY], plugins={"battery": {"charge": 50, "isCharging": False, "hasBattery": False}}),
    })
    devs = _by_id(build_snapshot(bus))
    assert (devs["on"]["battery"], devs["on"]["charging"]) == (80, True)
    assert (devs["off"]["battery"], devs["off"]["charging"]) == (None, None)
    assert (devs["none"]["battery"], devs["none"]["charging"]) == (None, None)


def test_sims_from_subscriptions_json():
    subs = [{"name": "Work", "networkType": "5G", "strength": 4}, {"name": "Home", "networkType": "LTE", "strength": 2}]
    bus = FakeBus({"p": device(loaded=[CONN], plugins={"connectivity_report": {
        "cellularNetworkType": "5G", "cellularNetworkStrength": 4, "subscriptionsJson": json.dumps(subs)}})})
    (d,) = build_snapshot(bus)["devices"]
    assert d["sims"] == subs


def test_sims_fallback_single():
    props = {"connectivity_report": {"cellularNetworkType": "LTE", "cellularNetworkStrength": 3, "subscriptionsJson": ""}}
    bus = FakeBus({"p": device(loaded=[CONN], plugins=props), "q": device(supported=[CONN], plugins=props)})
    devs = _by_id(build_snapshot(bus))
    assert devs["p"]["sims"] == [{"name": "SIM 1", "networkType": "LTE", "strength": 3}]
    assert devs["q"]["sims"] == []


def test_plugins_limited_to_relevant_and_supported():
    bus = FakeBus({"p": device(supported=["kdeconnect_ping", "kdeconnect_mousepad", "kdeconnect_share"],
                               loaded=["kdeconnect_mousepad"], enabled={"kdeconnect_share": False})})
    (d,) = build_snapshot(bus)["devices"]
    assert d["plugins"] == {"kdeconnect_mousepad": True, "kdeconnect_share": False}
    assert d["supportedPlugins"] == ["kdeconnect_ping", "kdeconnect_mousepad", "kdeconnect_share"]
    assert d["loadedPlugins"] == ["kdeconnect_mousepad"]
    assert RELEVANT_PLUGINS[0] == "kdeconnect_notifications" and len(RELEVANT_PLUGINS) == 10


def test_daemon_stopped_when_name_has_no_owner():
    snap = build_snapshot(FakeBus({"p": device()}, running=False))
    assert snap["daemon"] == "stopped" and snap["devices"] == []


def test_device_error_skips_device():
    bus = FakeBus({"a": device("A"), "b": device("B"), "c": device("C")})
    bus.failing.add("b")
    assert [d["id"] for d in build_snapshot(bus)["devices"]] == ["a", "c"]


def test_daemon_error_reported():
    class Broken(FakeBus):
        def devices(self):
            from kdeconnect_deck.bus import BusError
            raise BusError("devices: boom")

    snap = build_snapshot(Broken())
    assert snap["daemon"] == "running" and snap["devices"] == [] and snap["error"] == "devices: boom"
