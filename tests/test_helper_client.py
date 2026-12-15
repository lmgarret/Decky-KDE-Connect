import asyncio
import logging
import os
import sys
import time
from pathlib import Path

from kdeconnect_deck.helper_client import HelperClient, build_helper_argv

FAKE = str(Path(__file__).with_name("fake_helper.py"))


class ListLog(logging.Handler):
    def __init__(self):
        super().__init__()
        self.lines = []

    def emit(self, record):
        self.lines.append(record.getMessage())


def make_logger():
    log = logging.getLogger(f"test-helper-client-{time.monotonic_ns()}")
    log.setLevel(logging.DEBUG)
    handler = ListLog()
    log.addHandler(handler)
    return log, handler


def make_client(mode, events=None, **kw):
    log, handler = make_logger()
    received = events if events is not None else []

    async def on_event(name, data):
        received.append((name, data))

    client = HelperClient([sys.executable, FAKE, mode], dict(os.environ), on_event, log, **kw)
    return client, handler


async def wait_for(cond, timeout=2.0):
    deadline = time.monotonic() + timeout
    while not cond():
        if time.monotonic() > deadline:
            return False
        await asyncio.sleep(0.01)
    return True


async def test_request_roundtrip():
    client, _ = make_client("echo")
    await client.start()
    try:
        assert client.running
        res = await client.request("pair", dev="pixel", action="accept")
        assert res == {"ok": True, "result": {"op": "pair", "args": {"dev": "pixel", "action": "accept"}}}
        res = await client.request("fail")
        assert res == {"ok": False, "error": "boom"}
    finally:
        await client.stop()


async def test_events_forwarded():
    events = []
    client, _ = make_client("echo", events)
    await client.start()
    try:
        res = await client.request("emit", event="toast", data={"kind": "call", "title": "Incoming call"})
        assert res["ok"] is True
        assert await wait_for(lambda: events)
        assert events == [("toast", {"kind": "call", "title": "Incoming call"})]
    finally:
        await client.stop()


async def test_stderr_goes_to_log():
    client, handler = make_client("echo")
    await client.start()
    try:
        assert await wait_for(lambda: any("fake helper started in echo mode" in l for l in handler.lines))
    finally:
        await client.stop()


async def test_request_times_out():
    client, _ = make_client("silent", timeout=0.2)
    await client.start()
    try:
        t0 = time.monotonic()
        res = await client.request("snapshot")
        assert res == {"ok": False, "error": "timeout"}
        assert time.monotonic() - t0 < 1.0
    finally:
        await client.stop()


async def test_request_when_not_running():
    client, _ = make_client("echo")
    assert not client.running
    assert await client.request("snapshot") == {"ok": False, "error": "helper not running"}


async def test_restarts_dead_helper():
    client, handler = make_client("crash", backoff=(0.05,))
    await client.start()
    try:
        assert await wait_for(lambda: client.starts >= 2, timeout=1.0)
        assert any("fake helper started in crash mode" in l for l in handler.lines)
    finally:
        await client.stop()


async def test_spawn_failure_does_not_raise_and_retries():
    log, _ = make_logger()

    async def on_event(name, data):
        pass

    client = HelperClient(["/nonexistent/helper-binary"], dict(os.environ), on_event, log, backoff=(0.05,))
    await client.start()
    try:
        assert not client.running
        assert await wait_for(lambda: client.starts >= 2, timeout=1.0)
        assert await client.request("snapshot") == {"ok": False, "error": "helper not running"}
    finally:
        await client.stop()


async def test_stop_kills_process():
    client, _ = make_client("echo", backoff=(0.05,))
    await client.start()
    pid = client.pid
    assert pid is not None
    await client.stop()
    assert not client.running
    # Reaped by asyncio: the pid no longer exists, and no restart happens.
    starts = client.starts
    await asyncio.sleep(0.2)
    assert client.starts == starts
    assert not client.running
    try:
        os.kill(pid, 0)
        alive = True
    except ProcessLookupError:
        alive = False
    assert not alive


async def test_pending_request_fails_when_helper_dies():
    client, _ = make_client("silent", timeout=2.0, backoff=(10,))
    await client.start()
    try:
        task = asyncio.create_task(client.request("snapshot"))
        await asyncio.sleep(0.1)
        client._proc.kill()  # simulate a crash
        res = await asyncio.wait_for(task, 1.0)
        assert res["ok"] is False
        assert res["error"] != "timeout"
    finally:
        await client.stop()


def test_build_helper_argv():
    argv, env = build_helper_argv(Path("/plugins/kde"), 1000, "deck", "/home/deck", "unix:path=/run/user/1000/bus")
    assert argv == [
        "sudo", "-u", "deck", "env", "-i",
        "HOME=/home/deck",
        "USER=deck",
        "XDG_RUNTIME_DIR=/run/user/1000",
        "DBUS_SESSION_BUS_ADDRESS=unix:path=/run/user/1000/bus",
        "PYTHONPATH=/plugins/kde/py_modules:/plugins/kde/py_modules/vendor",
        "LD_LIBRARY_PATH=/usr/lib:/usr/lib64",
        "PATH=/usr/bin:/bin",
        "/usr/bin/python3", "-m", "kdeconnect_deck.helper",
    ]
    assert env["LD_LIBRARY_PATH"] == "/usr/lib:/usr/lib64"
    assert "LD_PRELOAD" not in env


async def test_on_exit_reports_crash_and_spawn_failure():
    log, _ = make_logger()
    reasons = []

    async def on_event(name, data):
        pass

    async def on_exit(reason):
        reasons.append(reason)

    client = HelperClient(["/nonexistent/helper-binary"], dict(os.environ), on_event, log, backoff=(0.05,),
                          on_exit=on_exit)
    await client.start()
    await client.stop()
    assert reasons and reasons[0].startswith("helper failed to start")
    assert client.last_error == reasons[-1]

    reasons.clear()
    client, _ = make_client("crash", backoff=(0.05,))
    client._on_exit = on_exit
    await client.start()
    try:
        assert await wait_for(lambda: bool(reasons), timeout=1.0)
        assert reasons[0].startswith("helper exited (status")
    finally:
        await client.stop()
