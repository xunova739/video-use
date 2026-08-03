#!/usr/bin/env python3
"""Match a compact VOX shot plan to a personal shot catalog deterministically."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
from pathlib import Path
from typing import Any

from render_prompts import validate_plan


PLAN_FIELD_WEIGHTS = {
    "visual_thesis": 5.0,
    "hero_action": 4.5,
    "motion": 3.0,
    "scene_family": 2.5,
    "narration": 2.0,
    "enter_object": 1.5,
    "exit_object": 1.5,
    "image_requirements": 1.0,
    "screen_text": 0.75,
}
SHOT_FIELD_WEIGHTS = {
    "title": 5.0,
    "keywords": 4.5,
    "purposes": 4.0,
    "forms": 3.5,
    "summary": 3.0,
    "recommendationStory": 2.4,
    "editableParams": 1.0,
}
STOP_TERMS = {
    "一个",
    "一种",
    "画面",
    "镜头",
    "内容",
    "当前",
    "最后",
    "开始",
    "使用",
    "出现",
    "进行",
}
TRANSITION_SIGNALS = (
    "转场",
    "换章",
    "下一段",
    "下一句",
    "进入下一",
    "交给",
    "接住",
    "切换",
    "推进",
    "揭示",
    "重组",
    "接管",
    "过桥",
    "下一目标",
    "下一任务",
    "上一章",
)
A_ROLL_SIGNALS = (
    "人物",
    "主讲",
    "正脸",
    "人物口播",
    "人物分屏",
    "人物回到",
    "a-roll",
)
A_ROLL_INTENT_FIELDS = (
    "visual_thesis",
    "hero_action",
    "scene_family",
    "enter_object",
    "exit_object",
    "image_requirements",
    "motion",
)
MIN_RELIABLE_SCORE = 80.0
INDEX_SCHEMA_VERSION = "vox-shot-recommendation-index.v1"
HANDOFF_SCHEMA_VERSION = "vox-shot-handoff.v1"
INTENT_BRIDGES: tuple[tuple[tuple[str, ...], tuple[str, ...]], ...] = (
    (
        ("人物", "口播", "主讲", "a-roll", "正脸", "分屏", "人物回到主画面"),
        ("人物", "人物口播", "a-roll", "主讲", "证据", "分屏", "解释"),
    ),
    (
        ("烧钱", "成本", "现金流", "代价", "吞噬", "损耗", "通胀"),
        ("烧钱", "成本", "现金流", "代价", "价值损耗", "胶片灼烧", "强调", "证明"),
    ),
    (
        ("三个", "三件", "逐项", "概念", "要点", "框架", "汇总"),
        ("三个", "概念", "要点", "依次", "汇总", "框架", "解释"),
    ),
    (
        ("右下角", "接住下一句", "右下", "圆形揭示"),
        ("右下角", "下一句", "圆形揭示", "接住", "转场"),
    ),
    (
        ("问题", "证据", "行动", "章节递进", "向上推进"),
        ("问题到解法", "章节推进", "底部推入", "向上推进", "步骤", "转场"),
    ),
    (
        ("点击", "确认操作", "按钮下压", "鼠标"),
        ("点击", "按钮", "确认", "鼠标", "微交互", "音效"),
    ),
    (
        ("聚焦", "细节", "逐个讲解", "连续放大", "停点"),
        ("连续推镜", "细节", "聚焦", "逐项解释", "语义目标"),
    ),
)


def _flatten(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, str):
        return value
    if isinstance(value, dict):
        return " ".join(_flatten(item) for item in value.values())
    if isinstance(value, list):
        return " ".join(_flatten(item) for item in value)
    return str(value)


def _normalize(value: Any) -> str:
    return re.sub(r"\s+", "", _flatten(value).lower())


def _terms(value: Any) -> set[str]:
    text = _flatten(value).lower()
    terms: set[str] = set()
    for segment in re.findall(r"[a-z0-9][a-z0-9_-]*|[\u4e00-\u9fff]+", text):
        if re.fullmatch(r"[a-z0-9][a-z0-9_-]*", segment):
            if len(segment) >= 2:
                terms.add(segment)
            continue
        if 2 <= len(segment) <= 12:
            terms.add(segment)
        for size in (2, 3, 4):
            if len(segment) < size:
                continue
            terms.update(segment[index : index + size] for index in range(len(segment) - size + 1))
    return {term for term in terms if term not in STOP_TERMS}


def _bridge_terms(query: str) -> set[str]:
    expanded: set[str] = set()
    for signals, bridge in INTENT_BRIDGES:
        if any(signal in query for signal in signals):
            expanded.update(bridge)
    return expanded


def _load_catalog(path: Path) -> list[dict[str, Any]]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    shots = payload.get("shots") if isinstance(payload, dict) else None
    if not isinstance(shots, list) or not shots:
        raise SystemExit("镜头目录必须包含非空 shots 数组")
    required = ("slug", "title", "summary", "recommendationStory")
    for index, shot in enumerate(shots):
        if not isinstance(shot, dict):
            raise SystemExit(f"catalog.shots[{index}] 必须是对象")
        missing = [field for field in required if not shot.get(field)]
        if missing:
            raise SystemExit(f"catalog.shots[{index}] 缺少字段: {', '.join(missing)}")
    return shots


def _sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _a_roll_candidate(
    entry: dict[str, Any], index: int, *, pending: bool
) -> dict[str, Any] | None:
    implementation_key = "workbench" if pending else "implementation"
    implementation = entry.get(implementation_key)
    if not isinstance(implementation, dict):
        return None
    composition_id = implementation.get("compositionId")
    commit = implementation.get("implementationCommit")
    if not composition_id or not commit:
        return None

    title = str(entry.get("title") or entry.get("id") or f"A-roll {index + 1}")
    summary = str(entry.get("summary") or entry.get("reason") or "可执行的人物口播工作台。")
    next_action = str(entry.get("nextAction") or "替换内容变量并完成视觉复核。")
    tags = entry.get("tags") if isinstance(entry.get("tags"), dict) else {}
    story = (
        entry.get("recommendationStory")
        if isinstance(entry.get("recommendationStory"), dict)
        else {}
    )
    purposes = list(tags.get("purpose") or ["A-roll", "人物口播", "解释"])
    forms = list(tags.get("form") or ["人物口播", "人物与证据分屏", "要点卡片"])
    energy = list(tags.get("energy") or ["中"])
    availability = str(
        implementation.get("status") or entry.get("status") or "template-ready"
    )
    recommendation_story = {
        "reason": story.get("trigger")
        or story.get("reason")
        or ("人物负责建立信任，证据卡负责完成解释。" if pending else summary),
        "move": story.get("story")
        or story.get("move")
        or "人物先建立主讲关系，再让出证据区，最后回到人物完成结论。",
        "avoid": story.get("avoid")
        or (
            "缺少合法人物输入时只能作为构图模板，不得把占位人物当成最终 A-roll。"
            if pending
            else "人物授权未确认时仅限本地复用，不发布人物预览。"
        ),
        "next": next_action,
    }
    editable_params = list(
        entry.get("editableParams")
        or [
            "人物媒体与脸部焦点",
            "主论点",
            "证据标题和 2 到 4 条证据",
            "人物左右位置",
            "主讲、分屏、证据与返回帧",
            "强调色与背景色",
        ]
    )
    return {
        "slug": str(entry.get("id") or f"a-roll-workbench-{index + 1}"),
        "title": title,
        "summary": summary,
        "purposes": purposes,
        "forms": forms,
        "energy": energy,
        "durationSeconds": entry.get("durationSeconds") or 7,
        "role": "a-roll-workbench" if pending else "a-roll-ready",
        "availability": availability,
        "keywords": [
            "A-roll",
            "人物口播",
            "主讲正脸",
            "人物分屏",
            "证据卡",
            "人物回到主画面",
            title,
            summary,
            *purposes,
            *forms,
        ],
        "recommendationStory": recommendation_story,
        "editableParams": editable_params,
        "compositionId": composition_id,
        "commit": commit,
        "sourceCatalog": "A-roll",
        "requiredFiles": entry.get("requiredFiles") or [],
        "nextAction": next_action,
    }


def _load_a_roll_catalog(path: Path) -> list[dict[str, Any]]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    entries = payload.get("entries") if isinstance(payload, dict) else None
    pending = payload.get("pendingInputs") if isinstance(payload, dict) else None
    if entries is None:
        entries = []
    if pending is None:
        pending = []
    if not isinstance(entries, list):
        raise SystemExit("A-roll 目录的 entries 必须是数组")
    if not isinstance(pending, list):
        raise SystemExit("A-roll 目录的 pendingInputs 必须是数组")

    candidates: list[dict[str, Any]] = []
    for index, entry in enumerate(entries):
        if not isinstance(entry, dict):
            raise SystemExit(f"A-roll entries[{index}] 必须是对象")
        candidate = _a_roll_candidate(entry, index, pending=False)
        if candidate:
            candidates.append(candidate)

    for index, entry in enumerate(pending):
        if not isinstance(entry, dict):
            raise SystemExit(f"A-roll pendingInputs[{index}] 必须是对象")
        candidate = _a_roll_candidate(entry, index, pending=True)
        if candidate:
            candidates.append(candidate)
    return candidates


def build_index(catalog_path: Path, a_roll_path: Path | None = None) -> dict[str, Any]:
    catalog = _load_catalog(catalog_path)
    if a_roll_path:
        catalog.extend(_load_a_roll_catalog(a_roll_path))
    executable = [shot for shot in catalog if _is_executable(shot)]
    indexed_shots = []
    retained_fields = (
        "slug",
        "title",
        "durationSeconds",
        "role",
        "availability",
        "recommendationStory",
        "editableParams",
        "compositionId",
        "commit",
        "sourceCatalog",
        "requiredFiles",
        "nextAction",
    )
    for shot in executable:
        indexed = {field: shot.get(field) for field in retained_fields if field in shot}
        indexed["isTransition"] = "转场" in set(shot.get("purposes") or [])
        indexed["searchFields"] = {
            field: _normalize(shot.get(field, "")) for field in SHOT_FIELD_WEIGHTS
        }
        indexed_shots.append(indexed)

    return {
        "schemaVersion": INDEX_SCHEMA_VERSION,
        "sources": {
            "catalogSha256": _sha256_file(catalog_path),
            "aRollCatalogSha256": _sha256_file(a_roll_path) if a_roll_path else None,
        },
        "counts": {
            "catalogShots": len(catalog),
            "executableShots": len(executable),
        },
        "shots": indexed_shots,
    }


def _load_index(
    path: Path, catalog_path: Path, a_roll_path: Path | None = None
) -> dict[str, Any]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    if payload.get("schemaVersion") != INDEX_SCHEMA_VERSION:
        raise SystemExit("推荐索引版本不受支持，请重建索引")
    expected = payload.get("sources") or {}
    current = {
        "catalogSha256": _sha256_file(catalog_path),
        "aRollCatalogSha256": _sha256_file(a_roll_path) if a_roll_path else None,
    }
    if expected != current:
        raise SystemExit("推荐索引已过期，请先重建索引")
    shots = payload.get("shots")
    if not isinstance(shots, list) or not shots:
        raise SystemExit("推荐索引必须包含非空 shots 数组")
    return payload


def _is_executable(shot: dict[str, Any]) -> bool:
    return bool(shot.get("compositionId") and shot.get("commit"))


def _prepare_plan_shot(
    plan_shot: dict[str, Any],
) -> tuple[str, dict[str, float], bool]:
    query_text = _normalize([plan_shot.get(field, "") for field in PLAN_FIELD_WEIGHTS])
    weighted_terms: dict[str, float] = {}
    for field, plan_weight in PLAN_FIELD_WEIGHTS.items():
        for term in _terms(plan_shot.get(field, "")):
            weighted_terms[term] = max(weighted_terms.get(term, 0.0), plan_weight)
    for term in _bridge_terms(query_text):
        weighted_terms[term] = max(weighted_terms.get(term, 0.0), 4.0)
    transition_intent = any(signal in query_text for signal in TRANSITION_SIGNALS)
    return query_text, weighted_terms, transition_intent


def _has_a_roll_intent(plan_shot: dict[str, Any]) -> bool:
    """Require explicit on-screen person intent before routing to A-roll."""

    visual_text = _normalize(
        [plan_shot.get(field, "") for field in A_ROLL_INTENT_FIELDS]
    )
    return any(signal in visual_text for signal in A_ROLL_SIGNALS)


def _score_shot(
    plan_shot: dict[str, Any],
    catalog_shot: dict[str, Any],
    prepared: tuple[str, dict[str, float], bool] | None = None,
) -> tuple[float, list[str]]:
    role = str(catalog_shot.get("role") or "").lower()
    if role.startswith("a-roll") and not _has_a_roll_intent(plan_shot):
        return 0.0, []

    _, weighted_terms, transition_intent = prepared or _prepare_plan_shot(
        plan_shot
    )

    purposes = set(catalog_shot.get("purposes") or [])
    transition_shot = bool(catalog_shot.get("isTransition")) or "转场" in purposes
    if transition_shot and not transition_intent:
        return 0.0, []

    cached_fields = catalog_shot.get("searchFields")
    catalog_fields = (
        cached_fields
        if isinstance(cached_fields, dict)
        else {field: _normalize(catalog_shot.get(field, "")) for field in SHOT_FIELD_WEIGHTS}
    )
    contributions: dict[str, float] = {}
    for term, plan_weight in weighted_terms.items():
        best_field_weight = max(
            (
                field_weight
                for field, field_weight in SHOT_FIELD_WEIGHTS.items()
                if term in catalog_fields[field]
            ),
            default=0.0,
        )
        if best_field_weight:
            length_bonus = 1.0 + min(len(term), 6) / 6
            contributions[term] = plan_weight * best_field_weight * length_bonus

    modifier = 0.0
    if transition_intent and transition_shot:
        modifier = 26.0
    availability = str(catalog_shot.get("availability") or "").lower()
    if availability == "ready":
        modifier += 18.0
    elif "pending" in availability or "template" in availability:
        modifier -= 8.0

    score = max(0.0, sum(contributions.values()) + modifier)
    matched = [
        term
        for term, _ in sorted(
            contributions.items(), key=lambda item: (-item[1], -len(item[0]), item[0])
        )[:5]
    ]
    if modifier > 0:
        if transition_intent and transition_shot:
            matched.append("转场意图")
        if availability == "ready":
            matched.append("可直接执行")
    return round(score, 1), matched


def recommend(
    plan: dict[str, Any],
    catalog: list[dict[str, Any]],
    top: int,
    min_score: float = MIN_RELIABLE_SCORE,
    catalog_total: int | None = None,
) -> dict[str, Any]:
    executable_catalog = [shot for shot in catalog if _is_executable(shot)]
    output: list[dict[str, Any]] = []
    for plan_shot in plan["shots"]:
        prepared = _prepare_plan_shot(plan_shot)
        ranked = []
        for shot in executable_catalog:
            score, matched = _score_shot(plan_shot, shot, prepared)
            if score < min_score:
                continue
            ranked.append((score, shot["slug"], matched, shot))
        ranked.sort(key=lambda item: (-item[0], item[1]))

        recommendations = []
        for score, _, matched, shot in ranked[:top]:
            story = shot.get("recommendationStory") or {}
            recommendations.append(
                {
                    "slug": shot["slug"],
                    "title": shot["title"],
                    "score": score,
                    "matched": matched,
                    "duration_seconds": shot.get("durationSeconds"),
                    "why": story.get("reason") or shot.get("summary"),
                    "move": story.get("move"),
                    "editable_params": shot.get("editableParams") or [],
                    "composition_id": shot.get("compositionId"),
                    "implementation_commit": shot.get("commit"),
                    "role": shot.get("role") or "atomic",
                    "availability": shot.get("availability") or "ready",
                    "source_catalog": shot.get("sourceCatalog") or "B-roll",
                    "required_files": shot.get("requiredFiles") or [],
                    "next_action": shot.get("nextAction") or story.get("next"),
                }
            )

        output.append(
            {
                "id": str(plan_shot["id"]),
                "narration": plan_shot["narration"],
                "estimated_seconds": plan_shot["estimated_seconds"],
                "recommendations": recommendations,
                "next_action": (
                    "读取首选镜头卡和源码，保留已调校时值后只替换变量"
                    if recommendations
                    else "现有目录无可靠匹配，进入新镜头设计与复刻评分"
                ),
            }
        )

    return {
        "schemaVersion": "vox-shot-recommendations.v1",
        "title": plan.get("title", ""),
        "catalog_shots": catalog_total if catalog_total is not None else len(catalog),
        "catalog_executable_shots": len(executable_catalog),
        "top_per_shot": top,
        "minimum_reliable_score": min_score,
        "shots": output,
    }


def _sequence_context(plan: dict[str, Any], index: int) -> dict[str, Any]:
    """Keep only the neighboring facts needed to judge a shot handoff."""

    shots = plan["shots"]
    current = shots[index]
    previous = shots[index - 1] if index > 0 else None
    following = shots[index + 1] if index + 1 < len(shots) else None
    context = {
        "previous_id": str(previous["id"]) if previous else None,
        "previous_exit_object": previous.get("exit_object") if previous else None,
        "enter_object": current.get("enter_object"),
        "scene_family": current.get("scene_family"),
        "hero_action": current.get("hero_action"),
        "exit_object": current.get("exit_object"),
        "reuse_mode": current.get("reuse_mode"),
        "next_id": str(following["id"]) if following else None,
        "next_enter_object": following.get("enter_object") if following else None,
    }
    return {
        key: value
        for key, value in context.items()
        if value not in (None, "", [], {})
    }


def _selected_handoff_candidate(candidate: dict[str, Any]) -> dict[str, Any]:
    retained = (
        "slug",
        "title",
        "score",
        "matched",
        "why",
        "move",
        "editable_params",
        "composition_id",
        "implementation_commit",
        "role",
        "availability",
        "source_catalog",
        "required_files",
        "next_action",
    )
    return {field: candidate.get(field) for field in retained}


def _alternative_handoff_candidate(candidate: dict[str, Any]) -> dict[str, Any]:
    retained = ("slug", "title", "score", "role", "availability")
    return {field: candidate.get(field) for field in retained}


def build_handoff(
    plan: dict[str, Any], recommendations: dict[str, Any]
) -> dict[str, Any]:
    """Compress Top-N output without dropping the selected implementation contract."""

    if len(plan["shots"]) != len(recommendations["shots"]):
        raise ValueError("计划与推荐镜头数量不一致")

    shots: list[dict[str, Any]] = []
    for index, recommendation in enumerate(recommendations["shots"]):
        plan_shot = plan["shots"][index]
        if str(plan_shot["id"]) != str(recommendation["id"]):
            raise ValueError("计划与推荐镜头 ID 顺序不一致")
        candidates = recommendation["recommendations"]
        shots.append(
            {
                "id": str(plan_shot["id"]),
                "narration": plan_shot["narration"],
                "estimated_seconds": plan_shot["estimated_seconds"],
                "sequence_context": _sequence_context(plan, index),
                "selected": (
                    _selected_handoff_candidate(candidates[0])
                    if candidates
                    else None
                ),
                "alternatives": [
                    _alternative_handoff_candidate(candidate)
                    for candidate in candidates[1:]
                ],
                "next_action": recommendation["next_action"],
            }
        )

    return {
        "schemaVersion": HANDOFF_SCHEMA_VERSION,
        "title": recommendations.get("title", ""),
        "catalog_shots": recommendations["catalog_shots"],
        "catalog_executable_shots": recommendations["catalog_executable_shots"],
        "selection_policy": {
            "top_per_shot": recommendations["top_per_shot"],
            "minimum_reliable_score": recommendations["minimum_reliable_score"],
            "selected_detail": "full implementation contract",
            "alternative_detail": "slug title score role availability",
        },
        "sources": recommendations.get("sources", {}),
        "shots": shots,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("input", type=Path, help="compact shot-plan.json")
    parser.add_argument("--catalog", type=Path, required=True, help="shot-library catalog.json")
    parser.add_argument(
        "--a-roll-catalog",
        type=Path,
        help="optional video-catalog/A-roll/entries.json; only executable workbenches are merged",
    )
    parser.add_argument("--top", type=int, default=3)
    parser.add_argument("--min-score", type=float, default=MIN_RELIABLE_SCORE)
    parser.add_argument(
        "--index",
        type=Path,
        help="optional precomputed recommendation index; source hashes must match",
    )
    parser.add_argument(
        "--format",
        choices=("full", "handoff"),
        default="full",
        help="full keeps every Top-N detail; handoff keeps full detail only for the selected shot",
    )
    parser.add_argument("-o", "--output", type=Path)
    args = parser.parse_args()
    if not 1 <= args.top <= 10:
        raise SystemExit("--top 必须在 1–10")
    if args.min_score <= 0:
        raise SystemExit("--min-score 必须大于 0")

    plan = json.loads(args.input.read_text(encoding="utf-8"))
    errors = validate_plan(plan)
    if errors:
        raise SystemExit("计划校验失败:\n- " + "\n- ".join(errors))
    catalog_total = None
    if args.index:
        index = _load_index(args.index, args.catalog, args.a_roll_catalog)
        catalog = index["shots"]
        catalog_total = int(index["counts"]["catalogShots"])
    else:
        catalog = _load_catalog(args.catalog)
        if args.a_roll_catalog:
            catalog.extend(_load_a_roll_catalog(args.a_roll_catalog))
    result = recommend(plan, catalog, args.top, args.min_score, catalog_total)
    result["sources"] = {
        "catalog_sha256": _sha256_file(args.catalog),
        "a_roll_catalog_sha256": (
            _sha256_file(args.a_roll_catalog) if args.a_roll_catalog else None
        ),
        "recommendation_index_sha256": _sha256_file(args.index) if args.index else None,
    }
    payload = build_handoff(plan, result) if args.format == "handoff" else result
    output = json.dumps(payload, ensure_ascii=False, indent=2) + "\n"
    if args.output:
        args.output.write_text(output, encoding="utf-8")
    else:
        print(output, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
