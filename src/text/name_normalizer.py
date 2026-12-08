from __future__ import annotations

import re
import unicodedata
from typing import Any


def normalize_planet_name(name: Any) -> str | None:
    if name is None:
        return None
    text = str(name).strip()
    if not text or text.lower() in {"nan", "none", "null", "n/a", "na"}:
        return None

    text = re.sub(r"[\u2010-\u2015\u2212]", "-", text)
    text = unicodedata.normalize("NFKD", text)
    text = "".join(ch for ch in text if not unicodedata.combining(ch))
    text = text.lower()

    text = re.sub(r"\[[^\]]*\]", "", text).strip()
    text = re.sub(r"[^a-z0-9\- ]+", " ", text)
    text = re.sub(r"\s*-\s*", "-", text)
    text = re.sub(r"\s+", " ", text).strip()
    return text or None


def extract_planet_text_features(planet_name: Any) -> dict[str, Any]:
    raw_str = "" if planet_name is None else str(planet_name).strip()
    norm = normalize_planet_name(raw_str) or ""

    designation_match = re.search(r"(?:\s|-)?([b-z])$", norm)
    planet_letter = designation_match.group(1) if designation_match else None

    has_catalog_prefix = bool(
        re.match(
            r"^(kepler|toi|k2|hd|hr|gj|gl|hat-p|hats|wasp|corot|trappist|lhs|ross|wolf|tau)\b",
            norm,
        )
    )
    has_bracket_note = bool(re.search(r"\[[^\]]+\]", raw_str))
    token_count = len([t for t in norm.split() if t])

    return {
        "normalized_planet_name": norm or None,
        "planet_designation_letter": planet_letter,
        "has_catalog_prefix": has_catalog_prefix,
        "has_bracket_note": has_bracket_note,
        "name_token_count": token_count,
    }
