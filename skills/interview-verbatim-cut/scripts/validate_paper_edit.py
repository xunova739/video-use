#!/usr/bin/env python3
"""Validate that a paper edit contains only source-anchored spoken spans."""

from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path
from typing import Any, Optional

from _common import (
    join_word_tokens,
    normalize_spoken_text,
    normalized_text_with_source_map,
    read_json,
    sha256_file,
    sha256_text,
    spoken_content_units,
    write_json,
)
from import_transcript import build_ledger


ALLOWED_JOIN_TYPES = {
    "same_answer_cut",
    "cross_answer",
    "cross_question",
    "cross_source",
    "speaker_change",
}


def _source_projection(ledger: dict[str, Any]) -> dict[str, Any]:
    segment_fields = (
        "id",
        "source_ref",
        "text",
        "raw_text",
        "start",
        "end",
        "speaker",
        "audio_events",
        "word_ids",
    )
    word_fields = (
        "id",
        "segment_id",
        "source_index",
        "text",
        "start",
        "end",
        "start_char",
        "end_char",
        "speaker",
    )
    return {
        "segments": [
            {field: item.get(field) for field in segment_fields}
            for item in ledger.get("segments", [])
        ],
        "words": [
            {field: item.get(field) for field in word_fields}
            for item in ledger.get("words", [])
        ],
    }


def _finding(
    severity: str,
    code: str,
    message: str,
    *,
    clip_id: Optional[str] = None,
    path: Optional[str] = None,
    human_review: bool = False,
) -> dict[str, Any]:
    finding = {
        "severity": severity,
        "code": code,
        "message": message,
        "requires_human_review": human_review,
    }
    if clip_id:
        finding["clip_id"] = clip_id
    if path:
        finding["path"] = path
    return finding


def _segment_bounds(segment: dict[str, Any], source_ref: dict[str, Any]) -> tuple[int, int]:
    start = source_ref.get("start_char", 0)
    end = source_ref.get("end_char", len(segment.get("text", "")))
    if not isinstance(start, int) or not isinstance(end, int):
        raise ValueError("start_char and end_char must be integers")
    if start < 0 or end <= start or end > len(segment.get("text", "")):
        raise ValueError(
            f"invalid character range [{start}, {end}) for segment length {len(segment.get('text', ''))}"
        )
    return start, end


def _derive_span_timing(
    segment: dict[str, Any],
    source_ref: dict[str, Any],
    words_by_id: dict[str, dict[str, Any]],
    compiled_text: str,
) -> tuple[Optional[float], Optional[float], str]:
    start_word_id = source_ref.get("start_word_id")
    end_word_id = source_ref.get("end_word_id")
    if start_word_id or end_word_id:
        if not start_word_id or not end_word_id:
            raise ValueError("start_word_id and end_word_id must be provided together")
        if start_word_id not in words_by_id or end_word_id not in words_by_id:
            raise ValueError("word anchor does not exist in source ledger")
        segment_word_ids = segment.get("word_ids", [])
        try:
            start_index = segment_word_ids.index(start_word_id)
            end_index = segment_word_ids.index(end_word_id)
        except ValueError as error:
            raise ValueError("word anchors are not listed in the referenced segment") from error
        if start_index > end_index:
            raise ValueError("word anchors are reversed")
        selected_ids = segment_word_ids[start_index : end_index + 1]
        selected_words = [words_by_id.get(word_id) for word_id in selected_ids]
        if any(word is None for word in selected_words):
            raise ValueError("word anchor range contains an unknown word")
        typed_words = [word for word in selected_words if word is not None]
        if any(word.get("segment_id") != segment["id"] for word in typed_words):
            raise ValueError("word anchors must belong to the referenced segment")
        if any(word.get("start_char") is None or word.get("end_char") is None for word in typed_words):
            raise ValueError("word anchors do not have verified character alignment")
        anchored_text = join_word_tokens(str(word.get("text", "")) for word in typed_words)
        if normalize_spoken_text(anchored_text) != normalize_spoken_text(compiled_text):
            raise ValueError("word anchor text does not match the selected character range")
        _, compiled_map = normalized_text_with_source_map(compiled_text)
        if not compiled_map:
            raise ValueError("selected character range has no lexical content")
        lexical_start = int(source_ref.get("start_char", 0)) + compiled_map[0]
        lexical_end = int(source_ref.get("start_char", 0)) + compiled_map[-1] + 1
        if int(typed_words[0]["start_char"]) != lexical_start or int(typed_words[-1]["end_char"]) != lexical_end:
            raise ValueError("word anchors point to a different occurrence than the selected character range")
        if any(word.get("start") is None or word.get("end") is None for word in typed_words):
            return None, None, "word_unverified"
        for word in typed_words:
            if (
                not math.isfinite(float(word["start"]))
                or not math.isfinite(float(word["end"]))
                or float(word["start"]) < 0
                or float(word["end"]) < float(word["start"])
            ):
                raise ValueError("word timing has negative or reversed duration")
        for previous, current in zip(typed_words, typed_words[1:]):
            if float(current["start"]) < float(previous["end"]):
                raise ValueError("word timing overlaps or is not monotonic")
        start_word = typed_words[0]
        end_word = typed_words[-1]
        return float(start_word["start"]), float(end_word["end"]), "word"
    start_char = source_ref.get("start_char", 0)
    end_char = source_ref.get("end_char", len(segment.get("text", "")))
    if (
        start_char == 0
        and end_char == len(segment.get("text", ""))
        and segment.get("start") is not None
        and segment.get("end") is not None
    ):
        return float(segment["start"]), float(segment["end"]), "segment"
    if segment.get("start") is not None and segment.get("end") is not None:
        return None, None, "segment_partial_unlocated"
    return None, None, "none"


