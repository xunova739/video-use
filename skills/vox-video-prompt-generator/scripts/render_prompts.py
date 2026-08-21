#!/usr/bin/env python3
"""Validate a compact VOX shot plan and expand locked prompt templates."""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path
from typing import Any


IMAGE_TEMPLATE = """# 图像生成提示词
仅可沿用配套风格规范里的材质素材：复古印刷拼贴肌理、带粗轮廓线与错位点缀描边的黑白半调网点人物剪贴画、大号数据数字、印刷颗粒质感。
**严禁照搬规范表的平面版式与扁平视觉**：每个镜头都是纵深立体的3D纸艺透视场景——所有剪贴素材是真实空间分层摆放的实体纸片，使用强烈浅景深效果，前景物体紧贴镜头划过。
镜头本身作为叙事载体：在纸片层间穿梭、环绕运镜、俯冲、快速横移、焦点推拉，单支镜头只采用一套完整电影级运镜。
每个镜头的背景可更换，但色彩必须严格遵循规范色卡。
【警示色满溢效果】：整帧画面瞬间铺满高饱和主点缀色，一键完成色调切换。

动态规范：带回弹过冲的弹性弹出、错落分批入场、数字跳动计数器。
音效规范：仅使用拟物环境音效——纸片弹响、气流呼啸、盖戳声、数字滴答声。**无背景音乐、无旁白配音**。

---

## 镜头画面要求
{image_requirements}"""

VIDEO_TEMPLATE = """画面风格
手工裁切纪实风拼纸动画，老旧新闻纸立体布景，多层纸张拥有清晰可辨的纵深层次；所有镜头运镜均带有真实视差滚动效果；黑白网点印刷照片剪片，搭配粗犷白色轮廓描边与偏移亮红色马克笔手绘线条；低饱和复古档案色调，仅用一处高饱和警示红作为视觉点缀；粗体压缩型大写标题字体，画面带有印刷颗粒质感、撕纸毛边、哑光平整纸质感，严禁光滑塑料质感三维 CG 渲染。全程严格匹配参考画面视觉风格，整段镜头保持统一质感。
镜头动态
{motion}
音频设计
{sfx}
仅保留音效设计，无背景音乐、无旁白配音。
禁止项
禁止镜头剪辑、禁止新增文字、禁止文字扭曲变形、禁止配乐、禁止人声解说。"""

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


def render(plan: dict[str, Any]) -> str:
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
                IMAGE_TEMPLATE.format(image_requirements=shot["image_requirements"].strip()),
                "",
                "### 视频提示词",
                "",
                VIDEO_TEMPLATE.format(motion=shot["motion"].strip(), sfx=shot["sfx"].strip()),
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
