import re
import unicodedata


def normalize_name(value: str) -> str:
    cleaned = " ".join(value.strip().split())
    if not cleaned:
        raise ValueError("Name is required.")
    if len(cleaned) < 2:
        raise ValueError("Name must contain at least 2 characters.")

    has_letter = False
    allowed_separators = {" ", "-", "'", "\u2019"}
    for character in cleaned:
        category = unicodedata.category(character)
        if character in allowed_separators:
            continue
        if character.isalpha() or category.startswith("M"):
            if character.isalpha():
                has_letter = True
            continue
        raise ValueError(
            "Name can contain letters, spaces, hyphens, and apostrophes only."
        )
    if not has_letter:
        raise ValueError(
            "Name can contain letters, spaces, hyphens, and apostrophes only."
        )
    return cleaned


def normalize_indian_mobile(value: str | None) -> str | None:
    if value is None or not value.strip():
        return None

    raw = value.strip()
    if re.search(r"[A-Za-z]", raw):
        raise ValueError("Phone number must contain digits only.")

    plus_country_code = raw.startswith("+")
    digits = re.sub(r"\D", "", raw)
    if plus_country_code:
        if not digits.startswith("91"):
            raise ValueError("Supported country code is +91.")
        digits = digits[2:]
    elif len(digits) == 12 and digits.startswith("91"):
        digits = digits[2:]

    if len(digits) != 10:
        raise ValueError("Indian mobile number must contain exactly 10 digits.")
    if digits[0] not in "6789":
        raise ValueError("Indian mobile number must start with 6, 7, 8, or 9.")
    return digits
