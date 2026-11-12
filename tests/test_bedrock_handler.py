"""Unit tests for src/bedrock_handler.py."""

from __future__ import annotations

import io
import os
import sys
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from bedrock_handler import lambda_handler, parse_bedrock_response  # noqa: E402


class TestBedrockHandler(unittest.TestCase):
    def test_parse_bedrock_response_extracts_xml_sections(self) -> None:
        raw = (
            "<corrected_translation>\n"
            "Estimado cliente, gracias por contactarnos.\n"
            "</corrected_translation>\n"
            "<review_notes>\n"
            "Adjusted greeting to formal register.\n"
            "</review_notes>"
        )
        corrected, notes = parse_bedrock_response(raw)
        self.assertEqual(corrected, "Estimado cliente, gracias por contactarnos.")
        self.assertEqual(notes, "Adjusted greeting to formal register.")

    def test_lambda_handler_standardizes_writes_corrected_and_cleans_intermediate(self) -> None:
        s3_mock = MagicMock()
        s3_mock.get_object.side_effect = [
            {"Body": io.BytesIO(b"Dear customer, thanks for reaching out.")},
            {"Body": io.BytesIO(b"Querido cliente, gracias por comunicarte.")},
        ]

        bedrock_mock = MagicMock()
        bedrock_mock.converse.return_value = {
            "output": {
                "message": {
                    "content": [
                        {
                            "text": (
                                "<corrected_translation>\n"
                                "Estimado cliente, gracias por ponerse en contacto con nosotros.\n"
                                "</corrected_translation>\n"
                                "<review_notes>\n"
                                "Elevated tone to formal enterprise Spanish.\n"
                                "</review_notes>"
                            )
                        }
                    ]
                }
            },
            "usage": {"inputTokens": 120, "outputTokens": 45, "totalTokens": 165},
        }

        event = {
            "source_bucket": "doc-input-bucket",
            "source_key": "es/welcome.txt",
            "intermediate_bucket": "doc-output-bucket",
            "intermediate_key": "intermediate/req-123/es/welcome.txt",
            "output_bucket": "doc-output-bucket",
            "corrected_key": "es/welcome_corrected.txt",
            "source_language": "en",
            "target_language": "es",
            "extension": ".txt",
        }

        with patch.dict(
            os.environ,
            {
                "BEDROCK_MODEL_ID": "us.anthropic.claude-3-5-sonnet-20241022-v2:0",
                "BRAND_TONE": "formal enterprise",
                "DOMAIN_CONTEXT": "customer support",
                "DELETE_INTERMEDIATE_ON_SUCCESS": "true",
            },
            clear=False,
        ):
            result = lambda_handler(
                event,
                s3_client=s3_mock,
                bedrock_client=bedrock_mock,
            )

        self.assertEqual(result["status"], "SUCCEEDED")
        self.assertEqual(result["output_key"], "es/welcome_corrected.txt")
        self.assertEqual(result["output_s3_uri"], "s3://doc-output-bucket/es/welcome_corrected.txt")
        self.assertEqual(result["token_usage"]["total_tokens"], 165)

        put_kwargs = s3_mock.put_object.call_args.kwargs
        self.assertEqual(put_kwargs["Bucket"], "doc-output-bucket")
        self.assertEqual(put_kwargs["Key"], "es/welcome_corrected.txt")
        self.assertIn(b"Estimado cliente", put_kwargs["Body"])

        s3_mock.delete_object.assert_called_once_with(
            Bucket="doc-output-bucket",
            Key="intermediate/req-123/es/welcome.txt",
        )


if __name__ == "__main__":
    unittest.main()
