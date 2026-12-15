import json

from kdeconnect_deck import settings
from kdeconnect_deck.settings import DEFAULTS, Settings


def test_defaults_on_missing_file(tmp_path):
    s = Settings(tmp_path / "settings.json")
    assert s.get() == {"enabled": False, "startOnBoot": True, "callToasts": True, "fileToasts": True}
    assert "bootId" in DEFAULTS


def test_corrupt_file_uses_defaults(tmp_path):
    path = tmp_path / "settings.json"
    path.write_text("{not json")
    assert Settings(path).get() == {k: v for k, v in DEFAULTS.items() if k != "bootId"}
    path.write_text('["a list"]')
    assert Settings(path).get()["startOnBoot"] is True
    path.write_text('{"enabled": "yes", "callToasts": false, "junk": 1}')
    assert Settings(path).get() == {"enabled": False, "startOnBoot": True, "callToasts": False, "fileToasts": True}


def test_set_persists(tmp_path):
    path = tmp_path / "sub" / "settings.json"
    assert Settings(path).set("callToasts", False) is True
    assert Settings(path).get()["callToasts"] is False
    assert json.loads(path.read_text())["callToasts"] is False


def test_set_rejects_unknown_and_non_bool(tmp_path):
    s = Settings(tmp_path / "settings.json")
    assert s.set("nope", True) is False
    assert s.set("enabled", 1) is False
    assert s.set("enabled", "true") is False
    assert s.set("bootId", True) is False
    assert s.get()["enabled"] is False
    assert not (tmp_path / "settings.json").exists()


def test_same_boot_restores_enabled(tmp_path):
    path = tmp_path / "settings.json"
    s = Settings(path)
    s.set("startOnBoot", False)
    s.set("enabled", True)
    assert s.resolve_enabled_on_load("boot-1") is False  # first load is a new boot
    s.set("enabled", True)
    assert Settings(path).resolve_enabled_on_load("boot-1") is True


def test_new_boot_with_start_on_boot(tmp_path):
    path = tmp_path / "settings.json"
    path.write_text(json.dumps({"enabled": True, "startOnBoot": True, "bootId": "old"}))
    assert Settings(path).resolve_enabled_on_load("new") is True
    assert json.loads(path.read_text())["bootId"] == "new"
    assert Settings(path).get()["enabled"] is True


def test_new_boot_without_start_on_boot_disables_and_persists(tmp_path):
    path = tmp_path / "settings.json"
    path.write_text(json.dumps({"enabled": True, "startOnBoot": False, "bootId": "old"}))
    assert Settings(path).resolve_enabled_on_load("new") is False
    stored = json.loads(path.read_text())
    assert stored["enabled"] is False and stored["bootId"] == "new"
    assert Settings(path).resolve_enabled_on_load("new") is False


def test_read_boot_id(monkeypatch, tmp_path):
    f = tmp_path / "boot_id"
    f.write_text("abc-123\n")
    monkeypatch.setattr(settings, "BOOT_ID_PATH", f)
    assert settings.read_boot_id() == "abc-123"
    monkeypatch.setattr(settings, "BOOT_ID_PATH", tmp_path / "missing")
    assert settings.read_boot_id() == ""
