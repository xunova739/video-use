#!/usr/bin/env python3
"""Validate a talking-head Motion Cue Sheet and optionally inspect SFX peaks."""

from __future__ import annotations

import argparse
import json
import math
import re
import shutil
import subprocess
import sys
from pathlib import Path
from typing import Any


ALLOWED_SOURCES = {"library", "generated", "external"}
WHOOSH_KINDS = {"whoosh", "swish", "pass-by"}
LANDING_KINDS = {"impact", "hit", "thud", "slam", "click", "tick", "snap", "tap"}
REQUIRED_DEVICES = {"headphones", "desktop-speaker", "phone-speaker"}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("cue_sheet", type=Path)
    parser.add_argument("--library-root", type=Path)
    parser.add_argument("--fps", type=float, default=30.0)
    parser.add_argument("--measure-assets", action="store_true")
    parser.add_argument("--strict", action="store_true", help="Treat warnings as failures")
    parser.add_argument("--json", action="store_true", dest="json_output")
    return parser.parse_args()


def number(value: Any) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def asset_path(sound: dict[str, Any], sheet: Path, library_root: Path | None) -> Path | None:
    asset = sound.get("asset")
    if not isinstance(asset, str) or not asset.strip():
        return None
    candidate = Path(asset).expanduser()
    if candidate.is_absolute():
        return candidate
    if sound.get("source") == "library" and library_root is not None:
        return library_root.expanduser() / candidate
    return sheet.parent / candidate


def measure_peak(path: Path) -> float | None:
    result = subprocess.run(
        ["ffmpeg", "-hide_banner", "-nostats", "-i", str(path), "-af", "volumedetect", "-f", "null", "-"],
        capture_output=True,
        text=True,
        check=False,
    )
    match = re.search(r"max_volume:\s*(-?(?:inf|\d+(?:\.\d+)?))\s*dB", result.stderr)
    if not match or match.group(1) == "-inf":
        return None
    return float(match.group(1))


