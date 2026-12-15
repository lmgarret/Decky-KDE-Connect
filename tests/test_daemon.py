import logging
import os
import shutil
import signal
import subprocess
import time
from pathlib import Path


from kdeconnect_deck import daemon
from kdeconnect_deck.daemon import ScriptProcess, Supervisor, bus_address, desktop_mode, focused_display

SCRIPT = Path("/plugin/defaults/run_kde_connect.sh")
FOCUS_GAME = "GAMESCOPE_FOCUSED_APP(CARDINAL) = 769\nOTHER(STRING) = \"x\"\n"
FOCUS_OTHER = "GAMESCOPE_FOCUSED_APP(CARDINAL) = 1234\n"
NO_FOCUS = "_NET_SUPPORTED(ATOM) = foo\n"


class FakeProc:
    _next_pid = 1000

    def __init__(self, argv):
        FakeProc._next_pid += 1
        self.pid = FakeProc._next_pid
        self.argv = argv
        self.returncode = None
        self.stopped = False

    def poll(self):
        return self.returncode

    def stop(self):
        self.stopped = True
        if self.returncode is None:
            self.returncode = -15

    def die(self, code=1):
        self.returncode = code


class World:
    """Fakes for everything the supervisor touches."""

    def __init__(self):
        self.xprop = FOCUS_GAME
        self.desktop = False
        self.now = 100.0
        self.procs: list[FakeProc] = []
        self.user_bus = True
        self.states = []
        self.sweeps = 0

    def kill_strays(self):
        self.sweeps += 1
        return 0

    def spawn(self, argv):
        p = FakeProc(argv)
        self.procs.append(p)
        return p

    def run(self, argv):
        assert argv == ["xprop", "-d", ":0", "-root"]
        return self.xprop

    def exists(self, path):
        return self.user_bus and path == "/run/user/1000/bus"

    async def on_state(self, state):
        self.states.append(state)

    def supervisor(self, **kw):
        return Supervisor(
            SCRIPT, self.spawn, self.run, logging.getLogger("test-daemon"),
            backoff=kw.pop("backoff", (1, 2, 5)),
            uid=1000,
            is_desktop=lambda: self.desktop,
            exists=self.exists,
            clock=lambda: self.now,
            on_state=self.on_state,
            kill_strays=kw.pop("kill_strays", self.kill_strays),
            **kw,
        )

    @property
    def live(self):
        return [p for p in self.procs if p.returncode is None]


def test_bus_address_prefers_user_bus():
    assert bus_address(1000, exists=lambda p: p == "/run/user/1000/bus") == ("unix:path=/run/user/1000/bus", False)


def test_bus_address_private_fallback():
    assert bus_address(1000, exists=lambda p: False) == ("unix:path=/run/user/1000/kdeconnect-decky-bus", True)


def test_focused_display():
    assert focused_display(FOCUS_GAME) == ":0"
    assert focused_display(FOCUS_OTHER) == ":1"
    assert focused_display(NO_FOCUS) is None
    assert focused_display("") is None


def test_desktop_mode_uses_pgrep():
    seen = []

    def pgrep(name):
        seen.append(name)
        return True

    assert desktop_mode(pgrep=pgrep) is True
    assert seen == ["plasmashell"]
    assert desktop_mode(pgrep=lambda name: False) is False


async def test_enable_spawns_script_with_display_and_bus():
    w = World()
    sup = w.supervisor()
    assert sup.state == "stopped" and sup.bus is None
    await sup.set_enabled(True)
    assert sup.state == "running"
    assert [p.argv for p in w.procs] == [
        ["/bin/bash", str(SCRIPT), ":0", "unix:path=/run/user/1000/bus", "0"]]
    assert sup.bus == "unix:path=/run/user/1000/bus"
    assert sup.display == ":0"
    assert w.states == ["running"]


