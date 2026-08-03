import importlib.util
import json
import sys
import tempfile
import unittest
from pathlib import Path


SKILL_DIR = Path(__file__).resolve().parents[1]
SCRIPT = SKILL_DIR / "scripts" / "recommend_shots.py"
sys.path.insert(0, str(SCRIPT.parent))
SPEC = importlib.util.spec_from_file_location("recommend_shots", SCRIPT)
MODULE = importlib.util.module_from_spec(SPEC)
assert SPEC and SPEC.loader
SPEC.loader.exec_module(MODULE)


class RecommendShotsTest(unittest.TestCase):
    def test_semantic_motion_fields_feed_the_matcher(self):
        plan_shot = {
            "id": "01",
            "narration": "证据从上一段接过来，变成一个可检查的结论。",
            "estimated_seconds": 6,
            "visual_thesis": "证据形成结论",
            "scene_family": "纸质证据工作台",
            "enter_object": "红色证据票据",
            "hero_action": "证据抽屉弹出并锁定",
            "exit_object": "盖章后的结论卡",
            "screen_text": ["证据", "结论"],
            "image_requirements": "一张证据卡",
            "motion": "抽屉进入后停住",
            "sfx": "纸片轻响",
        }

        _, terms, _ = MODULE._prepare_plan_shot(plan_shot)

        self.assertEqual(terms["证据抽屉"], 4.5)
        self.assertEqual(terms["纸质证据"], 2.5)
        self.assertEqual(terms["红色证据"], 1.5)
        self.assertEqual(terms["结论卡"], 1.5)

    def test_semantic_plan_routes_to_expected_shots(self):
        plan = json.loads(
            (SKILL_DIR / "tests" / "fixture-recommendation-plan.json").read_text(
                encoding="utf-8"
            )
        )
        catalog = MODULE._load_catalog(
            SKILL_DIR / "tests" / "fixture-shot-catalog.json"
        )

        result = MODULE.recommend(plan, catalog, top=2)

        expected = [
            "value-burn-double-exposure",
            "three-concept-progressive-list",
            "bottom-push-stack-wipe-transition",
            "bottom-right-radial-reveal",
        ]
        actual = [shot["recommendations"][0]["slug"] for shot in result["shots"]]
        self.assertEqual(actual, expected)
        self.assertEqual(result["catalog_shots"], 4)
        self.assertEqual(result["catalog_executable_shots"], 4)
        self.assertTrue(
            all(shot["recommendations"] for shot in result["shots"])
        )

    def test_transition_is_excluded_without_transition_intent(self):
        plan_shot = {
            "id": "01",
            "narration": "解释三个概念并汇总框架",
            "estimated_seconds": 6,
            "visual_thesis": "三个概念逐项出现",
            "image_requirements": "三张要点卡",
            "motion": "逐项进入并停住",
            "sfx": "纸片弹响",
        }
        catalog = MODULE._load_catalog(
            SKILL_DIR / "tests" / "fixture-shot-catalog.json"
        )
        result = MODULE.recommend({"title": "test", "shots": [plan_shot]}, catalog, top=4)
        self.assertEqual(
            result["shots"][0]["recommendations"][0]["slug"],
            "three-concept-progressive-list",
        )
        transition_slugs = {
            shot["slug"]
            for shot in catalog
            if shot.get("isTransition") or "转场" in (shot.get("purposes") or [])
        }
        recommended_slugs = {
            item["slug"] for item in result["shots"][0]["recommendations"]
        }
        self.assertTrue(transition_slugs.isdisjoint(recommended_slugs))

    def test_ignores_reference_only_and_weak_matches(self):
        plan_shot = {
            "id": "01",
            "narration": "天气不错，我们继续。",
            "estimated_seconds": 4,
            "visual_thesis": "平静地承接一句话",
            "image_requirements": "一张普通背景",
            "motion": "保持静止",
            "sfx": "无",
        }
        reference_only = {
            "slug": "reference-only",
            "title": "平静承接",
            "summary": "天气不错时用普通背景承接下一句话。",
            "purposes": ["承接"],
            "forms": ["静态背景"],
            "keywords": ["天气", "平静", "普通背景"],
            "recommendationStory": {
                "move": "静止",
                "reason": "语义完全相近，但没有可执行实现。",
            },
        }
        result = MODULE.recommend(
            {"title": "test", "shots": [plan_shot]},
            [reference_only],
            top=3,
        )

        self.assertEqual(result["catalog_shots"], 1)
        self.assertEqual(result["catalog_executable_shots"], 0)
        self.assertEqual(result["shots"][0]["recommendations"], [])
        self.assertIn("新镜头设计", result["shots"][0]["next_action"])

    def test_merges_executable_a_roll_workbench_without_treating_media_as_code(self):
        plan_shot = {
            "id": "01",
            "narration": "人物先讲核心判断，再让出空间展示四条证据，最后回到主讲人收束。",
            "estimated_seconds": 7,
            "visual_thesis": "专业科普人物口播与证据分屏",
            "image_requirements": "主讲正脸、右侧证据卡、人物回到主画面",
            "motion": "人物主画面进入，缩到一侧，证据逐项出现，再回到人物",
            "sfx": "纸片轻响",
        }
        b_roll = MODULE._load_catalog(
            SKILL_DIR / "tests" / "fixture-shot-catalog.json"
        )
        a_roll = MODULE._load_a_roll_catalog(
            SKILL_DIR / "tests" / "fixture-a-roll-catalog.json"
        )

        result = MODULE.recommend(
            {"title": "A-roll test", "shots": [plan_shot]},
            b_roll + a_roll,
            top=3,
        )

        first = result["shots"][0]["recommendations"][0]
        self.assertEqual(first["slug"], "a-roll-requirement-definition-editorial-layout")
        self.assertEqual(first["source_catalog"], "A-roll")
        self.assertEqual(first["role"], "a-roll-ready")
        self.assertEqual(first["availability"], "ready")
        self.assertEqual(first["required_files"], [])
        self.assertEqual(result["catalog_executable_shots"], 6)
        pending = next(
            item
            for item in result["shots"][0]["recommendations"]
            if item["slug"] == "a-roll-001-reference-portrait-replica"
        )
        self.assertEqual(pending["availability"], "template-ready")
        self.assertEqual(pending["required_files"], ["reference.mp4", "portrait.png"])

    def test_a_roll_requires_explicit_person_intent(self):
        plan_shot = {
            "id": "01",
            "narration": "口播解释四条证据如何形成最终判断。",
            "estimated_seconds": 6,
            "visual_thesis": "证据工作台逐项纠错",
            "scene_family": "纸质证据工作台",
            "enter_object": "错误标签",
            "hero_action": "四条证据依次锁定",
            "exit_object": "纠正后的结论卡",
            "image_requirements": "证据卡与状态标签",
            "motion": "卡片依次进入并停住",
        }
        a_roll_catalog = MODULE._load_a_roll_catalog(
            SKILL_DIR / "tests" / "fixture-a-roll-catalog.json"
        )

        for candidate in a_roll_catalog:
            score, matched = MODULE._score_shot(plan_shot, candidate)
            self.assertEqual(score, 0.0)
            self.assertEqual(matched, [])

    def test_ignores_a_roll_entry_without_implementation_commit(self):
        fixture = json.loads(
            (SKILL_DIR / "tests" / "fixture-a-roll-catalog.json").read_text(
                encoding="utf-8"
            )
        )
        fixture["entries"] = []
        fixture["pendingInputs"][0]["workbench"].pop("implementationCommit")
        with tempfile.TemporaryDirectory() as directory:
            fixture_path = Path(directory) / "a-roll.json"
            fixture_path.write_text(
                json.dumps(fixture, ensure_ascii=False), encoding="utf-8"
            )
            self.assertEqual(MODULE._load_a_roll_catalog(fixture_path), [])

    def test_index_matches_direct_results_and_rejects_stale_sources(self):
        plan = json.loads(
            (SKILL_DIR / "tests" / "fixture-recommendation-plan.json").read_text(
                encoding="utf-8"
            )
        )
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            catalog_path = root / "catalog.json"
            a_roll_path = root / "a-roll.json"
            index_path = root / "index.json"
            catalog_path.write_text(
                (SKILL_DIR / "tests" / "fixture-shot-catalog.json").read_text(
                    encoding="utf-8"
                ),
                encoding="utf-8",
            )
            a_roll_path.write_text(
                (SKILL_DIR / "tests" / "fixture-a-roll-catalog.json").read_text(
                    encoding="utf-8"
                ),
                encoding="utf-8",
            )

            direct_catalog = MODULE._load_catalog(catalog_path)
            direct_catalog.extend(MODULE._load_a_roll_catalog(a_roll_path))
            direct = MODULE.recommend(plan, direct_catalog, top=2)

            payload = MODULE.build_index(catalog_path, a_roll_path)
            index_path.write_text(
                json.dumps(payload, ensure_ascii=False), encoding="utf-8"
            )
            loaded = MODULE._load_index(index_path, catalog_path, a_roll_path)
            indexed = MODULE.recommend(
                plan,
                loaded["shots"],
                top=2,
                catalog_total=loaded["counts"]["catalogShots"],
            )
            self.assertEqual(indexed, direct)

            changed = json.loads(catalog_path.read_text(encoding="utf-8"))
            changed["shots"][0]["title"] += " 已更新"
            catalog_path.write_text(
                json.dumps(changed, ensure_ascii=False), encoding="utf-8"
            )
            with self.assertRaisesRegex(SystemExit, "索引已过期"):
                MODULE._load_index(index_path, catalog_path, a_roll_path)

    def test_handoff_keeps_selected_contract_and_minimizes_alternatives(self):
        plan = json.loads(
            (SKILL_DIR / "tests" / "fixture-recommendation-plan.json").read_text(
                encoding="utf-8"
            )
        )
        for index, shot in enumerate(plan["shots"]):
            shot["visual_thesis"] = f"{shot['visual_thesis']} 章节转场"
            shot["scene_family"] = "纸艺章节系统"
            shot["hero_action"] = f"第 {index + 1} 个主动作"
            shot["enter_object"] = "上一镜交接物" if index else "开场纸片"
            shot["exit_object"] = f"交接物 {index + 1}"
            shot["reuse_mode"] = "reuse-code"

        catalog = MODULE._load_catalog(
            SKILL_DIR / "tests" / "fixture-shot-catalog.json"
        )
        recommendations = MODULE.recommend(plan, catalog, top=3)
        recommendations["sources"] = {"recommendation_index_sha256": "abc123"}
        handoff = MODULE.build_handoff(plan, recommendations)

        self.assertEqual(handoff["schemaVersion"], "vox-shot-handoff.v1")
        self.assertEqual(
            handoff["shots"][1]["sequence_context"]["previous_exit_object"],
            "交接物 1",
        )
        self.assertEqual(
            handoff["shots"][1]["sequence_context"]["next_enter_object"],
            "上一镜交接物",
        )
        selected = handoff["shots"][0]["selected"]
        self.assertIn("composition_id", selected)
        self.assertIn("implementation_commit", selected)
        self.assertIn("editable_params", selected)
        self.assertIn("why", selected)
        self.assertNotIn("why", handoff["shots"][0]["alternatives"][0])
        self.assertNotIn("editable_params", handoff["shots"][0]["alternatives"][0])

        full_size = len(json.dumps(plan, ensure_ascii=False)) + len(
            json.dumps(recommendations, ensure_ascii=False)
        )
        handoff_size = len(json.dumps(handoff, ensure_ascii=False))
        self.assertLess(handoff_size, full_size * 0.8)


if __name__ == "__main__":
    unittest.main()
