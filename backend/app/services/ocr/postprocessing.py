"""
app/services/ocr/postprocessing.py
----------------------------------
OCR output postprocessing:
- Reading-order reconstruction from bounding boxes (handles multi-column / vertical bands).
- Multilingual script & language detection for English ('en'), Hindi ('hi'), Marathi ('mr').
"""

from __future__ import annotations

from typing import Any


_MARATHI_CUES = (
    "आहे", "नाही", "नाव", "पत्ता", "दिनांक", "अर्ज", "महाराष्ट्र", "पुणे", "मुंबई", "जन्म", "गाव", "तालुका",
)
_HINDI_CUES = (
    "है", "हैं", "नहीं", "नाम", "पता", "आवेदन", "जयपुर", "राजस्थान", "भारत", "पिता", "दिनांक",
)


def detect_language_from_text(text: str, hint: str = "en") -> str:
    """
    Detect 'en', 'hi', or 'mr' from extracted text.
    Checks Devanagari Unicode range (\u0900-\u097F) and Marathi/Hindi lexical markers.
    """
    if not text:
        return hint
    has_devanagari = any("\u0900" <= ch <= "\u097F" for ch in text)
    if not has_devanagari:
        return hint if hint in ("en", "hi", "mr") else "en"

    # Explicit Marathi vowel/suffix marker 'ळ' (U+0933) or Marathi cues
    if "ळ" in text:
        return "mr"
    mr_hits = sum(1 for tok in _MARATHI_CUES if tok in text)
    hi_hits = sum(1 for tok in _HINDI_CUES if tok in text)
    if mr_hits > hi_hits:
        return "mr"
    if hint == "mr" and mr_hits >= hi_hits:
        return "mr"
    return "hi"


def sort_bboxes_reading_order(bboxes: list[dict[str, Any]], row_tolerance: float = 12.0) -> list[dict[str, Any]]:
    """
    Sort bounding-box entries into natural reading order (top-to-bottom bands, left-to-right).
    Supports both 4-point polygon bboxes [[x0,y0],[x1,y1],...] and [x0,y0,x1,y1] lists.
    """
    if not bboxes:
        return bboxes

    def _xy(item: dict[str, Any]) -> tuple[float, float]:
        bb = item.get("bbox") or []
        if not bb:
            return 0.0, 0.0
        if isinstance(bb[0], (list, tuple)):
            xs = [float(pt[0]) for pt in bb if len(pt) >= 2]
            ys = [float(pt[1]) for pt in bb if len(pt) >= 2]
            return (min(xs) if xs else 0.0), (min(ys) if ys else 0.0)
        if len(bb) >= 2:
            return float(bb[0]), float(bb[1])
        return 0.0, 0.0

    with_pos = [(item, _xy(item)) for item in bboxes]
    with_pos.sort(key=lambda t: (round(t[1][1] / max(row_tolerance, 1.0)), t[1][0]))
    return [t[0] for t in with_pos]
