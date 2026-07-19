from __future__ import annotations

import hashlib
import json
import sys
import tempfile
import unittest
from pathlib import Path


SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))

from _common import normalize_spoken_text, sha256_file, spoken_content_units  # noqa: E402
from import_transcript import build_ledger  # noqa: E402
from locate_quote import locate  # noqa: E402
from validate_paper_edit import validate  # noqa: E402


class ImportTranscriptTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tempdir = tempfile.TemporaryDirectory()
        self.root = Path(self.tempdir.name)

    def tearDown(self) -> None:
        self.tempdir.cleanup()

    def write(self, name: str, content: str) -> Path:
        path = self.root / name
        path.write_text(content, encoding="utf-8")
        return path

    def test_srt_preserves_cues_speaker_and_segment_timing(self) -> None:
        path = self.write(
            "sample.srt",
            "1\n00:00:01,000 --> 00:00:03,500\n嘉宾：我当时很害怕。\n\n"
            "2\n00:00:04,000 --> 00:00:06,000\n后来我决定试一次。\n",
        )
        ledger = build_ledger(path)
        self.assertEqual(ledger["source"]["timing_granularity"], "segment")
        self.assertTrue(ledger["source"]["locate_ready"])
        self.assertFalse(ledger["source"]["auto_cut_ready"])
        self.assertEqual(ledger["segments"][0]["speaker"], "嘉宾")
        self.assertEqual(ledger["segments"][0]["text"], "我当时很害怕。")
        self.assertEqual(ledger["segments"][0]["source_ref"], "1")

    def test_vtt_voice_tag_preserves_speaker(self) -> None:
        path = self.write(
            "sample.vtt",
            "WEBVTT\n\n00:00:01.000 --> 00:00:03.000\n<v Alice>Hello there.</v>\n",
        )
        ledger = build_ledger(path)
        self.assertEqual(ledger["segments"][0]["speaker"], "Alice")
        self.assertEqual(ledger["segments"][0]["text"], "Hello there.")

    def test_multi_voice_vtt_cue_is_rejected(self) -> None:
        path = self.write(
            "multi.vtt",
            "WEBVTT\n\n00:00:01.000 --> 00:00:03.000\n<v Alice>Hello.</v> <v Bob>Hi.</v>\n",
        )
        with self.assertRaises(ValueError):
            build_ledger(path)

    def test_colon_labeled_multi_speaker_cue_is_rejected(self) -> None:
        path = self.write(
            "multi-speaker.srt",
            "1\n00:00:01,000 --> 00:00:03,000\nAlice: Hello.\nBob: Hi.\n",
        )
        with self.assertRaises(ValueError):
            build_ledger(path)

    def test_timed_markdown_infers_next_start_as_end(self) -> None:
        path = self.write(
            "sample.md",
            "[00:01.000] 访谈者：为什么？\n[00:03.500-00:05.000] 嘉宾：因为我想改变。\n",
        )
        ledger = build_ledger(path)
        self.assertEqual(ledger["segments"][0]["end"], 3.5)
        self.assertEqual(ledger["segments"][1]["speaker"], "嘉宾")

    def test_timed_markdown_accepts_body_on_following_lines(self) -> None:
        path = self.write(
            "blocks.md",
            "[00:01.000-00:04.000]\n嘉宾：第一行，\n第二行。\n\n[00:05.000-00:06.000] 结束。\n",
        )
        ledger = build_ledger(path)
        self.assertEqual(ledger["segments"][0]["speaker"], "嘉宾")
        self.assertEqual(ledger["segments"][0]["text"], "第一行，\n第二行。")

    def test_mixed_markdown_does_not_assign_time_to_untimed_paragraph(self) -> None:
        path = self.write(
            "mixed.md",
            "[00:01.000-00:02.000] 嘉宾：有时间。\n\n嘉宾：这段没有时间码。\n",
        )
        ledger = build_ledger(path)
        self.assertEqual(len(ledger["segments"]), 2)
        self.assertIsNone(ledger["segments"][1]["start"])
        self.assertEqual(ledger["source"]["timing_granularity"], "mixed")
        self.assertFalse(ledger["source"]["locate_ready"])

    def test_plain_markdown_skips_heading_and_never_invents_timing(self) -> None:
        path = self.write("plain.md", "# 编辑备注\n\n嘉宾：这是第一段。\n\n这是第二段。\n")
        ledger = build_ledger(path)
        self.assertEqual(len(ledger["segments"]), 2)
        self.assertEqual(ledger["source"]["timing_granularity"], "none")
        self.assertTrue(ledger["source"]["paper_edit_ready"])
        self.assertFalse(ledger["source"]["locate_ready"])
        self.assertIn("no_segment_timing_content_planning_only", ledger["summary"]["warnings"])

    def test_asr_segment_timing_is_not_claimed_as_word_timing(self) -> None:
        path = self.write(
            "asr.json",
            json.dumps({"segments": [{"start": 1.2, "end": 2.8, "text": "只有句段时间。"}]}),
        )
        ledger = build_ledger(path, declared_source="asr")
        self.assertEqual(ledger["source"]["timing_granularity"], "segment")
        self.assertEqual(ledger["source"]["verification_status"], "asr_unverified")
        self.assertIn("asr_has_no_verified_word_timing", ledger["summary"]["warnings"])

    def test_asr_word_timing_requires_human_approval_for_auto_cut(self) -> None:
        payload = {
            "segments": [
                {
                    "start": 0.0,
                    "end": 1.0,
                    "text": "我愿意",
                    "words": [
                        {"word": "我", "start": 0.0, "end": 0.2},
                        {"word": "愿意", "start": 0.2, "end": 1.0},
                    ],
                }
            ]
        }
        path = self.write("words.json", json.dumps(payload, ensure_ascii=False))
        unverified = build_ledger(path, declared_source="asr")
        approved = build_ledger(
            path,
            declared_source="human-approved",
            approved_by="test-user",
            media_alignment="verified",
        )
        self.assertEqual(unverified["source"]["timing_granularity"], "word")
        self.assertFalse(unverified["source"]["auto_cut_ready"])
        self.assertTrue(approved["source"]["auto_cut_candidate_ready"])
        self.assertFalse(approved["source"]["auto_cut_ready"])

    def test_partial_or_reversed_word_timing_is_not_promoted(self) -> None:
        payload = {
            "segments": [
                {
                    "start": 0.0,
                    "end": 2.0,
                    "text": "甲乙",
                    "words": [
                        {"word": "甲", "start": 0.0, "end": 1.0},
                        {"word": "乙", "start": 0.8, "end": 0.7},
                    ],
                }
            ]
        }
        path = self.write("bad-words.json", json.dumps(payload, ensure_ascii=False))
        ledger = build_ledger(
            path,
            declared_source="human-approved",
            approved_by="test-user",
            media_alignment="verified",
        )
        self.assertEqual(ledger["source"]["timing_granularity"], "segment")
        self.assertFalse(ledger["source"]["auto_cut_ready"])

    def test_incomplete_word_coverage_and_out_of_bounds_timing_are_not_promoted(self) -> None:
        payload = {
            "segments": [
                {
                    "start": 1.0,
                    "end": 2.0,
                    "text": "甲乙",
                    "words": [{"word": "甲", "start": 0.5, "end": 1.5}],
                }
            ]
        }
        path = self.write("incomplete-words.json", json.dumps(payload, ensure_ascii=False))
        ledger = build_ledger(
            path,
            declared_source="human-approved",
            approved_by="test-user",
            media_alignment="verified",
        )
        self.assertEqual(ledger["source"]["timing_granularity"], "segment")
        self.assertFalse(ledger["source"]["auto_cut_ready"])
        self.assertTrue(
            any("incomplete_word_text_coverage" in warning for warning in ledger["summary"]["warnings"])
        )

    def test_top_level_words_can_supply_segment_bounds(self) -> None:
        payload = {
            "words": [
                {"word": "可以", "start": 0.0, "end": 0.5},
                {"word": "开始", "start": 0.5, "end": 1.0},
            ]
        }
        path = self.write("top-words.json", json.dumps(payload, ensure_ascii=False))
        ledger = build_ledger(path, declared_source="asr")
        self.assertEqual(ledger["source"]["timing_granularity"], "word")
        self.assertEqual(ledger["segments"][0]["start"], 0.0)
        self.assertEqual(ledger["segments"][0]["end"], 1.0)

    def test_human_approved_source_requires_approval_identity(self) -> None:
        path = self.write("approved.md", "这是一句人工确认文字。")
        with self.assertRaises(ValueError):
            build_ledger(path, declared_source="human-approved")

    def test_unknown_asr_json_is_rejected(self) -> None:
        path = self.write("unknown.json", json.dumps({"mystery": {"copy": "不能猜"}}, ensure_ascii=False))
        with self.assertRaises(ValueError):
            build_ledger(path)

    def test_text_normalization_never_folds_case_or_numeric_punctuation(self) -> None:
        self.assertNotEqual(normalize_spoken_text("A"), normalize_spoken_text("a"))
        self.assertNotEqual(normalize_spoken_text("1.5"), normalize_spoken_text("15"))
        self.assertEqual(normalize_spoken_text("我，愿意。"), normalize_spoken_text("我愿意"))

    def test_spoken_content_units_count_han_english_and_numbers(self) -> None:
        result = spoken_content_units("我用 AI 做了 2 个 project。")
        self.assertEqual(result["han_characters"], 5)
        self.assertEqual(result["english_number_tokens"], 3)
        self.assertEqual(result["content_units"], 8)


class PaperEditValidationTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tempdir = tempfile.TemporaryDirectory()
        self.root = Path(self.tempdir.name)
        source = self.root / "source.srt"
        source.write_text(
            "1\n00:00:01,000 --> 00:00:03,000\n嘉宾：我曾经非常害怕。\n\n"
            "2\n00:00:04,000 --> 00:00:06,500\n嘉宾：后来我还是决定试一次。\n",
            encoding="utf-8",
        )
        self.ledger = build_ledger(source, declared_source="provided")
        self.ledger_path = self.root / "source_ledger.json"
        self.ledger_path.write_text(json.dumps(self.ledger, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    def tearDown(self) -> None:
        self.tempdir.cleanup()

    def edit(self, *, join: bool = True, changed_text: bool = False) -> dict:
        first, second = self.ledger["segments"]
        paper_edit = {
            "schema": "interview_paper_edit.v1",
            "source": {
                "ledger_sha256": sha256_file(self.ledger_path),
                "original_sha256": self.ledger["source"]["sha256"],
            },
            "topic": {
                "title": "害怕之后仍然行动",
                "soul_questions": {
                    "audience": "正在犹豫的人",
                    "message": "害怕不等于不能行动",
                    "intended_impact": "让人愿意迈出一步",
                    "opposition": "必须等到不害怕才能行动的误区",
                },
            },
            "sequence": [
                {
                    "id": "clip-001",
                    "kind": "spoken_span",
                    "source_ref": {
                        "segment_id": first["id"],
                        "segment_text_sha256": first["source_text_sha256"],
                        "start_char": 0,
                        "end_char": len(first["text"]),
                    },
                    "compiled_source_text": "我其实一点也不害怕。" if changed_text else first["text"],
                    "purpose": "hook",
                },
                {
                    "id": "clip-002",
                    "kind": "spoken_span",
                    "source_ref": {
                        "segment_id": second["id"],
                        "segment_text_sha256": second["source_text_sha256"],
                        "start_char": 0,
                        "end_char": len(second["text"]),
                    },
                    "compiled_source_text": second["text"],
                    "purpose": "turn",
                },
            ],
            "joins": [],
            "editorial_overlay": [{"type": "title", "text": "害怕也可以行动"}],
        }
        if join:
            paper_edit["joins"].append(
                {
                    "after_clip_id": "clip-001",
                    "before_clip_id": "clip-002",
                    "join_type": "same_answer_cut",
                    "visible_cut_required": True,
                    "meaning_shift_review": "approved",
                }
            )
        return paper_edit

    def validate_edit(self, edit: dict) -> dict:
        edit_path = self.root / "paper_edit.json"
        edit_path.write_text(json.dumps(edit, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        return validate(self.ledger_path, edit_path)

    def test_valid_reordered_spans_pass_with_explicit_join(self) -> None:
        report = self.validate_edit(self.edit())
        self.assertEqual(report["summary"]["verdict"], "pass")
        self.assertEqual(report["summary"]["error_count"], 0)
        self.assertEqual(report["compiled_sequence"][0]["compiled_source_text"], "我曾经非常害怕。")
        self.assertTrue(report["readiness"]["locate_ready"])
        self.assertFalse(report["readiness"]["auto_cut_ready"])
        estimate = report["summary"]["spoken_unit_estimate"]
        self.assertEqual(estimate["status"], "rough_budget_only")
        self.assertGreater(estimate["content_units"], 0)

    def test_invented_or_changed_words_fail(self) -> None:
        report = self.validate_edit(self.edit(changed_text=True))
        self.assertEqual(report["summary"]["verdict"], "fail")
        self.assertIn("changed_text", {item["code"] for item in report["findings"]})

    def test_discontinuous_spans_require_join(self) -> None:
        report = self.validate_edit(self.edit(join=False))
        self.assertEqual(report["summary"]["verdict"], "fail")
        self.assertIn("undeclared_join", {item["code"] for item in report["findings"]})

    def test_locator_returns_stable_range_and_segment_hash(self) -> None:
        matches = locate(self.ledger, "我曾经，非常害怕")
        self.assertEqual(len(matches), 1)
        self.assertEqual(matches[0]["compiled_source_text"], "我曾经非常害怕")
        self.assertEqual(matches[0]["segment_text_sha256"], self.ledger["segments"][0]["source_text_sha256"])

    def test_partial_segment_without_word_anchors_does_not_invent_precise_time(self) -> None:
        edit = self.edit()
        first_clip = edit["sequence"][0]
        first_clip["source_ref"]["end_char"] -= 1
        first_clip["compiled_source_text"] = first_clip["compiled_source_text"][:-1]
        report = self.validate_edit(edit)
        self.assertEqual(report["summary"]["verdict"], "pass")
        self.assertEqual(report["compiled_sequence"][0]["timing_precision"], "segment_partial_unlocated")
        self.assertIsNone(report["compiled_sequence"][0]["content_start"])
        self.assertFalse(report["readiness"]["locate_ready"])

    def test_auto_cut_requires_word_anchors_on_every_clip(self) -> None:
        asr_path = self.root / "word-level.json"
        asr_path.write_text(
            json.dumps(
                {
                    "segments": [
                        {
                            "start": 0.0,
                            "end": 1.0,
                            "text": "我愿意",
                            "words": [
                                {"word": "我", "start": 0.0, "end": 0.2},
                                {"word": "愿意", "start": 0.2, "end": 1.0},
                            ],
                        }
                    ]
                },
                ensure_ascii=False,
            ),
            encoding="utf-8",
        )
        ledger = build_ledger(
            asr_path,
            declared_source="human-approved",
            approved_by="test-user",
            media_alignment="verified",
        )
        ledger_path = self.root / "word-ledger.json"
        ledger_path.write_text(json.dumps(ledger, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        segment = ledger["segments"][0]
        base_ref = {
            "segment_id": segment["id"],
            "segment_text_sha256": segment["source_text_sha256"],
            "start_char": 0,
            "end_char": len(segment["text"]),
        }
        edit = {
            "schema": "interview_paper_edit.v1",
            "source": {
                "ledger_sha256": sha256_file(ledger_path),
                "original_sha256": ledger["source"]["sha256"],
            },
            "sequence": [
                {
                    "id": "clip-001",
                    "kind": "spoken_span",
                    "source_ref": dict(base_ref),
                    "compiled_source_text": segment["text"],
                }
            ],
            "joins": [],
        }
        edit_path = self.root / "word-edit.json"
        edit_path.write_text(json.dumps(edit, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        without_word_anchors = validate(ledger_path, edit_path)
        self.assertFalse(without_word_anchors["readiness"]["auto_cut_ready"])
        edit["sequence"][0]["source_ref"].update(
            {"start_word_id": segment["word_ids"][0], "end_word_id": segment["word_ids"][-1]}
        )
        edit_path.write_text(json.dumps(edit, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        with_word_anchors = validate(ledger_path, edit_path)
        self.assertFalse(with_word_anchors["readiness"]["auto_cut_ready"])
        edit["approval"] = {
            "topic_status": "approved",
            "paper_edit_status": "approved",
            "approved_by": "test-user",
        }
        edit_path.write_text(json.dumps(edit, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        with_word_anchors = validate(ledger_path, edit_path)
        self.assertTrue(with_word_anchors["readiness"]["auto_cut_candidate_ready"])
        self.assertFalse(with_word_anchors["readiness"]["auto_cut_ready"])
        self.assertTrue(with_word_anchors["readiness"]["external_approval_required"])
        edit["sequence"][0]["source_ref"].update(
            {"start_word_id": segment["word_ids"][0], "end_word_id": segment["word_ids"][0]}
        )
        edit_path.write_text(json.dumps(edit, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        mismatched_word_anchor = validate(ledger_path, edit_path)
        self.assertEqual(mismatched_word_anchor["summary"]["verdict"], "fail")
        self.assertIn("invalid_word_anchor", {item["code"] for item in mismatched_word_anchor["findings"]})

    def test_pending_same_answer_join_requires_human_review(self) -> None:
        edit = self.edit()
        edit["joins"][0]["meaning_shift_review"] = "pending"
        report = self.validate_edit(edit)
        self.assertEqual(report["summary"]["verdict"], "human_review")

    def test_duplicate_clip_ids_and_free_spoken_fields_fail(self) -> None:
        edit = self.edit()
        edit["sequence"][1]["id"] = "clip-001"
        edit["sequence"][0]["text"] = "伪造旁白"
        report = self.validate_edit(edit)
        codes = {item["code"] for item in report["findings"]}
        self.assertIn("duplicate_clip_id", codes)
        self.assertIn("unknown_clip_fields", codes)

    def test_ledger_text_must_match_fresh_import_of_original(self) -> None:
        edit = self.edit()
        self.ledger["segments"][0]["text"] = "伪造内容"
        self.ledger["segments"][0]["source_text_sha256"] = hashlib.sha256(
            "伪造内容".encode("utf-8")
        ).hexdigest()
        self.ledger_path.write_text(json.dumps(self.ledger, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        edit["source"]["ledger_sha256"] = sha256_file(self.ledger_path)
        edit["sequence"][0]["source_ref"].update(
            {
                "segment_text_sha256": self.ledger["segments"][0]["source_text_sha256"],
                "end_char": len("伪造内容"),
            }
        )
        edit["sequence"][0]["compiled_source_text"] = "伪造内容"
        report = self.validate_edit(edit)
        self.assertIn("ledger_source_content_mismatch", {item["code"] for item in report["findings"]})

    def test_ledger_speaker_and_timing_must_match_fresh_import(self) -> None:
        edit = self.edit()
        self.ledger["segments"][0]["speaker"] = "伪造说话人"
        self.ledger["segments"][0]["start"] = 99.0
        self.ledger_path.write_text(json.dumps(self.ledger, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        edit["source"]["ledger_sha256"] = sha256_file(self.ledger_path)
        report = self.validate_edit(edit)
        self.assertIn("ledger_source_content_mismatch", {item["code"] for item in report["findings"]})

    def test_source_ledger_change_invalidates_old_edit(self) -> None:
        edit = self.edit()
        self.ledger_path.write_text("{}\n", encoding="utf-8")
        report = self.validate_edit(edit)
        self.assertIn("stale_source", {item["code"] for item in report["findings"]})


if __name__ == "__main__":
    unittest.main()
