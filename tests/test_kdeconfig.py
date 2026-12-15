import os
import stat

from kdeconnect_deck import kdeconfig

DEV = "abc123_device"
RUN = "kdeconnect_runcommand"
SHARE = "kdeconnect_share"


def _write(home, plugin, text):
    path = kdeconfig.config_path(home, DEV, plugin)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


def test_config_path(tmp_path):
    assert kdeconfig.config_path(tmp_path, DEV, RUN) == tmp_path / ".config" / "kdeconnect" / DEV / RUN / "config"


def test_read_kde_written_file(tmp_path):
    # Exactly what QSettings writes: quoted because the JSON contains a comma.
    _write(tmp_path, RUN, '[General]\ncommands="@ByteArray({\\"{a1}\\":{\\"command\\":\\"systemctl suspend\\",'
                          '\\"name\\":\\"Suspend\\"}})"\n')
    assert kdeconfig.read_commands(tmp_path, DEV) == [
        {"key": "{a1}", "name": "Suspend", "command": "systemctl suspend"}]


def test_read_unquoted_bytearray(tmp_path):
    _write(tmp_path, RUN, '[General]\ncommands=@ByteArray({\\"{a1}\\":{\\"command\\":\\"systemctl suspend\\",'
                          '\\"name\\":\\"Suspend\\"}})\n')
    assert kdeconfig.read_commands(tmp_path, DEV) == [
        {"key": "{a1}", "name": "Suspend", "command": "systemctl suspend"}]


def test_read_plain_string_and_hex_escapes(tmp_path):
    # Plain string form, non-ASCII as Qt5 writes it (\x escapes of UTF-8 bytes inside @ByteArray).
    _write(tmp_path, RUN, '[General]\ncommands="@ByteArray({\\"{k}\\":{\\"command\\":\\"echo \\xc3\\xa9\\",'
                          '\\"name\\":\\"N\\"}})"\n')
    assert kdeconfig.read_commands(tmp_path, DEV)[0]["command"] == "echo é"
    _write(tmp_path, RUN, '[General]\ncommands="{\\"{k}\\":{\\"command\\":\\"c\\",\\"name\\":\\"n\\"}}"\n')
    assert kdeconfig.read_commands(tmp_path, DEV) == [{"key": "{k}", "name": "n", "command": "c"}]


def test_read_invalid_json_is_empty(tmp_path):
    _write(tmp_path, RUN, "[General]\ncommands=@ByteArray(not json)\n")
    assert kdeconfig.read_commands(tmp_path, DEV) == []


def test_missing_file_reads_empty(tmp_path):
    assert kdeconfig.read_commands(tmp_path, DEV) == []
    assert kdeconfig.read_incoming_path(tmp_path, DEV) is None


def test_add_then_read(tmp_path):
    k1 = kdeconfig.add_command(tmp_path, DEV, "Suspend", "systemctl suspend")
    k2 = kdeconfig.add_command(tmp_path, DEV, "Audio", "pactl list")
    assert k1.startswith("{") and k1.endswith("}") and len(k1) == 38
    assert k1 != k2
    assert kdeconfig.read_commands(tmp_path, DEV) == [
        {"key": k2, "name": "Audio", "command": "pactl list"},
        {"key": k1, "name": "Suspend", "command": "systemctl suspend"},
    ]
    text = kdeconfig.config_path(tmp_path, DEV, RUN).read_text()
    assert text.startswith("[General]\ncommands=\"@ByteArray({\\\"{")


def test_remove(tmp_path):
    k1 = kdeconfig.add_command(tmp_path, DEV, "A", "a")
    k2 = kdeconfig.add_command(tmp_path, DEV, "B", "b")
    kdeconfig.remove_command(tmp_path, DEV, k1)
    assert kdeconfig.read_commands(tmp_path, DEV) == [{"key": k2, "name": "B", "command": "b"}]
    kdeconfig.remove_command(tmp_path, DEV, "{missing}")
    kdeconfig.remove_command(tmp_path, DEV, k2)
    assert kdeconfig.read_commands(tmp_path, DEV) == []


def test_commands_roundtrip_special_chars(tmp_path):
    name = 'Say "hi" = ok\nnext'
    command = "echo 'é' ; ls \\ 1a\t😀,x"
    key = kdeconfig.add_command(tmp_path, DEV, name, command)
    assert kdeconfig.read_commands(tmp_path, DEV) == [{"key": key, "name": name, "command": command}]
    # One logical line: nothing in the file breaks the INI structure.
    lines = kdeconfig.config_path(tmp_path, DEV, RUN).read_text().splitlines()
    assert lines[0] == "[General]" and lines[1].startswith("commands=") and len(lines) == 2


def test_preserves_other_keys(tmp_path):
    path = _write(tmp_path, RUN, "; comment\n[General]\nfoo=bar\ncommands=@ByteArray({})\nzed=\"a,b\"\n\n"
                                 "[Other]\ncommands=keep\n")
    os.chmod(path, 0o640)
    key = kdeconfig.add_command(tmp_path, DEV, "N", "c")
    text = path.read_text()
    assert text.startswith("; comment\n[General]\nfoo=bar\ncommands=")
    assert 'zed="a,b"\n\n[Other]\ncommands=keep\n' in text
    assert kdeconfig.read_commands(tmp_path, DEV) == [{"key": key, "name": "N", "command": "c"}]
    assert stat.S_IMODE(os.stat(path).st_mode) == 0o640
    kdeconfig.write_incoming_path(tmp_path, DEV, "/x")
    assert "foo=bar" in path.read_text()  # runcommand file untouched by share writes
    assert not [p for p in path.parent.iterdir() if p.name != "config"]  # no temp files left


def test_adds_general_section_when_missing(tmp_path):
    path = _write(tmp_path, SHARE, "[Other]\na=1\n")
    kdeconfig.write_incoming_path(tmp_path, DEV, "/home/deck/Downloads")
    assert path.read_text() == "[General]\nincoming_path=/home/deck/Downloads\n\n[Other]\na=1\n"


def test_incoming_path_roundtrip(tmp_path):
    for value in ["/home/deck/Downloads", " /home/deck/My Files, é😀;=\"x\"\\ ", "@weird", "file:///home/deck/x"]:
        kdeconfig.write_incoming_path(tmp_path, DEV, value)
        assert kdeconfig.read_incoming_path(tmp_path, DEV) == value


def test_incoming_path_reads_kde_forms(tmp_path):
    _write(tmp_path, SHARE, '[General]\nincoming_path=" /home/deck/Dl é;x"\n')
    assert kdeconfig.read_incoming_path(tmp_path, DEV) == " /home/deck/Dl é;x"
    _write(tmp_path, SHARE, "[General]\nincoming_path=/home/deck/D\\x00e9 ; trailing comment\n")
    assert kdeconfig.read_incoming_path(tmp_path, DEV) == "/home/deck/Dé"
    _write(tmp_path, SHARE, "[General]\nincoming_path=@@at\n")
    assert kdeconfig.read_incoming_path(tmp_path, DEV) == "@at"
