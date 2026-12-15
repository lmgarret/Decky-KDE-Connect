import decky_plugin
from pathlib import Path
import json
import os
import subprocess
import sys
import shutil
import time
import asyncio
import traceback

logger = decky_plugin.logger

# Decky runs from a PyInstaller bundle that sets LD_LIBRARY_PATH to its own
# libraries. System binaries (bash, xprop, kdeconnectd) then load the wrong
# libs, e.g. "bash: undefined symbol: rl_trim_arg_from_keyseq".
def _system_env():
    env = {k: v for k, v in os.environ.items() if k not in ("LD_LIBRARY_PATH", "LD_PRELOAD")}
    env["LD_LIBRARY_PATH"] = "/usr/lib:/usr/lib64"
    env["PATH"] = "/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin"
    return env

std_out_file = open(Path(decky_plugin.DECKY_PLUGIN_LOG_DIR) / "std-out.log", "w")
std_err_file = open(Path(decky_plugin.DECKY_PLUGIN_LOG_DIR) / "std-err.log", "w")

class Plugin:
    _enabled = False

    async def is_enabled(self):
        return Plugin._enabled

    async def kdeconnect_runner(self):
        await asyncio.sleep(10)
        decky_plugin.logger.info("KDE Connecter started")
        script_path = str(Path(decky_plugin.DECKY_PLUGIN_DIR) / "run_kde_connect.sh")
        last_display = None
        proc = None
        while True:
            try:
                if not Plugin._enabled:
                    last_display = None
                    await asyncio.sleep(1.0)
                    continue
                display = ":0"
                ret = subprocess.run(["xprop","-d",":0","-root"], capture_output=True, env=_system_env())
                app_id = None
                for line in ret.stdout.decode("utf-8").split("\n"):
                    if "GAMESCOPE_FOCUSED_APP(CARDINAL)" in line:
                        app_id = line.split(" = ")[1]

                if app_id is None:
                    await asyncio.sleep(0.5)
                    continue

                if app_id != "769":
                    display = ":1"

                if display != last_display:
                    last_display = display
                    ret = subprocess.run(["pkill","kdeconnectd"], env=_system_env())
                    proc = subprocess.Popen(["/bin/bash", script_path, display], stdout=std_out_file, stderr=std_err_file, env=_system_env())
                    logger.info(proc)
                    logger.debug(f"Starting KDE connect on DISPLAY {last_display}")
            except Exception:
                logger.info(traceback.format_exc())
            await asyncio.sleep(0.5)

    async def set_enabled(self, enabled):
        logger.info(enabled)
        logger.info(type(enabled)) 
        if Plugin._enabled == True and enabled == False:
            ret = subprocess.run(["pkill","kdeconnectd"], env=_system_env())
        Plugin._enabled = enabled

    async def _main(self):
        try:
            loop = asyncio.get_event_loop()
            Plugin._runner_task = loop.create_task(Plugin.kdeconnect_runner(self))
            decky_plugin.logger.info("Initialized")
        except Exception:
            decky_plugin.logger.exception("main")
