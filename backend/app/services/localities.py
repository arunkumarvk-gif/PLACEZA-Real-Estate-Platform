"""Canonical Bengaluru locality names used by extraction, validation, and matching."""

import re
from collections.abc import Iterable

BENGALURU_LOCALITIES = (
    "Whitefield",
    "Brookefield",
    "Marathahalli",
    "Indiranagar",
    "Koramangala",
    "HSR Layout",
    "Electronic City",
    "Hebbal",
    "Jayanagar",
    "Yelahanka",
    "MG Road",
    "Bellandur",
    "Sarjapur Road",
    "JP Nagar",
    "BTM Layout",
    "Domlur",
    "Ulsoor",
    "Rajajinagar",
    "Banashankari",
    "Peenya",
)

_LOCALITY_ALIASES = {
    "brookfield": "brookefield",
    "hsr": "hsrlayout",
}
_CANONICAL_NAMES = {
    re.sub(r"[^a-z0-9]", "", locality.casefold()): locality
    for locality in BENGALURU_LOCALITIES
}


def normalize_locality(value: str | None) -> str:
    """Normalize case, spacing, punctuation, and known spelling aliases."""
    normalized = re.sub(r"[^a-z0-9]", "", (value or "").casefold())
    return _LOCALITY_ALIASES.get(normalized, normalized)


def canonicalize_locality(value: str | None) -> str | None:
    """Return a supported locality's display name, or None when unsupported."""
    return _CANONICAL_NAMES.get(normalize_locality(value))


def canonicalize_localities(values: Iterable[object]) -> tuple[list[str], list[str]]:
    """Deduplicate supported localities and return unsupported values separately."""
    valid: list[str] = []
    invalid: list[str] = []
    seen: set[str] = set()
    for value in values:
        canonical = canonicalize_locality(value) if isinstance(value, str) else None
        if canonical is None:
            label = str(value).strip()
            if label and label not in invalid:
                invalid.append(label)
            continue
        normalized = normalize_locality(canonical)
        if normalized not in seen:
            valid.append(canonical)
            seen.add(normalized)
    return valid, invalid


def extract_known_localities(text: str) -> list[str]:
    """Extract whole-token supported locality names in their order of appearance."""
    normalized_text = re.sub(
        r"\bh\s*\.?\s*s\s*\.?\s*r\.?(?![a-z])",
        "hsr",
        text,
        flags=re.IGNORECASE,
    )
    tokens = re.findall(r"[a-z0-9]+", normalized_text.casefold())
    forms: list[tuple[tuple[str, ...], str]] = []
    for locality in BENGALURU_LOCALITIES:
        forms.append((tuple(locality.casefold().split()), locality))
    forms.extend(
        [
            (("brookfield",), "Brookefield"),
            (("hsr",), "HSR Layout"),
        ]
    )

    found: list[tuple[int, str]] = []
    for start in range(len(tokens)):
        for form, canonical in forms:
            end = start + len(form)
            if tuple(tokens[start:end]) == form:
                found.append((start, canonical))
    found.sort(key=lambda item: item[0])
    return canonicalize_localities(name for _, name in found)[0]


_LOCATION_CONTEXT = re.compile(
    r"\b(?:in|near|around|at|locality(?:\s+of)?)\s+([^.;\n]+)",
    re.IGNORECASE,
)
_LOCATION_STOP = re.compile(
    r"\b(?:under|below|above|budget|between|from|with|within|near|around|at|"
    r"for\s+(?:rent|sale)|to\s+(?:rent|buy)|rent|sale)\b",
    re.IGNORECASE,
)
_LOCATION_SPLIT = re.compile(r"\s*(?:,|/|\bor\b|\band\b)\s*", re.IGNORECASE)
_GENERIC_LOCATION_STARTERS = {
    "a",
    "an",
    "the",
    "any",
    "preferred",
    "residential",
    "commercial",
    "apartment",
    "flat",
    "house",
    "villa",
    "office",
    "workspace",
    "property",
    "home",
    "bhk",
    "metro",
}
_CITY_NAMES = {"bengaluru", "bangalore", "bengaluruurban", "bangaloreurban"}


def extract_unsupported_locality_mentions(text: str) -> list[str]:
    """Find explicit locality phrases in supported location contexts that are unknown."""
    unsupported: list[str] = []
    for match in _LOCATION_CONTEXT.finditer(text):
        context = match.group(0).split(maxsplit=1)[0].casefold()
        if context in {"near", "around", "at"} and extract_known_localities(
            text[:match.start()]
        ):
            continue
        phrase = _LOCATION_STOP.split(match.group(1), maxsplit=1)[0].strip()
        for part in _LOCATION_SPLIT.split(phrase):
            candidate = part.strip(" \t\r\n-")
            if not candidate:
                continue
            canonical = canonicalize_locality(candidate)
            if canonical:
                continue
            known_mentions = extract_known_localities(candidate)
            if known_mentions:
                remainder = candidate.casefold()
                for locality in known_mentions:
                    remainder = re.sub(
                        re.escape(locality),
                        "",
                        remainder,
                        count=1,
                        flags=re.IGNORECASE,
                    )
                remainder = re.sub(r"\b(?:sector|phase|block|stage)\s*\d*\b", "", remainder)
                if not remainder.strip(" \t\r\n-.,"):
                    continue
            normalized = normalize_locality(candidate)
            if normalized in _CITY_NAMES:
                continue
            first_word = re.match(r"[a-z]+", candidate.casefold())
            if first_word and first_word.group(0) in _GENERIC_LOCATION_STARTERS:
                continue
            if candidate[0].isdigit():
                continue
            if candidate not in unsupported:
                unsupported.append(candidate)
    return unsupported
