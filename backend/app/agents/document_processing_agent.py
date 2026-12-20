"""Agent 4: Document Processing Agent (text extraction & cautious summarization)."""

from pathlib import Path
from typing import Any

from app.agents.gemini_client import generate_with_gemini

DOCUMENT_DISCLAIMER = (
    "Automated text extraction and summary only. Never rely on this as legal verification "
    "or proof of document authenticity without authoritative verification."
)


def extract_text_from_file(file_path: Path, extension: str) -> tuple[str, list[str]]:
    """Extract text safely from supported extensions (.txt, .md, .csv, .json, .pdf)."""
    flags: list[str] = []
    ext = extension.lower()
    if ext in {".txt", ".md", ".csv", ".json"}:
        text = file_path.read_text(encoding="utf-8", errors="replace").strip()
    elif ext == ".pdf":
        from pypdf import PdfReader

        reader = PdfReader(str(file_path))
        pages = [page.extract_text() or "" for page in reader.pages]
        text = "\n".join(pages).strip()
        if not text:
            flags.append("PDF contained no extractable text (may be scanned image PDF).")
    else:
        text = ""
        flags.append(f"Unsupported file extension '{ext}'.")

    if text and len(text) < 60:
        flags.append("Extracted text is very short; document may be incomplete or unclear.")
    if text:
        lower = text.lower()
        if not any(k in lower for k in ("bengaluru", "bangalore", "karnataka", "address", "plot", "flat")):
            flags.append("No clear property location/identifier keyword found in extracted text.")
        if not any(k in lower for k in ("date", "202", "agreement", "deed", "lease", "sale", "khata")):
            flags.append("Missing clear document type or date markers.")

    return text, flags


def summarize_document(extracted_text: str, filename: str, existing_flags: list[str]) -> dict[str, Any]:
    """Summarize extracted document text via Gemini or deterministic fallback."""
    flags = list(existing_flags)
    if not extracted_text.strip():
        return {
            "summary": f"No readable text could be extracted from '{filename}'.",
            "flags": flags,
            "provider": "deterministic_fallback",
            "model_name": None,
            "latency_ms": 0,
            "error_message": "Document contains no readable text.",
            "disclaimer": DOCUMENT_DISCLAIMER,
        }

    snippet = extracted_text[:4000]
    gem = generate_with_gemini(
        f"Summarize this real estate document '{filename}' in 3-5 concise bullet points and list any missing/unclear clauses. "
        f"Do NOT claim legal authenticity or ownership verification.\n\nDocument text:\n{snippet}",
        system_instruction="You summarize uploaded real estate documents cautiously without making legal claims.",
    )
    if gem.ok and gem.text:
        summary = gem.text
    else:
        lines = [ln.strip() for ln in extracted_text.splitlines() if ln.strip()][:5]
        summary = "Key extracted lines: " + " | ".join(lines)

    return {
        "summary": summary,
        "flags": flags,
        "provider": gem.provider,
        "model_name": gem.model_name,
        "latency_ms": gem.latency_ms,
        "error_message": gem.error_message,
        "disclaimer": DOCUMENT_DISCLAIMER,
    }
