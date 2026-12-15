# KDE Connect panel: design

Date: 2026-12-15. Prototype: `docs/prototypes/kde-connect-ui.html` (look and flow; the decisions below override it where they differ).

## Intent

Today the plugin is one Enable toggle that starts `kdeconnectd` in Game Mode. Pairing and every setting need Desktop Mode. The goal is to use KDE Connect from Game Mode without leaving the game: see connected devices and their state, pair, and turn KDE Connect plugins on and off, using KDE Connect's own terms, icons and screen structure, laid out like the owner's NetBird Control plugin (`lmgarret/decky-netbird-control`, branch `v1-implementation`).

Personal-use fork; it is installed from a ZIP, not the store.

## Goals

Numbers refer to the use-case list agreed during brainstorming.

- **Connected devices** on the Quick Access panel, each with its device-type icon (smartphone, tablet, laptop, desktop, TV), battery level and charging state (2), and phone signal: network type and strength (3).
- **Device page** following KDE Connect's device page groups:
  - Information: battery, one row per SIM for signal.
  - Controls: Receive notifications (9), Virtual input (11), System volume (13), Run commands (15), each a plugin on/off with KDE's icon.
  - Actions: Plugin Settings (18), Unpair (17).
- **Run commands** (15): per device, list, add and remove the commands that device may run on the Deck. This is KDE Connect's own per-device command list.
- **Plugin Settings page** (18): all relevant KDE Connect plugins for that device, with KDE's name, description and icon, each on/off. Includes Pause media during calls (10), Share and receive (14), Battery monitor, Connectivity monitor, Telephony integration.
- **Devices page** (16, 17): KDE Connect's three sections, Connected, Available and Remembered. Available devices get Request pairing, or Accept and Reject when they asked. Remembered devices get Unpair.
- **Pairing requests** (16): always a toast plus a warning line on the panel. This is not configurable, which matches KDE Connect.
- **Toasts**: phone notifications (9), incoming calls (10), received files with where they were saved (14), pairing requests (16).
- **Settings page**: Start on boot (19), this Deck's device name (17), toggles for the call and file toasts, daemon status, logs and Restart (20).
- **Where received files are saved** (14): per device, in the Share and receive entry of Plugin Settings, as KDE Connect does it (`incoming_path`). There is no plugin-wide value.
- **Reliability** (19, 20): the Enable state persists across reboots. A daemon that dies is restarted. Logs persist across plugin reloads with timestamps. The panel shows a warning line when the daemon is stopped.

## Non-goals

