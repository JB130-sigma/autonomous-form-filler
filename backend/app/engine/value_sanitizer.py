"""
app/engine/value_sanitizer.py
------------------------------
FF-A: Value Hygiene Layer — applied to EVERY extracted value before rendering.

Principle: a blank field is better than a wrong field.
Any value that fails hygiene checks is returned as None with a reason.
The caller must NOT render None values.

Rules applied in order:
1. None / empty → reject
2. Exceeds 500 chars → reject
3. Equals the field's own label → reject (label leakage)
4. Contains a known form-chrome / label stoplist string → reject
5. Contains pipe-joined section titles (| separated) → strip pipes, re-evaluate
6. Starts with lowercase mid-word fragment → reject
7. Is a standalone junk token (common words alone) → reject
8. Has no alphanumeric characters → reject
9. Ends with truncation marker (.., …, ...) → reject (truncation is forbidden)
10. For typed fields (ifsc/pan/aadhaar/pin/phone/vin) → extract only the regex-matching
    token, discard the rest of the string
"""

from __future__ import annotations

import re
from typing import Any, Optional

# ---------------------------------------------------------------------------
# Global label / form-chrome stoplist
# Values that CONTAIN any of these strings (case-insensitive) are rejected.
# ---------------------------------------------------------------------------
_GLOBAL_STOPLIST: list[str] = [
    "date of birth",
    "engine no:",
    "engine no.",
    "statement of account",
    "security markings",
    "hologram",
    "watermark",
    "signature of",
    "applicant's signature",
    "authorized signatory",
    "authorised signatory",
    "for office use",
    "office use only",
    "name of applicant",
    "name of the",
    "son/wife/daughter",
    "paste photo",
    "affix stamp",
    "rubber stamp",
    "page 1 of",
    "page no",
    "terms and conditions",
    "rubber stamp of",
    "attested by",
    "self attested",
    "duly notarised",
    "notary public",
    "court fee stamp",
    "affidavit",
    "undertaking",
    "declaration by",
    "photograph",
    "specimen signature",
    "official seal",
    "for bank use",
    "branch manager",
    "credit officer",
    "field investigation",
    "legal opinion",
]

# Standalone junk words — rejected when the entire value is one of these words
_STANDALONE_JUNK: set[str] = {
    "terms", "and", "or", "the", "of", "in", "at", "by", "for",
    "to", "a", "an", "is", "it", "on", "up", "so", "do", "we",
    "no", "na", "nil", "none", "null", "n/a", "-", "--", "---",
}

# ---------------------------------------------------------------------------
# Typed-field extraction patterns
# ---------------------------------------------------------------------------
_TYPED_PATTERNS: dict[str, str] = {
    "ifsc":    r"\b([A-Z]{4}0[A-Z0-9]{6})\b",
    "pan":     r"\b([A-Z]{5}[0-9]{4}[A-Z])\b",
    "aadhaar": r"\b(\d{4}\s?\d{4}\s?\d{4})\b",
    "pin":     r"\b([1-9][0-9]{5})\b",
    "phone":   r"\b([6-9][0-9]{9})\b",
    "vin":     r"\b([A-HJ-NPR-Z0-9]{17})\b",
}


def strip_pipe_junk(value: str) -> str:
    """
    Removes pipe-delimited section headers injected from source documents.
    e.g. 'UNBK0001234 | Statement of Account' → 'UNBK0001234'
    Keeps the segment before the first pipe if it contains alphanumerics.
    """
    if "|" not in value:
        return value
    parts = [p.strip() for p in value.split("|")]
    # Take the first part that has alphanumeric content
    for part in parts:
        if re.search(r"[A-Za-z0-9]", part):
            return part
    return value


def sanitize_value(
    value: Any,
    field_type: str = "text",
    form_label_tokens: Optional[set[str]] = None,
    field_label: str = "",
) -> tuple[Optional[str], str]:
    """
    Cleans and validates a raw extracted value before it is rendered onto a form.

    Parameters
    ----------
    value : Any
        Raw value from extractor / LLM / OCR.
    field_type : str
        One of: 'text', 'ifsc', 'pan', 'aadhaar', 'pin', 'phone', 'vin', 'date',
        'currency', 'name', 'address'.
    form_label_tokens : set[str] | None
        Per-form label strings (from field_detector). Value matching a label is rejected.
    field_label : str
        The specific field's own label. A value equal to the field label is always rejected.

    Returns
    -------
    (cleaned_value, reason) where cleaned_value is None if rejected.
    """
    # 1. None / empty
    if value is None:
        return None, "Value is None"
    raw = str(value).strip()
    if not raw:
        return None, "Value is empty"

    # 2. Length sanity
    if len(raw) > 500:
        return None, f"Value too long ({len(raw)} chars, max 500)"

    # 3. Truncation marker — forbidden
    if raw.endswith("..") or raw.endswith("…") or raw.endswith("..."):
        return None, f"Truncated value rejected: '{raw[-20:]}'"

    # 4. Starts with lowercase mid-word fragment
    # e.g. "s design, hologram…" or "nea.." — OCR artefacts (exempt valid emails/URLs)
    is_email = field_type == "email" or bool(re.match(r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$", raw))
    if raw and raw[0].islower() and not raw[0].isdigit() and not is_email:
        return None, f"Mid-word fragment rejected (starts lowercase): '{raw[:30]}'"

    # 5. Strip pipe junk, re-use cleaned version
    cleaned = strip_pipe_junk(raw)
    if cleaned != raw:
        raw = cleaned

    # 6. No alphanumeric characters
    if not re.search(r"[A-Za-z0-9]", raw):
        return None, f"No alphanumeric content in: '{raw}'"

    raw_lower = raw.lower()

    # 7. Field's own label leakage
    if field_label and raw_lower == field_label.lower().strip():
        return None, f"Label leakage: value equals field label '{field_label}'"

    # 8. Per-form label tokens leakage
    if form_label_tokens:
        for lbl in form_label_tokens:
            if lbl and raw_lower == lbl.lower().strip():
                return None, f"Label leakage: value equals form label '{lbl}'"

    # 9. Global stoplist containment
    for stop in _GLOBAL_STOPLIST:
        if stop in raw_lower:
            return None, f"Rejected: contains stoplist phrase '{stop}'"

    # 10. Standalone junk word check
    if raw_lower in _STANDALONE_JUNK:
        return None, f"Rejected standalone junk token: '{raw}'"

    # 11. Typed-field extraction — extract only the pattern-matching token
    if field_type in _TYPED_PATTERNS:
        pattern = _TYPED_PATTERNS[field_type]
        # Normalise spaces out of potential Aadhaar "XXXX XXXX XXXX" format
        search_str = raw.upper() if field_type != "phone" else raw
        match = re.search(pattern, search_str)
        if match:
            extracted = match.group(1).replace(" ", "")  # strip spaces from Aadhaar
            return extracted, f"Extracted {field_type.upper()} token from: '{raw[:50]}'"
        else:
            return None, f"No valid {field_type.upper()} token found in: '{raw[:50]}'"

    return raw, "OK"


def is_safe_to_render(value: Optional[str]) -> bool:
    """Convenience: returns True only when sanitize_value returned a non-None result."""
    return value is not None and len(value.strip()) > 0
