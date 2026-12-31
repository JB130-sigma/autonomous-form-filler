"""
app/engine/normalizers.py
-------------------------
Stage 4: Pure Normalization & Value Transformation Functions.
Transforms raw values into exact strings to write:
- Names: split/merge, title case or uppercase, initials, surname first
- Dates: format string conversion (DD/MM/YYYY, YYYY-MM-DD), comb 1-char-per-cell
- Numbers/Amounts: Indian (12,34,567) vs Western (1,234,567) grouping, decimals
- Text: uppercase enforcement, whitespace collapsing, deduplicated segments
- Addresses: line splitting without repeating components
- Choices/Enums: option synonym matching
- Field fit: text width estimation, font scaling floor, N/A fallback
"""

from __future__ import annotations

from datetime import datetime
import re
from typing import Any, Optional


# ── Text & String Normalization ──────────────────────────────────────────────

def normalize_text(text: Any, uppercase: bool = True, max_len: Optional[int] = None) -> str:
    """Collapses spaces, strips punctuation debris, and enforces uppercase."""
    if text is None:
        return ""
    s = str(text).strip()
    # Collapse multiple spaces and newlines
    s = re.sub(r"\s+", " ", s)
    # Collapse repeated commas or hyphens
    s = re.sub(r",\s*,+", ", ", s)
    s = re.sub(r"-{2,}", "-", s)

    if uppercase:
        s = s.upper()

    if max_len and len(s) > max_len:
        s = s[:max_len].strip()

    return s


def normalize_name(
    name: str,
    target_format: str = "full",  # "full" | "given" | "family" | "surname_first"
    uppercase: bool = True,
) -> str:
    """Formats personal name according to form requirements."""
    clean = normalize_text(name, uppercase=uppercase)
    parts = clean.split()
    if not parts:
        return ""

    if target_format == "given":
        return parts[0]
    elif target_format == "family":
        return parts[-1] if len(parts) > 1 else ""
    elif target_format == "surname_first":
        if len(parts) > 1:
            return f"{parts[-1]} {' '.join(parts[:-1])}"
        return clean

    return clean


# ── Date Normalization ───────────────────────────────────────────────────────

def normalize_date(
    date_val: Any,
    target_format: str = "%d/%m/%Y",
    comb_mode: bool = False,
) -> str:
    """
    Parses date and outputs formatted string.
    If comb_mode=True, returns digits only in target_format order (e.g. '15081985'),
    stripping all delimiters so each character fits precisely into one comb cell.
    Handles 4-digit and 2-digit years and invalid dates.
    """
    if not date_val:
        return ""

    s = str(date_val).strip()
    if not s:
        return ""

    # If it's already an 8-digit string DDMMYYYY or YYYYMMDD
    if s.isdigit() and len(s) == 8:
        if s.startswith(("19", "20")):
            try:
                dt = datetime.strptime(s, "%Y%m%d")
            except ValueError:
                dt = None
        else:
            try:
                dt = datetime.strptime(s, "%d%m%Y")
            except ValueError:
                dt = None
    else:
        dt = None
        formats = (
            "%d/%m/%Y", "%d-%m-%Y", "%Y-%m-%d", "%m/%d/%Y", "%d.%m.%Y",
            "%Y/%m/%d", "%d %b %Y", "%d %B %Y",
            # 2-digit year formats
            "%d/%m/%y", "%d-%m-%y", "%m/%d/%y", "%y-%m-%d", "%d.%m.%y",
        )
        for fmt in formats:
            try:
                dt = datetime.strptime(s, fmt)
                current_year = datetime.now().year
                if "%y" in fmt and dt.year > current_year:
                    dt = dt.replace(year=dt.year - 100)
                break
            except ValueError:
                pass

    if not dt:
        # Invalid or unparseable date
        if comb_mode:
            # Strictly return digits only for comb cells; no delimiters
            return re.sub(r"\D+", "", s)
        return s

    out_str = dt.strftime(target_format)
    if comb_mode:
        # Strictly return digits only
        out_str = re.sub(r"\D+", "", out_str)
    return out_str


