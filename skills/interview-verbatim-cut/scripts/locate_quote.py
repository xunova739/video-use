#!/usr/bin/env python3
"""Locate a proposed quote in the immutable source ledger and emit stable anchors."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from _common import (
    normalize_spoken_text,
    normalized_text_with_source_map,
    read_json,
)


def locate(ledger: dict[str, Any], quote: str, segment_id: str = "") -> list[dict[str, Any]]:
    normalized_quote = normalize_spoken_text(quote)
    if not normalized_quote:
        raise ValueError("quote has no lexical content")
    candidates: list[dict[str, Any]] = []
    for segment in ledger.get("segments", []):
        if segment_id and segment.get("id") != segment_id:
            continue
        source_text = segment.get("text", "")
        normalized_source, source_map = normalized_text_with_source_map(source_text)
        search_from = 0
        while True:
            found = normalized_source.find(normalized_quote, search_from)
            if found < 0:
                break
            source_start = source_map[found]
            source_end = source_map[found + len(normalized_quote) - 1] + 1
            candidates.append(
                {
                    "segment_id": segment.get("id"),
                    "segment_text_sha256": segment.get("source_text_sha256"),
                    "start_char": source_start,
                    "end_char": source_end,
                    "compiled_source_text": source_text[source_start:source_end],
                    "segment_start": segment.get("start"),
                    "segment_end": segment.get("end"),
                    "speaker": segment.get("speaker"),
                    "source_ref": segment.get("source_ref"),
                    "match_mode": (
                        "exact" if source_text[source_start:source_end] == quote else "punctuation_space_normalized"
                    ),
                }
            )
            search_from = found + 1
    return candidates


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Locate a quote and emit source_ref anchors")
    parser.add_argument("--ledger", type=Path, required=True)
    parser.add_argument("--quote", required=True)
    parser.add_argument("--segment-id", default="")
    parser.add_argument("--json", action="store_true", dest="as_json")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    try:
        candidates = locate(read_json(args.ledger), args.quote, args.segment_id)
    except (OSError, ValueError, json.JSONDecodeError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 2
    if args.as_json:
        print(json.dumps({"matches": candidates}, ensure_ascii=False, indent=2))
    else:
        for candidate in candidates:
            print(
                f"{candidate['segment_id']} [{candidate['start_char']}:{candidate['end_char']}] "
                f"{candidate['compiled_source_text']}"
            )
    if not candidates:
        print("no source match", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
