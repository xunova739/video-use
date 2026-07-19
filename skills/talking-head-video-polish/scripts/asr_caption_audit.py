#!/usr/bin/env python3
"""Audit talking-head video captions against a local whisper.cpp ASR timeline."""

from __future__ import annotations

import argparse
import csv
import json
import re
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable


DEFAULT_WHISPER = "/opt/homebrew/bin/whisper-cli"
DEFAULT_MODEL = "~/.cache/whisper.cpp/models/ggml-large-v3-turbo.bin"


@dataclass
class Segment:
    start: float
    end: float
    text: str


def run(cmd: list[str]) -> None:
    subprocess.run(cmd, check=True)


def fmt_time(seconds: float) -> str:
    minutes, sec = divmod(max(seconds, 0.0), 60)
    return f"{int(minutes):02d}:{sec:05.2f}"


def parse_time(value: str) -> float:
    value = value.strip().replace(",", ".")
    parts = value.split(":")
    if len(parts) == 3:
        h, m, s = parts
        return int(h) * 3600 + int(m) * 60 + float(s)
    if len(parts) == 2:
        m, s = parts
        return int(m) * 60 + float(s)
    return float(value)


def parse_srt(path: Path) -> list[Segment]:
    text = path.read_text(encoding="utf-8", errors="replace")
    blocks = re.split(r"\n\s*\n", text.strip())
    segments: list[Segment] = []
    for block in blocks:
        lines = [line.strip() for line in block.splitlines() if line.strip()]
        if len(lines) < 2:
            continue
        time_line = next((line for line in lines if "-->" in line), "")
        if not time_line:
            continue
        start_raw, end_raw = [part.strip() for part in time_line.split("-->", 1)]
        body = " ".join(line for line in lines if line != time_line and not line.isdigit())
        segments.append(Segment(parse_time(start_raw), parse_time(end_raw), body))
    return segments


def read_captions(path: Path) -> list[Segment]:
    rows: list[Segment] = []
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        required = {"start", "end", "text"}
        missing = required - set(reader.fieldnames or [])
        if missing:
            raise SystemExit(f"caption CSV missing columns: {', '.join(sorted(missing))}")
        for row in reader:
            rows.append(Segment(parse_time(row["start"]), parse_time(row["end"]), row["text"].strip()))
    return rows


def overlap(a: Segment, b: Segment) -> float:
    return max(0.0, min(a.end, b.end) - max(a.start, b.start))


def nearest_caption(asr: Segment, captions: list[Segment]) -> tuple[Segment | None, float]:
    if not captions:
        return None, 0.0
    best = max(captions, key=lambda cap: (overlap(asr, cap), -abs(((asr.start + asr.end) / 2) - ((cap.start + cap.end) / 2))))
    return best, best.start - asr.start


def frame_name(index: int, start: float) -> str:
    return f"frame_{index:03d}_{start:07.2f}.jpg"


def write_audit(
    out: Path,
    asr_segments: list[Segment],
    captions: list[Segment],
    frame_limit: int = 0,
) -> None:
    lines = [
        "# Caption Sync Audit",
        "",
        "Use ASR time as the source of truth. Positive drift means the current caption starts later than ASR.",
        "",
        "| # | ASR time | ASR text | Current caption time | Current caption text | Drift | Frame |",
        "|---:|---|---|---|---|---:|---|",
    ]
    for i, seg in enumerate(asr_segments, start=1):
        cap, drift = nearest_caption(seg, captions)
        cap_time = f"{fmt_time(cap.start)}-{fmt_time(cap.end)}" if cap else "-"
        cap_text = cap.text if cap else "-"
        frame = f"[frame](frames/{frame_name(i, seg.start)})" if frame_limit and i <= frame_limit else "-"
        lines.append(
            f"| {i} | {fmt_time(seg.start)}-{fmt_time(seg.end)} | {seg.text} | "
            f"{cap_time} | {cap_text} | {drift:+.2f}s | {frame} |"
        )
    out.write_text("\n".join(lines) + "\n", encoding="utf-8")


def extract_frames(video: Path, outdir: Path, segments: Iterable[Segment], limit: int) -> None:
    frame_dir = outdir / "frames"
    frame_dir.mkdir(parents=True, exist_ok=True)
    for i, seg in enumerate(list(segments)[:limit], start=1):
        target = frame_dir / frame_name(i, seg.start)
        run([
            "ffmpeg",
            "-y",
            "-hide_banner",
            "-loglevel",
            "error",
            "-ss",
            f"{seg.start:.3f}",
            "-i",
            str(video),
            "-frames:v",
            "1",
            str(target),
        ])


def write_frame_index(outdir: Path, segments: list[Segment], limit: int) -> None:
    lines = ["# ASR Frame Index", ""]
    for i, seg in enumerate(segments[:limit], start=1):
        name = frame_name(i, seg.start)
        lines.extend([
            f"## {i}. {fmt_time(seg.start)}-{fmt_time(seg.end)}",
            "",
            seg.text,
            "",
            f"![{name}](frames/{name})",
            "",
        ])
    (outdir / "frame-index.md").write_text("\n".join(lines), encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("video", type=Path)
    parser.add_argument("--captions", type=Path, help="CSV with start,end,text for current/burned caption plan")
    parser.add_argument("--outdir", type=Path, default=Path("caption-audit"))
    parser.add_argument("--whisper", default=DEFAULT_WHISPER)
    parser.add_argument("--model", default=DEFAULT_MODEL)
    parser.add_argument("--language", default="zh")
    parser.add_argument("--prompt", default="")
    parser.add_argument("--frames", action="store_true", help="Extract frame stills at ASR segment starts")
    parser.add_argument("--frame-limit", type=int, default=12)
    args = parser.parse_args()

    video = args.video.expanduser().resolve()
    outdir = args.outdir.expanduser().resolve()
    outdir.mkdir(parents=True, exist_ok=True)

    wav = outdir / "audio.wav"
    prefix = outdir / "asr"
    srt = outdir / "asr.srt"

    run([
        "ffmpeg",
        "-y",
        "-hide_banner",
        "-loglevel",
        "error",
        "-i",
        str(video),
        "-vn",
        "-ac",
        "1",
        "-ar",
        "16000",
        str(wav),
    ])

    cmd = [
        str(Path(args.whisper).expanduser()),
        "-m",
        str(Path(args.model).expanduser()),
        "-f",
        str(wav),
        "-l",
        args.language,
        "-osrt",
        "-oj",
        "-of",
        str(prefix),
        "-np",
    ]
    if args.prompt:
        cmd.extend(["--prompt", args.prompt, "--carry-initial-prompt"])
    run(cmd)

    asr_segments = parse_srt(srt)
    if args.frames:
        extract_frames(video, outdir, asr_segments, args.frame_limit)
        write_frame_index(outdir, asr_segments, args.frame_limit)
    captions = read_captions(args.captions.expanduser().resolve()) if args.captions else []
    write_audit(outdir / "audit.md", asr_segments, captions, args.frame_limit if args.frames else 0)

    summary = {
        "video": str(video),
        "asr_srt": str(srt),
        "audit": str(outdir / "audit.md"),
        "segments": len(asr_segments),
        "captions_compared": len(captions),
    }
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
