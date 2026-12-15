import io
import json

from fakes import FakeBus, device
from kdeconnect_deck import kdeconfig
from kdeconnect_deck.helper import Helper

NOTIF_IFACE = "org.kde.kdeconnect.device.notifications"
DEV = "/modules/kdeconnect/devices"


class Clock:
    def __init__(self):
        self.t = 100.0

    def __call__(self):
        return self.t


def make(tmp_path, bus=None):
    out = io.StringIO()
    clock = Clock()
    bus = bus or FakeBus({"pixel": device("Pixel 8", loaded=["kdeconnect_battery"])})
    h = Helper(bus, out, home=tmp_path, clock=clock)
    return h, bus, out, clock


def lines(out):
    return [json.loads(l) for l in out.getvalue().splitlines()]


def events(out, name):
    return [m["data"] for m in lines(out) if m.get("event") == name]


def request(h, out, op, **args):
    h.handle(json.dumps({"id": 7, "op": op, "args": args}))
    return [m for m in lines(out) if m.get("id") == 7][-1]


def test_snapshot_op(tmp_path):
    h, _, out, _ = make(tmp_path)
    r = request(h, out, "snapshot")
    assert r["ok"] is True
    assert [d["id"] for d in r["result"]["devices"]] == ["pixel"]


def test_unknown_op_returns_error(tmp_path):
    h, _, out, _ = make(tmp_path)
    r = request(h, out, "nope")
    assert r == {"id": 7, "ok": False, "error": "unknown op: nope"}


def test_bad_json_is_ignored(tmp_path):
    h, _, out, _ = make(tmp_path)
    h.handle("{not json")
    assert lines(out) == []


def test_bus_error_is_returned_short(tmp_path):
    h, bus, out, _ = make(tmp_path)
    bus.failing.add("pixel")
    r = request(h, out, "set_plugin_enabled", dev="pixel", plugin="kdeconnect_battery", on=False)
    assert r["ok"] is False and r["error"].startswith("device pixel failed")
    assert len(r["error"]) <= 60


def test_set_plugin_enabled(tmp_path):
    h, bus, out, _ = make(tmp_path)
    r = request(h, out, "set_plugin_enabled", dev="pixel", plugin="kdeconnect_battery", on=False)
    assert r["ok"] is True
    assert ("set_plugin_enabled", "pixel", "kdeconnect_battery", False) in bus.calls


def test_pair_and_device_name(tmp_path):
    h, bus, out, _ = make(tmp_path)
    assert request(h, out, "pair", dev="pixel", action="unpair")["ok"] is True
    assert ("pair_action", "pixel", "unpair") in bus.calls
    assert request(h, out, "set_device_name", name="deck")["ok"] is True
    assert bus.name == "deck"


def test_add_command_writes_and_emits_config_changed(tmp_path):
    h, bus, out, _ = make(tmp_path)
    r = request(h, out, "add_command", dev="pixel", name="Suspend", command="systemctl suspend")
    assert r["ok"] is True
    cmds = kdeconfig.read_commands(tmp_path, "pixel")
    assert [(c["name"], c["command"]) for c in cmds] == [("Suspend", "systemctl suspend")]
    assert ("emit_config_changed", "pixel", "kdeconnect_runcommand") in bus.calls
    listed = request(h, out, "get_commands", dev="pixel")["result"]
    assert listed[0]["key"] == cmds[0]["key"]
    assert request(h, out, "remove_command", dev="pixel", key=cmds[0]["key"])["ok"] is True
    assert kdeconfig.read_commands(tmp_path, "pixel") == []


def test_incoming_path(tmp_path):
    h, bus, out, _ = make(tmp_path)
    assert request(h, out, "get_incoming_path", dev="pixel")["result"] is None
    assert request(h, out, "set_incoming_path", dev="pixel", path="/home/deck/In")["ok"] is True
    assert request(h, out, "get_incoming_path", dev="pixel")["result"] == "/home/deck/In"
    assert ("emit_config_changed", "pixel", "kdeconnect_share") in bus.calls


