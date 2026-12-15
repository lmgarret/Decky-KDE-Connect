import shutil
import threading

import pytest

pytest.importorskip("jeepney")
if not shutil.which("dbus-daemon"):
    pytest.skip("dbus-daemon not installed", allow_module_level=True)

from fake_kdeconnect import DEVICES, FakeKdeConnect, private_bus, wait_for  # noqa: E402

from jeepney import HeaderFields, MatchRule, message_bus  # noqa: E402
from jeepney.io.blocking import open_dbus_connection  # noqa: E402

from kdeconnect_deck.bus import BusError, KdeConnectBus  # noqa: E402


@pytest.fixture
def address(tmp_path):
    with private_bus(tmp_path) as addr:
        yield addr


@pytest.fixture
def fake(address):
    f = FakeKdeConnect(address)
    yield f
    f.close()


@pytest.fixture
def bus(address):
    b = KdeConnectBus(address)
    yield b
    b.close()


def test_devices_and_props(fake, bus):
    assert bus.daemon_running()
    assert bus.devices() == ["pixel", "tab"]
    props = bus.device_props("pixel")
    assert props["isPaired"] is True
    assert props["supportedPlugins"] == ["kdeconnect_battery", "kdeconnect_connectivity_report"]
    assert bus.announced_name() == "Steam Deck"


def test_battery_props(fake, bus):
    assert bus.plugin_props("pixel", "battery", "org.kde.kdeconnect.device.battery") == {
        "charge": 80, "isCharging": True}
    assert bus.plugin_props("tab", "battery", "org.kde.kdeconnect.device.battery") == {}


def test_set_plugin_enabled_calls_method(fake, bus):
    bus.set_plugin_enabled("pixel", "kdeconnect_mousepad", True)
    assert ("setPluginEnabled", "pixel") in fake.calls
    assert bus.is_plugin_enabled("pixel", "kdeconnect_mousepad") is True
    assert bus.loaded_plugins("pixel") == ["kdeconnect_battery", "kdeconnect_connectivity_report"]


def test_reject_falls_back_to_cancel(fake, bus):
    bus.pair_action("tab", "reject")
    assert ("rejectPairing", "tab") in fake.calls
    assert ("cancelPairing", "tab") in fake.calls


def test_reject_uses_reject_when_present(address, bus):
    f = FakeKdeConnect(address, has_reject_pairing=True)
    try:
        bus.pair_action("tab", "reject")
        assert ("cancelPairing", "tab") not in f.calls
    finally:
        f.close()


def test_watch_delivers_signals(fake, bus):
    got = []
    t = threading.Thread(target=bus.watch, args=(lambda *sig: got.append(sig),), daemon=True)
    t.start()
    path = f"{DEVICES}/pixel/battery"
    assert wait_for(lambda: got, between=lambda: fake.emit(
        path, "org.kde.kdeconnect.device.battery", "refreshed", "bi", (False, 79)))
    assert got[0] == (path, "org.kde.kdeconnect.device.battery", "refreshed", (False, 79))
    bus.stop()
    t.join(3)
    assert not t.is_alive()


def test_watch_reports_name_owner_changed(address, bus):
    got = []
    t = threading.Thread(target=bus.watch, args=(lambda *sig: got.append(sig),), daemon=True)
    t.start()
    # The match rule is installed asynchronously; restart the fake until the signal arrives.
    def cycle():
        FakeKdeConnect(address).close()
    assert wait_for(lambda: any(s[2] == "NameOwnerChanged" for s in got), between=cycle)
    sig = next(s for s in got if s[2] == "NameOwnerChanged")
    assert sig[1] == "org.freedesktop.DBus" and sig[3][0] == "org.kde.kdeconnect"
    bus.stop()
    t.join(3)
    assert not t.is_alive()


def test_missing_daemon_raises_buserror(bus):
    assert bus.daemon_running() is False
    with pytest.raises(BusError):
        bus.devices()
    with pytest.raises(BusError):
        bus.pair_action("pixel", "accept")
    assert bus.pairing_requests() == []


def test_unreachable_bus_raises_buserror(tmp_path):
    b = KdeConnectBus(f"unix:path={tmp_path}/nobus")
    with pytest.raises(BusError):
        b.daemon_running()


def test_emit_config_changed(bus, address):
    rule = MatchRule(type="signal", interface="org.kde.kdeconnect.config", member="configChanged")
    with open_dbus_connection(address) as listener:
        listener.send_and_get_reply(message_bus.AddMatch(rule))
        with listener.filter(rule) as q:
            bus.emit_config_changed("pixel", "kdeconnect_runcommand")
            msg = listener.recv_until_filtered(q, timeout=3)
    assert msg.header.fields[HeaderFields.path] == "/kdeconnect/pixel/kdeconnect_runcommand"


def test_snapshot_over_dbus(fake, bus):
    from kdeconnect_deck.model import build_snapshot

    pixel, tab = build_snapshot(bus)["devices"]
    assert (pixel["status"], pixel["battery"], pixel["charging"]) == ("connected", 80, True)
    assert pixel["sims"] == [{"name": "SIM 1", "networkType": "5G", "strength": 3}]
    assert (tab["status"], tab["pairRequestedByPeer"]) == ("available", True)


def test_calls_do_not_auto_start_kdeconnect(address):
    """With no kdeconnectd on the bus, a call fails instead of activating one."""
    b = KdeConnectBus(address)
    try:
        with pytest.raises(BusError) as e:
            b.devices()
        assert e.value.name == "org.freedesktop.DBus.Error.NameHasNoOwner"  # ServiceUnknown if activation were tried
    finally:
        b.close()


def test_reconnects_after_bus_restart(tmp_path):
    """A cached connection to a bus that went away is replaced transparently."""
    (tmp_path / "a").mkdir()
    with private_bus(tmp_path / "a") as addr:
        fake = FakeKdeConnect(addr)
        b = KdeConnectBus(addr)
        assert b.devices() == ["pixel", "tab"]
        fake.close()
    with private_bus(tmp_path / "a") as addr2:
        assert addr2 == addr
        fake = FakeKdeConnect(addr)
        try:
            assert b.devices() == ["pixel", "tab"]
        finally:
            b.close()
            fake.close()


def test_watch_calls_on_subscribed(fake, bus):
    subscribed = threading.Event()
    t = threading.Thread(target=bus.watch, args=(lambda *a: None, subscribed.set), daemon=True)
    t.start()
    assert subscribed.wait(3)
    bus.stop()
    t.join(3)
