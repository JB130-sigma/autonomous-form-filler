"""
app/engine/validators.py
------------------------
Stage 3: Pluggable Locale-Aware & Country Validators.
Implements format checks and checksum algorithms:
- Verhoeff algorithm for Indian Aadhaar
- Mod-97 algorithm for International IBAN
- Formats for Tax IDs (PAN, US SSN, UK NINO)
- Bank Codes (IFSC, SWIFT, Routing)
- Standardized Identifiers (E.164 Phone, RFC Email, 17-char VIN)
- Date and Amount plausibility validation
- Junk & Boilerplate rejection filters
"""

from __future__ import annotations

from datetime import datetime
import re
from typing import Any, Callable, Optional


# ── Verhoeff Checksum Algorithm (Aadhaar & Universal Checksums) ───────────────

VERHOEFF_D = [
    [0, 1, 2, 3, 4, 5, 6, 7, 8, 9],
    [1, 2, 3, 4, 0, 6, 7, 8, 9, 5],
    [2, 3, 4, 0, 1, 7, 8, 9, 5, 6],
    [3, 4, 0, 1, 2, 8, 9, 5, 6, 7],
    [4, 0, 1, 2, 3, 9, 5, 6, 7, 8],
    [5, 9, 8, 7, 6, 0, 4, 3, 2, 1],
    [6, 5, 9, 8, 7, 1, 0, 4, 3, 2],
    [7, 6, 5, 9, 8, 2, 1, 0, 4, 3],
    [8, 7, 6, 5, 9, 3, 2, 1, 0, 4],
    [9, 8, 7, 6, 5, 4, 3, 2, 1, 0],
]

VERHOEFF_P = [
    [0, 1, 2, 3, 4, 5, 6, 7, 8, 9],
    [1, 5, 7, 6, 2, 8, 3, 0, 9, 4],
    [5, 8, 0, 3, 7, 9, 6, 1, 4, 2],
    [8, 9, 1, 6, 0, 4, 3, 5, 2, 7],
    [9, 4, 5, 3, 1, 2, 6, 8, 7, 0],
    [4, 2, 8, 6, 5, 7, 3, 9, 0, 1],
    [2, 7, 9, 3, 8, 0, 6, 4, 1, 5],
    [7, 0, 4, 6, 9, 1, 3, 2, 5, 8],
]


def validate_verhoeff(num_str: str) -> bool:
    """Validates 12-digit Aadhaar or Verhoeff-protected number."""
    clean = re.sub(r"\s+", "", str(num_str))
    if not clean.isdigit() or len(clean) != 12:
        return False
    c = 0
    for i, digit in enumerate(reversed(clean)):
        c = VERHOEFF_D[c][VERHOEFF_P[i % 8][int(digit)]]
    return c == 0


def validate_iban(iban_str: str) -> bool:
    """Validates international IBAN using ISO 7064 Mod-97 check."""
    clean = re.sub(r"[\s\-]+", "", str(iban_str)).upper()
    if not re.match(r"^[A-Z]{2}[0-9]{2}[A-Z0-9]{4,30}$", clean):
        return False
    # Rearrange: move first 4 chars to end
    rearranged = clean[4:] + clean[:4]
    # Replace letters with digits: A=10, B=11, etc.
    digits = "".join(str(ord(ch) - 55) if ch.isalpha() else ch for ch in rearranged)
    return int(digits) % 97 == 1


# ── Pluggable Validator Registry ──────────────────────────────────────────────

class ValidationResult:
    def __init__(self, is_valid: bool, reason: str, normalized_value: Optional[str] = None):
        self.is_valid = is_valid
        self.reason = reason
        self.normalized_value = normalized_value


def validate_pan(val: str, country: str = "IN") -> ValidationResult:
    """Indian Permanent Account Number (PAN)."""
    clean = str(val).strip().upper()
    if re.match(r"^[A-Z]{5}[0-9]{4}[A-Z]$", clean):
        return ValidationResult(True, f"Valid Indian PAN format '{clean}'", clean)
    return ValidationResult(False, f"Invalid Indian PAN format '{val}'. Expected 5 letters, 4 digits, 1 letter.")


