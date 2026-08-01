import importlib.util
import json
import sys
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

    def test_transition_is_penalized_without_transition_intent(self):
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


if __name__ == "__main__":
    unittest.main()
