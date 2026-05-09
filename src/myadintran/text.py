from __future__ import annotations

import re


_SPACE_RE = re.compile(r"\s+")
_NOISE_RE = re.compile(r"^[\W_]+$")


def normalize_ocr_text(text: str) -> str:
    cleaned = text.replace("\u00a0", " ")
    cleaned = cleaned.replace("|", "I")
    cleaned = _SPACE_RE.sub(" ", cleaned).strip()
    cleaned = cleaned.strip("`'\" ")
    if not cleaned or _NOISE_RE.match(cleaned):
        return ""
    return cleaned


def cache_key(source_text: str, source_lang: str = "en", target_lang: str = "my") -> str:
    normalized = normalize_ocr_text(source_text).casefold()
    return f"{source_lang}:{target_lang}:{normalized}"
