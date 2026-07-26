#!/usr/bin/env python3
"""Import a Tongyi Tingwu SRT and compare it with normalized ASR JSON.

Tingwu exports are segment-timed review evidence. They are never promoted to
word-level timing and must not silently replace a human-approved transcript.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
import sys
from dataclasses import asdict, dataclass
from difflib import SequenceMatcher
from pathlib import Path
from collections.abc import Sequence
from typing import Any


TIMECODE_RE = re.compile(
    r"^\s*(\d{1,3}):(\d{2}):(\d{2})[,.](\d{3})\s*-->\s*"
    r"(\d{1,3}):(\d{2}):(\d{2})[,.](\d{3})(?:\s+.*)?$"
)
TEXT_NORMALIZE_RE = re.compile(r"[\s，。！？；：、,.!?;:\"'“”‘’（）()\[\]【】<>《》…—-]+")


@dataclass(frozen=True)
class Cue:
    index: int
    start: float
    end: float
    text: str


def parse_time(groups: Sequence[str]) -> float:
    hours, minutes, seconds, millis = (int(value) for value in groups)
    return hours * 3600 + minutes * 60 + seconds + millis / 1000


def format_time(seconds: float) -> str:
    total_ms = max(0, round(seconds * 1000))
    hours, remainder = divmod(total_ms, 3_600_000)
    minutes, remainder = divmod(remainder, 60_000)
    secs, millis = divmod(remainder, 1000)
    return f"{hours:02d}:{minutes:02d}:{secs:02d},{millis:03d}"


def normalize_display_text(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def normalize_compare_text(text: str) -> str:
    return TEXT_NORMALIZE_RE.sub("", text).casefold()


def parse_srt(path: Path) -> list[Cue]:
    raw = path.read_text(encoding="utf-8-sig", errors="strict")
    blocks = re.split(r"\r?\n\s*\r?\n", raw.strip())
    cues: list[Cue] = []
    previous_start = -1.0

    for block_number, block in enumerate(blocks, start=1):
        lines = [line.rstrip() for line in block.splitlines() if line.strip()]
        if not lines:
            continue
        time_line_index = next(
            (i for i, line in enumerate(lines) if "-->" in line),
            None,
        )
        if time_line_index is None:
            raise ValueError(f"block {block_number}: missing SRT timecode")
        match = TIMECODE_RE.match(lines[time_line_index])
        if not match:
            raise ValueError(
                f"block {block_number}: invalid SRT timecode "
                f"{lines[time_line_index]!r}"
            )
        start = parse_time(match.groups()[0:4])
        end = parse_time(match.groups()[4:8])
        if end <= start:
            raise ValueError(
                f"block {block_number}: cue end must be after start"
            )
        if start < previous_start:
            raise ValueError(
                f"block {block_number}: cues are not in chronological order"
            )
        text = normalize_display_text(
            " ".join(lines[time_line_index + 1 :])
        )
        if not text:
            raise ValueError(f"block {block_number}: empty cue text")
        cues.append(Cue(len(cues) + 1, start, end, text))
        previous_start = start

    if not cues:
        raise ValueError("SRT contains no cues")
    return cues


def write_srt(path: Path, cues: list[Cue]) -> None:
    chunks = [
        f"{cue.index}\n{format_time(cue.start)} --> "
        f"{format_time(cue.end)}\n{cue.text}"
        for cue in cues
    ]
    path.write_text("\n\n".join(chunks) + "\n", encoding="utf-8")


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def media_duration(path: Path) -> float:
    proc = subprocess.run(
        [
            "ffprobe",
            "-v",
            "error",
            "-show_entries",
            "format=duration",
            "-of",
            "default=noprint_wrappers=1:nokey=1",
            str(path),
        ],
        check=True,
        capture_output=True,
        text=True,
    )
    return float(proc.stdout.strip())


def cue_warnings(cues: list[Cue], duration: float | None) -> list[str]:
    warnings: list[str] = []
    overlaps = sum(
        current.start < previous.end
        for previous, current in zip(cues, cues[1:])
    )
    if overlaps:
        warnings.append(f"{overlaps} overlapping cue boundary/boundaries")
    if duration is not None and cues[-1].end > duration + 1.0:
        warnings.append(
            "last cue exceeds media duration by "
            f"{cues[-1].end - duration:.3f}s"
        )
    return warnings


def load_asr_words(path: Path) -> list[dict[str, Any]]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    words = payload.get("words")
    if not isinstance(words, list):
        raise ValueError(f"{path}: expected top-level words[]")
    normalized: list[dict[str, Any]] = []
    for index, word in enumerate(words):
        if not isinstance(word, dict):
            continue
        text = normalize_display_text(str(word.get("text") or ""))
        try:
            start = float(word["start"])
            end = float(word["end"])
        except (KeyError, TypeError, ValueError) as exc:
            raise ValueError(
                f"{path}: invalid timing in words[{index}]"
            ) from exc
        if text and end >= start:
            normalized.append({"text": text, "start": start, "end": end})
    if not normalized:
        raise ValueError(f"{path}: words[] contains no timed text")
    return normalized


def words_for_cue(words: list[dict[str, Any]], cue: Cue) -> str:
    selected = [
        str(word["text"])
        for word in words
        if float(word["end"]) > cue.start and float(word["start"]) < cue.end
    ]
    return "".join(selected)


def compare_with_asr(
    cues: list[Cue],
    asr_path: Path,
    low_similarity: float,
) -> dict[str, Any]:
    words = load_asr_words(asr_path)
    rows: list[dict[str, Any]] = []
    ratios: list[float] = []
    covered = 0
    for cue in cues:
        asr_text = words_for_cue(words, cue)
        expected = normalize_compare_text(cue.text)
        actual = normalize_compare_text(asr_text)
        ratio = (
            SequenceMatcher(None, expected, actual).ratio()
            if expected and actual
            else 0.0
        )
        if actual:
            covered += 1
        ratios.append(ratio)
        rows.append(
            {
                "index": cue.index,
                "start": cue.start,
                "end": cue.end,
                "tingwu_text": cue.text,
                "asr_text": asr_text,
                "similarity": round(ratio, 4),
                "needs_review": ratio < low_similarity,
            }
        )
    return {
        "asr_path": str(asr_path),
        "cue_count": len(cues),
        "covered_cues": covered,
        "average_similarity": round(sum(ratios) / len(ratios), 4),
        "low_similarity_threshold": low_similarity,
        "needs_review_count": sum(row["needs_review"] for row in rows),
        "rows": rows,
    }


def markdown_cell(value: str) -> str:
    return value.replace("|", "\\|").replace("\n", " ")


def write_comparison_report(
    path: Path,
    comparisons: list[dict[str, Any]],
) -> None:
    lines = [
        "# Tingwu SRT Comparison",
        "",
        "> 听悟 SRT 是句段级校对证据，不是逐词剪点时间源。",
        "",
    ]
    for comparison in comparisons:
        lines.extend(
            [
                f"## `{comparison['asr_path']}`",
                "",
                f"- 覆盖：{comparison['covered_cues']}/"
                f"{comparison['cue_count']}",
                f"- 平均相似度：{comparison['average_similarity']:.4f}",
                f"- 待复核句段：{comparison['needs_review_count']}",
                "",
                "| # | 时间 | 听悟 | 对照 ASR | 相似度 |",
                "|---:|---|---|---|---:|",
            ]
        )
        for row in comparison["rows"]:
            if not row["needs_review"]:
                continue
            lines.append(
                "| {index} | {start}–{end} | {tingwu} | {asr} | "
                "{similarity:.4f} |".format(
                    index=row["index"],
                    start=format_time(row["start"]),
                    end=format_time(row["end"]),
                    tingwu=markdown_cell(row["tingwu_text"]),
                    asr=markdown_cell(row["asr_text"]),
                    similarity=row["similarity"],
                )
            )
        lines.append("")
    path.write_text("\n".join(lines), encoding="utf-8")


def build_payload(
    srt: Path,
    cues: list[Cue],
    source_url: str,
    media: Path | None,
    duration: float | None,
    warnings: list[str],
) -> dict[str, Any]:
    return {
        "schema": "tingwu_srt.v1",
        "provider": "tingwu-web",
        "source_srt": str(srt),
        "source_url": source_url or None,
        "source_media": str(media) if media else None,
        "source_media_sha256": sha256_file(media) if media else None,
        "timing_granularity": "segment",
        "review_status": "provider_unverified",
        "safe_for_word_level_cut": False,
        "summary": {
            "cue_count": len(cues),
            "first_start": cues[0].start,
            "last_end": cues[-1].end,
            "media_duration": duration,
            "warnings": warnings,
        },
        "segments": [asdict(cue) for cue in cues],
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("srt", type=Path)
    parser.add_argument("--outdir", type=Path, required=True)
    parser.add_argument("--media", type=Path)
    parser.add_argument("--source-url", default="")
    parser.add_argument(
        "--compare-json",
        type=Path,
        action="append",
        default=[],
        help="Normalized local/Doubao/ElevenLabs JSON with top-level words[].",
    )
    parser.add_argument("--low-similarity", type=float, default=0.72)
    args = parser.parse_args()

    if not 0 <= args.low_similarity <= 1:
        sys.exit("--low-similarity must be between 0 and 1")
    srt = args.srt.expanduser().resolve()
    if not srt.is_file():
        sys.exit(f"SRT not found: {srt}")
    media = args.media.expanduser().resolve() if args.media else None
    if media and not media.is_file():
        sys.exit(f"media not found: {media}")
    outdir = args.outdir.expanduser().resolve()
    outdir.mkdir(parents=True, exist_ok=True)

    cues = parse_srt(srt)
    duration = media_duration(media) if media else None
    warnings = cue_warnings(cues, duration)
    normalized_srt = outdir / "tingwu.normalized.srt"
    transcript_json = outdir / "tingwu.segment-transcript.json"
    comparison_json = outdir / "tingwu.comparison.json"
    comparison_md = outdir / "tingwu.comparison.md"

    write_srt(normalized_srt, cues)
    payload = build_payload(
        srt,
        cues,
        args.source_url,
        media,
        duration,
        warnings,
    )
    transcript_json.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    comparisons = [
        compare_with_asr(
            cues,
            path.expanduser().resolve(),
            args.low_similarity,
        )
        for path in args.compare_json
    ]
    comparison_json.write_text(
        json.dumps(
            {
                "schema": "tingwu_asr_comparison.v1",
                "source": str(transcript_json),
                "comparisons": comparisons,
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )
    write_comparison_report(comparison_md, comparisons)

    print(
        json.dumps(
            {
                "normalized_srt": str(normalized_srt),
                "segment_transcript": str(transcript_json),
                "comparison_json": str(comparison_json),
                "comparison_report": str(comparison_md),
                "cue_count": len(cues),
                "warnings": warnings,
                "safe_for_word_level_cut": False,
            },
            ensure_ascii=False,
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
