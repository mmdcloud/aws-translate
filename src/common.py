"""Shared utilities for serverless document translation and standardization."""

from __future__ import annotations

import json
import logging
import os
import posixpath
from dataclasses import dataclass
from typing import Any
from urllib.parse import unquote_plus


DEFAULT_SUPPORTED_LANGUAGES = frozenset(
    {
        "af", "sq", "am", "ar", "hy", "az", "bn", "bs", "bg", "ca",
        "zh", "zh-TW", "hr", "cs", "da", "fa-AF", "nl", "en", "et",
        "fa", "tl", "fi", "fr", "fr-CA", "ka", "de", "el", "gu", "ht",
        "ha", "he", "hi", "hu", "is", "id", "ga", "it", "ja", "kn",
        "kk", "ko", "lv", "lt", "mk", "ms", "ml", "mt", "mr", "mn",
        "no", "ps", "pl", "pt", "pt-PT", "pa", "ro", "ru", "sr", "si",
        "sk", "sl", "so", "es", "es-MX", "sw", "sv", "ta", "te", "th",
        "tr", "uk", "ur", "uz", "vi", "cy",
    }
)

SUPPORTED_EXTENSIONS = frozenset(
    {".txt", ".md", ".markdown", ".html", ".htm", ".csv", ".json", ".xml", ".yaml", ".yml"}
)

CONTENT_TYPE_BY_EXTENSION = {
    ".txt": "text/plain; charset=utf-8",
    ".md": "text/markdown; charset=utf-8",
    ".markdown": "text/markdown; charset=utf-8",
    ".html": "text/html; charset=utf-8",
    ".htm": "text/html; charset=utf-8",
    ".csv": "text/csv; charset=utf-8",
    ".json": "application/json; charset=utf-8",
    ".xml": "application/xml; charset=utf-8",
    ".yaml": "application/yaml; charset=utf-8",
    ".yml": "application/yaml; charset=utf-8",
}


class NonRetryableError(Exception):
    """Base exception for permanent input/validation errors that should not be retried."""


class InvalidInputKeyError(NonRetryableError):
    """Raised when an S3 object key does not follow the language-folder convention."""


class UnsupportedLanguageError(NonRetryableError):
    """Raised when the requested target or source language is not supported/enabled."""


class UnsupportedFormatError(NonRetryableError):
    """Raised when the uploaded document extension or encoding is unsupported."""


class EmptyDocumentError(NonRetryableError):
    """Raised when the uploaded document contains no translatable content."""


@dataclass(frozen=True)
class ParsedS3Document:
    """Parsed metadata derived from an input S3 object key."""

    source_bucket: str
    source_key: str
    source_language: str
    target_language: str
    relative_path: str
    extension: str

    @property
    def corrected_key(self) -> str:
        """Return the finalized output S3 key with a `_corrected` suffix."""
        return build_corrected_key(self.target_language, self.relative_path)


class _JsonFormatter(logging.Formatter):
    """Structured JSON formatter for CloudWatch Logs Insights."""

    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        extra = getattr(record, "extra", None)
        if isinstance(extra, dict):
            payload.update(extra)
        if record.exc_info:
            payload["exception"] = self.formatException(record.exc_info)
        return json.dumps(payload, default=str)


def get_logger(name: str) -> logging.Logger:
    """Return a configured structured JSON logger."""
    logger = logging.getLogger(name)
    if not logger.handlers:
        handler = logging.StreamHandler()
        handler.setFormatter(_JsonFormatter())
        logger.addHandler(handler)
    logger.setLevel(os.environ.get("LOG_LEVEL", "INFO").upper())
    logger.propagate = False
    return logger


def get_boto3_client(service_name: str, max_attempts: int = 5) -> Any:
    """Create a boto3 client with adaptive retries configured."""
    import boto3
    from botocore.config import Config

    config = Config(
        retries={"max_attempts": max_attempts, "mode": "adaptive"},
        connect_timeout=10,
        read_timeout=120,
    )
    return boto3.client(service_name, config=config)


def parse_supported_languages(raw: str | None) -> frozenset[str]:
    """Parse comma-separated language codes from environment configuration."""
    if not raw or not raw.strip():
        return DEFAULT_SUPPORTED_LANGUAGES
    parsed = {item.strip() for item in raw.split(",") if item.strip()}
    return frozenset(parsed) if parsed else DEFAULT_SUPPORTED_LANGUAGES


