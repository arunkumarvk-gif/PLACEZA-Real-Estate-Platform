"""Privacy-safe text handling for user-authored content shown to other users."""

import re
from collections.abc import Iterable

_EMAIL_RE = re.compile(
    r"(?i)(?<![\w.+-])[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}(?![\w.-])"
)
_URL_RE = re.compile(r"(?i)\b(?:https?://|www\.)[^\s<>()]+")
_PHONE_RE = re.compile(r"(?<!\w)\+?\d[\d\s().-]{5,}\d(?!\w)")
_PERSONAL_ID_RE = re.compile(
    r"(?i)\b(?:aadhaar|aadhar|pan(?:\s+card)?|passport|voter(?:\s+id)?|"
    r"driver'?s?\s+licen[cs]e|driving\s+licen[cs]e|"
    r"social\s+security(?:\s+number)?|ssn|national\s+id|"
    r"(?:customer|user|account|personal|employee|reference)\s+id|"
    r"id(?:entifier)?(?:\s+(?:number|no\.?))?)\b"
    r"\s*(?:(?:is|number|no\.?|#|:|-)\s*)?"
    r"[A-Z0-9][A-Z0-9-]*(?:\s+[A-Z0-9][A-Z0-9-]*){0,2}"
)
_AADHAAR_NUMBER_RE = re.compile(r"(?<!\d)(?:\d[\s-]?){11}\d(?!\d)")
_PAN_NUMBER_RE = re.compile(r"(?i)\b[A-Z]{5}\d{4}[A-Z]\b")
_SELF_NAME_RE = re.compile(r"(?i)\bmy\s+name\s+is\s+[^.!?;\n]+")
_SELF_INTRODUCTION_RE = re.compile(r"\bI(?:'m| am)\s+[A-Z][a-z'-]+(?:\s+[A-Z][a-z'-]+){0,2}")
_ADDRESS_RE = re.compile(
    r"(?i)\b(?:(?:my|our)\s+)?(?:home\s+)?address\s*(?:is|:)\s*[^.!?;\n]+"
    r"|\bI\s+live\s+at\s+[^.!?;\n]+"
)
_CONTACT_REQUEST_RE = re.compile(
    r"(?i)\b(?:call|text|phone|whats?app|email|contact|reach|message)\s+(?:me|us)\b"
)
_SOCIAL_HANDLE_RE = re.compile(r"(?<![\w])@[A-Za-z0-9_]{2,}")

_REDACTED = "[REDACTED]"


def redact_personal_information(
    text: str | None,
    *,
    known_values: Iterable[str] = (),
) -> str | None:
    """Redact contact data and common personal identifiers from user-authored text."""
    if text is None:
        return None

    sanitized = text
    sanitized = _EMAIL_RE.sub(_REDACTED, sanitized)
    sanitized = _URL_RE.sub(_REDACTED, sanitized)
    sanitized = _ADDRESS_RE.sub(_REDACTED, sanitized)
    sanitized = _SELF_NAME_RE.sub(_REDACTED, sanitized)
    sanitized = _SELF_INTRODUCTION_RE.sub(_REDACTED, sanitized)
    sanitized = _PERSONAL_ID_RE.sub(_REDACTED, sanitized)
    sanitized = _AADHAAR_NUMBER_RE.sub(_REDACTED, sanitized)
    sanitized = _PAN_NUMBER_RE.sub(_REDACTED, sanitized)

    def redact_phone(match: re.Match[str]) -> str:
        digit_count = sum(character.isdigit() for character in match.group())
        return _REDACTED if 7 <= digit_count <= 15 else match.group()

    sanitized = _PHONE_RE.sub(redact_phone, sanitized)
    sanitized = _SOCIAL_HANDLE_RE.sub(_REDACTED, sanitized)
    sanitized = _CONTACT_REQUEST_RE.sub("contact details redacted", sanitized)

    values = sorted(
        {
            value.strip()
            for value in known_values
            if isinstance(value, str) and len(value.strip()) >= 3
        },
        key=len,
        reverse=True,
    )
    for value in values:
        flexible_value = re.escape(value).replace(r"\ ", r"\s+")
        sanitized = re.sub(
            rf"(?<!\w){flexible_value}(?!\w)",
            _REDACTED,
            sanitized,
            flags=re.IGNORECASE,
        )
    return sanitized