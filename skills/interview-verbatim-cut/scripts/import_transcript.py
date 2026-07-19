#!/usr/bin/env python3
"""Import Markdown, SRT, VTT, or common ASR JSON into a stable source ledger."""

from __future__ import annotations

import argparse
import json
import math
import re
import sys
from pathlib import Path
from typing import Any, Optional, Union

from _common import (
    first_value,
    join_word_tokens,
    normalize_spoken_text,
    normalized_text_with_source_map,
    parse_timestamp,
    sha256_file,
    sha256_text,
    strip_markup,
    token_text,
    write_json,
)


TIME_RANGE_RE = re.compile(
    r"(?P<start>\d{1,2}(?::\d{1,2}){0,2}[,.]\d{1,3}|\d{1,2}:\d{2}(?::\d{2})?)"
    r"\s*-->\s*"
    r"(?P<end>\d{1,2}(?::\d{1,2}){0,2}[,.]\d{1,3}|\d{1,2}:\d{2}(?::\d{2})?)"
)
MD_TIMED_RE = re.compile(
    r"^\s*(?:[-*]\s*)?\["
    r"(?P<start>\d{1,2}:\d{2}(?::\d{2})?(?:[,.]\d{1,3})?)"
    r"(?:\s*(?:-->|-|~)\s*"
    r"(?P<end>\d{1,2}:\d{2}(?::\d{2})?(?:[,.]\d{1,3})?))?"
    r"\]\s*(?P<body>.*)$"
)
SPEAKER_RE = re.compile(r"^(?P<speaker>[^：:\n]{1,30})[：:]\s*(?P<text>.+)$", re.DOTALL)


def _segment(
    *,
    text: str,
    start: Optional[float] = None,
    end: Optional[float] = None,
    speaker: Optional[str] = None,
    source_ref: Optional[Union[str, int]] = None,
    raw_text: Optional[str] = None,
    audio_events: Optional[list[str]] = None,
    raw_words: Optional[list[dict[str, Any]]] = None,
) -> dict[str, Any]:
    return {
        "text": text.strip(),
        "raw_text": (raw_text if raw_text is not None else text).strip(),
        "start": start,
        "end": end,
        "speaker": speaker,
        "source_ref": source_ref,
        "audio_events": audio_events or [],
        "raw_words": raw_words or [],
    }


def parse_subtitle(text: str) -> list[dict[str, Any]]:
    blocks = re.split(r"\n\s*\n", text.replace("\r\n", "\n").lstrip("\ufeff"))
    segments: list[dict[str, Any]] = []
    for block in blocks:
        lines = [line.strip() for line in block.splitlines() if line.strip()]
        if not lines or lines[0].upper() == "WEBVTT":
            continue
        timing_index = next((i for i, line in enumerate(lines) if TIME_RANGE_RE.search(line)), None)
        if timing_index is None:
            continue
        match = TIME_RANGE_RE.search(lines[timing_index])
        assert match is not None
        cue_id = lines[timing_index - 1] if timing_index > 0 else len(segments) + 1
        raw_text = "\n".join(lines[timing_index + 1 :]).strip()
        voice_tags = re.findall(r"<v(?:\.[^\s>]+)?\s+([^>]+)>", raw_text, re.IGNORECASE)
        unique_voices = {voice.strip() for voice in voice_tags if voice.strip()}
        if len(unique_voices) > 1:
            raise ValueError(f"multi-speaker VTT cue is ambiguous: {cue_id}")
        spoken_lines = lines[timing_index + 1 :]
        if len(spoken_lines) > 1 and sum(line.startswith("-") for line in spoken_lines) > 1:
            raise ValueError(f"multi-speaker subtitle dialogue is ambiguous: {cue_id}")
        label_speakers: set[str] = set()
        clean_lines: list[str] = []
        for spoken_line in spoken_lines:
            clean_line = strip_markup(spoken_line)
            label_match = SPEAKER_RE.match(clean_line)
            if label_match:
                label_speakers.add(label_match.group("speaker").strip())
                clean_line = label_match.group("text").strip()
            clean_lines.append(clean_line)
        if len(label_speakers) > 1:
            raise ValueError(f"multi-speaker subtitle cue is ambiguous: {cue_id}")
        if unique_voices and label_speakers and unique_voices != label_speakers:
            raise ValueError(f"conflicting subtitle speaker labels: {cue_id}")
        speaker = next(iter(unique_voices or label_speakers), None)
        clean_text = " ".join(line for line in clean_lines if line).strip()
        if not clean_text:
            continue
        segments.append(
            _segment(
                text=clean_text,
                raw_text=raw_text,
                start=parse_timestamp(match.group("start")),
                end=parse_timestamp(match.group("end")),
                speaker=speaker,
                source_ref=cue_id,
            )
        )
    return segments