def test_notification_toast_mapping(tmp_path):
    bus = FakeBus({"pixel": device("Pixel 8", notifications={
        "1": {"appName": "Signal", "title": "Alex", "text": "Hi", "silent": False},
        "2": {"appName": "Gmail", "title": "", "text": "New mail", "silent": False},
        "3": {"appName": "Maps", "title": "Route", "text": "x", "silent": True},
    })})
    h, _, out, _ = make(tmp_path, bus)
    for pid in ("1", "2", "3"):
        h.on_signal(f"{DEV}/pixel/notifications", NOTIF_IFACE, "notificationPosted", (pid,))
    assert events(out, "toast") == [
        {"kind": "notification", "title": "Alex", "body": "Hi", "device": "Pixel 8", "app": "Signal"},
        {"kind": "notification", "title": "Gmail", "body": "New mail", "device": "Pixel 8", "app": "Gmail"},
    ]


def test_call_toast_only_on_ringing(tmp_path):
    h, _, out, _ = make(tmp_path)
    iface = "org.kde.kdeconnect.device.telephony"
    h.on_signal(f"{DEV}/pixel/telephony", iface, "callReceived", ("ringing", "+41 79", "Mom"))
    h.on_signal(f"{DEV}/pixel/telephony", iface, "callReceived", ("missedCall", "+41 79", "Mom"))
    h.on_signal(f"{DEV}/pixel/telephony", iface, "callReceived", ("ringing", "+41 79", ""))
    assert [(t["title"], t["body"]) for t in events(out, "toast")] == [
        ("Incoming call", "Mom"), ("Incoming call", "+41 79")]


def test_file_toast_body(tmp_path):
    h, _, out, _ = make(tmp_path)
    h.on_signal(f"{DEV}/pixel/share", "org.kde.kdeconnect.device.share", "shareReceived",
                ("file:///home/deck/Downloads/IMG%202041.jpg",))
    assert events(out, "toast") == [{"kind": "file", "title": "File received",
                                     "body": "IMG 2041.jpg · saved to /home/deck/Downloads",
                                     "device": "Pixel 8", "app": None}]


def test_pairing_toast_once_per_request(tmp_path):
    bus = FakeBus({"tab": device("Tab S9", "tablet", paired=False, pair_requested_by_peer=True)})
    h, _, out, _ = make(tmp_path, bus)
    h.publish_snapshot()
    h.publish_snapshot()
    toasts = events(out, "toast")
    assert toasts == [{"kind": "pairing", "title": "Pairing request", "body": "Tab S9 wants to pair",
                       "device": "Tab S9", "app": None}]
    bus.device_map["tab"]["props"]["isPairRequestedByPeer"] = False
    h.publish_snapshot()
    bus.device_map["tab"]["props"]["isPairRequestedByPeer"] = True
    h.publish_snapshot()
    assert len(events(out, "toast")) == 2


def test_snapshot_debounced(tmp_path):
    h, _, out, clock = make(tmp_path)
    for _ in range(5):
        h.on_signal(f"{DEV}/pixel/battery", "org.kde.kdeconnect.device.battery", "refreshed", (True, 80))
        clock.t += 0.02
    h.flush_due()
    assert events(out, "snapshot") == []
    clock.t += 0.3
    h.flush_due()
    h.flush_due()
    assert len(events(out, "snapshot")) == 1


def test_reconnects_after_name_owner_change(tmp_path):
    bus = FakeBus({"pixel": device()}, running=False)
    h, _, out, clock = make(tmp_path, bus)
    h.publish_snapshot()
    assert events(out, "snapshot")[-1]["daemon"] == "stopped"
    bus.running = True
    h.on_signal("/org/freedesktop/DBus", "org.freedesktop.DBus", "NameOwnerChanged",
                ("org.kde.kdeconnect", "", ":1.42"))
    clock.t += 0.5
    h.flush_due()
    assert events(out, "snapshot")[-1]["daemon"] == "running"
