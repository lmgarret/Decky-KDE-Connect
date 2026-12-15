"""The real helper process against the fake KDE Connect service on a private bus."""

import json
import os
import shutil
import subprocess
import sys
import threading
import queue
from pathlib import Path

import pytest

pytest.importorskip("jeepney")
if not shutil.which("dbus-daemon"):
    pytest.skip("dbus-daemon not installed", allow_module_level=True)

from fake_kdeconnect import DEVICES, FakeKdeConnect, private_bus  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent


def test_helper_process_end_to_end(tmp_path):
    with private_bus(tmp_path) as address:
        fake = FakeKdeConnect(address)
        env = {"HOME": str(tmp_path), "DBUS_SESSION_BUS_ADDRESS": address, "PATH": os.environ["PATH"],
               "PYTHONPATH": f"{ROOT}/py_modules:{ROOT}/py_modules/vendor"}
        proc = subprocess.Popen([sys.executable, "-m", "kdeconnect_deck.helper"], env=env, text=True,
                                stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        lines: "queue.Queue[dict]" = queue.Queue()
        threading.Thread(target=lambda: [lines.put(json.loads(l)) for l in proc.stdout], daemon=True).start()

        seen: list = []

        def next_matching(pred, timeout=5):
            for msg in seen:
                if pred(msg):
                    seen.remove(msg)
                    return msg
            while True:
                msg = lines.get(timeout=timeout)
                if pred(msg):
                    return msg
                seen.append(msg)

        try:
            proc.stdin.write(json.dumps({"id": 1, "op": "snapshot"}) + "\n")
            proc.stdin.flush()
            reply = next_matching(lambda m: m.get("id") == 1)
            assert reply["ok"] is True
            by_id = {d["id"]: d for d in reply["result"]["devices"]}
            assert by_id["pixel"]["status"] == "connected"
            assert by_id["pixel"]["battery"] == 80

            pairing = next_matching(lambda m: m.get("event") == "toast")
            assert pairing["data"]["kind"] == "pairing"

            # A signal from the daemon produces a snapshot event (watch may need a moment to subscribe).
            def poke():
                for _ in range(50):
                    fake.emit(f"{DEVICES}/pixel/battery", "org.kde.kdeconnect.device.battery", "refreshed",
                              "bi", (False, 79))
                    if stop.wait(0.1):
                        return
            fake.plugin_objects[f"{DEVICES}/pixel/battery"][1]["charge"] = 79
            stop = threading.Event()
            threading.Thread(target=poke, daemon=True).start()
            def battery(m):
                devs = {d["id"]: d for d in m["data"]["devices"]} if m.get("event") == "snapshot" else {}
                return devs.get("pixel", {}).get("battery")

            snap = next_matching(lambda m: battery(m) == 79)
            stop.set()
            assert snap["data"]["daemon"] == "running"
        finally:
            proc.stdin.close()
            proc.wait(timeout=5)
            fake.close()
        assert proc.returncode == 0, proc.stderr.read()