def audit(data: Any, sheet: Path, library_root: Path | None, fps: float, measure: bool) -> dict[str, Any]:
    errors: list[str] = []
    warnings: list[str] = []
    assets: list[dict[str, Any]] = []

    if not isinstance(data, dict):
        return {"errors": ["top level must be an object"], "warnings": [], "assets": []}
    if data.get("version") != 1:
        errors.append("version must be 1")
    cues = data.get("cues")
    if not isinstance(cues, list) or not cues:
        errors.append("cues must be a non-empty array")
        return {"errors": errors, "warnings": warnings, "assets": assets}
    if fps <= 0:
        errors.append("fps must be greater than zero")
        return {"errors": errors, "warnings": warnings, "assets": assets}

    seen_ids: set[str] = set()
    for index, cue in enumerate(cues):
        label = f"cue[{index}]"
        if not isinstance(cue, dict):
            errors.append(f"{label} must be an object")
            continue
        cue_id = cue.get("id")
        if not isinstance(cue_id, str) or not cue_id.strip():
            errors.append(f"{label}.id is required")
        elif cue_id in seen_ids:
            errors.append(f"{label}.id duplicates {cue_id!r}")
        else:
            seen_ids.add(cue_id)
            label = cue_id

        trigger = cue.get("trigger")
        visual = cue.get("visual")
        if not isinstance(trigger, dict) or not isinstance(trigger.get("text"), str) or not number(trigger.get("time_s")):
            errors.append(f"{label}: trigger.text and trigger.time_s are required")
            trigger_time = None
        else:
            trigger_time = float(trigger["time_s"])
        if not isinstance(visual, dict) or not isinstance(visual.get("event"), str) or not number(visual.get("landing_time_s")):
            errors.append(f"{label}: visual.event and visual.landing_time_s are required")
            landing_time = None
        else:
            landing_time = float(visual["landing_time_s"])
        if trigger_time is not None and landing_time is not None:
            drift_frames = abs(landing_time - trigger_time) * fps
            if drift_frames > 1.05:
                warnings.append(f"{label}: visual landing is {drift_frames:.2f} frames from the spoken trigger")

        sounds = cue.get("sounds")
        if not isinstance(sounds, list) or not sounds:
            errors.append(f"{label}: sounds must be a non-empty array")
            sounds = []
        if len(sounds) > 2:
            warnings.append(f"{label}: {len(sounds)} simultaneous sound layers; default maximum is 2")
        for sound_index, sound in enumerate(sounds):
            sound_label = f"{label}.sounds[{sound_index}]"
            if not isinstance(sound, dict):
                errors.append(f"{sound_label} must be an object")
                continue
            kind = sound.get("kind")
            source = sound.get("source")
            offset = sound.get("offset_frames")
            gain = sound.get("gain_db")
            if not isinstance(kind, str) or not kind:
                errors.append(f"{sound_label}.kind is required")
            if source not in ALLOWED_SOURCES:
                errors.append(f"{sound_label}.source must be one of {sorted(ALLOWED_SOURCES)}")
            if not number(offset):
                errors.append(f"{sound_label}.offset_frames must be numeric")
            elif kind in WHOOSH_KINDS and not -2 <= float(offset) <= 0:
                warnings.append(f"{sound_label}: whoosh usually leads by 0-2 frames")
            elif kind in LANDING_KINDS and not -1 <= float(offset) <= 2:
                warnings.append(f"{sound_label}: landing sound is usually within -1 to +2 frames")
            if not number(gain):
                errors.append(f"{sound_label}.gain_db must be an explicit numeric starting value")

            path = asset_path(sound, sheet, library_root)
            if path is None:
                if source != "generated":
                    errors.append(f"{sound_label}.asset is required")
                continue
            record: dict[str, Any] = {"cue": label, "kind": kind, "path": str(path)}
            if not path.is_file():
                errors.append(f"{sound_label}: asset not found: {path}")
            elif measure:
                peak = measure_peak(path)
                record["max_volume_db"] = peak
                if peak is None:
                    warnings.append(f"{sound_label}: could not measure max volume")
                elif peak <= -18 and number(gain) and float(gain) <= 0:
                    warnings.append(f"{sound_label}: source peak is {peak:.1f} dB and may disappear under dialogue; calibrate in the real mix")
            assets.append(record)

        qa = cue.get("qa")
        if not isinstance(qa, dict):
            errors.append(f"{label}: qa is required")
            continue
        start = qa.get("window_start_s")
        end = qa.get("window_end_s")
        if not number(start) or not number(end) or float(start) >= float(end):
            errors.append(f"{label}: qa window_start_s must be before window_end_s")
        elif trigger_time is not None and not float(start) <= trigger_time <= float(end):
            errors.append(f"{label}: QA window does not contain the spoken trigger")
        devices = qa.get("devices")
        if not isinstance(devices, list):
            errors.append(f"{label}: qa.devices must be an array")
        else:
            missing = REQUIRED_DEVICES.difference(devices)
            if missing:
                warnings.append(f"{label}: QA devices missing {sorted(missing)}")
        if qa.get("dialogue_priority") is not True:
            errors.append(f"{label}: qa.dialogue_priority must be true")

    duration = data.get("duration_s")
    if number(duration) and float(duration) > 0:
        density = len(cues) / (float(duration) / 10)
        if density > 4:
            warnings.append(f"cue density is {density:.1f}/10s; review whether a talking-head video is over-scored")

    return {"errors": errors, "warnings": warnings, "assets": assets}


def main() -> int:
    args = parse_args()
    if not args.cue_sheet.is_file():
        print(f"cue sheet not found: {args.cue_sheet}", file=sys.stderr)
        return 2
    if args.measure_assets and shutil.which("ffmpeg") is None:
        print("ffmpeg is required for --measure-assets", file=sys.stderr)
        return 2
    try:
        data = json.loads(args.cue_sheet.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        print(f"failed to read cue sheet: {exc}", file=sys.stderr)
        return 2

    result = audit(data, args.cue_sheet.resolve(), args.library_root, args.fps, args.measure_assets)
    if args.json_output:
        print(json.dumps(result, ensure_ascii=False, indent=2))
    else:
        print(f"errors={len(result['errors'])} warnings={len(result['warnings'])} assets={len(result['assets'])}")
        for item in result["errors"]:
            print(f"ERROR: {item}")
        for item in result["warnings"]:
            print(f"WARN: {item}")
        for item in result["assets"]:
            peak = item.get("max_volume_db")
            suffix = "" if peak is None else f" peak={peak:.1f}dB"
            print(f"ASSET: {item['cue']} {item['kind']} {item['path']}{suffix}")
    if result["errors"] or (args.strict and result["warnings"]):
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
