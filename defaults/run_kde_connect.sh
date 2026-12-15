#!/bin/bash
# Started by the Decky backend (root) as:
#   run_kde_connect.sh DISPLAY BUS_ADDRESS PRIVATE
# DISPLAY      X display for kdeconnectd (:0 or :1).
# BUS_ADDRESS  DBus address kdeconnectd joins, e.g. unix:path=/run/user/1000/bus.
# PRIVATE      1: start a private dbus-daemon at BUS_ADDRESS first (no user bus).
#
# The backend starts this script in its own process group and stops it by
# killing that group, which covers kdeconnectd and the private dbus-daemon.
DISPLAY_ARG="${1:-:0}"
DECK_USER="${DECK_USER:-deck}"
DECK_UID="$(id -u "$DECK_USER")"
DECK_HOME="$(getent passwd "$DECK_USER" | cut -d: -f6)"
RUNTIME_DIR="/run/user/$DECK_UID"
BUS_ADDRESS="${2:-unix:path=$RUNTIME_DIR/bus}"
PRIVATE="${3:-0}"

# kdeconnectd moved from /usr/lib to /usr/bin in SteamOS 3.7.8+
KDECONNECTD="$(command -v kdeconnectd || true)"
for p in /usr/bin/kdeconnectd /usr/lib/kdeconnectd /usr/libexec/kdeconnectd; do
    [ -z "$KDECONNECTD" ] && [ -x "$p" ] && KDECONNECTD="$p"
done
if [ -z "$KDECONNECTD" ]; then
    echo "kdeconnectd not found" >&2
    exit 1
fi

# Prefix that runs a command as the deck user; variables are passed explicitly
# since sudo -E no longer preserves them on recent SteamOS.
AS_DECK=(sudo -u "$DECK_USER" env -i
    PATH=/usr/local/bin:/usr/bin:/bin
    LD_LIBRARY_PATH=/usr/lib:/usr/lib64
    HOME="$DECK_HOME"
    USER="$DECK_USER"
    SHELL=/bin/bash
    XDG_RUNTIME_DIR="$RUNTIME_DIR"
    DISPLAY="$DISPLAY_ARG"
    DBUS_SESSION_BUS_ADDRESS="$BUS_ADDRESS"
    # Plugin debug output in kdeconnectd.log (Troubleshooting), e.g. why input or volume fails.
    QT_LOGGING_RULES="kdeconnect.plugin.*.debug=true")

bus_answers() {
    "${AS_DECK[@]}" dbus-send --session --dest=org.freedesktop.DBus --type=method_call \
        --print-reply /org/freedesktop/DBus org.freedesktop.DBus.GetId >/dev/null 2>&1
}

if [ "$PRIVATE" = "1" ]; then
    SOCKET="${BUS_ADDRESS#unix:path=}"
    SOCKET="${SOCKET%%,*}"
    if [ ! -d "$RUNTIME_DIR" ]; then
        install -d -m 0700 -o "$DECK_USER" -g "$(id -g "$DECK_USER")" "$RUNTIME_DIR"
    fi
    if [ -S "$SOCKET" ] && bus_answers; then
        echo "Reusing private DBus at $BUS_ADDRESS"
    else
        rm -f "$SOCKET"
        echo "Starting private DBus at $BUS_ADDRESS"
        "${AS_DECK[@]}" dbus-daemon --session --address="$BUS_ADDRESS" --nofork --nopidfile &
        for _ in $(seq 50); do
            [ -S "$SOCKET" ] && bus_answers && break
            sleep 0.1
        done
        if ! bus_answers; then
            echo "private dbus-daemon did not come up at $BUS_ADDRESS" >&2
            exit 1
        fi
    fi
fi

# exec keeps the PID the backend tracks: it becomes kdeconnectd's sudo.
exec "${AS_DECK[@]}" "$KDECONNECTD" --replace
