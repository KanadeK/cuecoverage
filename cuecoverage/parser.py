"""Strict supported SRT/WebVTT structures; return times without retaining text."""

from __future__ import annotations

import os
import re
import stat
from pathlib import Path

SRT_TIME = r"[0-9]{2,4}:[0-9]{2}:[0-9]{2},[0-9]{3}"
VTT_TIME = r"(?:[0-9]{2,4}:)?[0-9]{2}:[0-9]{2}\.[0-9]{3}"
MAX_CUES = 200_000


class InputError(ValueError):
    """Input diagnostic containing structure/line numbers rather than dialogue."""


def _error(line: int, reason: str):
    raise InputError(f"line {line}: {reason}")


def _stamp(text: str, line: int) -> int:
    whole, millis = text.replace(",", ".").split(".")
    parts = [int(value) for value in whole.split(":")]
    hours, minutes, seconds = parts if len(parts) == 3 else [0, *parts]
    if hours > 9999 or minutes > 59 or seconds > 59:
        _error(line, "timestamp component out of range")
    return ((hours * 60 + minutes) * 60 + seconds) * 1000 + int(millis)


def _blocks(lines: list[str], offset: int):
    block = []
    first = offset + 1
    for index, line in enumerate(lines, offset + 1):
        if not line.strip():
            if block:
                yield first, block
                block = []
        else:
            if not block:
                first = index
            block.append(line)
    if block:
        yield first, block


def parse(text: str, kind: str) -> list[tuple[int, int]]:
    """Parse the documented subset. Never recover by silently dropping a block."""
    if kind not in ("srt", "vtt"):
        raise InputError("format must be srt or vtt")
    if "\x00" in text:
        raise InputError("NUL bytes are not supported")
    text = text.removeprefix("\ufeff").replace("\r\n", "\n").replace("\r", "\n")
    lines = text.split("\n")
    offset = 0
    if kind == "vtt":
        if not re.fullmatch(r"WEBVTT(?:[ \t].*)?", lines[0]) or "-->" in lines[0]:
            _error(1, "missing WEBVTT signature")
        offset = next((i for i, line in enumerate(lines[1:], 1) if not line.strip()), len(lines))
        for index, line in enumerate(lines[1:offset], 2):
            if line.strip().upper().startswith("X-TIMESTAMP-MAP"):
                _error(index, "HLS timestamp maps are unsupported; normalize the timeline first")
            if "-->" in line:
                _error(index, "blank line required after WebVTT header")
    pattern = SRT_TIME if kind == "srt" else VTT_TIME
    timing = re.compile(rf"({pattern})[ \t]+-->[ \t]+({pattern})(.*)")
    cues = []
    for first, block in _blocks(lines[offset:], offset):
        if kind == "vtt" and (block[0] == "NOTE" or block[0].startswith(("NOTE ", "NOTE\t"))):
            continue
        if kind == "vtt" and block[0] in ("STYLE", "REGION"):
            if cues:
                _error(first, "STYLE/REGION blocks must precede cues")
            continue
        if kind == "srt":
            if not re.fullmatch(r"[0-9]+", block[0]) or len(block) < 3:
                _error(first, "SRT block requires numeric identifier, timing and payload")
            position = 1
        else:
            position = 0 if "-->" in block[0] else 1
            if len(block) <= position + 1:
                _error(first, "WebVTT cue requires timing and payload")
        match = timing.fullmatch(block[position])
        if not match:
            _error(first + position, "invalid cue timing")
        start, end, suffix = match.groups()
        if suffix and not suffix[0].isspace():
            _error(first + position, "whitespace required before cue settings")
        if kind == "srt" and suffix.strip():
            _error(first + position, "SRT coordinate/settings suffixes are unsupported")
        if kind == "vtt" and any(
            not re.fullmatch(r"(?:vertical|line|position|size|align|region):[^\s]+", token)
            for token in suffix.split()
        ):
            _error(first + position, "unknown or malformed WebVTT layout setting")
        begin = _stamp(start, first + position)
        finish = _stamp(end, first + position)
        if finish <= begin:
            _error(first + position, "end must be after start")
        payload = block[position + 1 :]
        if any(re.match(r"^[0-9:,.]+[ \t]+-->", line) for line in payload):
            _error(
                first + position + 1, "timing line inside payload; possible missing block separator"
            )
        cues.append((begin, finish))
        if len(cues) > MAX_CUES:
            raise InputError("cue limit exceeded")
    return cues


def _signature(info: os.stat_result) -> tuple:
    return info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns


def read(path: str | Path, *, kind: str | None = None, max_bytes: int = 16_777_216) -> list:
    if type(max_bytes) is not int or not 1 <= max_bytes <= 67_108_864:
        raise InputError("file byte limit must be between 1 and 67108864")
    path = Path(path)
    kind = kind or path.suffix.removeprefix(".").lower()
    if kind not in ("srt", "vtt"):
        raise InputError("use .srt/.vtt extension or an explicit format")
    if not stat.S_ISREG(path.stat().st_mode):
        raise InputError("input must be a regular file")
    with path.open("rb") as stream:
        before = _signature(os.fstat(stream.fileno()))
        if before[2] > max_bytes:
            raise InputError("file byte limit exceeded")
        data = stream.read(max_bytes + 1)
        if len(data) > max_bytes:
            raise InputError("file byte limit exceeded")
        if before != _signature(os.fstat(stream.fileno())) or before != _signature(path.stat()):
            raise InputError("input changed while reading")
    try:
        text = data.decode("utf-8-sig")
    except UnicodeError as exc:
        raise InputError("invalid UTF-8") from exc
    return parse(text, kind)