def extract_s3_event_location(event: dict[str, Any]) -> tuple[str, str, int | None]:
    """Extract bucket, decoded object key, and optional size from EventBridge or direct input."""
    if "detail" in event and isinstance(event["detail"], dict):
        detail = event["detail"]
        bucket = detail.get("bucket", {}).get("name")
        obj = detail.get("object", {})
        key = obj.get("key")
        size = obj.get("size")
    elif "Records" in event and event["Records"]:
        s3_info = event["Records"][0]["s3"]
        bucket = s3_info["bucket"]["name"]
        key = s3_info["object"]["key"]
        size = s3_info["object"].get("size")
    else:
        bucket = event.get("bucket") or event.get("source_bucket")
        key = event.get("key") or event.get("source_key")
        size = event.get("size")

    if not bucket or not key:
        raise InvalidInputKeyError("Event payload missing required S3 bucket or object key.")

    decoded_key = unquote_plus(str(key)).lstrip("/")
    return str(bucket), decoded_key, int(size) if size is not None else None


def parse_s3_key(
    bucket: str,
    key: str,
    default_source_language: str = "auto",
    supported_target_languages: frozenset[str] | None = None,
) -> ParsedS3Document:
    """Parse language-folder prefixes from an input S3 object key.

    Supported layouts:
      1. `<target_lang>/<filename>` (e.g. `es/guide.txt`)
      2. `<source_lang>/<target_lang>/<filename>` (e.g. `en/es/legal/nda.md`)
    """
    decoded_key = unquote_plus(key).lstrip("/")
    if not decoded_key or decoded_key.endswith("/"):
        raise InvalidInputKeyError(f"Key '{key}' is empty or represents a folder marker.")

    parts = [part for part in decoded_key.split("/") if part]
    if len(parts) < 2:
        raise InvalidInputKeyError(
            f"Key '{decoded_key}' must be uploaded inside a language folder, "
            "such as '<target_lang>/<file>' or '<source_lang>/<target_lang>/<file>'."
        )

    allowed_targets = supported_target_languages or DEFAULT_SUPPORTED_LANGUAGES
    allowed_lookup = {lang.lower(): lang for lang in allowed_targets}
    all_lookup = {lang.lower(): lang for lang in DEFAULT_SUPPORTED_LANGUAGES}
    all_lookup["auto"] = "auto"

    first = parts[0].lower()
    second = parts[1].lower()

    # Prefer `<source_lang>/<target_lang>/<path>` when at least 3 segments exist and
    # both leading segments are valid language codes with the second in allowed targets.
    if len(parts) >= 3 and first in all_lookup and second in allowed_lookup:
        source_lang = all_lookup[first]
        target_lang = allowed_lookup[second]
        relative_path = "/".join(parts[2:])
    elif first in allowed_lookup:
        source_lang = default_source_language
        target_lang = allowed_lookup[first]
        relative_path = "/".join(parts[1:])
    else:
        raise UnsupportedLanguageError(
            f"Folder prefix '{parts[0]}' in key '{decoded_key}' is not a supported target language."
        )

    if source_lang != "auto" and source_lang.lower() == target_lang.lower():
        raise InvalidInputKeyError(
            f"Source and target language cannot be identical ('{target_lang}')."
        )

    _, ext = posixpath.splitext(relative_path)
    ext_lower = ext.lower()
    if ext_lower not in SUPPORTED_EXTENSIONS:
        raise UnsupportedFormatError(
            f"Unsupported file extension '{ext_lower or '<none>'}' for '{decoded_key}'. "
            f"Supported formats: {', '.join(sorted(SUPPORTED_EXTENSIONS))}."
        )

    return ParsedS3Document(
        source_bucket=bucket,
        source_key=decoded_key,
        source_language=source_lang,
        target_language=target_lang,
        relative_path=relative_path,
        extension=ext_lower,
    )


def build_corrected_key(target_language: str, relative_path: str) -> str:
    """Build the output S3 key with a `_corrected` suffix before the file extension."""
    clean_rel = relative_path.lstrip("/")
    directory, filename = posixpath.split(clean_rel)
    stem, ext = posixpath.splitext(filename)
    corrected_filename = f"{stem}_corrected{ext}"
    if directory:
        return f"{target_language}/{directory}/{corrected_filename}"
    return f"{target_language}/{corrected_filename}"