def parse_markdown(text: str) -> list[dict[str, Any]]:
    normalized = text.replace("\r\n", "\n").lstrip("\ufeff")
    segments: list[dict[str, Any]] = []

    def append_segment(
        body_lines: list[str],
        source_ref: str,
        start: Optional[float] = None,
        end: Optional[float] = None,
    ) -> None:
        cleaned_lines: list[str] = []
        label_speakers: set[str] = set()
        for line in body_lines:
            clean_line = line.strip()
            if not clean_line:
                continue
            label_match = SPEAKER_RE.match(clean_line)
            if label_match:
                label_speakers.add(label_match.group("speaker").strip())
                clean_line = label_match.group("text").strip()
            cleaned_lines.append(clean_line)
        if len(label_speakers) > 1:
            raise ValueError(f"multi-speaker Markdown block is ambiguous: {source_ref}")
        body = "\n".join(cleaned_lines).strip()
        if body:
            speaker = next(iter(label_speakers), None)
            segments.append(
                _segment(
                    text=body,
                    start=start,
                    end=end,
                    speaker=speaker,
                    source_ref=source_ref,
                )
            )

    blocks = [block for block in re.split(r"\n\s*\n", normalized) if block.strip()]
    for block_index, block in enumerate(blocks, start=1):
        lines = [line for line in block.splitlines() if line.strip() and not line.lstrip().startswith("#")]
        if not lines:
            continue
        has_timing = any(MD_TIMED_RE.match(line) for line in lines)
        if not has_timing:
            append_segment(lines, f"paragraph-{block_index}")
            continue
        current_body: list[str] = []
        current_start: Optional[float] = None
        current_end: Optional[float] = None
        cue_index = 0
        untimed_prefix: list[str] = []
        for line in lines:
            match = MD_TIMED_RE.match(line)
            if match:
                if current_start is not None:
                    append_segment(
                        current_body,
                        f"block-{block_index}-cue-{cue_index}",
                        current_start,
                        current_end,
                    )
                elif untimed_prefix:
                    append_segment(untimed_prefix, f"block-{block_index}-untimed")
                    untimed_prefix = []
                cue_index += 1
                current_start = parse_timestamp(match.group("start"))
                current_end = parse_timestamp(match.group("end")) if match.group("end") else None
                current_body = [match.group("body").strip()] if match.group("body").strip() else []
            elif current_start is None:
                untimed_prefix.append(line)
            else:
                current_body.append(line)
        if current_start is not None:
            append_segment(
                current_body,
                f"block-{block_index}-cue-{cue_index}",
                current_start,
                current_end,
            )
        elif untimed_prefix:
            append_segment(untimed_prefix, f"block-{block_index}-untimed")

    for index, segment in enumerate(segments[:-1]):
        following = segments[index + 1]
        if segment["start"] is not None and segment["end"] is None and following["start"] is not None:
            segment["end"] = following["start"]
    return segments