def validate(ledger_path: Path, edit_path: Path) -> dict[str, Any]:
    ledger = read_json(ledger_path)
    edit = read_json(edit_path)
    findings: list[dict[str, Any]] = []

    if ledger.get("schema") != "interview_source_ledger.v1":
        findings.append(_finding("error", "unsupported_ledger_schema", "Unsupported source ledger schema"))
    if edit.get("schema") != "interview_paper_edit.v1":
        findings.append(_finding("error", "unsupported_edit_schema", "Unsupported paper edit schema"))

    expected_ledger_hash = edit.get("source", {}).get("ledger_sha256")
    actual_ledger_hash = sha256_file(ledger_path)
    if not expected_ledger_hash:
        findings.append(
            _finding("error", "missing_ledger_hash", "paper_edit.source.ledger_sha256 is required")
        )
    elif expected_ledger_hash != actual_ledger_hash:
        findings.append(
            _finding("error", "stale_source", "Paper edit references a different source ledger hash")
        )

    source_meta = ledger.get("source", {})
    original_path_value = source_meta.get("path")
    original_sha = source_meta.get("sha256")
    if not original_path_value or not original_sha:
        findings.append(
            _finding("error", "missing_original_source", "Source ledger must retain original path and SHA-256")
        )
    else:
        original_path = Path(str(original_path_value))
        if not original_path.exists():
            findings.append(
                _finding("error", "original_source_missing", f"Original transcript is missing: {original_path}")
            )
        elif sha256_file(original_path) != original_sha:
            findings.append(
                _finding("error", "original_source_changed", "Original transcript hash no longer matches ledger")
            )
        else:
            try:
                rebuilt = build_ledger(
                    original_path,
                    source_id=source_meta.get("id"),
                    declared_source="provided",
                    time_unit=source_meta.get("time_unit", "auto"),
                )
                if _source_projection(rebuilt) != _source_projection(ledger):
                    findings.append(
                        _finding(
                            "error",
                            "ledger_source_content_mismatch",
                            "Ledger text, speakers, or timing do not match a fresh import of the original transcript",
                        )
                    )
            except (OSError, ValueError, json.JSONDecodeError) as error:
                findings.append(
                    _finding("error", "source_reimport_failed", f"Could not reimport original transcript: {error}")
                )

    expected_original_sha = edit.get("source", {}).get("original_sha256")
    if not expected_original_sha:
        findings.append(
            _finding("error", "missing_original_hash", "paper_edit.source.original_sha256 is required")
        )
    elif expected_original_sha != original_sha:
        findings.append(
            _finding("error", "stale_original_source", "Paper edit references a different original source hash")
        )

    segments_by_id = {item.get("id"): item for item in ledger.get("segments", []) if item.get("id")}
    words_by_id = {item.get("id"): item for item in ledger.get("words", []) if item.get("id")}
    sequence = edit.get("sequence")
    if not isinstance(sequence, list) or not sequence:
        findings.append(_finding("error", "empty_sequence", "paper_edit.sequence must contain spoken spans"))
        sequence = []

    compiled_clips: list[dict[str, Any]] = []
    seen_refs: set[tuple[Any, ...]] = set()
    seen_clip_ids: set[str] = set()
    allowed_clip_fields = {
        "id",
        "kind",
        "source_ref",
        "compiled_source_text",
        "purpose",
        "selection_reason",
        "speaker",
        "context_snapshot",
        "notes",
    }
    for index, clip in enumerate(sequence):
        clip_path = f"sequence[{index}]"
        if not isinstance(clip, dict):
            findings.append(_finding("error", "invalid_clip", "Each sequence item must be an object", path=clip_path))
            continue
        raw_clip_id = clip.get("id")
        if not isinstance(raw_clip_id, str) or not raw_clip_id.strip():
            clip_id = f"__invalid_clip_{index + 1}"
            findings.append(
                _finding("error", "missing_clip_id", "Each spoken span requires a nonempty string id", path=clip_path)
            )
        else:
            clip_id = raw_clip_id.strip()
        if clip_id in seen_clip_ids:
            findings.append(
                _finding("error", "duplicate_clip_id", f"Duplicate clip id: {clip_id}", clip_id=clip_id)
            )
        seen_clip_ids.add(clip_id)
        unknown_fields = sorted(set(clip) - allowed_clip_fields)
        if unknown_fields:
            findings.append(
                _finding(
                    "error",
                    "unknown_clip_fields",
                    f"Unsupported clip fields: {unknown_fields}; oral text must come only from source_ref",
                    clip_id=clip_id,
                    path=clip_path,
                )
            )
        if clip.get("kind") != "spoken_span":
            findings.append(
                _finding(
                    "error",
                    "non_spoken_in_sequence",
                    "Only spoken_span items may appear in sequence; put titles and CTA in editorial_overlay",
                    clip_id=clip_id,
                    path=clip_path,
                )
            )
            continue
        source_ref = clip.get("source_ref")
        if not isinstance(source_ref, dict):
            findings.append(
                _finding("error", "missing_source_ref", "spoken_span requires source_ref", clip_id=clip_id)
            )
            continue
        segment_id = source_ref.get("segment_id")
        segment = segments_by_id.get(segment_id)
        if segment is None:
            findings.append(
                _finding(
                    "error", "unknown_segment", f"Unknown source segment: {segment_id}", clip_id=clip_id
                )
            )
            continue
        expected_segment_hash = source_ref.get("segment_text_sha256")
        stored_segment_hash = segment.get("source_text_sha256")
        actual_segment_hash = sha256_text(segment.get("text", ""))
        if stored_segment_hash != actual_segment_hash:
            findings.append(
                _finding(
                    "error",
                    "ledger_segment_hash_mismatch",
                    "Stored segment hash does not match ledger segment text",
                    clip_id=clip_id,
                )
            )
        if not expected_segment_hash:
            findings.append(
                _finding(
                    "error",
                    "missing_segment_hash",
                    "source_ref.segment_text_sha256 is required",
                    clip_id=clip_id,
                )
            )
        elif expected_segment_hash != actual_segment_hash:
            findings.append(
                _finding("error", "stale_segment", "Source segment text changed", clip_id=clip_id)
            )
        try:
            start_char, end_char = _segment_bounds(segment, source_ref)
        except ValueError as error:
            findings.append(_finding("error", "invalid_span_range", str(error), clip_id=clip_id))
            continue
        compiled_text = segment["text"][start_char:end_char]
        cached_text = clip.get("compiled_source_text")
        if cached_text is not None and normalize_spoken_text(str(cached_text)) != normalize_spoken_text(compiled_text):
            findings.append(
                _finding(
                    "error",
                    "changed_text",
                    "compiled_source_text does not match the anchored source range",
                    clip_id=clip_id,
                )
            )
        if not normalize_spoken_text(compiled_text):
            findings.append(
                _finding("error", "empty_spoken_span", "Anchored range has no lexical content", clip_id=clip_id)
            )
        try:
            content_start, content_end, timing_precision = _derive_span_timing(
                segment, source_ref, words_by_id, compiled_text
            )
        except ValueError as error:
            findings.append(_finding("error", "invalid_word_anchor", str(error), clip_id=clip_id))
            content_start, content_end, timing_precision = None, None, "none"

        speaker = segment.get("speaker")
        if clip.get("speaker") not in (None, speaker):
            findings.append(
                _finding("error", "speaker_changed", "Clip speaker differs from source ledger", clip_id=clip_id)
            )

        ref_key = (segment_id, start_char, end_char)
        if ref_key in seen_refs:
            findings.append(
                _finding(
                    "warning", "duplicate_span", "The same source span is used more than once", clip_id=clip_id
                )
            )
        seen_refs.add(ref_key)
        compiled_clips.append(
            {
                "id": clip_id,
                "segment_id": segment_id,
                "source_id": segment.get("source_id"),
                "speaker": speaker,
                "start_char": start_char,
                "end_char": end_char,
                "compiled_source_text": compiled_text,
                "compiled_text_sha256": sha256_text(compiled_text),
                "content_start": content_start,
                "content_end": content_end,
                "timing_precision": timing_precision,
                "purpose": clip.get("purpose"),
            }
        )

    joins = edit.get("joins", [])
    if not isinstance(joins, list):
        findings.append(_finding("error", "invalid_joins", "paper_edit.joins must be a list"))
        joins = []
    joins_by_pair: dict[tuple[str, str], dict[str, Any]] = {}
    for index, join in enumerate(joins):
        if not isinstance(join, dict):
            findings.append(
                _finding("error", "invalid_join", "Each join must be an object", path=f"joins[{index}]")
            )
            continue
        after_clip_id = join.get("after_clip_id")
        before_clip_id = join.get("before_clip_id")
        if not isinstance(after_clip_id, str) or not isinstance(before_clip_id, str):
            findings.append(
                _finding("error", "invalid_join_pair", "Join clip ids must be nonempty strings", path=f"joins[{index}]")
            )
            continue
        pair = (after_clip_id, before_clip_id)
        if pair in joins_by_pair:
            findings.append(_finding("error", "duplicate_join", f"Duplicate join declaration: {pair}"))
        raw_join_types = join.get("join_types", join.get("join_type"))
        if isinstance(raw_join_types, str):
            join_types = [raw_join_types]
        elif isinstance(raw_join_types, list) and all(isinstance(item, str) for item in raw_join_types):
            join_types = raw_join_types
        else:
            join_types = []
        join_record = dict(join)
        join_record["_join_types"] = join_types
        joins_by_pair[pair] = join_record
        if not join_types or any(join_type not in ALLOWED_JOIN_TYPES for join_type in join_types):
            findings.append(
                _finding(
                    "error",
                    "invalid_join_type",
                    f"join_types must contain only {sorted(ALLOWED_JOIN_TYPES)}",
                    path=f"joins[{index}]",
                )
            )
        if join.get("visible_cut_required") is not True:
            findings.append(
                _finding(
                    "error",
                    "visible_cut_not_required",
                    "Every discontinuous join must set visible_cut_required=true",
                    path=f"joins[{index}]",
                )
            )

    undeclared_join_count = 0
    context_risk_count = 0
    for previous, current in zip(compiled_clips, compiled_clips[1:]):
        continuous = (
            previous["source_id"] == current["source_id"]
            and previous["segment_id"] == current["segment_id"]
            and previous["end_char"] == current["start_char"]
        )
        pair = (previous["id"], current["id"])
        join = joins_by_pair.get(pair)
        if continuous:
            if join:
                findings.append(
                    _finding("info", "redundant_join", f"Join {pair} describes an already continuous span")
                )
            continue
        if not join:
            undeclared_join_count += 1
            findings.append(
                _finding(
                    "error",
                    "undeclared_join",
                    f"Discontinuous spans {pair[0]} -> {pair[1]} require an explicit join",
                    clip_id=current["id"],
                )
            )
            continue
        join_types = set(join.get("_join_types", []))
        speakers_differ = previous.get("speaker") != current.get("speaker")
        if speakers_differ and "speaker_change" not in join_types:
            findings.append(
                _finding(
                    "error",
                    "speaker_merge",
                    "A speaker change must include speaker_change in join_types",
                    clip_id=current["id"],
                )
            )
        if not speakers_differ and "speaker_change" in join_types:
            findings.append(
                _finding(
                    "error",
                    "false_speaker_change",
                    "speaker_change cannot be declared when adjacent speakers are equal",
                    clip_id=current["id"],
                )
            )
        context_risk_count += 1
        review_state = join.get("meaning_shift_review", "pending")
        findings.append(
            _finding(
                "warning" if review_state == "approved" else "review",
                "context_shift",
                f"Discontinuous join {', '.join(sorted(join_types)) or 'unclassified'} requires human context review",
                clip_id=current["id"],
                human_review=review_state != "approved",
            )
        )

    referenced_pairs = {
        (compiled_clips[index]["id"], compiled_clips[index + 1]["id"])
        for index in range(max(0, len(compiled_clips) - 1))
    }
    for pair in joins_by_pair:
        if pair not in referenced_pairs:
            findings.append(_finding("warning", "orphan_join", f"Join {pair} is not between adjacent clips"))

    for field in ("script", "narration", "voiceover", "quote"):
        if field in edit:
            findings.append(
                _finding(
                    "error",
                    "unknown_spoken_surface",
                    f"Top-level {field} is forbidden; consume compiled_sequence instead",
                    path=field,
                )
            )

    if "spoken_text" in edit:
        findings.append(
            _finding(
                "error",
                "forbidden_spoken_text",
                "Top-level spoken_text is forbidden; use the validator's compiled_sequence",
                path="spoken_text",
            )
        )

    errors = sum(1 for item in findings if item["severity"] == "error")
    reviews = sum(1 for item in findings if item["requires_human_review"])
    ledger_source = ledger.get("source", {})
    timing = ledger_source.get("timing_granularity", "none")
    paper_edit_ready = errors == 0
    approval = edit.get("approval", {})
    approval_declared = (
        isinstance(approval, dict)
        and approval.get("topic_status") == "approved"
        and approval.get("paper_edit_status") == "approved"
        and isinstance(approval.get("approved_by"), str)
        and bool(approval.get("approved_by", "").strip())
    )
    locate_ready = (
        paper_edit_ready
        and bool(compiled_clips)
        and all(item["timing_precision"] in {"segment", "word"} for item in compiled_clips)
    )
    auto_cut_candidate_ready = (
        paper_edit_ready
        and reviews == 0
        and timing == "word"
        and ledger_source.get("verification_status") == "human_approved_declared"
        and ledger_source.get("media_alignment_state") == "verified"
        and approval_declared
        and bool(compiled_clips)
        and all(item["timing_precision"] == "word" for item in compiled_clips)
    )
    if errors:
        verdict = "fail"
    elif reviews:
        verdict = "human_review"
    else:
        verdict = "pass"

    durations = [
        item["content_end"] - item["content_start"]
        for item in compiled_clips
        if item["content_start"] is not None and item["content_end"] is not None
    ]
    selected_spoken_text = "\n".join(
        item["compiled_source_text"] for item in compiled_clips if item["compiled_source_text"]
    )
    unit_estimate = spoken_content_units(selected_spoken_text)
    return {
        "schema": "interview_verbatim_audit.v1",
        "inputs": {
            "ledger_path": str(ledger_path.resolve()),
            "ledger_sha256": actual_ledger_hash,
            "paper_edit_path": str(edit_path.resolve()),
            "paper_edit_sha256": sha256_file(edit_path),
            "policy": "verbatim-v1",
        },
        "summary": {
            "verdict": verdict,
            "spoken_span_count": len(sequence),
            "valid_span_count": len(compiled_clips),
            "error_count": errors,
            "human_review_count": reviews,
            "undeclared_join_count": undeclared_join_count,
            "context_risk_count": context_risk_count,
            "estimated_spoken_duration_s": round(sum(durations), 3) if durations else None,
            "spoken_unit_estimate": {
                **unit_estimate,
                "status": "rough_budget_only",
                "basis": "Chinese Han characters plus English/number tokens",
            },
        },
        "readiness": {
            "paper_edit_ready": paper_edit_ready,
            "locate_ready": locate_ready,
            "auto_cut_candidate_ready": auto_cut_candidate_ready,
            "auto_cut_ready": False,
            "external_approval_required": auto_cut_candidate_ready,
            "approval_declared": approval_declared,
            "timing_granularity": timing,
        },
        "compiled_sequence": compiled_clips,
        "findings": findings,
    }


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Validate interview_paper_edit.v1 against a source ledger")
    parser.add_argument("--ledger", type=Path, required=True)
    parser.add_argument("--paper-edit", type=Path, required=True)
    parser.add_argument("--output", "-o", type=Path, required=True)
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    try:
        report = validate(args.ledger, args.paper_edit)
        write_json(args.output, report)
    except (OSError, ValueError, json.JSONDecodeError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 2
    print(
        f"{report['summary']['verdict']}: {report['summary']['valid_span_count']} valid spans, "
        f"{report['summary']['error_count']} errors, "
        f"{report['summary']['human_review_count']} reviews"
    )
    return 0 if report["summary"]["verdict"] != "fail" else 2


if __name__ == "__main__":
    raise SystemExit(main())
