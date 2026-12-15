#!/bin/bash
# Started by the Decky backend (root) with the target X display as $1.
DISPLAY_ARG="${1:-:0}"
DECK_USER="${DECK_USER:-deck}"
DECK_UID="$(id -u "$DECK_USER")"
DECK_HOME="$(getent passwd "$DECK_USER" | cut -d: -f6)"

# kdeconnectd moved from /usr/lib to /usr/bin in SteamOS 3.7.8+
KDECONNECTD="$(command -v kdeconnectd || true)"
for p in /usr/bin/kdeconnectd /usr/lib/kdeconnectd /usr/libexec/kdeconnectd; do
    [ -z "$KDECONNECTD" ] && [ -x "$p" ] && KDECONNECTD="$p"
done
if [ -z "$KDECONNECTD" ]; then
    echo "kdeconnectd not found" >&2
    exit 1
fi

# Run as the deck user with a fresh DBus session; variables are passed
# explicitly since sudo -E no longer preserves them on recent SteamOS.
exec sudo -u "$DECK_USER" env -i \
    PATH=/usr/local/bin:/usr/bin:/bin \
    LD_LIBRARY_PATH=/usr/lib:/usr/lib64 \
    HOME="$DECK_HOME" \
    USER="$DECK_USER" \
    SHELL=/bin/bash \
    XDG_RUNTIME_DIR="/run/user/$DECK_UID" \
    DISPLAY="$DISPLAY_ARG" \
    dbus-run-session -- "$KDECONNECTD" --replace
