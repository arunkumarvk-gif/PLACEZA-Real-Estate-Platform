"""Safe backend wrapper around the official Google Gen AI SDK (google-genai)."""

import time
from dataclasses import dataclass

from app.core.config import settings


@dataclass
class GeminiGenerationResult:
    ok: bool
    text: str | None
    provider: str  # "gemini" | "deterministic_fallback"
    model_name: str | None
    latency_ms: int
    error_message: str | None = None


def generate_with_gemini(prompt: str, system_instruction: str | None = None) -> GeminiGenerationResult:
    """Call Gemini safely via google-genai SDK; never raise or fake success on failure."""
    start = time.perf_counter()
    if not settings.is_gemini_configured:
        elapsed = int((time.perf_counter() - start) * 1000)
        return GeminiGenerationResult(
            ok=False,
            text=None,
            provider="deterministic_fallback",
            model_name=None,
            latency_ms=elapsed,
            error_message="GEMINI_API_KEY is not configured; using deterministic backend logic.",
        )

    try:
        from google import genai
        from google.genai import types

        client = genai.Client(api_key=settings.gemini_api_key)
        config = (
            types.GenerateContentConfig(system_instruction=system_instruction)
            if system_instruction
            else None
        )
        response = client.models.generate_content(
            model=settings.gemini_model,
            contents=prompt,
            config=config,
        )
        elapsed = int((time.perf_counter() - start) * 1000)
        text = (getattr(response, "text", None) or "").strip()
        if not text:
            return GeminiGenerationResult(
                ok=False,
                text=None,
                provider="deterministic_fallback",
                model_name=settings.gemini_model,
                latency_ms=elapsed,
                error_message="Gemini returned an empty response; fell back to deterministic logic.",
            )
        return GeminiGenerationResult(
            ok=True,
            text=text,
            provider="gemini",
            model_name=settings.gemini_model,
            latency_ms=elapsed,
            error_message=None,
        )
    except Exception as exc:  # noqa: BLE001 - intentional safe boundary around external SDK
        elapsed = int((time.perf_counter() - start) * 1000)
        return GeminiGenerationResult(
            ok=False,
            text=None,
            provider="deterministic_fallback",
            model_name=settings.gemini_model,
            latency_ms=elapsed,
            error_message=f"Gemini request failed ({type(exc).__name__}): {exc}",
        )
