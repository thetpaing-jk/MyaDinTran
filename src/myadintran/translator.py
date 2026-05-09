from __future__ import annotations

from dataclasses import dataclass


TRANSLATION_PROMPT = (
    "Translate the following English game subtitle into natural Myanmar Burmese. "
    "Keep it short enough for an on-screen subtitle. Return only the Myanmar translation.\n\n"
    "English: {text}"
)


@dataclass(frozen=True)
class ApiUsageSnapshot:
    provider: str
    input_tokens: int | None = None
    output_tokens: int | None = None
    total_tokens: int | None = None
    remaining_tokens: int | None = None
    remaining_requests: int | None = None
    reset_tokens: str | None = None
    reset_requests: str | None = None
    note: str = ""


def _to_int(value: object) -> int | None:
    if value is None:
        return None
    try:
        return int(str(value).replace(",", "").strip())
    except ValueError:
        return None


def _header(headers: object, name: str) -> str | None:
    if headers is None:
        return None
    getter = getattr(headers, "get", None)
    if getter is None:
        return None
    value = getter(name)
    return str(value) if value is not None else None


class GeminiTranslator:
    def __init__(self, api_key: str, model: str) -> None:
        if not api_key:
            raise ValueError("GEMINI_API_KEY is missing. Add it to .env first.")

        from google import genai

        self.client = genai.Client(api_key=api_key)
        self.model = model
        self.last_usage: ApiUsageSnapshot | None = None

    def translate_to_myanmar(self, text: str) -> str:
        prompt = TRANSLATION_PROMPT.format(text=text)
        response = self.client.models.generate_content(model=self.model, contents=prompt)
        usage = getattr(response, "usage_metadata", None)
        self.last_usage = ApiUsageSnapshot(
            provider="Gemini",
            input_tokens=_to_int(getattr(usage, "prompt_token_count", None)),
            output_tokens=_to_int(getattr(usage, "candidates_token_count", None)),
            total_tokens=_to_int(getattr(usage, "total_token_count", None)),
            note="Gemini does not expose remaining account tokens through the API key.",
        )
        translated = getattr(response, "text", "") or ""
        return translated.strip()


class OpenAiTranslator:
    def __init__(self, api_key: str, model: str) -> None:
        if not api_key:
            raise ValueError("OPENAI_API_KEY is missing. Add it in Settings first.")

        from openai import OpenAI

        self.client = OpenAI(api_key=api_key)
        self.model = model
        self.last_usage: ApiUsageSnapshot | None = None

    def translate_to_myanmar(self, text: str) -> str:
        raw_response = self.client.responses.with_raw_response.create(
            model=self.model,
            input=TRANSLATION_PROMPT.format(text=text),
        )
        response = raw_response.parse()
        headers = getattr(raw_response, "headers", None)
        usage = getattr(response, "usage", None)
        self.last_usage = ApiUsageSnapshot(
            provider="OpenAI",
            input_tokens=_to_int(getattr(usage, "input_tokens", None)),
            output_tokens=_to_int(getattr(usage, "output_tokens", None)),
            total_tokens=_to_int(getattr(usage, "total_tokens", None)),
            remaining_tokens=_to_int(_header(headers, "x-ratelimit-remaining-tokens")),
            remaining_requests=_to_int(_header(headers, "x-ratelimit-remaining-requests")),
            reset_tokens=_header(headers, "x-ratelimit-reset-tokens"),
            reset_requests=_header(headers, "x-ratelimit-reset-requests"),
            note="OpenAI remaining tokens are the current rate-limit window, not total billing balance.",
        )
        translated = getattr(response, "output_text", "") or ""
        return translated.strip()


def create_translator(provider: str, api_key: str, model: str):
    normalized = provider.strip().lower()
    if normalized == "openai":
        return OpenAiTranslator(api_key, model)
    return GeminiTranslator(api_key, model)
