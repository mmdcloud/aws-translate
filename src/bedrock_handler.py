"""Step 2 Lambda: Tone validation, transcreation, and domain standardization via Amazon Bedrock."""

from __future__ import annotations

import os
import re
from typing import Any

from common import (
    chunk_text_by_bytes,
    get_boto3_client,
    get_logger,
    read_s3_text,
    write_s3_text,
)

logger = get_logger(__name__)

DEFAULT_BEDROCK_MODEL_ID = "us.anthropic.claude-3-5-sonnet-20241022-v2:0"
DEFAULT_BRAND_TONE = "professional, clear, natural, and culturally appropriate"
DEFAULT_DOMAIN_CONTEXT = "enterprise technical and business documentation"
DEFAULT_MAX_CHUNK_BYTES = 18000
DEFAULT_MAX_OUTPUT_TOKENS = 4096

_TRANSLATION_TAG_RE = re.compile(
    r"<corrected_translation>\s*(.*?)\s*</corrected_translation>",
    re.DOTALL | re.IGNORECASE,
)
_NOTES_TAG_RE = re.compile(
    r"<review_notes>\s*(.*?)\s*</review_notes>",
    re.DOTALL | re.IGNORECASE,
)


def build_system_prompt(brand_tone: str, domain_context: str) -> str:
    """Construct the Bedrock system prompt for translation review and transcreation."""
    return (
        "You are a senior localization editor and domain specialist. "
        "Your task is to review a machine-translated document against its original source text "
        "and produce a finalized, publication-ready translation.\n\n"
        f"Target Brand Tone: {brand_tone}\n"
        f"Domain Context: {domain_context}\n\n"
        "Requirements:\n"
        "1. Tone Validation: Ensure the register, politeness, and voice match the target brand tone.\n"
        "2. Transcreation: Replace awkward literal phrasing or idioms with natural target-language "
        "expressions while preserving exact meaning and intent.\n"
        "3. Domain Accuracy: Verify technical, legal, or business terminology is accurate and consistent.\n"
        "4. Structural Fidelity: Preserve all formatting (Markdown, HTML tags, JSON/YAML keys, "
        "CSV delimiters, placeholders like {var} or {{var}}, URLs, numbers, and line breaks). "
        "Do NOT translate code identifiers, JSON keys, or URLs.\n"
        "5. Output Format: Respond ONLY with the following XML tags and nothing outside them:\n"
        "<corrected_translation>\n"
        "...finalized document text...\n"
        "</corrected_translation>\n"
        "<review_notes>\n"
        "...concise 1-3 sentence summary of key tone, transcreation, and terminology improvements...\n"
        "</review_notes>"
    )


def build_user_prompt(
    source_chunk: str,
    base_translation_chunk: str,
    source_language: str,
    target_language: str,
    chunk_index: int,
    total_chunks: int,
) -> str:
    """Construct the user prompt pairing source text and Amazon Translate base output."""
    part_header = (
        f"(Segment {chunk_index + 1} of {total_chunks})\n" if total_chunks > 1 else ""
    )
    return (
        f"Source Language: {source_language}\n"
        f"Target Language: {target_language}\n"
        f"{part_header}\n"
        f"<source_document>\n{source_chunk}\n</source_document>\n\n"
        f"<base_translation>\n{base_translation_chunk}\n</base_translation>"
    )


def parse_bedrock_response(raw_text: str) -> tuple[str, str]:
    """Extract corrected translation and review notes from Bedrock model output."""
    translation_match = _TRANSLATION_TAG_RE.search(raw_text)
    notes_match = _NOTES_TAG_RE.search(raw_text)

    if translation_match:
        corrected = translation_match.group(1).strip()
    else:
        # Fallback if a model omits XML wrapper tags.
        corrected = _NOTES_TAG_RE.sub("", raw_text).strip()

    notes = notes_match.group(1).strip() if notes_match else "Validated and standardized via Bedrock."
    if not corrected:
        raise ValueError("Bedrock returned an empty corrected translation.")
    return corrected, notes


