# KDE Connect Panel Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Turn the one-toggle Decky plugin into a KDE Connect panel for Game Mode:
- connected devices with their battery and signal
- pairing
- per-device plugin toggles and run commands
- toasts
- persistent, self-healing daemon management

**Architecture:**
- **Root backend** (`main.py` plus `py_modules/kdeconnect_deck/`): supervises `kdeconnectd` and owns the plugin's settings and logs.
- **Helper process** (`kdeconnect_deck.helper`): runs as `deck` under the system Python. It talks to `kdeconnectd` over DBus with the vendored jeepney library, and exchanges JSON lines with the backend over stdin/stdout.
- **Frontend** (`src/`): uses `@decky/ui` and `@decky/api` and receives a debounced `snapshot` event plus `toast` events.

**Tech Stack:**
- Python 3.11+ for the backend (Decky's runtime). The helper runs under any Python 3.9 or newer.
- jeepney 0.9 (MIT), vendored under `py_modules/vendor/`.
- pytest, with `dbus-daemon` for one integration test.
- TypeScript, React, `@decky/ui`, `@decky/api`, `@decky/rollup`, vitest.
- pnpm 9.

**Spec:** `docs/superpowers/specs/2026-12-15-kde-connect-panel-design.md` (read it first). Look and flow: `docs/prototypes/kde-connect-ui.html`. Reference plugin for stack and patterns: `lmgarret/decky-netbird-control`, branch `v1-implementation` (`main.py`, `src/index.tsx`, `src/components/Page.tsx`, `src/notify.ts`, `rollup.config.js`, `package.json`, `tests/conftest.py`).

## Global Constraints

- `plugin.json`: `"api_version": 1`, `"flags": ["root"]`, `"name": "KDE Connect"`.
- Every child process the backend starts gets `_system_env()` from today's `main.py`. That function removes `LD_LIBRARY_PATH` and `LD_PRELOAD`, then sets `LD_LIBRARY_PATH=/usr/lib:/usr/lib64` and a system `PATH`.
- Use only DBus members that exist in KDE Connect 23.08 and later. Where an older or newer name may be missing, try `rejectPairing` and then `cancelPairing`. A failed call returns an error result; it never crashes the helper.
- UI copy, exactly:
  - Plugin names: "Receive notifications", "Virtual input", "System volume", "Run commands", "Pause media during calls", "Battery monitor", "Connectivity monitor", "Share and receive", "Telephony integration".
  - Section names: "Connected", "Available", "Remembered", "Information", "Controls", "Actions".
  - Action labels: "Request pairing", "Accept", "Reject", "Unpair", "Plugin Settings".
- Plugin ids and icons (Breeze symbolic, inlined SVG with `currentColor`):

  | Plugin id | Icon |
  |---|---|
  | `kdeconnect_notifications` | `preferences-desktop-notification` |
  | `kdeconnect_mousepad` | `edit-select` |
  | `kdeconnect_systemvolume` | `audio-volume-high` |
  | `kdeconnect_runcommand` | `system-run` |
  | `kdeconnect_pausemusic` | `media-playback-pause` |
  | `kdeconnect_battery` | `preferences-system-power-management` |
  | `kdeconnect_connectivity_report` | `network-wireless` |
  | `kdeconnect_share` | `folder-network` |
  | `kdeconnect_telephony` | `call-start` |

- Device type icons:

  | KDE type | Icon |
  |---|---|
  | `smartphone` / `phone` | `smartphone` |
  | `tablet` | `tablet` |
  | `laptop` | `computer-laptop` |
  | `desktop` | `computer` |
  | `tv` | `video-television` |
  | anything else | `smartphone` |

- The plugin stores only `enabled`, `startOnBoot`, `callToasts`, `fileToasts` and `bootId`. Everything else is read from KDE Connect.
- No per-app notification filter. The hint text is "Choose apps in KDE Connect on your phone".
- In Desktop Mode (`plasmashell` running), the plugin does not start, stop or restart `kdeconnectd`, and runs no helper.
- No hard-coded phone app names anywhere.

## Review Focus

1. **The daemon restarts on a display switch while a page is open.** The helper reconnects, the snapshot shows `daemon: "running"` again, and the UI keeps working without a reload. Owned by Task 5 (`test_reconnects_after_name_owner_change`).
2. **A device is unpaired or leaves while its page is open.** The page shows "This device is no longer connected" with a Back button, not a crash or a blank page. Owned by Task 12.
3. **A run command or device name with quotes, newlines, `=` or non-ASCII text.** It round-trips exactly through KDE Connect's INI and JSON config. Owned by Task 4 (`test_commands_roundtrip_special_chars`).
4. **The helper dies or `sudo` fails.** The backend logs the error, reports `daemon: "stopped"` with an error string, and retries with back-off. It never hangs a callable longer than 5 s. Owned by Task 6 (`test_request_times_out`, `test_restarts_dead_helper`).
5. **A notification with no title or text, or a `silent` one.** Silent notifications give no toast. An empty title falls back to the app name. Owned by Task 5 (`test_notification_toast_mapping`).

---

### Task 1: Toolchain migration and test scaffolding

**Files:**
- Modify:
  - `package.json`: new deps matching NetBird, `"type": "module"`, scripts `build`, `typecheck`, `test`.
  - `rollup.config.js`: `@decky/rollup` default.
  - `tsconfig.json`: copy from NetBird.
  - `plugin.json`: per Global Constraints.
  - `Makefile`: the `zip` target also copies `py_modules/` and `defaults/`.
  - `.gitignore`: add `__pycache__/` and `.pytest_cache/`.
- Create:
  - `vitest.config.ts`: as in NetBird.
  - `pyproject.toml`: pytest `pythonpath = ["py_modules", "."]`, `asyncio_mode = "auto"`.
  - `requirements-dev.txt`: `pytest`, `pytest-asyncio`.
  - `tests/conftest.py`: installs a fake `decky` module in `sys.modules` with `logger`, `emit` (records calls), `DECKY_PLUGIN_DIR`, `DECKY_PLUGIN_LOG_DIR`, `DECKY_SETTINGS_DIR` set to tmp dirs.
  - `py_modules/kdeconnect_deck/__init__.py`.
  - `py_modules/vendor/jeepney/`: jeepney 0.9.0 unpacked, with its `LICENSE`.
- Replace: `pnpm-lock.yaml` (regenerate with pnpm 9).
- Rewrite: `src/index.tsx`. It keeps today's Enable toggle, ported to `@decky/api` `callable("is_enabled")` and `callable("set_enabled")` and `definePlugin({ name, titleView, content, icon })`. It reuses `src/KdeConnectIcon.tsx`.

**Interfaces:**
- Produces: `pnpm build` writes `dist/index.js`; `pnpm typecheck`, `pnpm test`, `python -m pytest` and `make zip` all work. The zip contains `main.py`, `plugin.json`, `package.json`, `dist/`, `py_modules/`, `defaults/`, `LICENSE`, `README.md`.
- Root `main.py` changes only `import decky_plugin` to `import decky` and uses `decky.logger`, `decky.DECKY_PLUGIN_DIR` and `decky.DECKY_PLUGIN_LOG_DIR`. Behavior is unchanged.

- [ ] **Step 1:** Write `tests/test_smoke.py::test_main_imports`, which imports `main` and asserts `hasattr(main.Plugin, "set_enabled")`.
- [ ] **Step 2:** Run `python -m pytest tests/test_smoke.py -v`. Expected: FAIL (`ModuleNotFoundError: decky` or conftest missing).
- [ ] **Step 3:** Do the file changes above. Vendor jeepney with `pip download jeepney==0.9.0 --no-deps` and unzip only `jeepney/` and `LICENSE` into `py_modules/vendor/`.
- [ ] **Step 4:** Run `python -m pytest -v && pnpm i && pnpm typecheck && pnpm test && pnpm build && make zip && unzip -l kde-connect.zip`. Expected: all pass, and the zip lists `py_modules/vendor/jeepney/__init__.py` and `dist/index.js`.
- [ ] **Step 5:** Commit with the message "Move to @decky/api and add test scaffolding".

---

### Task 2: KDE Connect DBus client (`bus.py`)

**Files:**
- Create: `py_modules/kdeconnect_deck/bus.py`
- Test:
  - `tests/fake_kdeconnect.py`: a jeepney-based fake `org.kde.kdeconnect` service.
  - `tests/test_bus.py`: integration tests. Skip with `pytest.importorskip` and `shutil.which("dbus-daemon")`.

**Interfaces:**
- Produces, in `bus.py`:

  ```python
  class BusError(Exception): ...

  class KdeConnectBus:  # blocking, one connection; thread-safe for calls via a lock
      def __init__(self, address: str | None = None)  # None: $DBUS_SESSION_BUS_ADDRESS
      def close(self) -> None
      def daemon_running(self) -> bool  # org.freedesktop.DBus.NameHasOwner("org.kde.kdeconnect")
      def devices(self) -> list[str]  # daemon.devices(False, False)
      def announced_name(self) -> str
      def set_announced_name(self, name: str) -> None
      def pairing_requests(self) -> list[str]  # property; [] when missing
      def device_props(self, dev: str) -> dict[str, Any]  # GetAll on org.kde.kdeconnect.device
      def is_plugin_enabled(self, dev: str, plugin: str) -> bool
      def set_plugin_enabled(self, dev: str, plugin: str, on: bool) -> None
      def loaded_plugins(self, dev: str) -> list[str]
      def pair_action(self, dev: str, action: Literal["request", "accept", "reject", "unpair"]) -> None
      def plugin_props(self, dev: str, path_suffix: str, iface: str) -> dict[str, Any]  # {} on error
      def notification(self, dev: str, public_id: str) -> dict[str, Any]
      def emit_config_changed(self, dev: str, plugin: str) -> None
      def watch(self, on_signal: Callable[[str, str, str, tuple], None]) -> None
          # blocks; calls on_signal(path, interface, member, args) for every signal from
          # sender org.kde.kdeconnect and for NameOwnerChanged of org.kde.kdeconnect
  ```

- DBus paths:

  | Object | Path | Interface |
  |---|---|---|
  | Daemon | `/modules/kdeconnect` | `org.kde.kdeconnect.daemon` |
  | Device | `/modules/kdeconnect/devices/<id>` | `org.kde.kdeconnect.device` |
  | Notification | `/modules/kdeconnect/devices/<id>/notifications/<publicId>` | `org.kde.kdeconnect.device.notifications.notification` |

  `"reject"` calls `rejectPairing` and falls back to `cancelPairing` on `UnknownMethod`. Every DBus error becomes `BusError`.

- [ ] **Step 1:** Write `tests/fake_kdeconnect.py`. It owns `org.kde.kdeconnect` on a given connection and serves one daemon and two devices:
  - `pixel`: paired, reachable, `type="smartphone"`, battery 80 charging, `connectivity_report` type "5G" strength 3.
  - `tab`: unpaired, reachable, `isPairRequestedByPeer=true`.
  - It records method calls in `fake.calls` and has `fake.emit(path, iface, member, signature, args)`.
- [ ] **Step 2:** Write the tests:
  - `test_devices_and_props`: `devices() == ["pixel", "tab"]`, and `device_props("pixel")["isPaired"] is True`.
  - `test_battery_props`: `plugin_props("pixel", "battery", "org.kde.kdeconnect.device.battery") == {"charge": 80, "isCharging": True, ...}`.
  - `test_set_plugin_enabled_calls_method`.
  - `test_reject_falls_back_to_cancel`: the fake has only `cancelPairing`, and `("cancelPairing", "tab")` ends up in `fake.calls`.
  - `test_watch_delivers_signals`: `fake.emit(".../devices/pixel/battery", "org.kde.kdeconnect.device.battery", "refreshed", "bi", (False, 79))` reaches the callback.
  - `test_missing_daemon_raises_buserror`.

  Each test starts `dbus-daemon --session --print-address --nofork` in a fixture.
- [ ] **Step 3:** Run `python -m pytest tests/test_bus.py -v`. Expected: FAIL (`kdeconnect_deck.bus` missing).
- [ ] **Step 4:** Implement `bus.py` with `jeepney.io.blocking.open_dbus_connection`, `jeepney.DBusAddress` and `new_method_call`, and `jeepney.bus_messages.MatchRule`. Import jeepney from `py_modules/vendor` by inserting that path in `sys.path` at the top of `bus.py`, if it isn't importable already.
- [ ] **Step 5:** Run `python -m pytest tests/test_bus.py -v`. Expected: PASS.
- [ ] **Step 6:** Commit with the message "Add KDE Connect DBus client".

---

### Task 3: Snapshot model (`model.py`)

**Files:**
- Create: `py_modules/kdeconnect_deck/model.py`
- Test: `tests/test_model.py`

**Interfaces:**
- Consumes: `KdeConnectBus`, or any object with the same methods (tests use `FakeBus`, a plain in-memory class in `tests/fakes.py`).
- Produces:
  - `build_snapshot(bus) -> dict`. Shape (keys are camelCase because they go to the UI):

    ```
    {"daemon": "running"|"stopped", "announcedName": str, "error": str|None,
     "devices": [{"id","name","type","status":"connected"|"available"|"remembered",
                  "battery": int|None, "charging": bool|None,
                  "sims": [{"name","networkType","strength"}],   # strength -1..4
                  "plugins": {pluginId: bool}, "supportedPlugins": [str],
                  "loadedPlugins": [str],
                  "pairRequestedByPeer": bool, "pairRequested": bool,
                  "verificationKey": str}]}
    ```

  - `RELEVANT_PLUGINS: list[str]`: the 9 ids from Global Constraints, in that order. `plugins` holds only these, and only the ones in `supportedPlugins`.
  - Status rule:

    | `isPaired` | `isReachable` | Status |
    |---|---|---|
    | true | true | connected |
    | false | true | available |
    | true | false | remembered |
    | false | false | dropped |

  - `sims`: parse `subscriptionsJson` when non-empty. If not, use one entry `{"name": "SIM 1", "networkType": cellularNetworkType, "strength": cellularNetworkStrength}` when `kdeconnect_connectivity_report` is loaded. Otherwise use `[]`.
  - The battery is `None` unless `kdeconnect_battery` is loaded and `hasBattery` is not false.

- [ ] **Step 1:** Write the tests:
  - `test_status_mapping`: covers all four rows of the status rule.
  - `test_battery_only_when_plugin_loaded`.
  - `test_sims_from_subscriptions_json`: two SIMs, names kept.
  - `test_sims_fallback_single`.
  - `test_plugins_limited_to_relevant_and_supported`.
  - `test_daemon_stopped_when_name_has_no_owner`: `devices == []` and `daemon == "stopped"`.
  - `test_device_error_skips_device`: `BusError` on one device; the others are still listed.
- [ ] **Step 2:** Run `python -m pytest tests/test_model.py -v`. Expected: FAIL.
- [ ] **Step 3:** Implement `build_snapshot`.
- [ ] **Step 4:** Run the tests. Expected: PASS.
- [ ] **Step 5:** Commit with the message "Add snapshot model".

---

### Task 4: Plugin config files (`kdeconfig.py`)

**Files:**
- Create: `py_modules/kdeconnect_deck/kdeconfig.py`
- Test: `tests/test_kdeconfig.py`

**Interfaces:**
- Produces:

  ```python
  def config_path(home: Path, dev: str, plugin: str) -> Path  # home/.config/kdeconnect/<dev>/<plugin>/config
  def read_commands(home, dev) -> list[dict]  # [{"key","name","command"}], sorted by name
  def add_command(home, dev, name: str, command: str) -> str  # returns new key (uuid4 in braces, as KDE does)
  def remove_command(home, dev, key: str) -> None
  def read_incoming_path(home, dev) -> str | None
  def write_incoming_path(home, dev, path: str) -> None
  ```

- Format: QSettings IniFormat, section `[General]`.
  - `commands` holds the JSON object `{"{uuid}": {"name": ..., "command": ...}}`, in the form QSettings writes for a QByteArray (`@ByteArray(...)`), with QSettings escaping.
  - Reading accepts both the `@ByteArray(...)` form and a plain string.
  - Other keys and sections in the file are preserved.
  - Writes are atomic: temp file plus `os.replace`.
  - Callers emit `configChanged` (see Task 5); this module only touches files.

- [ ] **Step 1:** Write the tests:
  - `test_read_kde_written_file`: a fixture file as KDE writes it, `commands=@ByteArray({\"{a1}\":{\"command\":\"systemctl suspend\",\"name\":\"Suspend\"}})`.
  - `test_add_then_read`.
  - `test_remove`.
  - `test_commands_roundtrip_special_chars`: name `Say "hi" = ok\nnext`, command `echo 'é' ; ls`.
  - `test_preserves_other_keys`.
  - `test_incoming_path_roundtrip`.
  - `test_missing_file_reads_empty`.
- [ ] **Step 2:** Run the tests. Expected: FAIL.
- [ ] **Step 3:** Implement a small QSettings-compatible reader and writer for this one section. Handle escapes for `\\`, `\"`, `\n` and `\t`; `\xNN` and `\uNNNN` for read only; and keys/values quoted when they contain `;`, `,`, `=` or `"`.
- [ ] **Step 4:** Run the tests. Expected: PASS.
- [ ] **Step 5:** Commit with the message "Read and write KDE Connect plugin configs".

---

### Task 5: Helper process (`helper.py`)

**Files:**
- Create: `py_modules/kdeconnect_deck/helper.py`
- Test: `tests/test_helper.py` (uses `FakeBus` and in-memory streams)

**Interfaces:**
- Consumes: `KdeConnectBus` (Task 2), `build_snapshot` (Task 3), `kdeconfig` (Task 4).
- Protocol: one JSON object per line.
  - The backend sends requests `{"id": int, "op": str, "args": {...}}`.
  - The helper answers each with `{"id": int, "ok": bool, "result"?: any, "error"?: str}`.
  - The helper sends events `{"event": "snapshot", "data": snapshot}` and `{"event": "toast", "data": {"kind", "title", "body", "device"}}`.
- Ops and their args:

  | Op | Args |
  |---|---|
  | `snapshot` | none |
  | `set_plugin_enabled` | `dev`, `plugin`, `on` |
  | `pair` | `dev`, `action` |
  | `set_device_name` | `name` |
  | `get_commands` | `dev` |
  | `add_command` | `dev`, `name`, `command` |
  | `remove_command` | `dev`, `key` |
  | `get_incoming_path` | `dev` |
  | `set_incoming_path` | `dev`, `path` |

  Ops that write a plugin config then call `bus.emit_config_changed(dev, "kdeconnect_runcommand")` or `bus.emit_config_changed(dev, "kdeconnect_share")`.
- Entry point: `python3 -m kdeconnect_deck.helper`. It reads `HOME` and `DBUS_SESSION_BUS_ADDRESS` from the environment. One thread runs `bus.watch`; the main thread serves stdin.
- Signal handling:
  - **Device, daemon or plugin signals:** schedule a snapshot event, debounced to 300 ms.
  - **`NameOwnerChanged` for `org.kde.kdeconnect`:** reconnect if needed and send a snapshot.
  - **Notification `notificationPosted(publicId)`:** read the notification. Silent notifications produce no toast. Otherwise send toast `kind="notification"`, `title = title or appName`, `body = text`, and `device` = the device name.
  - **Telephony `callReceived(event, number, contactName)`:** only for `event == "ringing"`. Toast `kind="call"`, title "Incoming call", body `contactName or number`.
  - **Share `shareReceived(url)`:** toast `kind="file"`, title "File received", body = the file name from `url` plus " · saved to " plus its directory.
  - **`pairingRequestsChanged`, or a device with `isPairRequestedByPeer` that just became true:** toast `kind="pairing"`, title "Pairing request", body `"<name> wants to pair"`.
- A failing op returns `ok: false` with `error` = the `BusError` message, cut to 60 characters. The helper never exits on an op error.

- [ ] **Step 1:** Write the tests:
  - `test_snapshot_op`.
  - `test_unknown_op_returns_error`.
  - `test_add_command_writes_and_emits_config_changed`.
  - `test_notification_toast_mapping`: silent gives no toast; an empty title gives `title == appName`.
  - `test_call_toast_only_on_ringing`.
  - `test_file_toast_body`.
  - `test_pairing_toast_once_per_request`.
  - `test_snapshot_debounced`: 5 signals within 100 ms give 1 snapshot event.
  - `test_reconnects_after_name_owner_change`.
- [ ] **Step 2:** Run the tests. Expected: FAIL.
- [ ] **Step 3:** Implement `Helper(bus_factory, stdin, stdout, clock)` and `main()`.
- [ ] **Step 4:** Run the tests. Expected: PASS.
- [ ] **Step 5:** Commit with the message "Add DBus helper process".

---

### Task 6: Helper client on the root side (`helper_client.py`)

**Files:**
- Create: `py_modules/kdeconnect_deck/helper_client.py`
- Test: `tests/test_helper_client.py` (spawns `tests/fake_helper.py`, a tiny script speaking the protocol, with modes `echo`, `silent` and `crash`)

**Interfaces:**
- Produces:

  ```python
  class HelperClient:
      def __init__(self, argv: list[str], env: dict[str, str],
                   on_event: Callable[[str, Any], Awaitable[None]], log: Logger,
                   timeout: float = 5.0, backoff: tuple[float, ...] = (1, 2, 5, 10, 30))
      async def start(self) -> None
      async def stop(self) -> None
      async def request(self, op: str, **args) -> dict  # {"ok", "result"?, "error"?}; never raises
      @property
      def running(self) -> bool
  ```

  `request` returns `{"ok": False, "error": "timeout"}` after `timeout`, and `{"ok": False, "error": "helper not running"}` when the helper isn't up. When the helper process exits while it should be running, the client restarts it after the next back-off delay. The delay resets after 60 s of uptime. Every line on the helper's stderr goes to `log`.
- `build_helper_argv(plugin_dir: Path, uid: int, user: str, home: str, bus_address: str) -> tuple[list[str], dict]` returns:
  - argv: `["sudo", "-u", user, "env", "-i", f"HOME={home}", f"USER={user}", f"DBUS_SESSION_BUS_ADDRESS={bus_address}", f"PYTHONPATH={plugin_dir}/py_modules:{plugin_dir}/py_modules/vendor", "LD_LIBRARY_PATH=/usr/lib:/usr/lib64", "PATH=/usr/bin:/bin", "/usr/bin/python3", "-m", "kdeconnect_deck.helper"]`
  - env: `_system_env()`.

- [ ] **Step 1:** Write the tests:
  - `test_request_roundtrip`.
  - `test_events_forwarded`.
  - `test_request_times_out`: `silent` mode, `timeout=0.2`.
  - `test_restarts_dead_helper`: `crash` mode, back-off `(0.05,)`, start count ≥ 2 within 1 s.
  - `test_stop_kills_process`.
  - `test_build_helper_argv`.
- [ ] **Step 2:** Run the tests. Expected: FAIL.
- [ ] **Step 3:** Implement with `asyncio.create_subprocess_exec`, a reader task and a dict of pending futures.
- [ ] **Step 4:** Run the tests. Expected: PASS.
- [ ] **Step 5:** Commit with the message "Add helper client with restart and timeouts".

---

### Task 7: Daemon supervisor (`daemon.py`) and launch script

**Files:**
- Create: `py_modules/kdeconnect_deck/daemon.py`
- Modify: `defaults/run_kde_connect.sh`
- Test: `tests/test_daemon.py` (injected fakes for process spawning, `xprop` output and the `plasmashell` check)

**Interfaces:**
- Produces:

  ```python
  def bus_address(uid: int, exists=os.path.exists) -> tuple[str, bool]
      # ("unix:path=/run/user/<uid>/bus", False) if that socket exists,
      # else ("unix:path=/run/user/<uid>/kdeconnect-decky-bus", True)  # True = private bus needed
  def focused_display(xprop_output: str) -> str | None   # ":0" if GAMESCOPE_FOCUSED_APP == 769, ":1" otherwise, None if absent
  def desktop_mode(pgrep=...) -> bool                     # plasmashell running
  class Supervisor:
      def __init__(self, script: Path, spawn, run, log, backoff=(1, 2, 5, 10, 30))
      async def set_enabled(self, on: bool) -> None
      async def restart(self) -> None
      async def tick(self) -> None        # called every 0.5 s by main: display follow + death check
      state: Literal["stopped", "running", "desktop"]
      restarts: int
  ```

- Behavior:
  - **Tracking:** `Supervisor` tracks the PID it spawned. Stopping kills only that process group. There is no `pkill`.
  - **Desktop Mode:** when `desktop_mode()` is true, `state = "desktop"` and nothing is spawned or killed.
  - **Display changes:** a display change restarts the daemon, as today.
  - **Crashes:** an unexpected exit restarts it with back-off and increments `restarts`.
- `run_kde_connect.sh DISPLAY BUS_ADDRESS PRIVATE(0|1)`:
  - When `PRIVATE=1`, it starts `dbus-daemon --session --address=<BUS_ADDRESS> --nofork` as `deck` in the background, unless that socket already answers.
  - It then `exec`s `kdeconnectd --replace` as `deck` with `env -i`, the variables of today's script, and `DBUS_SESSION_BUS_ADDRESS=<BUS_ADDRESS>`.
  - `dbus-run-session` is removed.

- [ ] **Step 1:** Write the tests:
  - `test_bus_address_prefers_user_bus`.
  - `test_bus_address_private_fallback`.
  - `test_focused_display`: covers 769 → `:0`, other → `:1`, missing → `None`.
  - `test_desktop_mode_does_nothing`.
  - `test_display_change_restarts`.
  - `test_unexpected_exit_restarts_with_backoff`.
  - `test_disable_kills_only_own_process`.
- [ ] **Step 2:** Run the tests. Expected: FAIL.
- [ ] **Step 3:** Implement `daemon.py` and update the script. Check the script with `bash -n defaults/run_kde_connect.sh`.
- [ ] **Step 4:** Run the tests. Expected: PASS.
- [ ] **Step 5:** Commit with the message "Supervise kdeconnectd with restart and Desktop Mode back-off".

---

### Task 8: Settings and logs (`settings.py`, `log.py`)

**Files:**
- Create:
  - `py_modules/kdeconnect_deck/settings.py`
  - `py_modules/kdeconnect_deck/log.py`
- Test:
  - `tests/test_settings.py`
  - `tests/test_log.py`

**Interfaces:**
- Produces:

  ```python
  DEFAULTS = {"enabled": False, "startOnBoot": True, "callToasts": True, "fileToasts": True, "bootId": ""}
  class Settings:
      def __init__(self, path: Path)            # JSON file; missing or corrupt -> DEFAULTS
      def get(self) -> dict                     # without bootId
      def set(self, key: str, value: bool) -> bool   # False for unknown key or non-bool
      def resolve_enabled_on_load(self, boot_id: str) -> bool
          # same boot: stored enabled; new boot: stored enabled and startOnBoot, and if not, store enabled=False; then store bootId
  def read_boot_id() -> str  # /proc/sys/kernel/random/boot_id, stripped
  def setup_logging(log_dir: Path) -> logging.Logger  # RotatingFileHandler plugin.log, 1_000_000 bytes, backupCount=1, "%(asctime)s %(levelname)s %(message)s"
  def tail(path: Path, lines: int = 200) -> list[str]
  ```

- [ ] **Step 1:** Write the tests:
  - `test_defaults_on_missing_file`.
  - `test_corrupt_file_uses_defaults`.
  - `test_set_rejects_unknown_and_non_bool`.
  - `test_same_boot_restores_enabled`.
  - `test_new_boot_with_start_on_boot`.
  - `test_new_boot_without_start_on_boot_disables_and_persists`.
  - `test_log_appends_across_setups`.
  - `test_tail_last_lines`.
- [ ] **Step 2:** Run the tests. Expected: FAIL.
- [ ] **Step 3:** Implement both modules.
- [ ] **Step 4:** Run the tests. Expected: PASS.
- [ ] **Step 5:** Commit with the message "Add plugin settings with boot handling and persistent logs".

---

### Task 9: Backend entry point (`main.py`)

**Files:**
- Modify: `main.py` (rewrite as a thin `Plugin` delegating to `Backend`, as in NetBird)
- Test: `tests/test_main.py`

**Interfaces:**
- Consumes: Tasks 5 to 8.
- Produces these Decky callables, consumed by Tasks 10 to 14:

  | Callable | Returns |
  |---|---|
  | `get_snapshot()` | snapshot (Task 3 shape, plus `"daemon": "desktop"` in Desktop Mode, plus `"restarts": int`) |
  | `set_enabled(on: bool)` | `{"ok", "error"}` |
  | `is_enabled()` | `bool` |
  | `set_plugin_enabled(dev, plugin, on)` | `{"ok", "error"}` |
  | `pair(dev, action)` | `{"ok", "error"}` |
  | `get_commands(dev)` | `list` |
  | `add_command(dev, name, command)` | `{"ok", "error"}` |
  | `remove_command(dev, key)` | `{"ok", "error"}` |
  | `get_incoming_path(dev)` | `str \| None` |
  | `set_incoming_path(dev, path)` | `{"ok", "error"}` |
  | `set_device_name(name)` | `{"ok", "error"}` |
  | `get_settings()` | `dict` |
  | `set_setting(key, value)` | `{"ok", "error"}` |
  | `restart_daemon()` | `{"ok", "error"}` |
  | `get_logs(lines=200)` | `list[str]` |

- Events emitted with `decky.emit`:
  - `"snapshot"` carries a snapshot. It is forwarded from the helper, and also sent when the supervisor state changes.
  - `"toast"` carries a toast. `kind == "call"` is dropped when `callToasts` is false, and `kind == "file"` when `fileToasts` is false.
- `get_snapshot` when the helper isn't running returns `{"daemon": supervisor.state, "devices": [], "announcedName": "", "error": ..., "restarts": n}`.
- The latest pending pairing toast is also kept in the snapshot through `pairRequestedByPeer`, since Decky drops events sent before the frontend listens.
- `_main`:
  - Calls `setup_logging` and `resolve_enabled_on_load(read_boot_id())`.
  - Starts a tick loop: `supervisor.tick()` every 0.5 s.
  - Starts the helper when the supervisor is `running`, and stops it otherwise.
  - `_unload` stops everything.
- `set_device_name` rejects an empty name, or one longer than 32 characters, with `{"ok": False, "error": "Invalid name"}`.

- [ ] **Step 1:** Write the tests, with a fake helper client and a fake supervisor:
  - `test_set_enabled_persists_and_starts`.
  - `test_snapshot_when_helper_down`.
  - `test_toast_filtered_by_settings`.
  - `test_callables_never_raise`: every callable returns an error dict when its fake raises.
  - `test_set_device_name_validation`.
  - `test_get_logs`.
- [ ] **Step 2:** Run the tests. Expected: FAIL.
- [ ] **Step 3:** Rewrite `main.py`.
- [ ] **Step 4:** Run `python -m pytest -v`. Expected: all PASS.
- [ ] **Step 5:** Commit with the message "Wire backend: callables, events, lifecycle".

---

### Task 10: Frontend API, view logic and icons

**Files:**
- Create:
  - `src/api.ts`: typed `callable`s for every Task 9 callable, the `Snapshot`/`Device`/`Toast` types matching Task 3 and Task 5, and `EVENTS = { snapshot: "snapshot", toast: "toast" }`.
  - `src/view.ts`: pure logic.
  - `src/icons.tsx`: Breeze symbolic SVGs, fetched from `invent.kde.org/frameworks/breeze-icons` (`icons/*/16/` or `icons/*/22/`), inlined with `fill="currentColor"`, plus the LGPL notice in a header comment. Also contains `BatteryIcon({ level, charging })` and `SignalIcon({ strength })`, drawn as in the prototype.
  - `src/plugins.ts`: `PLUGIN_INFO: Record<pluginId, {name, description, icon}>`. Names are from Global Constraints; descriptions are KDE 24.12.3's, verified:

    | Plugin | Description |
    |---|---|
    | Receive notifications | "Show device's notifications on this computer and keep them in sync" |
    | Virtual input | "Use your phone as a touchpad and keyboard" |
    | System volume | "Control the system volume from your phone" |
    | Run commands | "Execute console commands remotely" |
    | Pause media during calls | "Pause music/videos during a phone call" |
    | Battery monitor | "Show your phone battery next to your computer battery" |
    | Connectivity monitor | "Show your phone's network signal strength" |
    | Share and receive | "Receive and send files, URLs or plain text easily" |
    | Telephony integration | "Show notifications for incoming calls" |

    `CONTROLS` holds the 4 ids of the device page's Controls group, in that order.
- Test: `src/view.test.ts`

**Interfaces:**
- Produces, in `view.ts`:

  ```ts
  byStatus(devices: Device[]): Record<"connected" | "available" | "remembered", Device[]>  // each sorted by name
  batteryLabel(d: Device): string | null   // "80%" / "80% (Charging)" / null
  simLabel(s: Sim): string                 // "SIM 1: LTE" or "SIM 1: No signal" when strength < 0
  deviceIcon(type: string): IconName       // mapping from Global Constraints
  panelWarnings(s: Snapshot): Warning[]
      // daemon stopped (while enabled): {kind: "stopped"};
      // each device with pairRequestedByPeer: {kind: "pairing", dev}
  ```

- [ ] **Step 1:** Write the tests:
  - `byStatus groups and sorts`.
  - `batteryLabel charging`.
  - `batteryLabel null without battery`.
  - `simLabel no signal`.
  - `deviceIcon fallback`.
  - `panelWarnings stopped only when enabled`.
  - `panelWarnings pairing`.
- [ ] **Step 2:** Run `pnpm test`. Expected: FAIL.
- [ ] **Step 3:** Implement the four files.
- [ ] **Step 4:** Run `pnpm test && pnpm typecheck`. Expected: PASS.
- [ ] **Step 5:** Commit with the message "Add frontend API, view logic and KDE icons".

---

### Task 11: Quick Access panel and plugin-level toasts

**Files:**
- Create:
  - `src/components/Panel.tsx`
  - `src/notify.ts` (as NetBird's, title "KDE Connect")
  - `src/routes.ts`: `ROUTES = { device: "/kdeconnect/device/:id", devices: "/kdeconnect/devices", settings: "/kdeconnect/settings", plugins: "/kdeconnect/device/:id/plugins" }` plus `devicePath(id)` and `pluginsPath(id)`.
  - `src/components/Page.tsx`: copied from NetBird.
  - `src/useSnapshot.ts`: a hook returning the latest snapshot. It calls `getSnapshot` on mount and subscribes to `EVENTS.snapshot`.
- Modify: `src/index.tsx`. Its `definePlugin` registers the `toast` listener at plugin level. A toast calls `toaster.toast({ title, body, icon })`, with the icon chosen by kind. A pairing toast's `onClick` opens the Devices page. It also registers the routes for Tasks 12 to 14, which are empty placeholders until those tasks.
- Test: none beyond typecheck. The logic lives in `view.ts`. Run a manual check in the prototype-equivalent order.

**Interfaces:**
- Consumes: `api.ts`, `view.ts`, `icons.tsx` and `routes.ts`.
- The panel follows the prototype's Quick Access layout:
  - The Enable toggle.
  - `panelWarnings` lines: amber for pairing, which opens the Devices page; red for stopped, which calls `restartDaemon`.
  - When `daemon == "desktop"`: one line "Managed by Desktop Mode" and nothing else.
  - The "Connected" list. Each row is a focusable `Field` with `onActivate` opening `devicePath(id)`, and shows the type icon, name, `SignalIcon` with the network type, and `BatteryIcon` with the percentage.
  - When nothing is connected: "No devices connected".
  - Buttons "Devices" and "Settings", which navigate and close the side menus.

- [ ] **Step 1:** Implement the files.
- [ ] **Step 2:** Run `pnpm typecheck && pnpm build`. Expected: PASS.
- [ ] **Step 3:** Commit with the message "Add Quick Access panel and toasts".

---

### Task 12: Device page, Plugin Settings page, run commands

**Files:**
- Create:
  - `src/pages/DevicePage.tsx`
  - `src/pages/PluginSettingsPage.tsx`
  - `src/components/CommandDialog.tsx`: a `ConfirmModal` with two `TextField`s, Name and Command, and an Add button disabled until both are non-blank.
  - `src/components/ConfirmModal.tsx`: for Unpair.
- Modify: `src/index.tsx` (routes)
- Test: `src/view.test.ts` gains `deviceById returns undefined for missing`, with `deviceById` added to `view.ts`.

**Interfaces:**
- Consumes: `useSnapshot`, `setPluginEnabled`, `getCommands`, `addCommand`, `removeCommand`, `getIncomingPath`, `setIncomingPath`, `pair`, `PLUGIN_INFO`, `CONTROLS`.
- **Device page:**
  - Header: type icon, name, "Connected".
  - Information: Battery row when `battery != null`, and one row per SIM.
  - Controls: the `CONTROLS` plugins that the device supports, each with icon, name, description and toggle. Receive notifications adds the hint from Global Constraints.
  - When `kdeconnect_runcommand` is enabled: a "Run commands" list with Remove per row and an "Add command" button.
  - Actions: "Plugin Settings", and "Unpair" (with confirmation; afterwards navigate to the Devices page).
  - If the device is missing or not connected: "This device is no longer connected" and a Back button.
- **Plugin Settings page:**
  - Every `RELEVANT_PLUGINS` entry in `supportedPlugins`, each with icon, name, description and toggle.
  - Under "Share and receive" when it's on: a "Save received files to" `TextField`. It saves on blur through `setIncomingPath`.
- Toggles that fail notify "Failed" and remount from the snapshot (NetBird's `rev` trick in `SettingsPage.tsx`).

- [ ] **Step 1:** Write the test `deviceById returns undefined for missing`.
- [ ] **Step 2:** Run `pnpm test`. Expected: FAIL.
- [ ] **Step 3:** Implement `deviceById` and the pages.
- [ ] **Step 4:** Run `pnpm test && pnpm typecheck && pnpm build`. Expected: PASS.
- [ ] **Step 5:** Commit with the message "Add device and plugin settings pages".

---

### Task 13: Devices page and pairing dialog

**Files:**
- Create:
  - `src/pages/DevicesPage.tsx`
  - `src/components/PairingDialog.tsx`
- Modify: `src/index.tsx`, `src/components/Panel.tsx` (the pairing warning opens the dialog)

**Interfaces:**
- Consumes: `byStatus`, `pair`, `useSnapshot`.
- **Header:** "Devices", with the subtitle "This device: <announcedName>".
- **Sections:** "Connected", "Available" and "Remembered", each with "No devices" when empty.
  - Connected rows open the device page.
  - Available rows show "Accept"/"Reject" when `pairRequestedByPeer`, "Waiting for the device…" when `pairRequested`, and "Request pairing" otherwise.
  - Remembered rows show "Unpair".
- **"Refresh":** calls `getSnapshot`.
- **Pairing dialog:** device name, `verificationKey` in a monospace box, "Accept" and "Reject".

- [ ] **Step 1:** Implement.
- [ ] **Step 2:** Run `pnpm typecheck && pnpm build`. Expected: PASS.
- [ ] **Step 3:** Commit with the message "Add Devices page and pairing dialog".

---

### Task 14: Settings page

**Files:**
- Create: `src/pages/SettingsPage.tsx`
- Modify: `src/index.tsx`

**Interfaces:**
- Consumes: `getSettings`, `setSetting`, `setDeviceName`, `restartDaemon`, `getLogs`, `useSnapshot`.
- **Toggles:** "Start on boot".
- **Device name:** a `TextField` that saves on blur through `setDeviceName`, with the hint "How this Deck appears on your other devices".
- **Toasts section:** toggles "Incoming calls" and "Received files".
- **Troubleshooting section:** a "KDE Connect daemon" row showing "Running · restarted N times", "Stopped" or "Managed by Desktop Mode"; a scrollable logs box with the last 200 lines; and "Restart KDE Connect" and "Refresh logs" buttons.

- [ ] **Step 1:** Implement.
- [ ] **Step 2:** Run `pnpm typecheck && pnpm build`. Expected: PASS.
- [ ] **Step 3:** Commit with the message "Add Settings page".

---

### Task 15: Docs, checklist and release ZIP

**Files:**
- Modify: `README.md`: the feature list, the remaining known issues, the logs path (`plugin.log`), and the jeepney and Breeze licence notes.
- Create: `docs/manual-test-checklist.md`, covering:
  - The helper connects on the user bus. Check with `busctl --user list | grep kdeconnect` as `deck`.
  - The private-bus fallback.
  - Pair from Game Mode both ways.
  - Notification, call and file toasts while in a game.
  - A display switch with the device page open.
  - A reboot with "Start on boot" on and off.
  - Desktop Mode leaves Plasma's daemon alone.
  - Unpair.
  - Run commands executed from the phone.

- [ ] **Step 1:** Write the docs.
- [ ] **Step 2:** Run `python -m pytest && pnpm typecheck && pnpm test && make zip && unzip -l kde-connect.zip`. Expected: all pass, and the zip has `main.py`, `plugin.json`, `dist/index.js`, `py_modules/kdeconnect_deck/helper.py`, `py_modules/vendor/jeepney/` and `defaults/run_kde_connect.sh`.
- [ ] **Step 3:** Commit with the message "Update README and add manual test checklist". Push the branch.
