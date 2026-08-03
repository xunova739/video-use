import json
import tempfile
import unittest
from pathlib import Path

from helpers.transcribe import (
    SOURCE_METADATA_KEY,
    source_fingerprint,
    transcript_cache_matches_source,
)


class TranscriptCacheTests(unittest.TestCase):
    def test_cache_requires_exact_source_hash(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            source = root / "take.mov"
            transcript = root / "take.json"
            source.write_bytes(b"first source bytes")
            transcript.write_text(
                json.dumps({SOURCE_METADATA_KEY: source_fingerprint(source)}),
                encoding="utf-8",
            )

            self.assertTrue(transcript_cache_matches_source(transcript, source))

            source.write_bytes(b"other source bytes")

            self.assertFalse(transcript_cache_matches_source(transcript, source))

    def test_legacy_cache_without_fingerprint_is_stale(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            source = root / "take.mov"
            transcript = root / "take.json"
            source.write_bytes(b"source")
            transcript.write_text(json.dumps({"words": []}), encoding="utf-8")

            self.assertFalse(transcript_cache_matches_source(transcript, source))


if __name__ == "__main__":
    unittest.main()