# ── Amount & Number Normalization ────────────────────────────────────────────

def normalize_amount(
    amount_val: Any,
    style: str = "indian",  # "indian" | "western" | "plain"
    decimals: int = 2,
    currency_symbol: Optional[str] = None,
) -> str:
    """
    Formats monetary amounts.
    Indian style: 12,34,567.00
    Western style: 1,234,567.00
    """
    if amount_val is None:
        return ""

    # Strip existing currency symbols and commas
    clean = re.sub(r"[^\d.]+", "", str(amount_val).strip())
    try:
        val = float(clean)
    except ValueError:
        return str(amount_val).strip()

    if style == "plain":
        return f"{val:.{decimals}f}"

    if style == "western":
        formatted = f"{val:,.{decimals}f}"
    else:
        # Indian lakh/crore grouping
        parts = f"{val:.{decimals}f}".split(".")
        int_part = parts[0]
        dec_part = parts[1] if len(parts) > 1 else ""

        if len(int_part) <= 3:
            grouped = int_part
        else:
            last_3 = int_part[-3:]
            rest = int_part[:-3]
            # Group in 2s
            rest_grouped = re.sub(r"\B(?=(\d{2})+(?!\d))", ",", rest)
            grouped = f"{rest_grouped},{last_3}"

        formatted = f"{grouped}.{dec_part}" if decimals > 0 else grouped

    if currency_symbol:
        return f"{currency_symbol} {formatted}"
    return formatted


# ── Address Normalization ────────────────────────────────────────────────────

def normalize_address(address_val: Any, max_line_len: int = 50) -> list[str]:
    """
    Splits address across multiple lines at clean word boundaries without
    duplicating segments.
    """
    if not address_val:
        return [""]

    s = normalize_text(address_val, uppercase=False)
    # Split on existing newlines or commas
    tokens = [t.strip() for t in re.split(r"[,;\n]+", s) if t.strip()]

    lines: list[str] = []
    current_line = ""

    for tok in tokens:
        if not current_line:
            current_line = tok
        elif len(current_line) + len(tok) + 2 <= max_line_len:
            current_line = f"{current_line}, {tok}"
        else:
            lines.append(current_line)
            current_line = tok

    if current_line:
        lines.append(current_line)

    return lines if lines else [""]


# ── Option & Enum Matching ───────────────────────────────────────────────────

def match_option_choice(choice_val: Any, option_labels: list[str]) -> Optional[str]:
    """
    Matches a user value or boolean to one of the form's option labels.
    Checks exact matches first before substring search to avoid false positives (e.g. 'male' in 'female').
    """
    if choice_val is None:
        return None

    s = str(choice_val).strip().lower()

    # Pass 1: Exact string match
    for opt in option_labels:
        if opt.lower().strip() == s:
            return opt

    # Pass 2: Boolean mapping
    if s in ("true", "yes", "y", "1"):
        for opt in option_labels:
            if opt.lower() in ("yes", "y", "true", "individual", "resident", "ri", "salaried", "new"):
                return opt
    if s in ("false", "no", "n", "0"):
        for opt in option_labels:
            if opt.lower() in ("no", "n", "false", "non-resident", "nri"):
                return opt

    # Pass 3: Word boundary match
    for opt in option_labels:
        opt_clean = opt.lower().strip()
        if re.search(rf"\b{re.escape(opt_clean)}\b", s) or re.search(rf"\b{re.escape(s)}\b", opt_clean):
            return opt

    return None


# ── Field-Fit & Font Scaling ─────────────────────────────────────────────────

def check_no_truncation(value: str) -> bool:
    """Returns True if value does NOT end with a truncation marker (.., …, ...)."""
    return not (value.endswith("..") or value.endswith("…") or value.endswith("..."))