async def test_private_bus_flag_passed():
    w = World()
    w.user_bus = False
    sup = w.supervisor()
    await sup.set_enabled(True)
    assert w.procs[0].argv[3:] == ["unix:path=/run/user/1000/kdeconnect-decky-bus", "1"]
    assert sup.bus == "unix:path=/run/user/1000/kdeconnect-decky-bus"


async def test_waits_for_known_display():
    w = World()
    w.xprop = NO_FOCUS
    sup = w.supervisor()
    await sup.set_enabled(True)
    await sup.tick()
    assert w.procs == [] and sup.state == "stopped"
    w.xprop = FOCUS_OTHER
    await sup.tick()
    assert w.procs[0].argv[2] == ":1" and sup.state == "running"


async def test_desktop_mode_does_nothing():
    w = World()
    w.desktop = True
    sup = w.supervisor()
    await sup.set_enabled(True)
    await sup.tick()
    await sup.restart()
    await sup.tick()
    assert w.procs == []
    assert sup.state == "desktop"
    assert w.states == ["desktop"]


async def test_entering_desktop_mode_stops_only_own_daemon():
    w = World()
    sup = w.supervisor()
    await sup.set_enabled(True)
    own = w.procs[0]
    w.desktop = True
    await sup.tick()
    assert own.stopped
    assert sup.state == "desktop" and sup.bus is None
    w.desktop = False
    await sup.tick()
    assert len(w.live) == 1 and sup.state == "running"
    assert sup.restarts == 0


async def test_display_change_restarts():
    w = World()
    sup = w.supervisor()
    await sup.set_enabled(True)
    await sup.tick()
    assert len(w.procs) == 1
    w.xprop = FOCUS_OTHER
    await sup.tick()
    assert w.procs[0].stopped
    assert len(w.procs) == 2 and w.procs[1].argv[2] == ":1"
    assert sup.state == "running"
    assert sup.restarts == 0  # a display switch is not a crash
    # Unknown focus keeps the current daemon.
    w.xprop = NO_FOCUS
    await sup.tick()
    assert len(w.procs) == 2 and len(w.live) == 1


async def test_unexpected_exit_restarts_with_backoff():
    w = World()
    sup = w.supervisor(backoff=(1, 2, 5))
    await sup.set_enabled(True)

    w.procs[-1].die()
    await sup.tick()
    assert sup.state == "stopped" and sup.restarts == 1
    assert w.procs[-1].stopped  # leftover group members are cleaned up
    assert len(w.procs) == 1
    w.now += 0.9
    await sup.tick()
    assert len(w.procs) == 1
    w.now += 0.2
    await sup.tick()
    assert len(w.procs) == 2 and sup.state == "running"

    w.procs[-1].die()
    await sup.tick()
    assert sup.restarts == 2
    w.now += 1.5
    await sup.tick()
    assert len(w.procs) == 2  # second delay is 2 s
    w.now += 0.6
    await sup.tick()
    assert len(w.procs) == 3

    # The delay resets after 60 s of uptime.
    w.now += 61
    await sup.tick()
    w.procs[-1].die()
    await sup.tick()
    w.now += 1.0
    await sup.tick()
    assert len(w.procs) == 4
    assert sup.restarts == 3
    assert w.states == ["running", "stopped", "running", "stopped", "running", "stopped", "running"]


async def test_backoff_caps_at_last_value():
    w = World()
    sup = w.supervisor(backoff=(1, 2))
    await sup.set_enabled(True)
    for _ in range(4):
        w.procs[-1].die()
        await sup.tick()
        w.now += 2.0
        await sup.tick()
    assert len(w.procs) == 5 and sup.restarts == 4


async def test_disable_kills_only_own_process():
    w = World()
    sup = w.supervisor()
    await sup.set_enabled(True)
    own = w.procs[0]
    await sup.set_enabled(False)
    assert own.stopped
    assert sup.state == "stopped" and sup.bus is None
    await sup.tick()
    assert len(w.procs) == 1
    assert not hasattr(daemon, "pkill")


