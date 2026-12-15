# Decky KDE Connect Plugin

Run [KDE Connect](https://kdeconnect.kde.org/) in Steam Deck Game Mode: remote input, volume control, file sharing.

This is a fork of [safijari/Decky-KDE-Connect](https://github.com/safijari/Decky-KDE-Connect) with the fixes for recent SteamOS versions (3.7.8+) gathered from the upstream issues and PRs:

- `kdeconnectd` moved from `/usr/lib` to `/usr/bin`: the launch script now finds it in either place.
- `sudo -E` no longer keeps the environment: the daemon is started as `deck` with an explicit environment and its own DBus session.
- Decky's bundled `LD_LIBRARY_PATH` broke system binaries (`bash: undefined symbol: rl_trim_arg_from_keyseq`): it is stripped for child processes.
- The panel title and plugin icon now use KDE Connect's name and logo.

## Usage

1. In Desktop Mode, open KDE Connect and pair your phone with the Deck.
2. Install the plugin (see below).
3. In Game Mode, open the Quick Access menu, go to the KDE Connect plugin and toggle **Enable**.
4. Turn it off when you are not using it.

## Installation

This fork is not in the Decky store, so it is installed from a ZIP.

1. Get `kde-connect.zip` (build it yourself, see below).
2. On the Deck, in Decky's settings, enable **Developer mode**.
3. In Decky's **Developer** settings, choose **Install Plugin from ZIP File** and select the ZIP.

If you previously installed the store version, uninstall it first.

## Building

Requirements: Node.js, [pnpm](https://pnpm.io/) 8 (the lockfile is v6), `zip` and `make`.

```bash
make zip
```

This installs dependencies, builds the frontend and writes `kde-connect.zip` at the repository root.

To deploy directly to a Deck over SSH instead, run `make init`, set `DECK_HOST` in `.env`, then `make it`.

## Troubleshooting

The launch script's output goes to `std-out.log` and `std-err.log` in the plugin's folder under `~/homebrew/logs/` on the Deck.

## Known issues

These are open upstream and not fixed here:

- Sending the clipboard does not work in Game Mode.
- The mouse cursor auto-hides and is not shown again by KDE Connect pointer movement.