def calculate_field_fit(
    text: str,
    field_width: float,
    base_font_size: float = 9.0,
    min_font_size: float = 6.5,
    char_width_factor: float = 0.55,
) -> tuple[Optional[str], float]:
    """
    Calculates whether text fits in the field and returns the fitted value.

    FF-B compliance — truncation is FORBIDDEN:
      1. Fits as-is → return (text, font_size)
      2. Scale font down to min_font_size (6.5pt) → return if fits
      3. Apply safe abbreviations → return if fits at min size
      4. Still overflows → return (None, min_font_size) ← caller must flag for annexure/review
         NEVER return a truncated or clipped string.

    Returns
    -------
    (fitted_text, final_font_size)
    fitted_text is None when no fitting strategy worked (needs annexure / review).
    """
    if not text:
        return "", base_font_size

    def _fits(t: str, size: float) -> bool:
        return len(t) * (size * char_width_factor) <= field_width - 4

    # Step 1: fits at base size
    if _fits(text, base_font_size):
        return text, base_font_size

    # Step 2: scale font down to min
    needed_size = (field_width - 4) / (len(text) * char_width_factor)
    if needed_size >= min_font_size:
        return text, round(max(min_font_size, needed_size), 1)

    # Step 3: safe abbreviations at min font
    abbrev_map = {
        "LIMITED":   "LTD",
        "PRIVATE":   "PVT",
        "ROAD":      "RD",
        "STREET":    "ST",
        "SECTOR":    "SEC",
        "APARTMENT": "APT",
        "FLOOR":     "FLR",
        "BUILDING":  "BLDG",
        "NAGAR":     "NGR",
        "RESIDENCY": "RESCY",
        "SOCIETY":   "SOC",
        "COMPLEX":   "CMPLX",
    }
    abbrev_text = text
    for full, abb in abbrev_map.items():
        abbrev_text = re.sub(rf"\b{full}\b", abb, abbrev_text)

    if _fits(abbrev_text, min_font_size):
        return abbrev_text, min_font_size

    # Step 4: still overflows — signal to caller (must use annexure or review)
    # NEVER return a clipped or '..'-suffixed string.
    return None, min_font_size


# ── FF-F: Locale-Correct Field Formatting ────────────────────────────────────

def format_field_value(
    field_kind: str,
    value: Any,
    unit_in_label: bool = False,
    country_code_in_form: bool = False,
) -> str:
    """
    Central formatter. Applies locale-correct formatting based on the field's declared kind.

    Parameters
    ----------
    field_kind : str
        One of: 'currency' | 'area' | 'phone' | 'id' | 'percentage' | 'text' | 'name'
    value : Any
        Raw or lightly-cleaned value.
    unit_in_label : bool
        If True (e.g., label already says "(Sq Ft)"), omit the unit from the value.
    country_code_in_form : bool
        If True (form shows a country-code box like +91), include country code in phone.

    Returns
    -------
    Formatted string suitable for writing onto an Indian form.
    """
    if value is None:
        return ""
    s = str(value).strip()

    if field_kind == "currency":
        # Indian lakh/crore grouping; no Rs prefix (form prints it)
        from app.engine.validators import format_indian_currency
        return format_indian_currency(s, include_decimals=False)

    elif field_kind == "area":
        # Strip any unit suffix if the label already has the unit
        num_only = re.sub(r"[^\d.]", "", s)
        if unit_in_label:
            return num_only
        return f"{num_only} sq.ft." if num_only else s

    elif field_kind == "phone":
        # 10-digit Indian mobile — no +91 unless form shows country-code box
        digits = re.sub(r"[\s\-\(\)\+]", "", s)
        if digits.startswith("91") and len(digits) == 12:
            digits = digits[2:]
        if digits.startswith("0") and len(digits) == 11:
            digits = digits[1:]
        if country_code_in_form and len(digits) == 10:
            return f"+91{digits}"
        return digits[:10] if len(digits) >= 10 else digits

    elif field_kind == "id":
        # Strip spaces from IDs (PAN/Aadhaar/IFSC) — form draws the boxes
        return re.sub(r"\s+", "", s).upper()

    elif field_kind == "percentage":
        num = re.sub(r"[^\d.]", "", s)
        try:
            return f"{float(num):.2f}%"
        except ValueError:
            return s

    elif field_kind == "name":
        return normalize_text(s, uppercase=True)

    else:
        return s