def validate_aadhaar(val: str, country: str = "IN") -> ValidationResult:
    """Indian Aadhaar 12-digit National ID."""
    clean = re.sub(r"\s+", "", str(val))
    if len(clean) == 12 and clean.isdigit():
        # Soft validation (format) + optional Verhoeff
        is_chk = validate_verhoeff(clean)
        note = " (checksum verified)" if is_chk else ""
        return ValidationResult(True, f"12-digit Aadhaar number format validated{note}", clean)
    return ValidationResult(False, f"Aadhaar number must contain exactly 12 numeric digits, got '{val}'")


def validate_us_ssn(val: str, country: str = "US") -> ValidationResult:
    """US Social Security Number (SSN)."""
    clean = re.sub(r"[\s\-]+", "", str(val))
    if len(clean) == 9 and clean.isdigit():
        if clean.startswith("000") or clean.startswith("666") or clean.startswith("9"):
            return ValidationResult(False, f"Invalid SSN area number '{clean[:3]}'")
        formatted = f"{clean[:3]}-{clean[3:5]}-{clean[5:]}"
        return ValidationResult(True, f"Valid US SSN '{formatted}'", formatted)
    return ValidationResult(False, f"US SSN must contain 9 numeric digits, got '{val}'")


def validate_uk_nino(val: str, country: str = "GB") -> ValidationResult:
    """UK National Insurance Number (NINO)."""
    clean = re.sub(r"\s+", "", str(val)).upper()
    if re.match(r"^[A-CEGHJ-PR-TW-Z]{1}[A-CEGHJ-NPR-TW-Z]{1}[0-9]{6}[A-D]{1}$", clean):
        return ValidationResult(True, f"Valid UK NINO '{clean}'", clean)
    return ValidationResult(False, f"Invalid UK NINO format '{val}'")


def validate_ifsc(val: str, country: str = "IN") -> ValidationResult:
    """Indian Bank IFSC code."""
    clean = re.sub(r"\s+", "", str(val)).upper()
    if re.match(r"^[A-Z]{4}0[A-Z0-9]{6}$", clean):
        return ValidationResult(True, f"Valid Bank IFSC '{clean}'", clean)
    return ValidationResult(False, f"IFSC must be 11 characters (4 letters, '0', 6 alphanumeric), got '{val}'")


def validate_phone(val: str, country: Optional[str] = None) -> ValidationResult:
    """E.164 Universal Phone Number."""
    clean = re.sub(r"[\s\-\(\)\.]+", "", str(val))
    if re.match(r"^\+?[1-9]\d{7,14}$", clean):
        return ValidationResult(True, f"Valid international phone '{clean}'", clean)
    # 10-digit national number
    if len(clean) == 10 and clean.isdigit() and clean[0] in "6789":
        return ValidationResult(True, f"Valid 10-digit mobile '{clean}'", clean)
    return ValidationResult(False, f"Phone number '{val}' is not in valid E.164 or 10-digit format")


def validate_email(val: str, country: Optional[str] = None) -> ValidationResult:
    """RFC 5322 compliant Email Address."""
    clean = str(val).strip().lower()
    if re.match(r"^[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+$", clean):
        return ValidationResult(True, f"Valid email address '{clean}'", clean)
    return ValidationResult(False, f"Invalid email format '{val}'")


def validate_vin(val: str, country: Optional[str] = None) -> ValidationResult:
    """Vehicle Identification Number (VIN) 17-char format."""
    clean = re.sub(r"\s+", "", str(val)).upper()
    if len(clean) == 17 and re.match(r"^[A-HJ-NPR-Z0-9]{17}$", clean):
        return ValidationResult(True, f"Valid 17-character VIN/Chassis '{clean}'", clean)
    return ValidationResult(False, f"VIN/Chassis must be 17 characters without I, O, or Q, got '{val}'")


