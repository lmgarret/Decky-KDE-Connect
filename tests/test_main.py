import logging

import pytest

import main
from kdeconnect_deck.settings import Settings


class FakeSupervisor:
    def __init__(self):
        self.state = "stopped"
        self.bus = None
        self.restarts = 0
        self.enabled_calls = []
        self.restarted = 0
        self.on_state = None
        self.enabled = False
        self.ticks = 0

    async def set_enabled(self, on):
        self.enabled = on
        self.enabled_calls.append(on)
        self.state = "running" if on else "stopped"
        self.bus = "unix:path=/run/user/1000/bus" if on else None
        if self.on_state:
            await self.on_state(self.state)

    async def restart(self):
        self.restarted += 1

    async def tick(self):
        self.ticks += 1


class FakeHelper:
    def __init__(self, bus, on_event, on_exit):
        self.bus = bus
        self.on_event = on_event
        self.on_exit = on_exit
        self.running = False
        self.requests = []
        self.replies = {}
        self.raise_on = set()

    async def start(self):
        self.running = True

    async def stop(self):
        self.running = False

    async def request(self, op, **args):
        self.requests.append((op, args))
        if op in self.raise_on:
            raise RuntimeError("boom")
        return self.replies.get(op, {"ok": True, "result": None})


@pytest.fixture
def backend(tmp_path):
    helpers = []

    def factory(bus, on_event, on_exit):
        h = FakeHelper(bus, on_event, on_exit)
        helpers.append(h)
        return h

    emitted = []

    async def emit(event, data):
        emitted.append((event, data))

    sup = FakeSupervisor()
    b = main.Backend(Settings(tmp_path / "settings.json"), sup, factory, emit, logging.getLogger("t"), tmp_path)
    sup.on_state = b.on_state
    b.helpers, b.emitted, b.sup = helpers, emitted, sup
    return b


def snap(**kw):
    return {"daemon": "running", "announcedName": "deck", "error": None, "devices": [], **kw}


async def test_set_enabled_persists_and_starts(backend, tmp_path):
    assert await backend.set_enabled(True) == {"ok": True, "error": None}
    assert backend.sup.enabled_calls == [True]
    assert Settings(tmp_path / "settings.json").get()["enabled"] is True
    assert await backend.is_enabled() is True
    assert backend.helpers[-1].running and backend.helpers[-1].bus == "unix:path=/run/user/1000/bus"
    await backend.set_enabled(False)
    assert not backend.helpers[-1].running


async def test_set_enabled_rejects_non_bool(backend):
    assert (await backend.set_enabled("yes"))["ok"] is False


async def test_snapshot_when_helper_down(backend):
    backend.sup.restarts = 2
    s = await backend.get_snapshot()
    assert s["daemon"] == "stopped" and s["devices"] == [] and s["restarts"] == 2


async def test_snapshot_from_helper_and_desktop_override(backend):
    await backend.set_enabled(True)
    backend.helpers[-1].replies["snapshot"] = {"ok": True, "result": snap(devices=[{"id": "p"}])}
    s = await backend.get_snapshot()
    assert s["devices"] == [{"id": "p"}] and s["restarts"] == 0
    backend.sup.state = "desktop"
    await backend.on_state("desktop")
    s = await backend.get_snapshot()
    assert s["daemon"] == "desktop" and s["devices"] == []


async def test_helper_snapshot_event_is_decorated(backend):
    await backend.set_enabled(True)
    backend.sup.restarts = 3
    await backend.helpers[-1].on_event("snapshot", snap())
    assert ("snapshot", snap(restarts=3)) in backend.emitted


async def test_toast_filtered_by_settings(backend):
    await backend.set_enabled(True)
    on_event = backend.helpers[-1].on_event
    toast = {"kind": "call", "title": "Incoming call", "body": "Mom", "device": "Pixel", "app": None}
    await on_event("toast", toast)
    assert ("toast", toast) in backend.emitted
    await backend.set_setting("callToasts", False)
    backend.emitted.clear()
    await on_event("toast", toast)
    file_toast = dict(toast, kind="file")
    await on_event("toast", file_toast)
    assert backend.emitted == [("toast", file_toast)]


async def test_callables_forward_to_helper(backend):
    await backend.set_enabled(True)
    h = backend.helpers[-1]
    h.replies["get_commands"] = {"ok": True, "result": [{"key": "{a}", "name": "n", "command": "c"}]}
    assert await backend.set_plugin_enabled("p", "kdeconnect_battery", False) == {"ok": True, "error": None}
    assert await backend.pair("p", "accept") == {"ok": True, "error": None}
    assert await backend.get_commands("p") == [{"key": "{a}", "name": "n", "command": "c"}]
    await backend.add_command("p", "n", "c")
    await backend.remove_command("p", "{a}")
    await backend.set_incoming_path("p", "/x")
    assert [op for op, _ in h.requests] == ["set_plugin_enabled", "pair", "get_commands", "add_command",
                                            "remove_command", "set_incoming_path"]
    assert h.requests[1][1] == {"dev": "p", "action": "accept"}


async def test_pair_rejects_unknown_action(backend):
    await backend.set_enabled(True)
    assert await backend.pair("p", "explode") == {"ok": False, "error": "Invalid action"}


