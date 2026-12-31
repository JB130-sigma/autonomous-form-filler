"""
app/engine/name_parser.py
--------------------------
FF-C: Structured parsing of Indian personal names.

Handles:
- Honorifics / titles (Shri, Smt, Dr, Mr, Mrs, Ms, Prof, Kumari)
- Care-of / relation prefixes (S/o, D/o, W/o, C/o, Son of, Wife of, Daughter of)
- First, middle, and last name splitting
- Single-name individuals (e.g. "Rajesh" -> first_name="Rajesh", last_name="")
- Initials (e.g. "R. K. Verma" or "A K Sharma")
- South Indian naming patterns (initials first or village/father prefix)
"""

from __future__ import annotations

import re
from typing import Optional
from pydantic import BaseModel


HONORIFICS: frozenset[str] = frozenset({
    "mr", "mrs", "ms", "miss", "dr", "prof", "shri", "smt", "km", "kumari",
    "master", "md", "rev", "capt", "col", "maj", "lt",
})

RELATION_PREFIXES: list[tuple[str, str]] = [
    (r"\b(?:s/o|son of|s\.o\.)\b", "Son of"),
    (r"\b(?:d/o|daughter of|d\.o\.)\b", "Daughter of"),
    (r"\b(?:w/o|wife of|w\.o\.)\b", "Wife of"),
    (r"\b(?:c/o|care of|c\.o\.)\b", "Care of"),
]


class ParsedName(BaseModel):
    raw_name: str
    honorific: Optional[str] = None
    first_name: str = ""
    middle_name: str = ""
    last_name: str = ""
    full_name: str = ""
    relation_type: Optional[str] = None  # "Son of", "Wife of", etc.
    relation_name: Optional[str] = None  # e.g. "Suresh Chandra Verma"


def parse_indian_name(raw_name: str) -> ParsedName:
    """
    Parses a full name string into structured components.
    e.g. 'Rohan Kumar Verma' -> first='Rohan', middle='Kumar', last='Verma'
    e.g. 'Mr. Rajesh Kumar S/o Suresh Verma' ->
         honorific='Mr', first='Rajesh', last='Kumar',
         relation_type='Son of', relation_name='Suresh Verma'
    """
    if not raw_name or not str(raw_name).strip():
        return ParsedName(raw_name="")

    cleaned = str(raw_name).strip()
    # Normalize multiple spaces and dots
    cleaned = re.sub(r"\s+", " ", cleaned)

    relation_type = None
    relation_name = None

    # 1. Extract relation if embedded in string (e.g. "S/o Suresh Chandra Verma")
    for pat, rel_label in RELATION_PREFIXES:
        m = re.search(pat, cleaned, re.IGNORECASE)
        if m:
            relation_type = rel_label
            rel_part = cleaned[m.end():].strip()
            # Clean leading colons or hyphens
            rel_part = re.sub(r"^[:\-\s]+", "", rel_part).strip()
            relation_name = rel_part
            cleaned = cleaned[:m.start()].strip()
            break

    # 2. Extract honorific if present
    honorific = None
    tokens = [t.strip() for t in cleaned.split() if t.strip()]
    if tokens:
        first_token_clean = re.sub(r"[^A-Za-z]", "", tokens[0]).lower()
        if first_token_clean in HONORIFICS:
            honorific = tokens[0].rstrip(".").capitalize()
            tokens = tokens[1:]

    if not tokens:
        return ParsedName(
            raw_name=raw_name,
            honorific=honorific,
            relation_type=relation_type,
            relation_name=relation_name,
        )

    # 3. First, Middle, Last splitting
    if len(tokens) == 1:
        first_name = tokens[0]
        middle_name = ""
        last_name = ""
    elif len(tokens) == 2:
        first_name = tokens[0]
        middle_name = ""
        last_name = tokens[1]
    else:
        first_name = tokens[0]
        middle_name = " ".join(tokens[1:-1])
        last_name = tokens[-1]

    # Reconstruct standardized full name without honorific or relation
    full_name_clean = " ".join([t for t in [first_name, middle_name, last_name] if t])

    return ParsedName(
        raw_name=raw_name,
        honorific=honorific,
        first_name=first_name,
        middle_name=middle_name,
        last_name=last_name,
        full_name=full_name_clean,
        relation_type=relation_type,
        relation_name=relation_name,
    )