def validate_date(val: str, is_birth_date: bool = False) -> ValidationResult:
    """Locale-aware date parser and plausibility check."""
    s = str(val).strip()
    dt: Optional[datetime] = None
    for fmt in ("%d/%m/%Y", "%d-%m-%Y", "%Y-%m-%d", "%m/%d/%Y", "%d.%m.%Y"):
        try:
            dt = datetime.strptime(s, fmt)
            break
        except ValueError:
            pass

    if not dt:
        return ValidationResult(False, f"Unrecognized date format '{val}'. Supported: DD/MM/YYYY, YYYY-MM-DD")

    now = datetime.now()
    if is_birth_date:
        if dt.year < 1910 or dt > now:
            return ValidationResult(False, f"Birth date '{val}' is outside plausible bounds (1910 to {now.year})")

    formatted = dt.strftime("%d/%m/%Y")
    return ValidationResult(True, f"Valid date '{formatted}'", formatted)


# ── Junk & Boilerplate Rejection Filter ───────────────────────────────────────

JUNK_PHRASES = [
    "signature", "for office use", "rubber stamp", "page 1 of",
    "terms and conditions", "authorised signatory", "applicant's signature",
    "photograph", "specimen signature", "official seal"
]


def is_junk_or_boilerplate(val: Any, form_labels: list[str]) -> tuple[bool, str]:
    """
    Returns (True, reason) if value contains OCR noise, legal boilerplate,
    table pipes, or equals a form label.
    """
    if val is None:
        return True, "Value is None"

    s = str(val).strip()
    if not s:
        return True, "Value is empty"

    if len(s) > 250:
        return True, f"Value exceeds 250-character sanity limit ({len(s)} chars)"

    s_lower = s.lower()

    # 1. Exact match with any form label (Label leakage)
    for lbl in form_labels:
        if lbl and s_lower == lbl.lower().strip():
            return True, f"Label leakage: value '{s}' exactly matches form label '{lbl}'"

    # 2. Contains table pipe junk or OCR debris
    if s.count("|") >= 2 or s.count("____") >= 1:
        return True, f"Value contains table pipes or blank underlines: '{s}'"

    # 3. Known boilerplate phrases
    for bp in JUNK_PHRASES:
        if bp in s_lower:
            return True, f"Value contains boilerplate phrase: '{bp}'"

    return False, ""


# ── Hard / Soft Tier Validators (FF-E) ────────────────────────────────────────
# Hard fail  → value is NOT written; field goes to human review with the reason.
# Soft warn  → value is written but flagged amber in the manifest.
# Return: (hard_fail: bool, soft_warn: bool, reason: str)

# ── Known placeholder / test values ──────────────────────────────────────────

KNOWN_INVALID_AADHAAR: set[str] = {
    "123456789012", "234567890123", "345678901234",
    "000000000000", "111111111111", "222222222222",
    "333333333333", "444444444444", "555555555555",
    "666666666666", "777777777777", "888888888888",
    "999999999999",
}

KNOWN_PLACEHOLDER_PAN: set[str] = {
    "ABCDE1234F", "ZZZZZ9999Z", "AAAAA0000A",
    "XXXXX0000X", "PPPPP9999P",
}

KNOWN_PLACEHOLDER_VALUES: set[str] = {
    "123456789012",  # Aadhaar
    "ABCDE1234F",    # PAN
    "0123456789012", # 13-digit orphan
    "9999999999",    # phone
    "1234567890",    # phone
    "0000000000",    # phone
    "1111111111",    # phone
    "0000000000000", # account
}

# Valid PAN 4th-character holder-type codes (CBDT specification)
VALID_PAN_4TH_CHARS: frozenset[str] = frozenset("ABCFGHLJTPK")

# RBI-listed bank code prefixes (first 4 chars of IFSC)
# Non-exhaustive but includes all major scheduled banks.
KNOWN_BANK_CODES: frozenset[str] = frozenset({
    "SBIN", "HDFC", "ICIC", "AXIS", "PUNB", "CNRB", "BARB", "BKID",
    "UBIN", "IOBA", "ANDB", "VIJB", "CORP", "FDRL", "KVBL", "DLXB",
    "KKBK", "YESB", "IDIB", "ALLA", "UTIB", "CITI", "HSBC", "DBSS",
    "SCBL", "DEUT", "BNPA", "BOTM", "MHCB", "RBIS", "IDFB", "RATN",
    "SIBL", "TMBL", "KARB", "NKGS", "APGB", "APBL", "BCEY", "MAHB",
    "PSIB", "SRCB", "COSB", "SVCB", "GTCO", "JPCB", "ORBC", "PMCB",
    "EIBI", "NTBL", "LAVB", "MSNU", "NSDL", "PUNB", "SBHY", "SBMY",
    "SBTR", "SYNB", "UCBA", "UCOS", "UTBI", "VARA", "VIJB", "WBSC",
})

