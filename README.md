# Decky KDE Connect Plugin

Use [KDE Connect](https://kdeconnect.kde.org/) from Steam Deck Game Mode.

A fork of [safijari/Decky-KDE-Connect](https://github.com/safijari/Decky-KDE-Connect), with the fixes for recent SteamOS versions gathered from the upstream issues and a full Game Mode panel.

## Features

- **Quick Access panel:** Enable toggle, connected devices with their type, battery and phone signal, and a warning line for pairing requests or a stopped daemon.
- **Device page:** battery and signal, the Receive notifications, Virtual input, Clipboard, System volume and Run commands plugins, the device's run commands (add, remove), Plugin Settings and Unpair.
- **Plugin Settings:** every relevant KDE Connect plugin for the device, and where received files are saved.
- **Devices page:** Connected, Available and Remembered devices; request, accept or reject pairing; unpair.
- **Toasts** in Game Mode: phone notifications, incoming calls, received files and pairing requests.
- **Settings:** start on boot, this Deck's name, call and file toasts, daemon status, logs and restart.
- The daemon is restarted if it dies, follows the focused display, and is left alone in Desktop Mode, where Plasma runs its own.

Which phone apps send notifications is chosen in KDE Connect on the phone.

## Installation

This fork is not in the Decky store, so it is installed from a ZIP.

1. Get `kde-connect.zip` (build it yourself, see below).
2. On the Deck, in Decky's settings, enable **Developer mode**.
3. In Decky's **Developer** settings, choose **Install Plugin from ZIP File** and select the ZIP.

If you previously installed the store version, uninstall it first.

## Building

Requirements: Node.js, [pnpm](https://pnpm.io/) 9, `zip` and `make`. For the tests: Python 3.11+ and `dbus-daemon`.

```bash
make zip
```

This installs dependencies, builds the frontend and writes `kde-connect.zip` at the repository root.

Tests:

```bash
pip install -r requirements-dev.txt && python -m pytest
```

```bash
pnpm test && pnpm typecheck
```

To deploy directly to a Deck over SSH instead, run `make init`, set `DECK_HOST` in `.env`, then `make it`.

## How it works

- The backend (`main.py`, `py_modules/kdeconnect_deck/`) runs as root under Decky. It starts `kdeconnectd` as `deck` on the user's session bus (or a private bus when there is none) through `defaults/run_kde_connect.sh`.
- A small helper process runs as `deck` under the system Python and talks to `kdeconnectd` over DBus. It sends device snapshots and toasts to the backend as JSON lines.
- The frontend (`src/`) uses `@decky/ui` and `@decky/api`.

## Troubleshooting

Logs are in the plugin's folder under `~/homebrew/logs/` on the Deck: `plugin.log` for the plugin, `kdeconnectd.log` for the daemon. The Settings page shows both. See `docs/manual-test-checklist.md` for what to check on a device.

## Known issues

Open upstream and not fixed here:

- Sending the clipboard does not work in Game Mode.
- The mouse cursor auto-hides and is not shown again by KDE Connect pointer movement.

## Licences

- The plugin: BSD-3-Clause (`LICENSE`).
- [jeepney](https://gitlab.com/takluyver/jeepney), vendored in `py_modules/vendor/jeepney`: MIT.
- KDE's Breeze icons in `src/icons.tsx`: LGPL-3.0, from KDE's breeze-icons.
- The KDE Connect logo in `src/KdeConnectIcon.tsx`: from KDE's kdeconnect-kde repository, under its licence.
