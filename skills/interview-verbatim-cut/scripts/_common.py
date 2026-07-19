#!/usr/bin/env python3
"""Shared deterministic helpers for interview-verbatim-cut."""

from __future__ import annotations

import hashlib
import json
import re
import unicodedata
from pathlib import Path
from typing import Any, Iterable, Optional


HAN_RE = re.compile(r"[\u3400-\u4dbf\u4e00-\u9fff\uf900-\ufaff]")
LATIN_NUMBER_RE = re.compile(r"[A-Za-z]+(?:['’-][A-Za-z]+)*|\d+(?:[.,]\d+)*")


def read_json(path: Path) -> Any:
    with path.open("r", encoding="utf-8") as handle:
        return json.load(handle)


def write_json(path: Path, value: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as handle:
        json.dump(value, handle, ensure_ascii=False, indent=2)
        handle.write("\n")


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _keep_punctuation(text: str, index: int) -> bool:
    char = text[index]
    previous = text[index - 1] if index > 0 else ""
    following = text[index + 1] if index + 1 < len(text) else ""
    if char in {".", ",", ":", "/"}:
        return previous.isascii() and previous.isdigit() and following.isascii() and following.isdigit()
    if char in {"'", "-", "_"}:
        return (
            previous.isascii()
            and previous.isalnum()
            and following.isascii()
            and following.isalnum()
        )
    return False


def normalize_spoken_text(text: str) -> str:
    """Ignore layout whitespace and non-semantic punctuation, but never fold letters or digits."""
    normalized: list[str] = []
    for index, char in enumerate(text):
        if char.isspace():
            continue
        if unicodedata.category(char).startswith("P") and not _keep_punctuation(text, index):
            continue
        normalized.append(char)
    return "".join(normalized)


def spoken_content_units(text: str) -> dict[str, int | float]:
    """Count spoken units deterministically for rough untimed duration budgeting."""
    han_characters = len(HAN_RE.findall(text))
    english_number_tokens = len(LATIN_NUMBER_RE.findall(text))
    content_units = han_characters + english_number_tokens
    return {
        "han_characters": han_characters,
        "english_number_tokens": english_number_tokens,
        "content_units": content_units,
        "estimated_minutes_at_300_per_min": round(content_units / 300, 3),
        "estimated_minutes_at_280_per_min": round(content_units / 280, 3),
    }


def normalized_text_with_source_map(text: str) -> tuple[str, list[int]]:
    normalized: list[str] = []
    source_indexes: list[int] = []
    for source_index, char in enumerate(text):
        if char.isspace():
            continue
        if unicodedata.category(char).startswith("P") and not _keep_punctuation(text, source_index):
            continue
        normalized.append(char)
        source_indexes.append(source_index)
    return "".join(normalized), source_indexes


def strip_markup(text: str) -> str:
    return re.sub(r"<[^>]+>", "", text).strip()


def token_text(item: dict[str, Any]) -> str:
    for key in ("text", "word", "token", "value"):
        value = item.get(key)
        if value is not None:
            return str(value)
    return ""


def first_value(item: dict[str, Any], keys: Iterable[str]) -> tuple[Any, Optional[str]]:
    for key in keys:
        if key in item and item[key] not in (None, ""):
            return item[key], key
    return None, None


def parse_timestamp(value: str) -> float:
    clean = value.strip().replace(",", ".")
    parts = clean.split(":")
    if len(parts) == 3:
        hours, minutes, seconds = parts
    elif len(parts) == 2:
        hours = "0"
        minutes, seconds = parts
    elif len(parts) == 1:
        return float(parts[0])
    else:
        raise ValueError(f"invalid timestamp: {value}")
    return int(hours) * 3600 + int(minutes) * 60 + float(seconds)


def format_timestamp(seconds: Optional[float]) -> str:
    if seconds is None:
        return "--:--:--.---"
    milliseconds = max(0, round(seconds * 1000))
    hours, remainder = divmod(milliseconds, 3_600_000)
    minutes, remainder = divmod(remainder, 60_000)
    secs, millis = divmod(remainder, 1000)
    return f"{hours:02d}:{minutes:02d}:{secs:02d}.{millis:03d}"


def join_word_tokens(tokens: Iterable[str]) -> str:
    result = ""
    previous = ""
    for token in tokens:
        if not token:
            continue
        if result and not token.startswith((" ", "\n")):
            if previous and previous[-1:].isascii() and previous[-1:].isalnum():
                if token[:1].isascii() and token[:1].isalnum():
                    result += " "
        result += token
        previous = token
    return result.strip()