def decode_document_bytes(raw_bytes: bytes, key: str) -> str:
    """Decode UTF-8 document bytes and ensure non-empty text."""
    try:
        text = raw_bytes.decode("utf-8-sig")
    except UnicodeDecodeError as exc:
        raise UnsupportedFormatError(
            f"Document '{key}' is not valid UTF-8 text."
        ) from exc

    if not text.strip():
        raise EmptyDocumentError(f"Document '{key}' is empty.")
    return text


def chunk_text_by_bytes(text: str, max_bytes: int = 9000) -> list[str]:
    """Split text into chunks whose UTF-8 byte length never exceeds `max_bytes`.

    Preserves paragraph and line boundaries whenever possible so machine
    translation and LLM transcreation maintain context.
    """
    if max_bytes <= 0:
        raise ValueError("max_bytes must be positive.")

    if len(text.encode("utf-8")) <= max_bytes:
        return [text]

    chunks: list[str] = []
    current_parts: list[str] = []
    current_bytes = 0

    paragraphs = text.split("\n\n")
    for idx, paragraph in enumerate(paragraphs):
        piece = paragraph if idx == len(paragraphs) - 1 else paragraph + "\n\n"
        piece_bytes = len(piece.encode("utf-8"))

        if piece_bytes <= max_bytes:
            if current_bytes + piece_bytes <= max_bytes:
                current_parts.append(piece)
                current_bytes += piece_bytes
            else:
                if current_parts:
                    chunks.append("".join(current_parts))
                current_parts = [piece]
                current_bytes = piece_bytes
            continue

        # Flush accumulated chunks before splitting oversized paragraph.
        if current_parts:
            chunks.append("".join(current_parts))
            current_parts = []
            current_bytes = 0

        for sub_piece in _split_oversized_segment(piece, max_bytes):
            chunks.append(sub_piece)

    if current_parts:
        chunks.append("".join(current_parts))

    return chunks


def _split_oversized_segment(segment: str, max_bytes: int) -> list[str]:
    """Split an oversized paragraph by lines, words, or UTF-8 character boundaries."""
    parts: list[str] = []
    buffer: list[str] = []
    buffer_bytes = 0

    lines = segment.splitlines(keepends=True)
    for line in lines:
        line_bytes = len(line.encode("utf-8"))
        if line_bytes <= max_bytes:
            if buffer_bytes + line_bytes <= max_bytes:
                buffer.append(line)
                buffer_bytes += line_bytes
            else:
                if buffer:
                    parts.append("".join(buffer))
                buffer = [line]
                buffer_bytes = line_bytes
            continue

        if buffer:
            parts.append("".join(buffer))
            buffer = []
            buffer_bytes = 0

        # Fall back to character-level safe UTF-8 splitting for very long single lines.
        current_chars: list[str] = []
        current_char_bytes = 0
        for ch in line:
            ch_bytes = len(ch.encode("utf-8"))
            if current_char_bytes + ch_bytes > max_bytes:
                parts.append("".join(current_chars))
                current_chars = [ch]
                current_char_bytes = ch_bytes
            else:
                current_chars.append(ch)
                current_char_bytes += ch_bytes
        if current_chars:
            parts.append("".join(current_chars))

    if buffer:
        parts.append("".join(buffer))
    return parts


def read_s3_text(s3_client: Any, bucket: str, key: str) -> str:
    """Download an S3 object and decode it as UTF-8 text."""
    response = s3_client.get_object(Bucket=bucket, Key=key)
    raw_bytes = response["Body"].read()
    return decode_document_bytes(raw_bytes, key)


def write_s3_text(
    s3_client: Any,
    bucket: str,
    key: str,
    content: str,
    extension: str,
    metadata: dict[str, str] | None = None,
) -> None:
    """Upload UTF-8 text to S3 with an appropriate Content-Type and metadata."""
    content_type = CONTENT_TYPE_BY_EXTENSION.get(extension.lower(), "text/plain; charset=utf-8")
    kwargs: dict[str, Any] = {
        "Bucket": bucket,
        "Key": key,
        "Body": content.encode("utf-8"),
        "ContentType": content_type,
    }
    if metadata:
        kwargs["Metadata"] = {k: str(v) for k, v in metadata.items()}
    s3_client.put_object(**kwargs)
