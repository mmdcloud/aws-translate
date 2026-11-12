"""Unit tests for src/common.py."""

from __future__ import annotations

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from common import (  # noqa: E402
    EmptyDocumentError,
    InvalidInputKeyError,
    UnsupportedFormatError,
    UnsupportedLanguageError,
    build_corrected_key,
    chunk_text_by_bytes,
    decode_document_bytes,
    extract_s3_event_location,
    parse_s3_key,
)


class TestCommon(unittest.TestCase):
    def test_extract_eventbridge_s3_location_decodes_key(self) -> None:
        event = {
            "detail": {
                "bucket": {"name": "my-input-bucket"},
                "object": {"key": "es/legal/my+contract%20v1.txt", "size": 128},
            }
        }
        bucket, key, size = extract_s3_event_location(event)
        self.assertEqual(bucket, "my-input-bucket")
        self.assertEqual(key, "es/legal/my contract v1.txt")
        self.assertEqual(size, 128)

    def test_parse_s3_key_single_target_folder(self) -> None:
        doc = parse_s3_key("input-bkt", "es/product/guide.md", default_source_language="auto")
        self.assertEqual(doc.source_language, "auto")
        self.assertEqual(doc.target_language, "es")
        self.assertEqual(doc.relative_path, "product/guide.md")
        self.assertEqual(doc.corrected_key, "es/product/guide_corrected.md")

    def test_parse_s3_key_source_and_target_folders(self) -> None:
        doc = parse_s3_key("input-bkt", "en/fr/release_notes.txt", default_source_language="auto")
        self.assertEqual(doc.source_language, "en")
        self.assertEqual(doc.target_language, "fr")
        self.assertEqual(doc.relative_path, "release_notes.txt")
        self.assertEqual(doc.corrected_key, "fr/release_notes_corrected.txt")

    def test_parse_s3_key_rejects_folder_marker(self) -> None:
        with self.assertRaises(InvalidInputKeyError):
            parse_s3_key("input-bkt", "es/")

    def test_parse_s3_key_rejects_unsupported_language(self) -> None:
        with self.assertRaises(UnsupportedLanguageError):
            parse_s3_key(
                "input-bkt",
                "zz/doc.txt",
                supported_target_languages=frozenset({"es", "fr"}),
            )

    def test_parse_s3_key_rejects_unsupported_extension(self) -> None:
        with self.assertRaises(UnsupportedFormatError):
            parse_s3_key("input-bkt", "es/archive.zip")

    def test_build_corrected_key_handles_subfolders(self) -> None:
        self.assertEqual(
            build_corrected_key("de", "2026/q4/memo.html"),
            "de/2026/q4/memo_corrected.html",
        )

    def test_chunk_text_by_bytes_respects_utf8_limit(self) -> None:
        # Multi-byte UTF-8 characters (3 bytes each in Japanese)
        paragraph = "あいうえお" * 20
        text = f"{paragraph}\n\n{paragraph}\n\n{paragraph}"
        chunks = chunk_text_by_bytes(text, max_bytes=120)
        self.assertGreater(len(chunks), 2)
        for chunk in chunks:
            self.assertLessEqual(len(chunk.encode("utf-8")), 120)
        self.assertEqual("".join(chunks), text)

    def test_decode_document_bytes_rejects_empty_or_binary(self) -> None:
        with self.assertRaises(EmptyDocumentError):
            decode_document_bytes(b"   \n\t ", "es/empty.txt")
        with self.assertRaises(UnsupportedFormatError):
            decode_document_bytes(b"\xff\xfe\x00\x01", "es/bad.txt")


if __name__ == "__main__":
    unittest.main()