async def test_restart_respawns_and_resets_backoff():
    w = World()
    sup = w.supervisor(backoff=(1, 30))
    await sup.set_enabled(True)
    w.procs[-1].die()
    await sup.tick()
    w.now += 1
    await sup.tick()
    w.procs[-1].die()
    await sup.tick()  # now waiting 30 s
    await sup.restart()
    assert len(w.live) == 1 and sup.state == "running"
    old = w.live[0]
    await sup.restart()
    assert old.stopped and len(w.live) == 1


async def test_restart_when_disabled_does_nothing():
    w = World()
    sup = w.supervisor()
    await sup.restart()
    await sup.tick()
    assert w.procs == []


async def test_tick_survives_errors():
    w = World()

    def bad_run(argv):
        raise OSError("xprop missing")

    sup = Supervisor(SCRIPT, w.spawn, bad_run, logging.getLogger("t"), uid=1000,
                     is_desktop=lambda: False, exists=w.exists, clock=lambda: w.now)
    await sup.set_enabled(True)
    await sup.tick()
    assert w.procs == [] and sup.state == "stopped"


# -- the real process handle -------------------------------------------------

def _alive(pid):
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    # A zombie still answers kill(0); treat it as dead.
    try:
        with open(f"/proc/{pid}/stat") as f:
            return f.read().split(")")[-1].split()[0] != "Z"
    except FileNotFoundError:
        return False


def test_script_process_kills_whole_group(tmp_path):
    script = tmp_path / "s.sh"
    pidfile = tmp_path / "child.pid"
    # A background child (like the private dbus-daemon) plus an exec'd foreground process.
    script.write_text(f"sleep 30 &\necho $! > {pidfile}\nexec sleep 30\n")
    proc = ScriptProcess.spawn(["/bin/bash", str(script)])
    deadline = time.monotonic() + 2
    while not pidfile.exists() or not pidfile.read_text().strip():
        assert time.monotonic() < deadline
        time.sleep(0.01)
    child = int(pidfile.read_text())
    assert os.getpgid(proc.pid) == proc.pid  # own process group
    assert proc.poll() is None
    proc.stop()
    assert proc.poll() is not None
    deadline = time.monotonic() + 2
    while _alive(child) and time.monotonic() < deadline:
        time.sleep(0.01)
    assert not _alive(child)


def test_script_process_sigkill_after_timeout(tmp_path):
    script = tmp_path / "s.sh"
    script.write_text("trap '' TERM\nwhile true; do sleep 0.05; done\n")
    proc = ScriptProcess.spawn(["/bin/bash", str(script)])
    time.sleep(0.1)
    t0 = time.monotonic()
    proc.stop(timeout=0.3)
    assert proc.poll() == -signal.SIGKILL
    assert time.monotonic() - t0 < 2


def test_script_process_uses_system_env(tmp_path, monkeypatch):
    monkeypatch.setenv("LD_PRELOAD", "/bad.so")
    out = tmp_path / "out"
    script = tmp_path / "s.sh"
    script.write_text(f'echo "${{LD_PRELOAD:-none}} $LD_LIBRARY_PATH" > {out}\n')
    proc = ScriptProcess.spawn(["/bin/bash", str(script)])
    deadline = time.monotonic() + 2
    while proc.poll() is None and time.monotonic() < deadline:
        time.sleep(0.01)
    assert out.read_text().strip() == "none /usr/lib:/usr/lib64"
    proc.stop()  # no-op on an exited process


def test_script_process_output_file(tmp_path):
    out = tmp_path / "daemon.log"
    script = tmp_path / "s.sh"
    script.write_text("echo hello; echo oops >&2\n")
    proc = ScriptProcess.spawn(["/bin/bash", str(script)], output=out)
    deadline = time.monotonic() + 2
    while proc.poll() is None and time.monotonic() < deadline:
        time.sleep(0.01)
    assert out.read_text().split() == ["hello", "oops"]


