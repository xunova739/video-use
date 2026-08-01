import importlib.util
import json
import tempfile
import unittest
from pathlib import Path


SKILL_DIR = Path(__file__).resolve().parents[1]
SCRIPT = SKILL_DIR / "scripts" / "render_prompts.py"
SPEC = importlib.util.spec_from_file_location("render_prompts", SCRIPT)
assert SPEC and SPEC.loader
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


class RenderPromptsTest(unittest.TestCase):
    def setUp(self) -> None:
        fixture = SKILL_DIR / "tests" / "fixture-shot-plan.json"
        self.plan = json.loads(fixture.read_text(encoding="utf-8"))

    def test_valid_fixture_expands_locked_templates(self) -> None:
        self.assertEqual(MODULE.validate_plan(self.plan), [])
        output = MODULE.render(self.plan)
        self.assertIn("# 图像生成提示词", output)
        self.assertIn("禁止镜头剪辑、禁止新增文字", output)
        self.assertIn("仅保留音效设计，无背景音乐、无旁白配音。", output)
        self.assertIn("错误流程持续吞噬现金", output)

    def test_rejects_overlong_and_cut_language(self) -> None:
        self.plan["shots"][0]["estimated_seconds"] = 10.1
        self.plan["shots"][0]["motion"] = "切到另一个镜头"
        errors = MODULE.validate_plan(self.plan)
        self.assertTrue(any("0–10 秒" in error for error in errors))
        self.assertTrue(any("禁用词" in error for error in errors))

    def test_reference_file_is_the_single_template_source(self) -> None:
        reference = SKILL_DIR / "references" / "prompt-templates.md"
        with tempfile.TemporaryDirectory() as temp_dir:
            custom_reference = Path(temp_dir) / "prompt-templates.md"
            custom_reference.write_text(
                reference.read_text(encoding="utf-8").replace(
                    "复古印刷拼贴肌理", "测试专用纸艺肌理", 1
                ),
                encoding="utf-8",
            )
            output = MODULE.render(self.plan, custom_reference)
        self.assertIn("测试专用纸艺肌理", output)
        self.assertNotIn("复古印刷拼贴肌理", output)

    def test_rejects_reference_with_missing_placeholder(self) -> None:
        reference = SKILL_DIR / "references" / "prompt-templates.md"
        with tempfile.TemporaryDirectory() as temp_dir:
            invalid_reference = Path(temp_dir) / "prompt-templates.md"
            invalid_reference.write_text(
                reference.read_text(encoding="utf-8").replace("{{MOTION}}", "固定动作"),
                encoding="utf-8",
            )
            with self.assertRaisesRegex(ValueError, "MOTION"):
                MODULE.load_prompt_templates(invalid_reference)


if __name__ == "__main__":
    unittest.main()
