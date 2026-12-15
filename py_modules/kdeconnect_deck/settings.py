"""The plugin's own settings, stored as JSON in Decky's settings dir."""

from __future__ import annotations

import json
import os
from pathlib import Path

DEFAULTS = {"enabled": False, "startOnBoot": True, "callToasts": True, "fileToasts": True, "bootId": ""}
BOOT_ID_PATH = Path("/proc/sys/kernel/random/boot_id")


def read_boot_id() -> str:
    try:
        return BOOT_ID_PATH.read_text().strip()
    except OSError:
        return ""


class Settings:
    def __init__(self, path: Path):
        self._path = Path(path)
        self._data = dict(DEFAULTS)
        try:
            stored = json.loads(self._path.read_text())
        except (OSError, ValueError):
            stored = None
        if isinstance(stored, dict):
            for key, default in DEFAULTS.items():
                if isinstance(stored.get(key), type(default)):
                    self._data[key] = stored[key]

    def get(self) -> dict:
        return {k: v for k, v in self._data.items() if k != "bootId"}

    def set(self, key: str, value: bool) -> bool:
        if key not in DEFAULTS or key == "bootId" or not isinstance(value, bool):
            return False
        self._data[key] = value
        self._save()
        return True

    def resolve_enabled_on_load(self, boot_id: str) -> bool:
        """Same boot: keep `enabled`. New boot: keep it only with `startOnBoot`, else store False."""
        if self._data["bootId"] != boot_id and not self._data["startOnBoot"]:
            self._data["enabled"] = False
        self._data["bootId"] = boot_id
        self._save()
        return self._data["enabled"]

    def _save(self) -> None:
        self._path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self._path.with_name(self._path.name + ".tmp")
        with open(tmp, "w") as fh:
            json.dump(self._data, fh, indent=2)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp, self._path)