def _align_chunks(
    source_text: str,
    base_translation: str,
    max_chunk_bytes: int,
) -> list[tuple[str, str]]:
    """Pair source and base translation into bounded segments for Bedrock."""
    base_chunks = chunk_text_by_bytes(base_translation, max_bytes=max_chunk_bytes)
    if len(base_chunks) == 1 and len(source_text.encode("utf-8")) <= max_chunk_bytes:
        return [(source_text, base_chunks[0])]

    source_paragraphs = source_text.split("\n\n")
    base_paragraphs = base_translation.split("\n\n")
    if len(source_paragraphs) == len(base_paragraphs) and len(base_paragraphs) > 1:
        aligned: list[tuple[str, str]] = []
        src_buf: list[str] = []
        tgt_buf: list[str] = []
        buf_bytes = 0

        for idx, (src_p, tgt_p) in enumerate(zip(source_paragraphs, base_paragraphs)):
            suffix = "" if idx == len(base_paragraphs) - 1 else "\n\n"
            src_piece = src_p + suffix
            tgt_piece = tgt_p + suffix
            pair_bytes = max(len(src_piece.encode("utf-8")), len(tgt_piece.encode("utf-8")))

            if src_buf and buf_bytes + pair_bytes > max_chunk_bytes:
                aligned.append(("".join(src_buf), "".join(tgt_buf)))
                src_buf = [src_piece]
                tgt_buf = [tgt_piece]
                buf_bytes = pair_bytes
            else:
                src_buf.append(src_piece)
                tgt_buf.append(tgt_piece)
                buf_bytes += pair_bytes

        if src_buf:
            aligned.append(("".join(src_buf), "".join(tgt_buf)))
        return aligned

    # Fallback when paragraph counts diverge: pair chunk indices with source slices.
    source_chunks = chunk_text_by_bytes(source_text, max_bytes=max_chunk_bytes)
    aligned_fallback: list[tuple[str, str]] = []
    for idx, tgt_chunk in enumerate(base_chunks):
        src_chunk = source_chunks[idx] if idx < len(source_chunks) else source_chunks[-1]
        aligned_fallback.append((src_chunk, tgt_chunk))
    return aligned_fallback


def standardize_translation(
    source_text: str,
    base_translation: str,
    source_language: str,
    target_language: str,
    bedrock_client: Any,
    *,
    model_id: str,
    brand_tone: str,
    domain_context: str,
    max_chunk_bytes: int = DEFAULT_MAX_CHUNK_BYTES,
    max_tokens: int = DEFAULT_MAX_OUTPUT_TOKENS,
    temperature: float = 0.2,
) -> tuple[str, list[str], dict[str, int]]:
    """Run Bedrock Converse API across document segments and aggregate results."""
    system_prompt = build_system_prompt(brand_tone=brand_tone, domain_context=domain_context)
    pairs = _align_chunks(source_text, base_translation, max_chunk_bytes=max_chunk_bytes)

    corrected_segments: list[str] = []
    review_notes: list[str] = []
    usage_totals = {"input_tokens": 0, "output_tokens": 0, "total_tokens": 0}

    for idx, (src_chunk, tgt_chunk) in enumerate(pairs):
        user_prompt = build_user_prompt(
            source_chunk=src_chunk,
            base_translation_chunk=tgt_chunk,
            source_language=source_language,
            target_language=target_language,
            chunk_index=idx,
            total_chunks=len(pairs),
        )

        response = bedrock_client.converse(
            modelId=model_id,
            system=[{"text": system_prompt}],
            messages=[{"role": "user", "content": [{"text": user_prompt}]}],
            inferenceConfig={
                "maxTokens": max_tokens,
                "temperature": temperature,
            },
        )

        content_blocks = response["output"]["message"]["content"]
        raw_text = "".join(block.get("text", "") for block in content_blocks)
        corrected_chunk, notes = parse_bedrock_response(raw_text)
        corrected_segments.append(corrected_chunk)
        review_notes.append(notes)

        usage = response.get("usage", {})
        usage_totals["input_tokens"] += int(usage.get("inputTokens", 0))
        usage_totals["output_tokens"] += int(usage.get("outputTokens", 0))
        usage_totals["total_tokens"] += int(usage.get("totalTokens", 0))

    separator = "\n\n" if len(corrected_segments) > 1 else ""
    finalized_text = separator.join(corrected_segments)
    return finalized_text, review_notes, usage_totals