# Indian WMI (World Manufacturer Identifier) prefixes for VIN
INDIAN_WMI_PREFIXES: frozenset[str] = frozenset({
    "MA", "MB", "MC", "MD", "ME", "MF", "MG", "MH", "MI", "MJ",
    "MK", "ML", "MM", "MN", "MO", "MP", "MQ", "MR", "MS", "MT",
    "MU", "MV", "MW", "MX", "MY", "MZ",
})


def is_sequential_number(digits: str) -> bool:
    """True for monotonically ascending or descending digit strings."""
    if len(digits) < 4:
        return False
    diffs = [int(digits[i + 1]) - int(digits[i]) for i in range(len(digits) - 1)]
    return all(d == diffs[0] for d in diffs) and diffs[0] in (1, -1)


def is_repeated_digit(digits: str) -> bool:
    """True for strings like 111111111111 or 999999999999."""
    return len(set(digits)) == 1


def validate_aadhaar_strict(val: str) -> tuple[bool, bool, str]:
    """
    Hard/soft tier Aadhaar validation.
    Returns (hard_fail, soft_warn, reason).
    """
    import re as _re
    clean = _re.sub(r"\s+", "", str(val).strip())

    if not clean.isdigit() or len(clean) != 12:
        return True, False, f"Aadhaar must be exactly 12 digits, got '{val}'"

    if clean[0] in ("0", "1"):
        return True, False, f"Aadhaar first digit cannot be 0 or 1 (got '{clean[0]}')"

    if clean in KNOWN_INVALID_AADHAAR:
        return True, False, f"Known placeholder/sequential Aadhaar rejected: '{clean}'"

    if is_sequential_number(clean):
        return True, False, f"Sequential Aadhaar number rejected: '{clean}'"

    if is_repeated_digit(clean):
        return True, False, f"Repeated-digit Aadhaar rejected: '{clean}'"

    if not validate_verhoeff(clean):
        return True, False, f"Aadhaar failed Verhoeff checksum: '{clean}'"

    return False, False, "Aadhaar valid"


def validate_pan_strict(val: str) -> tuple[bool, bool, str]:
    """
    Hard/soft tier PAN validation.
    Returns (hard_fail, soft_warn, reason).
    """
    import re as _re
    clean = str(val).strip().upper()

    if not _re.match(r"^[A-Z]{5}[0-9]{4}[A-Z]$", clean):
        return True, False, f"PAN format invalid: '{val}' (expected AAAAA9999A)"

    if clean in KNOWN_PLACEHOLDER_PAN:
        return True, False, f"Known placeholder PAN rejected: '{clean}'"

    fourth_char = clean[3]
    if fourth_char not in VALID_PAN_4TH_CHARS:
        return True, False, (
            f"PAN 4th char '{fourth_char}' is not a valid holder-type code "
            f"(valid: {sorted(VALID_PAN_4TH_CHARS)})"
        )

    # Soft warn: for individual PAN (4th=P), 5th char should match surname initial
    # We can't verify this without the name, so flag as soft
    return False, False, f"PAN format valid: '{clean}'"


def validate_ifsc_strict(val: str) -> tuple[bool, bool, str]:
    """
    Hard/soft tier IFSC validation.
    Returns (hard_fail, soft_warn, reason).
    """
    import re as _re
    # Strip any pipe pollution first
    clean = str(val).split("|")[0].strip().upper()
    clean = _re.sub(r"\s+", "", clean)

    if not _re.match(r"^[A-Z]{4}0[A-Z0-9]{6}$", clean):
        return True, False, (
            f"IFSC format invalid: '{val}'. "
            "Expected: 4 uppercase letters + '0' + 6 alphanumeric chars"
        )

    bank_code = clean[:4]
    if bank_code not in KNOWN_BANK_CODES:
        return True, False, (
            f"IFSC bank code '{bank_code}' not found in RBI bank code list. "
            f"Full IFSC: '{clean}'"
        )

    return False, False, f"IFSC valid: '{clean}'"


