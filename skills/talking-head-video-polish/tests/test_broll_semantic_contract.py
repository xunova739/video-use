import json
from pathlib import Path
import unittest


SKILL_ROOT = Path(__file__).resolve().parents[1]


class BrollSemanticContractTests(unittest.TestCase):
    def test_rule_exposes_required_contract_and_decisions(self):
        rule = (SKILL_ROOT / "rules" / "broll-semantic-contract.md").read_text()

        for field in (
            "spoken_claim",
            "must_convey",
            "broll_function",
            "deletion_cost",
            "asset_source",
            "asset_status",
            "rights_status",
            "fallback",
            "delete_if_missing",
            "forbidden_misread",
            "viewer_answer",
        ):
            self.assertIn(field, rule)

        for decision in ("KEEP", "SIMPLIFY", "REPLACE", "DELETE"):
            self.assertIn(decision, rule)

    def test_entrypoints_route_broll_through_semantic_contract(self):
        skill = (SKILL_ROOT / "SKILL.md").read_text()
        assembly = (SKILL_ROOT / "rules" / "long-video-assembly.md").read_text()
        editorial = (
            SKILL_ROOT / "references" / "editorial-shot-language.md"
        ).read_text()

        self.assertIn("rules/broll-semantic-contract.md", skill)
        self.assertIn("镜头语义合同 + 删除测试", skill)
        self.assertIn("broll-semantic-contract.md", assembly)
        self.assertIn("broll-semantic-contract.md", editorial)
        self.assertIn("from_state / shared_object / to_state / sound_cause", editorial)
        self.assertIn("证据身份是阻断门槛", skill)
        self.assertIn("不得为了转场顺滑而发明", skill)
        self.assertIn("不得为计数器、仪表盘或动画虚构过渡分数", skill)

    def test_preproduction_visual_readiness_is_routed_and_templated(self):
        skill = (SKILL_ROOT / "SKILL.md").read_text()
        readiness = (
            SKILL_ROOT / "rules" / "preproduction-visual-readiness.md"
        ).read_text()
        template = (
            SKILL_ROOT
            / "assets"
            / "templates"
            / "preproduction-visual-readiness.md"
        ).read_text()

        self.assertIn("rules/preproduction-visual-readiness.md", skill)
        self.assertIn("assets/templates/preproduction-visual-readiness.md", skill)
        self.assertIn("NEED_RECORD", readiness)
        self.assertIn("NEED_FIND", readiness)
        self.assertIn("CAN_GENERATE", readiness)
        self.assertIn("BLOCKED", readiness)
        self.assertIn("action-result", readiness)
        self.assertIn("自有真源", readiness)
        self.assertIn("不按每个句号逐句配图", readiness)
        self.assertIn("reference-only / pending", readiness)
        self.assertIn("GO / NO-GO", template)
        self.assertIn("asset-manifest.json", template)
        self.assertIn("就不得标为 `READY`", template)
        self.assertIn("reference-only / pending", template)

    def test_broll_evals_cover_deletion_evidence_and_transition(self):
        data = json.loads((SKILL_ROOT / "evals" / "evals.json").read_text())
        evals = {item["id"]: item for item in data["evals"]}

        self.assertEqual(len(evals), len(data["evals"]))
        for eval_id in (31, 32, 33, 34, 35, 36):
            self.assertIn(eval_id, evals)
            self.assertGreaterEqual(len(evals[eval_id]["expectations"]), 3)

        self.assertIn("谁该观望", evals[33]["prompt"])
        self.assertIn("还没拍", evals[34]["prompt"])
        self.assertIn("实验录屏找不到", evals[35]["prompt"])
        self.assertIn("每句话都配一张AI图", evals[36]["prompt"])


if __name__ == "__main__":
    unittest.main()