def lambda_handler(
    event: dict[str, Any],
    context: Any = None,
    *,
    s3_client: Any | None = None,
    bedrock_client: Any | None = None,
) -> dict[str, Any]:
    """AWS Lambda entrypoint for Step Functions Bedrock standardization step."""
    model_id = os.environ.get("BEDROCK_MODEL_ID", DEFAULT_BEDROCK_MODEL_ID).strip()
    brand_tone = os.environ.get("BRAND_TONE", DEFAULT_BRAND_TONE).strip()
    domain_context = os.environ.get("DOMAIN_CONTEXT", DEFAULT_DOMAIN_CONTEXT).strip()
    max_chunk_bytes = int(os.environ.get("MAX_BEDROCK_CHUNK_BYTES", str(DEFAULT_MAX_CHUNK_BYTES)))
    max_tokens = int(os.environ.get("BEDROCK_MAX_TOKENS", str(DEFAULT_MAX_OUTPUT_TOKENS)))
    temperature = float(os.environ.get("BEDROCK_TEMPERATURE", "0.2"))
    delete_intermediate = os.environ.get("DELETE_INTERMEDIATE_ON_SUCCESS", "true").lower() == "true"

    source_bucket = event["source_bucket"]
    source_key = event["source_key"]
    intermediate_bucket = event["intermediate_bucket"]
    intermediate_key = event["intermediate_key"]
    output_bucket = event["output_bucket"]
    corrected_key = event["corrected_key"]
    source_language = event["source_language"]
    target_language = event["target_language"]
    extension = event.get("extension", ".txt")

    s3 = s3_client or get_boto3_client("s3")
    bedrock = bedrock_client or get_boto3_client("bedrock-runtime")

    logger.info(
        "Starting Bedrock standardization",
        extra={
            "extra": {
                "source_s3_uri": f"s3://{source_bucket}/{source_key}",
                "intermediate_s3_uri": f"s3://{intermediate_bucket}/{intermediate_key}",
                "model_id": model_id,
                "target_language": target_language,
            }
        },
    )

    source_text = read_s3_text(s3, source_bucket, source_key)
    base_translation = read_s3_text(s3, intermediate_bucket, intermediate_key)

    finalized_text, review_notes, usage_totals = standardize_translation(
        source_text=source_text,
        base_translation=base_translation,
        source_language=source_language,
        target_language=target_language,
        bedrock_client=bedrock,
        model_id=model_id,
        brand_tone=brand_tone,
        domain_context=domain_context,
        max_chunk_bytes=max_chunk_bytes,
        max_tokens=max_tokens,
        temperature=temperature,
    )

    write_s3_text(
        s3_client=s3,
        bucket=output_bucket,
        key=corrected_key,
        content=finalized_text,
        extension=extension,
        metadata={
            "source-bucket": source_bucket,
            "source-key": source_key,
            "source-language": source_language,
            "target-language": target_language,
            "bedrock-model-id": model_id,
            "stage": "bedrock-standardized",
        },
    )

    if delete_intermediate:
        try:
            s3.delete_object(Bucket=intermediate_bucket, Key=intermediate_key)
        except Exception as exc:  # pragma: no cover - non-fatal cleanup; S3 lifecycle backs this up
            logger.warning(
                "Failed to delete intermediate object; S3 lifecycle will expire it",
                extra={"extra": {"key": intermediate_key, "error": str(exc)}},
            )

    summary = " | ".join(dict.fromkeys(review_notes))
    result = {
        "status": "SUCCEEDED",
        "source_s3_uri": f"s3://{source_bucket}/{source_key}",
        "output_bucket": output_bucket,
        "output_key": corrected_key,
        "output_s3_uri": f"s3://{output_bucket}/{corrected_key}",
        "source_language": source_language,
        "target_language": target_language,
        "bedrock_model_id": model_id,
        "final_character_count": len(finalized_text),
        "token_usage": usage_totals,
        "review_summary": summary[:1000],
    }

    logger.info("Bedrock standardization completed", extra={"extra": result})
    return result
