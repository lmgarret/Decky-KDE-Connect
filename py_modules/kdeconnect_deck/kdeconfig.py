"""Read and write KDE Connect per-device plugin configs.

KDE Connect keeps them at ``~/.config/kdeconnect/<deviceId>/<pluginName>/config``
in Qt's ``QSettings::IniFormat``. This module handles only the ``[General]``
section keys we need (run commands and the share plugin's ``incoming_path``)
and leaves every other line of the file as it was.

The helper process imports this under the system Python (3.9+), so keep it
free of 3.10+ syntax at runtime.
"""

from __future__ import annotations

import json
import os
import uuid
from pathlib import Path
from typing import List, Optional, Union

RUNCOMMAND = "kdeconnect_runcommand"
SHARE = "kdeconnect_share"
_SECTION = "[General]"

# QSettings escape letters (both directions).
_ESCAPES = {"a": "\a", "b": "\b", "f": "\f", "n": "\n", "r": "\r", "t": "\t", "v": "\v",
            '"': '"', "?": "?", "'": "'", "\\": "\\"}
_WRITE_ESCAPES = {"\a": "\\a", "\b": "\\b", "\f": "\\f", "\n": "\\n", "\r": "\\r", "\t": "\\t",
                  "\v": "\\v", '"': '\\"', "\\": "\\\\"}
_HEX = "0123456789abcdefABCDEF"


def config_path(home: Path, dev: str, plugin: str) -> Path:
    return Path(home) / ".config" / "kdeconnect" / dev / plugin / "config"


# --- QSettings value encoding -------------------------------------------------

def _escape(text: str) -> str:
    """Escape like QSettings' iniEscapedString.

    Non-ASCII is written as ``\\x`` escapes of UTF-16 code units (Qt 5 without
    an INI codec does the same, and Qt 6 reads them back), so the file reads the
    same under Qt 5 and Qt 6. Inside ``@ByteArray(...)`` every char is a byte,
    so this yields ``\\xNN`` per byte exactly as Qt writes it.
    """
    out = []
    needs_quotes = False
    escape_next_if_hex = False
    for ch in text:
        if ch in ";,=":
            needs_quotes = True
        if escape_next_if_hex and ch in _HEX:
            out.append("\\x%x" % ord(ch))
            continue
        escape_next_if_hex = False
        code = ord(ch)
        if ch == "\0":
            out.append("\\0")
            escape_next_if_hex = True
        elif ch in _WRITE_ESCAPES:
            out.append(_WRITE_ESCAPES[ch])
        elif code <= 0x1F or code >= 0x7F:
            if code > 0xFFFF:
                code -= 0x10000
                out.append("\\x%x\\x%x" % (0xD800 + (code >> 10), 0xDC00 + (code & 0x3FF)))
            else:
                out.append("\\x%x" % code)
            escape_next_if_hex = True
        else:
            out.append(ch)
    result = "".join(out)
    if needs_quotes or result.startswith(" ") or result.endswith(" "):
        result = '"' + result + '"'
    return result


def _format_value(value: Union[str, bytes]) -> str:
    if isinstance(value, bytes):
        return _escape("@ByteArray(" + value.decode("latin-1") + ")")
    if value.startswith("@"):
        value = "@" + value
    return _escape(value)


def _unescape(raw: str) -> str:
    """Parse a raw INI value like QSettings' iniUnescapedStringList.

    Unquoted commas are kept literally (Qt would split a list; we only store
    scalars). An unquoted ``;`` starts a comment.
    """
    out: List[str] = []
    keep = 0  # out[:keep] must not be trimmed (quoted or escaped text)
    in_quotes = False
    i, n = 0, len(raw)
    while i < n:
        ch = raw[i]
        if ch == '"':
            in_quotes = not in_quotes
            keep = len(out)
            i += 1
        elif ch == "\\":
            i += 1
            if i >= n:
                break
            ch = raw[i]
            if ch in "xX" and i + 1 < n and raw[i + 1] in _HEX:
                j = i + 1
                while j < n and raw[j] in _HEX:
                    j += 1
                out.append(chr(int(raw[i + 1:j], 16) & 0xFFFF))
                i = j
            elif ch in "01234567":
                j = i
                while j < n and raw[j] in "01234567":
                    j += 1
                out.append(chr(int(raw[i:j], 8) & 0xFFFF))
                i = j
            else:
                out.append(_ESCAPES.get(ch, ch))
                i += 1
            keep = len(out)
        elif ch == ";" and not in_quotes:
            break
        else:
            out.append(ch)
            if in_quotes:
                keep = len(out)
            i += 1
    text = "".join(out[:keep]) + "".join(out[keep:]).rstrip()
    # Join UTF-16 surrogate pairs that came from \x escapes.
    return text.encode("utf-16-le", "surrogatepass").decode("utf-16-le", "replace")


def _parse_value(raw: str) -> Union[str, bytes]:
    text = _unescape(raw.strip())
    if text.startswith("@ByteArray(") and text.endswith(")"):
        inner = text[len("@ByteArray("):-1]
        return b"".join(bytes([ord(c)]) if ord(c) < 256 else c.encode("utf-8") for c in inner)
    if text.startswith("@String(") and text.endswith(")"):  # Qt 6 form for strings with NUL
        return text[len("@String("):-1]
    if text.startswith("@@"):
        return text[1:]
    return text


