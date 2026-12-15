"""Environment for child processes started by the root backend."""

from __future__ import annotations

import os

SYSTEM_PATH = "/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin"
SYSTEM_LD_LIBRARY_PATH = "/usr/lib:/usr/lib64"


def system_env() -> dict[str, str]:
    """Return os.environ cleaned for running system binaries.

    Decky runs from a PyInstaller bundle that sets LD_LIBRARY_PATH to its own
    libraries. System binaries (bash, xprop, kdeconnectd) then load the wrong
    libs, e.g. "bash: undefined symbol: rl_trim_arg_from_keyseq".
    """
    env = {k: v for k, v in os.environ.items() if k not in ("LD_LIBRARY_PATH", "LD_PRELOAD")}
    env["LD_LIBRARY_PATH"] = SYSTEM_LD_LIBRARY_PATH
    env["PATH"] = SYSTEM_PATH
    return env
