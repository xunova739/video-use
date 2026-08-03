from __future__ import annotations

import importlib.util
import json
import sys
import tempfile
import unittest
from pathlib import Path


SCRIPT = (
    Path(__file__).resolve().parents[1]
    / "scripts"
    / "tingwu_srt_bridge.py"
)
SPEC = importlib.util.spec_from_file_location("tingwu_srt_bridge", SCRIPT)
assert SPEC and SPEC.loader
bridge = importlib.util.module_from_spec(SPEC)
sys.modules[SPEC.name] = bridge
SPEC.loader.exec_module(bridge)


class TingwuSrtBridgeTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tempdir = tempfile.TemporaryDirectory()
        self.root = Path(self.tempdir.name)

    def tearDown(self) -> None:
        self.tempdir.cleanup()

    def write_srt(self, body: str) -> Path:
        path = self.root / "tingwu.srt"
        path.write_text(body, encoding="utf-8")
        return path

    def test_parse_multiline_and_normalize_indices(self) -> None:
        path = self.write_srt(
            "\ufeff7\n00:00:01,000 --> 00:00:02,500\n第一行\n第二行\n\n"
            "9\n00:00:03.000 --> 00:00:04.250\nNext AI\n"
        )
        cues = bridge.parse_srt(path)
        self.assertEqual([cue.index for cue in cues], [1, 2])
        self.assertEqual(cues[0].text, "第一行 第二行")
        self.assertEqual(cues[1].start, 3.0)

    def test_rejects_out_of_order_and_empty_text(self) -> None:
        out_of_order = self.write_srt(
            "1\n00:00:03,000 --> 00:00:04,000\n后\n\n"
            "2\n00:00:01,000 --> 00:00:02,000\n前\n"
        )
        with self.assertRaisesRegex(ValueError, "chronological"):
            bridge.parse_srt(out_of_order)

        empty = self.write_srt(
            "1\n00:00:01,000 --> 00:00:02,000\n"
        )
        with self.assertRaisesRegex(ValueError, "empty cue text"):
            bridge.parse_srt(empty)

    def test_comparison_flags_only_low_similarity_cues(self) -> None:
        path = self.write_srt(
            "1\n00:00:00,000 --> 00:00:02,000\n你好世界\n\n"
            "2\n00:00:02,000 --> 00:00:04,000\n镜头库\n"
        )
        asr = self.root / "local.json"
        asr.write_text(
            json.dumps(
                {
                    "words": [
                        {"text": "你好", "start": 0.1, "end": 0.8},
                        {"text": "世界", "start": 0.8, "end": 1.4},
                        {"text": "完全不同", "start": 2.2, "end": 3.2},
                    ]
                },
                ensure_ascii=False,
            ),
            encoding="utf-8",
        )
        result = bridge.compare_with_asr(
            bridge.parse_srt(path),
            asr,
            0.72,
        )
        self.assertEqual(result["covered_cues"], 2)
        self.assertFalse(result["rows"][0]["needs_review"])
        self.assertTrue(result["rows"][1]["needs_review"])

    def test_payload_never_claims_word_level_safety(self) -> None:
        path = self.write_srt(
            "1\n00:00:00,000 --> 00:00:01,000\n测试\n"
        )
        cues = bridge.parse_srt(path)
        payload = bridge.build_payload(
            path,
            cues,
            "https://tingwu.aliyun.com/doc/transcripts/example",
            None,
            None,
            [],
        )
        self.assertEqual(payload["timing_granularity"], "segment")
        self.assertFalse(payload["safe_for_word_level_cut"])
        self.assertEqual(payload["review_status"], "provider_unverified")


if __name__ == "__main__":
    unittest.main()