- Ring my phone, Ping, sending files or text to the phone, SMS, media control from the phone (4, 5, 6, 7, 8, 12). Dropped in brainstorming.
- A per-app notification filter on the Deck. KDE Connect has none on the receiving side; apps are chosen in the phone's KDE Connect app. The device page says so in the hint text.
- Fixing the clipboard and the auto-hiding cursor (upstream issues #3, #5).
- Store publication.

## Anti-goals

- Hard-coded lists of phone apps, or anything else that duplicates state KDE Connect owns. KDE Connect's config and DBus API are the source of truth. The plugin stores only its own settings: Enable, Start on boot and the two toast toggles.
- Terminology that drifts from KDE Connect. Use the plugin names of released KDE Connect (23.08 to 25.04, identical across them; master renamed three, owner said either is fine): "Receive notifications", "Virtual input", "System volume", "Run commands", "Pause media during calls", "Battery monitor", "Connectivity monitor", "Share and receive", "Telephony integration". Section names: "Connected", "Available", "Remembered", "Information", "Controls", "Actions". Actions: "Request pairing", "Accept", "Reject", "Unpair", "Plugin Settings".
- Fighting Plasma's own `kdeconnectd` in Desktop Mode.
- Breaking what works today: remote input and volume control in Game Mode, and display switching between `:0` and `:1`.

## Constraints

- Decky Loader on SteamOS 3.7/3.8. The backend runs as root with a PyInstaller Python and no third-party packages. `LD_LIBRARY_PATH` must be cleaned for child processes, as `main.py` does today.
- `kdeconnectd` runs as `deck`. SteamOS ships a released KDE Connect, not master. Use only DBus members present in KDE Connect 23.08 and later. When a member is missing (for example `rejectPairing` vs `cancelPairing`), try the alternatives and degrade gracefully.
- The daemon is restarted whenever the focused display changes, so the backend must reconnect to it at any time.
- KDE Connect's DBus API (from `kdeconnect-kde` source):
  - Service `org.kde.kdeconnect`. Daemon at `/modules/kdeconnect` (`org.kde.kdeconnect.daemon`): `devices(onlyReachable, onlyPaired)`, `announcedName`, `setAnnouncedName`, `pairingRequests` property, and signals `deviceAdded`, `deviceRemoved`, `deviceVisibilityChanged`, `deviceListChanged`, `pairingRequestsChanged`.
  - Device at `/modules/kdeconnect/devices/<id>` (`org.kde.kdeconnect.device`):
    - properties `type`, `name`, `isReachable`, `isPaired`, `isPairRequestedByPeer`, `verificationKey`, `supportedPlugins`
    - methods `isPluginEnabled`, `setPluginEnabled`, `loadedPlugins`, `requestPairing`, `acceptPairing`, `cancelPairing`/`rejectPairing`, `unpair`
    - signals `reachableChanged`, `pairStateChanged`, `pluginsChanged`, `nameChanged`
  - Plugins under the device path:
    - `/battery` (`charge`, `isCharging`, signal `refreshed`)
    - `/connectivity_report` (`cellularNetworkType`, `cellularNetworkStrength`, `subscriptionsJson`, signal `refreshed`)
    - `/notifications` (signal `notificationPosted(publicId)`; each notification at `/notifications/<publicId>` with `appName`, `title`, `text`, `silent`)
    - `/telephony` (signal `callReceived(event, number, contactName)`)
    - `/share` (signal `shareReceived(url)`)
- Plugin configs live in `~deck/.config/kdeconnect/<deviceId>/<pluginName>/config` (INI, `[General]` section). Run commands use key `commands`, a JSON object `{uuid: {name, command}}`. Share uses key `incoming_path`. After writing, emit DBus signal `configChanged` on `/kdeconnect/<deviceId>/<pluginName>`, interface `org.kde.kdeconnect.config`, so the running daemon reloads.

## Approaches

How the backend talks to `kdeconnectd`:

1. **Pure-Python DBus client bundled in `py_modules`** (jeepney, or a minimal equivalent). Gives method calls, properties and signal subscriptions, so pairing requests, notifications and calls arrive live. Cost: a vendored dependency. **Picked.**
2. **Shell out to `busctl --json` or `gdbus` per call.** No dependency, but no practical signal subscription: polling cannot catch notifications or calls reliably, and there is a process spawn per call.
3. **`kdeconnect-cli`.** Covers listing, pairing and unpairing only. No battery, signal, plugin state or events.

Picked by the builder (the owner handed over the how): 1, because live events are central to toasts and pairing.

Which bus `kdeconnectd` runs on:

- **Picked:** the `deck` user's session bus at `/run/user/<uid>/bus` when it exists, which is the normal case on SteamOS with a systemd user session. Otherwise, start a private `dbus-daemon` at a fixed socket path the backend knows. This replaces the anonymous `dbus-run-session` added in the SteamOS fix.
- **Risk:** this changes the launch path fixed for SteamOS 3.7.8+. Keep the private-bus fallback, and verify on a Deck before release.
- Builder's call: the DBus client always runs as `deck`, in a helper process (system `/usr/bin/python3`, vendored jeepney on `PYTHONPATH`) started with `sudo -u deck` and a clean environment. It talks to the root backend over stdin/stdout JSON lines. Root never connects to the user's bus, and plugin config files are written as their owner.

Frontend:

- Move from `decky-frontend-lib` to `@decky/ui` and `@decky/api` (`api_version: 1`), the same stack, Rollup setup and patterns as NetBird Control: backend events through `decky.emit`, listeners registered at plugin level so toasts fire while the Quick Access menu is closed, `routerHook` pages.

## Design

### Backend (`main.py` and `py_modules/kdeconnect_deck/`)

- **daemon**: starts and stops `kdeconnectd` (existing display-following logic), restarts it if it dies (back-off, counted), and records the restart count. Clean env as today.
- **bus**: DBus connection to the bus the daemon is on. Reconnects when the daemon restarts, detected through `NameOwnerChanged` for `org.kde.kdeconnect`.
- **model**: builds a snapshot `{daemon: running|stopped, announcedName, devices: [...]}`. Each device has `id, name, type, status: connected|available|remembered, battery?, charging?, sims[], plugins{name: enabled}, pairRequestedByPeer, verificationKey`. Status mapping: paired and reachable gives connected; not paired and reachable gives available; paired and not reachable gives remembered.
- **events**: emits `snapshot` (debounced) on any device, pair or plugin signal. Emits `toast` events for notifications, calls, received files and pairing requests. Notification toasts skip `silent` notifications.
- **config**: reads and writes the per-device runcommand and share plugin configs as `deck`, then emits `configChanged`.
- **settings**: the plugin's own settings in Decky's settings dir: `enabled`, `startOnBoot`, `callToasts`, `fileToasts`, and the last seen `boot_id` (`/proc/sys/kernel/random/boot_id`). Builder's call on load:
  - Same boot (a Decky restart or plugin update): restore `enabled` as it was.
  - New boot: if `startOnBoot` is on, restore `enabled`. If it is off, set `enabled` to false, so the toggle shows off.
- **Desktop Mode** (builder's call): when `plasmashell` is running, the plugin backs off entirely. It does not start, kill or restart `kdeconnectd`, and keeps no bus client. Plasma owns the daemon there. The panel shows "Managed by Desktop Mode". `pkill` is limited to the daemon the plugin started (tracked PID), never every `kdeconnectd`.
- **logs**: append mode, timestamped, size-capped (for example 1 MB, keeping one rotated file). The Settings page shows the last 200 lines.
- Callables: `get_snapshot`, `set_enabled`, `set_plugin_enabled(device, plugin, on)`, `request_pairing`, `accept_pairing`, `reject_pairing`, `unpair`, `get_commands(device)`, `add_command(device, name, command)`, `remove_command(device, key)`, `get_settings`, `set_setting`, `set_device_name`, `restart_daemon`, `get_logs`.

### Frontend (`src/`)

- **Quick Access panel**:
  - Enable toggle.
  - Warning lines: daemon stopped (select to restart), and pairing request from "X" (opens the pairing dialog).
  - "Connected" list: type icon, name, signal and battery on the right. Selecting a device opens its page.
  - Buttons: Devices, Settings.
  - Remembered devices are not on the panel, only on the Devices page. This is the builder's call; the owner's question about it was left open.
- **Device page**:
  - Information: rows that appear only when Battery monitor or Connectivity monitor is loaded.
  - Controls: the four plugins with KDE icons and toggles. Receive notifications shows the hint "Choose apps in KDE Connect on your phone".
  - Run commands, when on: the command list with Add and Remove. Add opens a dialog with Name and Command.
  - Actions: Plugin Settings, Unpair (with confirmation).
- **Plugin Settings page**: the plugins in the Goals list that the device supports (`supportedPlugins`), each with icon, KDE name, KDE description and a toggle.
- **Devices page**: the three sections as in the prototype, plus Refresh.
- **Pairing dialog**: device, verification key, Accept, Reject.
- **Settings page**: as in Goals.
- **Icons**: Breeze symbolic icons (LGPL, KDE), inlined as SVG components using `currentColor`. Plugin icons are the ones each plugin declares:
  - `preferences-desktop-notification`, `edit-select`, `audio-volume-high`, `system-run`, `media-playback-pause`, `preferences-system-power-management`, `network-wireless`, `folder-network`, `call-start`.
  - Device types: `smartphone`, `tablet`, `computer-laptop`, `computer`, `video-television`.
  - The battery glyph shows level and charging state, as in the prototype.

### Testing

- Python: pytest with a fake bus covering the snapshot mapping, event to toast mapping, config read and write (INI and JSON round trip), the settings and boot logic, and the restart back-off.
- TypeScript: vitest for pure view logic (status grouping, labels, battery and signal formatting), as in NetBird Control.
- A manual on-device checklist in `docs/manual-test-checklist.md`: the bus check, pairing from Game Mode, toasts while in a game, display switching, reboot with Start on boot.

## Left to the builder

- Exact module split, debounce timings, back-off numbers, log size.
- Whether to vendor jeepney or write a minimal client. Prefer jeepney if it runs under Decky's Python.
- Visual details beyond the prototype.
