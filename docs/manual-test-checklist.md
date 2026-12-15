# Manual test checklist (on a Steam Deck)

Install the ZIP from Decky's Developer settings. Logs are under `~/homebrew/logs/<plugin folder>/`: `plugin.log` (the plugin and its helper) and `kdeconnectd.log` (the daemon). The Settings page shows both.

## Daemon and bus

- [ ] Enable in Game Mode. As `deck`, `busctl --user list | grep kdeconnect` shows `org.kde.kdeconnect`, and the panel lists connected devices.
- [ ] Private-bus fallback: if `/run/user/1000/bus` doesn't exist, `kdeconnectd.log` shows a private `dbus-daemon` and the panel still works.
- [ ] Switch between Steam and a game a few times (display `:0`/`:1`). Remote input keeps working, the panel recovers within a few seconds, and an open device page keeps working.
- [ ] `kill` the `kdeconnectd` process. The panel shows "KDE Connect stopped" briefly, then the daemon comes back and Settings shows "restarted 1 times".
- [ ] Disable. No `kdeconnectd` started by the plugin is left running.

## Pairing

- [ ] From the phone, pair with the Deck. A "Pairing request" toast appears in a game, and the panel shows the amber line. Accept from the dialog: the verification key matches the phone's.
- [ ] Reject a request: the phone reports it was rejected.
- [ ] From the Deck's Devices page, "Request pairing" to the phone; accept on the phone.
- [ ] Unpair from the device page and from Remembered: the device moves to Available or disappears.

## Device page

- [ ] Battery and charging state match the phone; plug/unplug updates within a few seconds.
- [ ] Signal row shows the network type (needs Connectivity monitor on the phone).
- [ ] Each Controls toggle changes the plugin in Desktop Mode's KDE Connect settings too.
- [ ] Run commands: add one with quotes and a non-ASCII name, run it from the phone, remove it.
- [ ] Plugin Settings: change "Save received files to", send a file from the phone, it lands there.

## Toasts (while in a game)

- [ ] A phone notification shows as a toast with the app name; silent notifications don't.
- [ ] An incoming call shows "Incoming call"; with "Pause media during calls" on, media pauses.
- [ ] A received file shows "File received" with its folder.
- [ ] Turning off "Incoming calls" / "Received files" in Settings stops those toasts.

## Boot and Desktop Mode

- [ ] Reboot with "Start on boot" on: KDE Connect is enabled after boot.
- [ ] Reboot with it off: the toggle shows off after boot.
- [ ] Restart Decky (or reinstall the ZIP) while enabled: it comes back enabled, whatever "Start on boot" says.
- [ ] Switch to Desktop Mode: the panel shows "Managed by Desktop Mode", and Plasma's own KDE Connect works normally. Back in Game Mode, the plugin takes over again.
- [ ] Rename the Deck in Settings: the phone shows the new name.
