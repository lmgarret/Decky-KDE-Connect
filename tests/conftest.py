"""Inject a stub `decky` module before anything imports it (main.py does at import)."""

import logging
import sys
import tempfile
import types


def _make_decky_stub() -> types.ModuleType:
    mod = types.ModuleType("decky")
    mod.logger = logging.getLogger("kdeconnect_deck")
    mod.emitted = []

    async def emit(event, *args):
        mod.emitted.append((event, *args))

    mod.emit = emit
    for name in ("HOME", "USER", "DECKY_VERSION", "DECKY_USER", "DECKY_USER_HOME", "DECKY_HOME",
                 "DECKY_PLUGIN_NAME", "DECKY_PLUGIN_VERSION", "DECKY_PLUGIN_AUTHOR", "DECKY_PLUGIN_LOG"):
        setattr(mod, name, "")
    for name in ("DECKY_PLUGIN_DIR", "DECKY_PLUGIN_SETTINGS_DIR", "DECKY_PLUGIN_RUNTIME_DIR", "DECKY_PLUGIN_LOG_DIR"):
        setattr(mod, name, tempfile.mkdtemp(prefix=name.lower() + "-"))
    return mod


sys.modules.setdefault("decky", _make_decky_stub())
