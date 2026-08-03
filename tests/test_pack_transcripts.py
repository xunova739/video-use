import json
import tempfile
import unittest
from pathlib import Path

from helpers.pack_transcripts import pack_one_file, transcript_json_files


class TranscriptDiscoveryTests(unittest.TestCase):
    def test_ignores_macos_appledouble_sidecars(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            transcripts_dir = Path(temp_dir)
            transcript = transcripts_dir / "take-01.json"
            transcript.write_text(
                json.dumps(
                    {
                        "provider": "doubao",
                        "utterances": [
                            {
                                "text": "这是有效转写。",
                                "start_time": 0,
                                "end_time": 1200,
                            }
                        ],
                    },
                    ensure_ascii=False,
                ),
                encoding="utf-8",
            )
            (transcripts_dir / "._take-01.json").write_bytes(
                b"\x00\x05\x16\x07AppleDouble\xb0"
            )

            discovered = transcript_json_files(transcripts_dir)

            self.assertEqual(discovered, [transcript])
            name, duration, phrases = pack_one_file(discovered[0], 0.5)
            self.assertEqual(name, "take-01")
            self.assertAlmostEqual(duration, 1.2)
            self.assertEqual(phrases[0]["text"], "这是有效转写。")


if __name__ == "__main__":
    unittest.main()