def test_launch_script_syntax():
    script = Path(__file__).resolve().parent.parent / "defaults" / "run_kde_connect.sh"
    assert subprocess.run(["bash", "-n", str(script)]).returncode == 0


async def test_strays_are_stopped_before_each_start():
    w = World()
    sup = w.supervisor()
    await sup.set_enabled(True)
    assert w.sweeps == 1 and len(w.live) == 1
    await sup.restart()
    assert w.sweeps == 2 and len(w.live) == 1


async def test_stray_sweep_failure_does_not_block_start():
    w = World()

    def boom():
        raise OSError("no pkill")

    sup = w.supervisor(kill_strays=boom)
    await sup.set_enabled(True)
    assert len(w.live) == 1


async def test_no_sweep_in_desktop_mode():
    w = World()
    w.desktop = True
    sup = w.supervisor()
    await sup.set_enabled(True)
    assert w.sweeps == 0 and w.live == []


def test_kill_stray_daemons_real_process(tmp_path, monkeypatch):
    # A process named exactly "kdeconnectd" owned by the current user stands in for a stray.
    import pwd as _pwd
    monkeypatch.setattr(daemon, "DECK_USER", _pwd.getpwuid(os.getuid()).pw_name)
    fake = tmp_path / "kdeconnectd"
    shutil.copy("/bin/sleep", fake)
    proc = subprocess.Popen([str(fake), "30"])
    try:
        time.sleep(0.2)
        assert daemon.kill_stray_daemons(wait=2) >= 1
        assert proc.wait(timeout=3) is not None
    finally:
        if proc.poll() is None:
            proc.kill()
    assert daemon.kill_stray_daemons() == 0


async def test_unknown_focus_falls_back_to_display_0(caplog):
    w = World()
    w.xprop = "xprop: unable to open display ':0'\n"
    sup = w.supervisor()
    with caplog.at_level(logging.WARNING, logger="test-daemon"):
        await sup.set_enabled(True)
        await sup.tick()
    assert w.procs == []
    assert sum("unable to open display" in r.getMessage() for r in caplog.records) == 1
    w.now += daemon.FOCUS_FALLBACK
    await sup.tick()
    assert w.procs[0].argv[2] == ":0" and sup.state == "running"
    w.xprop = FOCUS_OTHER
    await sup.tick()
    assert w.procs[-1].argv[2] == ":1"


def test_xauthority_picks_newest_cookie(tmp_path):
    d = tmp_path / "1000"
    d.mkdir()
    assert daemon.xauthority(1000, str(tmp_path), str(tmp_path / "noproc")) is None
    old, new = d / "xauth_old", d / "xauth_new"
    old.write_text("")
    new.write_text("")
    os.utime(old, (1, 1))
    assert daemon.xauthority(1000, str(tmp_path), str(tmp_path / "noproc")) == str(new)
    assert daemon.xauthority(1001, str(tmp_path), str(tmp_path / "noproc")) is None


def test_xauthority_from_session_process(tmp_path):
    uid = os.getuid()
    cookie = tmp_path / "gamescope.xauth"
    cookie.write_text("")
    proc = tmp_path / "proc"
    for pid, comm, env in [("10", "bash", b"XAUTHORITY=/nope\0"), ("11", "steam", b"A=1\0XAUTHORITY=" + str(cookie).encode() + b"\0"),
                           ("self", "steam", b"")]:
        (proc / pid).mkdir(parents=True)
        (proc / pid / "comm").write_text(comm + "\n")
        (proc / pid / "environ").write_bytes(env)
    assert daemon.xauthority(uid, str(tmp_path / "run"), str(proc)) == str(cookie)
    assert daemon.xauthority(uid + 1, str(tmp_path / "run"), str(proc)) is None


def test_run_command_reports_errors():
    assert daemon.run_command(["/nonexistent/xprop"]).startswith("/nonexistent/xprop: ")
    assert "oops" in daemon.run_command(["bash", "-c", "echo oops >&2; exit 1"])