def _time_value(item: dict[str, Any], start: bool, time_unit: str) -> tuple[Optional[float], bool]:
    keys = (
        ("start", "start_time", "startTime", "begin", "begin_time", "start_ms")
        if start
        else ("end", "end_time", "endTime", "stop", "finish", "end_ms")
    )
    value, key = first_value(item, keys)
    if value is None:
        return None, False
    try:
        numeric = float(value)
    except (TypeError, ValueError):
        return None, False
    inferred_ms = False
    if time_unit == "milliseconds" or (key and key.endswith("_ms")):
        numeric /= 1000
    elif time_unit == "auto" and key in {"start_time", "end_time", "begin_time"} and numeric >= 1000:
        numeric /= 1000
        inferred_ms = True
    return numeric, inferred_ms


def _extract_candidates(payload: Any) -> tuple[list[dict[str, Any]], str]:
    if isinstance(payload, list) and all(isinstance(item, dict) for item in payload):
        return payload, "list"
    if not isinstance(payload, dict):
        return [], "unknown"
    for key in ("utterances", "segments", "transcripts", "items"):
        value = payload.get(key)
        if isinstance(value, list) and value and all(isinstance(item, dict) for item in value):
            return value, key
    words = payload.get("words")
    if isinstance(words, list) and words and all(isinstance(item, dict) for item in words):
        return [{"text": join_word_tokens(token_text(item) for item in words), "words": words}], "words"
    for key in ("result", "data", "output", "response"):
        if key in payload:
            found, shape = _extract_candidates(payload[key])
            if found:
                return found, f"{key}.{shape}"
    return [], "unknown"


def parse_asr_json(payload: Any, time_unit: str) -> tuple[list[dict[str, Any]], list[str], str]:
    candidates, shape = _extract_candidates(payload)
    warnings: list[str] = []
    segments: list[dict[str, Any]] = []
    inferred_ms_any = False
    for index, item in enumerate(candidates, start=1):
        raw_words = item.get("words") or item.get("tokens") or []
        if not isinstance(raw_words, list):
            raw_words = []
        text = token_text(item).strip()
        if not text and raw_words:
            text = join_word_tokens(token_text(word) for word in raw_words)
        if not text:
            continue
        start, inferred_start = _time_value(item, True, time_unit)
        end, inferred_end = _time_value(item, False, time_unit)
        if raw_words and start is None:
            start, inferred_word_start = _time_value(raw_words[0], True, time_unit)
            inferred_start = inferred_start or inferred_word_start
        if raw_words and end is None:
            end, inferred_word_end = _time_value(raw_words[-1], False, time_unit)
            inferred_end = inferred_end or inferred_word_end
        inferred_ms_any = inferred_ms_any or inferred_start or inferred_end
        speaker, _ = first_value(item, ("speaker", "speaker_id", "speakerId", "channel"))
        source_ref, _ = first_value(item, ("id", "segment_id", "utterance_id", "index"))
        audio_events = item.get("audio_events") or item.get("events") or []
        if isinstance(audio_events, str):
            audio_events = [audio_events]
        segments.append(
            _segment(
                text=text,
                start=start,
                end=end,
                speaker=str(speaker) if speaker is not None else None,
                source_ref=source_ref if source_ref is not None else index,
                audio_events=[str(event) for event in audio_events if event],
                raw_words=[word for word in raw_words if isinstance(word, dict)],
            )
        )
    if inferred_ms_any:
        warnings.append("auto_inferred_milliseconds_from_asr_time_fields")
    if not segments:
        warnings.append("no_supported_asr_segments_found")
    return segments, warnings, shape