async def test_callables_never_raise(backend):
    await backend.set_enabled(True)
    h = backend.helpers[-1]
    h.raise_on = {"set_plugin_enabled", "get_commands", "snapshot", "get_incoming_path"}
    assert (await backend.set_plugin_enabled("p", "x", True))["ok"] is False
    assert await backend.get_commands("p") == []
    assert await backend.get_incoming_path("p") is None
    assert (await backend.get_snapshot())["devices"] == []


async def test_helper_error_is_returned(backend):
    await backend.set_enabled(True)
    backend.helpers[-1].replies["pair"] = {"ok": False, "error": "timeout"}
    assert await backend.pair("p", "request") == {"ok": False, "error": "timeout"}


async def test_calls_without_helper(backend):
    assert await backend.pair("p", "request") == {"ok": False, "error": "KDE Connect is not running"}


async def test_set_device_name_validation(backend):
    await backend.set_enabled(True)
    assert await backend.set_device_name("") == {"ok": False, "error": "Invalid name"}
    assert await backend.set_device_name("x" * 33) == {"ok": False, "error": "Invalid name"}
    assert (await backend.set_device_name("  my deck "))["ok"] is True
    assert backend.helpers[-1].requests[-1] == ("set_device_name", {"name": "my deck"})


async def test_settings(backend):
    assert (await backend.get_settings())["startOnBoot"] is True
    assert await backend.set_setting("startOnBoot", False) == {"ok": True, "error": None}
    assert await backend.set_setting("enabled", True) == {"ok": False, "error": "Invalid setting"}
    assert await backend.set_setting("nope", True) == {"ok": False, "error": "Invalid setting"}


async def test_restart(backend):
    assert (await backend.restart_daemon())["ok"] is True
    assert backend.sup.restarted == 1


async def test_get_logs(backend, tmp_path):
    (tmp_path / "plugin.log").write_text("a\nb\nc\n")
    (tmp_path / "kdeconnectd.log").write_text("d1\nd2\n")
    assert await backend.get_logs(2) == ["b", "c", "--- kdeconnectd ---", "d1", "d2"]
    assert await backend.get_logs("x") == ["a", "b", "c", "--- kdeconnectd ---", "d1", "d2"]


async def test_running_emits_no_empty_snapshot(backend):
    await backend.set_enabled(True)
    assert not [d for e, d in backend.emitted if e == "snapshot"]
    await backend.set_enabled(False)
    assert backend.emitted[-1][1]["daemon"] == "stopped"


async def test_helper_exit_is_reported_until_next_snapshot(backend):
    await backend.set_enabled(True)
    h = backend.helpers[-1]
    await h.on_exit("helper exited (status 1)")
    assert backend.emitted[-1] == ("snapshot", main.empty_snapshot("running", "helper exited (status 1)"))
    h.raise_on = {"snapshot"}
    assert (await backend.get_snapshot())["error"] == "helper exited (status 1)"
    await h.on_event("snapshot", snap())
    assert (await backend.get_snapshot())["error"] is None


def test_launch_script_prefers_defaults(tmp_path):
    assert main.launch_script(tmp_path) == tmp_path / "run_kde_connect.sh"
    (tmp_path / "defaults").mkdir()
    (tmp_path / "defaults" / "run_kde_connect.sh").write_text("")
    (tmp_path / "run_kde_connect.sh").write_text("")  # left over by an older version
    assert main.launch_script(tmp_path) == tmp_path / "defaults" / "run_kde_connect.sh"


async def test_unloaded_callables_have_safe_defaults(monkeypatch):
    monkeypatch.setattr(main, "_backend", None)
    p = main.Plugin()
    assert (await p.get_snapshot())["devices"] == []
    assert await p.is_enabled() is False
    assert await p.get_commands("x") == []
    assert await p.get_incoming_path("x") is None
    assert "bootId" not in await p.get_settings()
    assert (await p.pair("x", "accept"))["ok"] is False


async def test_daemon_not_up_yet_is_starting_then_stopped(tmp_path):
    now = [0.0]
    emitted = []

    async def emit(event, data):
        emitted.append((event, data))

    sup = FakeSupervisor()
    helpers = []
    b = main.Backend(Settings(tmp_path / "s.json"), sup,
                     lambda bus, ev, ex: helpers.append(FakeHelper(bus, ev, ex)) or helpers[-1],
                     emit, logging.getLogger("t"), tmp_path, clock=lambda: now[0])
    sup.on_state = b.on_state
    await b.set_enabled(True)
    h = helpers[-1]
    h.replies["snapshot"] = {"ok": True, "result": snap(daemon="stopped", announcedName="")}
    assert (await b.get_snapshot())["daemon"] == "starting"
    now[0] = main.STARTUP_GRACE - 1
    await b.tick()
    assert emitted == [] and sup.ticks == 1
    now[0] = main.STARTUP_GRACE
    await b.tick()
    assert emitted[-1][1]["daemon"] == "stopped"
    await b.tick()
    assert len(emitted) == 1  # published once
    assert (await b.restart_daemon())["ok"]
    assert (await b.get_snapshot())["daemon"] == "starting"
    await h.on_event("snapshot", snap())
    assert emitted[-1][1]["daemon"] == "running"
    await b.set_enabled(False)
    assert emitted[-1][1]["daemon"] == "stopped"
