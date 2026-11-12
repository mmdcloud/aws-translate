"""Step 1 Lambda: Parse S3 document location and generate base translation via Amazon Translate."""

from __future__ import annotations

import os
import uuid
from typing import Any

from common import (
    EmptyDocumentError,
    chunk_text_by_bytes,
    extract_s3_event_location,
    get_boto3_client,
    get_logger,
    parse_s3_key,
    parse_supported_languages,
    read_s3_text,
    write_s3_text,
)

logger = get_logger(__name__)

# Amazon Translate TranslateText API allows up to 10,000 UTF-8 bytes per call.
DEFAULT_MAX_TRANSLATE_BYTES = 9000
DEFAULT_MAX_FILE_SIZE_BYTES = 5 * 1024 * 1024  # 5 MiB


def _build_translate_settings() -> dict[str, str] | None:
    formality = os.environ.get("TRANSLATE_FORMALITY", "").strip().upper()
    if formality in {"FORMAL", "INFORMAL"}:
        return {"Formality": formality}
    return None


def _get_terminology_names() -> list[str]:
    raw = os.environ.get("TRANSLATE_TERMINOLOGY_NAMES", "").strip()
    if not raw:
        return []
    return [name.strip() for name in raw.split(",") if name.strip()]


def translate_document(
    text: str,
    source_language: str,
    target_language: str,
    translate_client: Any,
    max_chunk_bytes: int = DEFAULT_MAX_TRANSLATE_BYTES,
) -> tuple[str, str, int]:
    """Translate text in byte-safe chunks using Amazon Translate.

    Returns (translated_text, resolved_source_language, chunk_count).
    """
    chunks = chunk_text_by_bytes(text, max_bytes=max_chunk_bytes)
    terminology_names = _get_terminology_names()
    settings = _build_translate_settings()

    translated_parts: list[str] = []
    resolved_source_lang = source_language

    for chunk in chunks:
        kwargs: dict[str, Any] = {
            "Text": chunk,
            "SourceLanguageCode": resolved_source_lang,
            "TargetLanguageCode": target_language,
        }
        if terminology_names:
            kwargs["TerminologyNames"] = terminology_names
        if settings:
            kwargs["Settings"] = settings

        response = translate_client.translate_text(**kwargs)
        translated_parts.append(response["TranslatedText"])

        # Lock detected language after the first chunk so multi-chunk documents stay consistent.
        if resolved_source_lang == "auto" and response.get("SourceLanguageCode"):
            resolved_source_lang = response["SourceLanguageCode"]

    return "".join(translated_parts), resolved_source_lang, len(chunks)


def lambda_handler(
    event: dict[str, Any],
    context: Any = None,
    *,
    s3_client: Any | None = None,
    translate_client: Any | None = None,
) -> dict[str, Any]:
    """AWS Lambda entrypoint for Step Functions base translation step."""
    output_bucket = os.environ.get("OUTPUT_BUCKET", "").strip()
    if not output_bucket:
        raise RuntimeError("Environment variable OUTPUT_BUCKET must be configured.")

    default_source_lang = os.environ.get("DEFAULT_SOURCE_LANGUAGE", "auto").strip() or "auto"
    supported_targets = parse_supported_languages(os.environ.get("SUPPORTED_TARGET_LANGUAGES"))
    max_file_bytes = int(os.environ.get("MAX_FILE_SIZE_BYTES", str(DEFAULT_MAX_FILE_SIZE_BYTES)))
    max_chunk_bytes = int(os.environ.get("MAX_TRANSLATE_BYTES", str(DEFAULT_MAX_TRANSLATE_BYTES)))

    bucket, key, object_size = extract_s3_event_location(event)
    if object_size is not None:
        if object_size == 0:
            raise EmptyDocumentError(f"S3 object 's3://{bucket}/{key}' has zero bytes.")
        if object_size > max_file_bytes:
            raise ValueError(
                f"S3 object 's3://{bucket}/{key}' ({object_size} bytes) exceeds "
                f"MAX_FILE_SIZE_BYTES ({max_file_bytes})."
            )

    doc = parse_s3_key(
        bucket=bucket,
        key=key,
        default_source_language=default_source_lang,
        supported_target_languages=supported_targets,
    )

    s3 = s3_client or get_boto3_client("s3")
    translate = translate_client or get_boto3_client("translate")

    logger.info(
        "Starting base translation",
        extra={
            "extra": {
                "source_bucket": doc.source_bucket,
                "source_key": doc.source_key,
                "source_language": doc.source_language,
                "target_language": doc.target_language,
            }
        },
    )

    source_text = read_s3_text(s3, doc.source_bucket, doc.source_key)
    translated_text, resolved_source_lang, chunk_count = translate_document(
        text=source_text,
        source_language=doc.source_language,
        target_language=doc.target_language,
        translate_client=translate,
        max_chunk_bytes=max_chunk_bytes,
    )

    request_id = getattr(context, "aws_request_id", None) or uuid.uuid4().hex
    intermediate_key = f"intermediate/{request_id}/{doc.target_language}/{doc.relative_path}"

    write_s3_text(
        s3_client=s3,
        bucket=output_bucket,
        key=intermediate_key,
        content=translated_text,
        extension=doc.extension,
        metadata={
            "source-bucket": doc.source_bucket,
            "source-key": doc.source_key,
            "source-language": resolved_source_lang,
            "target-language": doc.target_language,
            "stage": "base-translate",
        },
    )

    result = {
        "source_bucket": doc.source_bucket,
        "source_key": doc.source_key,
        "source_s3_uri": f"s3://{doc.source_bucket}/{doc.source_key}",
        "source_language": resolved_source_lang,
        "target_language": doc.target_language,
        "relative_path": doc.relative_path,
        "extension": doc.extension,
        "intermediate_bucket": output_bucket,
        "intermediate_key": intermediate_key,
        "output_bucket": output_bucket,
        "corrected_key": doc.corrected_key,
        "character_count": len(source_text),
        "translated_character_count": len(translated_text),
        "chunk_count": chunk_count,
        "terminology_applied": bool(_get_terminology_names()),
    }

    logger.info("Base translation completed", extra={"extra": result})
    return result
