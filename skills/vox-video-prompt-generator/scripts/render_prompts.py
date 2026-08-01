#!/usr/bin/env python3
"""Validate a compact VOX shot plan and expand locked prompt templates."""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from typing import Any


SKILL_DIR = Path(__file__).resolve().parents[1]
TEMPLATE_REFERENCE = SKILL_DIR / "references" / "prompt-templates.md"
IMAGE_REQUIREMENTS_TOKEN = "{{IMAGE_REQUIREMENTS}}"
MOTION_TOKEN = "{{MOTION}}"
SFX_TOKEN = "{{SFX}}"

REQUIRED_FIELDS = (
    "id",
    "narration",
    "estimated_seconds",
    "visual_thesis",
    "image_requirements",
    "motion",
    "sfx",
)
FORBIDDEN_MOTION = ("切到", "转场至", "蒙太奇", "多镜头", "cut to", "montage")
FORBIDDEN_AUDIO = ("背景音乐", "配乐", "旁白", "人声解说", "bgm", "voiceover")


def _extract_text_template(document: str, heading: str) -> str:
    marker = f"## {heading}"
    section_start = document.find(marker)
    if section_start < 0:
        raise ValueError(f"模板参考缺少章节: {marker}")
    fence_start = document.find("```text", section_start)
    if fence_start < 0:
        raise ValueError(f"模板参考章节缺少 text 代码块: {marker}")
    body_start = fence_start + len("```text")
    fence_end = document.find("```", body_start)
    if fence_end < 0:
        raise ValueError(f"模板参考章节代码块未闭合: {marker}")
    return document[body_start:fence_end].strip("\n")


def load_prompt_templates(path: Path = TEMPLATE_REFERENCE) -> tuple[str, str]:
    document = path.read_text(encoding="utf-8")
    image_template = _extract_text_template(document, "图像生成提示词模板")
    video_template = _extract_text_template(document, "视频提示词模板")
    if image_template.count(IMAGE_REQUIREMENTS_TOKEN) != 1:
        raise ValueError(f"图像模板必须且只能包含一个 {IMAGE_REQUIREMENTS_TOKEN}")
    if video_template.count(MOTION_TOKEN) != 1 or video_template.count(SFX_TOKEN) != 1:
        raise ValueError(f"视频模板必须且只能各包含一个 {MOTION_TOKEN} 和 {SFX_TOKEN}")
    return image_template, video_template


def _nonempty(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def validate_plan(plan: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    shots = plan.get("shots")
    if not isinstance(shots, list) or not shots:
        return ["shots 必须是非空数组"]

    seen: set[str] = set()
    for index, shot in enumerate(shots, start=1):
        prefix = f"shots[{index - 1}]"
        if not isinstance(shot, dict):
            errors.append(f"{prefix} 必须是对象")
            continue
        for field in REQUIRED_FIELDS:
            if field == "estimated_seconds":
                continue
            if not _nonempty(shot.get(field)):
                errors.append(f"{prefix}.{field} 不能为空")
        shot_id = str(shot.get("id", "")).strip()
        if shot_id in seen:
            errors.append(f"{prefix}.id 重复: {shot_id}")
        seen.add(shot_id)
        seconds = shot.get("estimated_seconds")
        if not isinstance(seconds, (int, float)) or isinstance(seconds, bool):
            errors.append(f"{prefix}.estimated_seconds 必须是数字")
        elif not 0 < float(seconds) <= 10:
            errors.append(f"{prefix}.estimated_seconds 必须在 0–10 秒")
        motion = str(shot.get("motion", "")).lower()
        for term in FORBIDDEN_MOTION:
            if term in motion:
                errors.append(f"{prefix}.motion 含一镜到底禁用词: {term}")
        sfx = str(shot.get("sfx", "")).lower()
        for term in FORBIDDEN_AUDIO:
            if term in sfx:
                errors.append(f"{prefix}.sfx 不应主动写入: {term}")
    return errors


def render(plan: dict[str, Any], template_path: Path = TEMPLATE_REFERENCE) -> str:
    image_template, video_template = load_prompt_templates(template_path)
    rows = ["## 分段总览", "", "| 镜头 | 预计时长 | 口播文案 | 视觉主命题 |", "|---|---:|---|---|"]
    for shot in plan["shots"]:
        narration = re.sub(r"\s+", " ", shot["narration"].strip()).replace("|", "\\|")
        thesis = re.sub(r"\s+", " ", shot["visual_thesis"].strip()).replace("|", "\\|")
        rows.append(f"| {shot['id']} | {shot['estimated_seconds']:g} 秒 | {narration} | {thesis} |")

    for shot in plan["shots"]:
        rows.extend(
            [
                "",
                f"## 镜头 {shot['id']}",
                f"口播文案：{shot['narration'].strip()}",
                f"预计时长：{shot['estimated_seconds']:g} 秒",
                "",
                "### 图像生成提示词",
                "",
                image_template.replace(IMAGE_REQUIREMENTS_TOKEN, shot["image_requirements"].strip()),
                "",
                "### 视频提示词",
                "",
                video_template.replace(MOTION_TOKEN, shot["motion"].strip()).replace(
                    SFX_TOKEN, shot["sfx"].strip()
                ),
            ]
        )
    return "\n".join(rows) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("input", type=Path)
    parser.add_argument("-o", "--output", type=Path)
    args = parser.parse_args()
    plan = json.loads(args.input.read_text(encoding="utf-8"))
    errors = validate_plan(plan)
    if errors:
        raise SystemExit("计划校验失败:\n- " + "\n- ".join(errors))
    output = render(plan)
    if args.output:
        args.output.write_text(output, encoding="utf-8")
    else:
        print(output, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
