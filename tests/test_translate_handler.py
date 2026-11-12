"""Unit tests for src/translate_handler.py."""

from __future__ import annotations

import io
import os
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from common import EmptyDocumentError  # noqa: E402
from translate_handler import lambda_handler  # noqa: E402


class TestTranslateHandler(unittest.TestCase):
    def test_lambda_handler_translates_and_writes_intermediate(self) -> None:
        s3_mock = MagicMock()
        s3_mock.get_object.return_value = {
            "Body": io.BytesIO(b"Hello world.\n\nSecond paragraph.")
        }

        translate_mock = MagicMock()
        translate_mock.translate_text.side_effect = [
            {"TranslatedText": "Hola mundo.\n\n", "SourceLanguageCode": "en"},
            {"TranslatedText": "Segundo parrafo.", "SourceLanguageCode": "en"},
        ]

        event = {
            "detail": {
                "bucket": {"name": "doc-input-bucket"},
                "object": {"key": "es/welcome.txt", "size": 31},
            }
        }
        ctx = SimpleNamespace(aws_request_id="req-123")

        with patch.dict(
            os.environ,
            {
                "OUTPUT_BUCKET": "doc-output-bucket",
                "DEFAULT_SOURCE_LANGUAGE": "auto",
                "SUPPORTED_TARGET_LANGUAGES": "es,fr,de",
                "MAX_TRANSLATE_BYTES": "20",
            },
            clear=False,
        ):
            result = lambda_handler(
                event,
                ctx,
                s3_client=s3_mock,
                translate_client=translate_mock,
            )

        self.assertEqual(result["source_language"], "en")
        self.assertEqual(result["target_language"], "es")
        self.assertEqual(result["corrected_key"], "es/welcome_corrected.txt")
        self.assertEqual(result["intermediate_key"], "intermediate/req-123/es/welcome.txt")
        self.assertEqual(result["chunk_count"], 2)

        # Second chunk should lock onto detected 'en' instead of 'auto'.
        second_call_kwargs = translate_mock.translate_text.call_args_list[1].kwargs
        self.assertEqual(second_call_kwargs["SourceLanguageCode"], "en")

        put_kwargs = s3_mock.put_object.call_args.kwargs
        self.assertEqual(put_kwargs["Bucket"], "doc-output-bucket")
        self.assertEqual(put_kwargs["Key"], "intermediate/req-123/es/welcome.txt")
        self.assertEqual(put_kwargs["Body"], b"Hola mundo.\n\nSegundo parrafo.")

    def test_lambda_handler_rejects_zero_byte_object(self) -> None:
        event = {
            "detail": {
                "bucket": {"name": "doc-input-bucket"},
                "object": {"key": "es/empty.txt", "size": 0},
            }
        }
        with patch.dict(os.environ, {"OUTPUT_BUCKET": "doc-output-bucket"}, clear=False):
            with self.assertRaises(EmptyDocumentError):
                lambda_handler(event, s3_client=MagicMock(), translate_client=MagicMock())


if __name__ == "__main__":
    unittest.main()