# --- File access --------------------------------------------------------------

def _read_lines(path: Path) -> List[str]:
    try:
        data = path.read_bytes()
    except FileNotFoundError:
        return []
    text = data.decode("utf-8", "surrogateescape")
    if text.startswith("﻿"):
        text = text[1:]
    return text.splitlines()


def _is_header(line: str) -> bool:
    return line.strip().startswith("[")


def _key_of(line: str) -> Optional[str]:
    stripped = line.strip()
    if not stripped or stripped.startswith(";") or stripped.startswith("[") or "=" not in stripped:
        return None
    return stripped.split("=", 1)[0].strip()


def _general_range(lines: List[str]):
    """Return (start, end) of the [General] body, or None if there is no such section."""
    for idx, line in enumerate(lines):
        if line.strip() == _SECTION:
            end = idx + 1
            while end < len(lines) and not _is_header(lines[end]):
                end += 1
            return idx + 1, end
    return None


def _read_value(home: Path, dev: str, plugin: str, key: str) -> Optional[Union[str, bytes]]:
    lines = _read_lines(config_path(home, dev, plugin))
    rng = _general_range(lines)
    if rng is None:
        return None
    value = None
    for line in lines[rng[0]:rng[1]]:
        if _key_of(line) == key:
            value = _parse_value(line.split("=", 1)[1])  # last one wins, as in QSettings
    return value


def _atomic_write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    try:
        mode: Optional[int] = os.stat(path).st_mode & 0o7777
    except FileNotFoundError:
        mode = None
    tmp = path.with_name(".%s.%s.tmp" % (path.name, uuid.uuid4().hex))
    fd = os.open(str(tmp), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o666)  # umask applies
    try:
        with os.fdopen(fd, "wb") as fh:
            fh.write(text.encode("utf-8", "surrogateescape"))
            fh.flush()
            os.fsync(fh.fileno())
        if mode is not None:
            os.chmod(str(tmp), mode)
        os.replace(str(tmp), str(path))
    except BaseException:
        try:
            os.unlink(str(tmp))
        except OSError:
            pass
        raise


def _write_value(home: Path, dev: str, plugin: str, key: str, value: Union[str, bytes]) -> None:
    path = config_path(home, dev, plugin)
    lines = _read_lines(path)
    entry = "%s=%s" % (key, _format_value(value))
    rng = _general_range(lines)
    if rng is None:
        head = [_SECTION, entry]
        if lines and lines[0].strip():
            head.append("")
        lines = head + lines
    else:
        start, end = rng
        matches = [i for i in range(start, end) if _key_of(lines[i]) == key]
        if matches:
            lines[matches[0]] = entry
            for i in reversed(matches[1:]):
                del lines[i]
        else:
            pos = end
            while pos > start and not lines[pos - 1].strip():
                pos -= 1
            lines.insert(pos, entry)
    _atomic_write(path, "\n".join(lines) + "\n")


# --- Run commands -------------------------------------------------------------

def _load_commands(home: Path, dev: str) -> dict:
    value = _read_value(home, dev, RUNCOMMAND, "commands")
    if value is None:
        return {}
    if isinstance(value, bytes):
        value = value.decode("utf-8", "replace")
    try:
        data = json.loads(value) if value.strip() else {}
    except ValueError:
        return {}
    return data if isinstance(data, dict) else {}


def _store_commands(home: Path, dev: str, commands: dict) -> None:
    # Compact with sorted keys, as QJsonDocument::toJson(Compact) writes it.
    data = json.dumps(commands, separators=(",", ":"), ensure_ascii=False, sort_keys=True)
    _write_value(home, dev, RUNCOMMAND, "commands", data.encode("utf-8"))


def read_commands(home: Path, dev: str) -> List[dict]:
    result = []
    for key, entry in _load_commands(home, dev).items():
        if not isinstance(entry, dict):
            continue
        name, command = entry.get("name"), entry.get("command")
        result.append({"key": key,
                       "name": name if isinstance(name, str) else "",
                       "command": command if isinstance(command, str) else ""})
    result.sort(key=lambda c: (c["name"].casefold(), c["key"]))
    return result


def add_command(home: Path, dev: str, name: str, command: str) -> str:
    commands = _load_commands(home, dev)
    key = "{%s}" % uuid.uuid4()
    commands[key] = {"name": name, "command": command}
    _store_commands(home, dev, commands)
    return key


def remove_command(home: Path, dev: str, key: str) -> None:
    commands = _load_commands(home, dev)
    if key in commands:
        del commands[key]
        _store_commands(home, dev, commands)


# --- Share plugin -------------------------------------------------------------

def read_incoming_path(home: Path, dev: str) -> Optional[str]:
    value = _read_value(home, dev, SHARE, "incoming_path")
    if isinstance(value, bytes):
        value = value.decode("utf-8", "replace")
    return value


def write_incoming_path(home: Path, dev: str, path: str) -> None:
    _write_value(home, dev, SHARE, "incoming_path", path)