def build_ledger(
    source_path: Path,
    *,
    source_id: Optional[str] = None,
    declared_source: str = "auto",
    time_unit: str = "auto",
    approved_by: Optional[str] = None,
    media_alignment: str = "not_checked",
) -> dict[str, Any]:
    if declared_source not in {"auto", "provided", "asr", "human-approved"}:
        raise ValueError(f"unsupported declared source: {declared_source}")
    if media_alignment not in {"not_checked", "sampled", "verified"}:
        raise ValueError(f"unsupported media alignment state: {media_alignment}")
    if declared_source == "human-approved" and not approved_by:
        raise ValueError("--approved-by is required for human-approved sources")
    suffix = source_path.suffix.lower()
    warnings: list[str] = []
    shape = suffix.lstrip(".")
    if suffix in {".srt", ".vtt"}:
        segments = parse_subtitle(source_path.read_text(encoding="utf-8-sig"))
        input_kind = "subtitle"
    elif suffix in {".md", ".markdown", ".txt"}:
        segments = parse_markdown(source_path.read_text(encoding="utf-8-sig"))
        input_kind = "markdown"
    elif suffix == ".json":
        payload = json.loads(source_path.read_text(encoding="utf-8-sig"))
        segments, json_warnings, shape = parse_asr_json(payload, time_unit)
        warnings.extend(json_warnings)
        input_kind = "asr_json"
    else:
        raise ValueError(f"unsupported input format: {suffix or '<none>'}")

    if not segments:
        raise ValueError("no transcript segments found")

    canonical_source_id = source_id or source_path.stem
    words: list[dict[str, Any]] = []
    any_segment_timing = False
    all_segment_timing_valid = True
    all_segments_word_covered = True
    all_word_timing_valid = True
    for segment_index, segment in enumerate(segments, start=1):
        segment_id = f"seg-{segment_index:04d}"
        segment["id"] = segment_id
        segment["source_id"] = canonical_source_id
        segment["source_order"] = segment_index
        segment["source_text_sha256"] = sha256_text(segment["text"])
        segment["normalized_text"] = normalize_spoken_text(segment["text"])
        segment_has_timing = segment["start"] is not None and segment["end"] is not None
        any_segment_timing = any_segment_timing or segment_has_timing
        segment_start_value: Optional[float] = None
        segment_end_value: Optional[float] = None
        if segment_has_timing:
            segment_start_value = float(segment["start"])
            segment_end_value = float(segment["end"])
            if (
                not math.isfinite(segment_start_value)
                or not math.isfinite(segment_end_value)
                or segment_start_value < 0
                or segment_end_value < segment_start_value
            ):
                all_segment_timing_valid = False
                warnings.append(f"invalid_segment_timing:{segment_id}")
        else:
            all_segment_timing_valid = False
        word_ids: list[str] = []
        normalized_source, source_map = normalized_text_with_source_map(segment["text"])
        normalized_cursor = 0
        previous_word_end: Optional[float] = None
        for raw_word in segment.pop("raw_words", []):
            text = token_text(raw_word)
            if not text:
                continue
            start, inferred_start = _time_value(raw_word, True, time_unit)
            end, inferred_end = _time_value(raw_word, False, time_unit)
            if inferred_start or inferred_end:
                warning = "auto_inferred_milliseconds_from_word_time_fields"
                if warning not in warnings:
                    warnings.append(warning)
            word_id = f"word-{len(words) + 1:06d}"
            word_ids.append(word_id)
            normalized_word = normalize_spoken_text(text)
            normalized_position = normalized_source.find(normalized_word, normalized_cursor)
            if normalized_word and normalized_position >= 0:
                start_char = source_map[normalized_position]
                end_char = source_map[normalized_position + len(normalized_word) - 1] + 1
                normalized_cursor = normalized_position + len(normalized_word)
            else:
                start_char = None
                end_char = None
                all_word_timing_valid = False
                warnings.append(f"word_text_not_aligned:{word_id}")
            timing_valid = start is not None and end is not None
            if timing_valid:
                timing_valid = (
                    math.isfinite(float(start))
                    and math.isfinite(float(end))
                    and float(start) >= 0
                    and float(end) >= float(start)
                    and (previous_word_end is None or float(start) >= previous_word_end)
                    and (
                        segment_start_value is None
                        or segment_end_value is None
                        or (
                            float(start) >= segment_start_value
                            and float(end) <= segment_end_value
                        )
                    )
                )
            if not timing_valid:
                all_word_timing_valid = False
                warnings.append(f"invalid_word_timing:{word_id}")
            else:
                previous_word_end = float(end)
            words.append(
                {
                    "id": word_id,
                    "segment_id": segment_id,
                    "source_id": canonical_source_id,
                    "source_index": len(word_ids) - 1,
                    "text": text,
                    "start": start,
                    "end": end,
                    "start_char": start_char,
                    "end_char": end_char,
                    "speaker": segment["speaker"],
                }
            )
        segment["word_ids"] = word_ids
        if not word_ids:
            all_segments_word_covered = False
        elif normalized_cursor != len(normalized_source):
            all_segments_word_covered = False
            warnings.append(f"incomplete_word_text_coverage:{segment_id}")

    has_segment_timing = all_segment_timing_valid and bool(segments)
    has_word_timing = (
        bool(words) and all_segments_word_covered and all_word_timing_valid and has_segment_timing
    )
    if not any_segment_timing:
        warnings.append("no_segment_timing_content_planning_only")
    elif not has_segment_timing:
        warnings.append("mixed_or_invalid_segment_timing")
    if input_kind == "asr_json" and not has_word_timing:
        warnings.append("asr_has_no_verified_word_timing")

    if has_word_timing:
        timing_granularity = "word"
    elif has_segment_timing:
        timing_granularity = "segment"
    elif any_segment_timing:
        timing_granularity = "mixed"
    else:
        timing_granularity = "none"

    if declared_source == "auto":
        verification_status = "asr_unverified" if input_kind == "asr_json" else "provided_unverified"
    else:
        verification_status = {
            "asr": "asr_unverified",
            "provided": "provided_unverified",
            "human-approved": "human_approved_declared",
        }[declared_source]

    locate_ready = has_segment_timing
    auto_cut_candidate_ready = (
        has_word_timing
        and verification_status == "human_approved_declared"
        and media_alignment == "verified"
    )
    return {
        "schema": "interview_source_ledger.v1",
        "source": {
            "id": canonical_source_id,
            "path": str(source_path.resolve()),
            "sha256": sha256_file(source_path),
            "format": suffix.lstrip("."),
            "input_kind": input_kind,
            "input_shape": shape,
            "time_unit": time_unit,
            "verification_status": verification_status,
            "approved_by": approved_by,
            "approval_provenance": "self_declared" if approved_by else "none",
            "media_alignment_state": media_alignment,
            "timing_granularity": timing_granularity,
            "paper_edit_ready": True,
            "locate_ready": locate_ready,
            "auto_cut_candidate_ready": auto_cut_candidate_ready,
            "auto_cut_ready": False,
        },
        "segments": segments,
        "words": words,
        "summary": {
            "segment_count": len(segments),
            "word_count": len(words),
            "timed_segment_count": sum(
                1 for item in segments if item["start"] is not None and item["end"] is not None
            ),
            "timed_word_count": sum(
                1 for item in words if item["start"] is not None and item["end"] is not None
            ),
            "warnings": warnings,
        },
    }


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Import .md/.txt/.srt/.vtt/common ASR .json into interview_source_ledger.v1"
    )
    parser.add_argument("input", type=Path)
    parser.add_argument("--output", "-o", type=Path, required=True)
    parser.add_argument("--source-id")
    parser.add_argument(
        "--declared-source",
        choices=("auto", "provided", "asr", "human-approved"),
        default="auto",
    )
    parser.add_argument(
        "--time-unit", choices=("auto", "seconds", "milliseconds"), default="auto"
    )
    parser.add_argument("--approved-by")
    parser.add_argument(
        "--media-alignment",
        choices=("not_checked", "sampled", "verified"),
        default="not_checked",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    try:
        ledger = build_ledger(
            args.input,
            source_id=args.source_id,
            declared_source=args.declared_source,
            time_unit=args.time_unit,
            approved_by=args.approved_by,
            media_alignment=args.media_alignment,
        )
        write_json(args.output, ledger)
    except (OSError, ValueError, json.JSONDecodeError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 2
    print(
        f"wrote {args.output} ({ledger['summary']['segment_count']} segments, "
        f"timing={ledger['source']['timing_granularity']})"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