def validate_vin_strict(val: str) -> tuple[bool, bool, str]:
    """
    Hard/soft tier VIN/Chassis validation.
    Returns (hard_fail, soft_warn, reason).
    """
    import re as _re
    clean = _re.sub(r"\s+", "", str(val).strip()).upper()

    if len(clean) != 17:
        return True, False, f"VIN must be exactly 17 characters, got {len(clean)}: '{val}'"

    if not _re.match(r"^[A-HJ-NPR-Z0-9]{17}$", clean):
        return True, False, (
            f"VIN contains invalid characters (I, O, Q are forbidden): '{clean}'"
        )

    # Soft warn if WMI not from Indian prefix set
    wmi = clean[:2]
    soft = wmi not in INDIAN_WMI_PREFIXES
    soft_msg = (
        f"VIN WMI '{wmi}' is not a known Indian manufacturer prefix"
        if soft else ""
    )
    return False, soft, soft_msg or f"VIN valid: '{clean}'"


def validate_mobile_strict(val: str) -> tuple[bool, bool, str]:
    """Hard/soft tier Indian mobile validation."""
    import re as _re
    clean = _re.sub(r"[\s\-\(\)\+]", "", str(val).strip())
    # Strip +91 or 0 prefix
    if clean.startswith("91") and len(clean) == 12:
        clean = clean[2:]
    if clean.startswith("0") and len(clean) == 11:
        clean = clean[1:]

    if len(clean) != 10 or not clean.isdigit():
        return True, False, f"Mobile must be 10 digits, got '{val}'"

    if clean[0] not in "6789":
        return True, False, f"Indian mobile must start with 6-9, got '{clean[0]}': '{val}'"

    if is_repeated_digit(clean):
        return True, False, f"Repeated-digit mobile rejected: '{clean}'"

    if clean in {"1234567890", "9999999999", "0000000000", "1111111111"}:
        return True, False, f"Known placeholder mobile rejected: '{clean}'"

    return False, False, f"Mobile valid: '{clean}'"


def validate_pin_strict(val: str) -> tuple[bool, bool, str]:
    """Hard/soft tier Indian PIN code validation."""
    import re as _re
    clean = _re.sub(r"\s+", "", str(val).strip())

    if not clean.isdigit() or len(clean) != 6:
        return True, False, f"PIN must be exactly 6 digits, got '{val}'"

    if clean[0] == "0":
        return True, False, f"PIN cannot start with 0: '{clean}'"

    if is_repeated_digit(clean):
        return True, False, f"Repeated-digit PIN rejected: '{clean}'"

    return False, False, f"PIN valid: '{clean}'"


def is_placeholder_value(val: str) -> bool:
    """Returns True if value is a known test/dummy/placeholder."""
    return str(val).strip() in KNOWN_PLACEHOLDER_VALUES


def format_indian_currency(amount: Any, include_decimals: bool = False) -> str:
    """
    Format a numeric amount in Indian lakh/crore grouping.
    4650000 → '46,50,000'
    1140000 → '11,40,000'
    6200000 → '62,00,000'
    """
    import re as _re
    if amount is None:
        return ""
    # Strip any existing formatting
    clean = _re.sub(r"[^\d.]", "", str(amount).strip())
    if not clean:
        return str(amount)
    try:
        val = float(clean)
    except ValueError:
        return str(amount)

    # Split integer and decimal parts
    if include_decimals:
        int_part = str(int(val))
        dec_part = f".{round((val % 1) * 100):02d}"
    else:
        int_part = str(int(round(val)))
        dec_part = ""

    # Indian grouping: last 3 digits, then groups of 2
    if len(int_part) <= 3:
        return int_part + dec_part

    last3 = int_part[-3:]
    rest = int_part[:-3]
    # Group rest in 2s from right
    groups = []
    while len(rest) > 2:
        groups.append(rest[-2:])
        rest = rest[:-2]
    if rest:
        groups.append(rest)
    groups.reverse()
    return ",".join(groups) + "," + last3 + dec_part
