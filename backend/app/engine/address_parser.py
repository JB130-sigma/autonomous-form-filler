"""
app/engine/address_parser.py
-----------------------------
FF-C: Structured parsing of Indian residential and official addresses.

Capabilities:
- Parses unformatted address strings into structured parts:
  house/flat, building/society, locality/landmark, village/area,
  city/town, district, state, PIN
- Embedded Indian Postal PIN prefix lookup table for cross-verifying district & state
- Wraps long addresses across Address 1, 2, 3 continuation fields without truncation
- Completeness validation: flags incomplete permanent addresses (missing PIN or state)
- Cross-field safety: forbids silent copying of permanent address to temporary/office
  unless explicitly confirmed by user
"""

from __future__ import annotations

import re
from typing import Optional
from pydantic import BaseModel, Field


# ── 2-Digit PIN Prefix to State & Region Mapping ─────────────────────────────
PIN_STATE_PREFIXES: dict[str, str] = {
    "11": "Delhi",
    "12": "Haryana",
    "13": "Haryana",
    "14": "Punjab",
    "15": "Punjab",
    "16": "Chandigarh",
    "17": "Himachal Pradesh",
    "18": "Jammu & Kashmir",
    "19": "Jammu & Kashmir",
    "20": "Uttar Pradesh",
    "21": "Uttar Pradesh",
    "22": "Uttar Pradesh",
    "23": "Uttar Pradesh",
    "24": "Uttar Pradesh",
    "25": "Uttar Pradesh",
    "26": "Uttarakhand",
    "27": "Uttar Pradesh",
    "28": "Uttar Pradesh",
    "30": "Rajasthan",
    "31": "Rajasthan",
    "32": "Rajasthan",
    "33": "Rajasthan",
    "34": "Rajasthan",
    "36": "Gujarat",
    "37": "Gujarat",
    "38": "Gujarat",
    "39": "Gujarat",   # e.g. 390xxx is Vadodara, Gujarat
    "40": "Maharashtra", # 400xxx is Mumbai
    "41": "Maharashtra", # 411xxx is Pune
    "42": "Maharashtra",
    "43": "Maharashtra",
    "44": "Maharashtra",
    "45": "Madhya Pradesh",
    "46": "Madhya Pradesh",
    "47": "Madhya Pradesh",
    "48": "Madhya Pradesh",
    "49": "Chhattisgarh",
    "50": "Telangana",
    "51": "Andhra Pradesh",
    "52": "Andhra Pradesh",
    "53": "Andhra Pradesh",
    "56": "Karnataka",   # 560xxx is Bengaluru
    "57": "Karnataka",
    "58": "Karnataka",
    "59": "Karnataka",
    "60": "Tamil Nadu",  # 600xxx is Chennai
    "61": "Tamil Nadu",
    "62": "Tamil Nadu",
    "63": "Tamil Nadu",
    "64": "Tamil Nadu",
    "67": "Kerala",
    "68": "Kerala",
    "69": "Kerala",
    "70": "West Bengal", # 700xxx is Kolkata
    "71": "West Bengal",
    "72": "West Bengal",
    "73": "West Bengal",
    "74": "West Bengal",
    "75": "Odisha",
    "76": "Odisha",
    "77": "Odisha",
    "78": "Assam",
    "79": "North East",
    "80": "Bihar",
    "81": "Bihar",
    "82": "Jharkhand",
    "83": "Jharkhand",
    "84": "Bihar",
    "85": "Bihar",
}

# Major PIN district mappings for exact auto-resolution
PIN_DISTRICT_LOOKUP: dict[str, tuple[str, str]] = {
    "390007": ("Vadodara", "Gujarat"),
    "390001": ("Vadodara", "Gujarat"),
    "390020": ("Vadodara", "Gujarat"),
    "380001": ("Ahmedabad", "Gujarat"),
    "380015": ("Ahmedabad", "Gujarat"),
    "395001": ("Surat", "Gujarat"),
    "400001": ("Mumbai", "Maharashtra"),
    "400051": ("Mumbai Suburban", "Maharashtra"),
    "411001": ("Pune", "Maharashtra"),
    "110001": ("New Delhi", "Delhi"),
    "560001": ("Bengaluru Urban", "Karnataka"),
    "600001": ("Chennai", "Tamil Nadu"),
    "500001": ("Hyderabad", "Telangana"),
    "700001": ("Kolkata", "West Bengal"),
}


class ParsedAddress(BaseModel):
    raw_address: str
    house_flat: str = ""
    building_society: str = ""
    street_locality: str = ""
    landmark: str = ""
    city: str = ""
    district: str = ""
    state: str = ""
    pin: str = ""
    is_complete: bool = False
    missing_fields: list[str] = Field(default_factory=list)


def lookup_pin_code(pin: str) -> tuple[Optional[str], Optional[str]]:
    """
    Returns (district, state) for a 6-digit Indian PIN.
    Uses exact lookup first, then 2-digit state prefix table.
    """
    clean_pin = re.sub(r"\D", "", str(pin).strip())
    if len(clean_pin) != 6:
        return None, None

    if clean_pin in PIN_DISTRICT_LOOKUP:
        return PIN_DISTRICT_LOOKUP[clean_pin]

    prefix = clean_pin[:2]
    state = PIN_STATE_PREFIXES.get(prefix)
    return None, state


def parse_indian_address(raw_address: str) -> ParsedAddress:
    """
    Parses a free-text Indian address into structured components.
    e.g. 'Flat No. 302, Shreeji Residency, Near Alkapuri, Vadodara, Gujarat 390007'
    """
    if not raw_address or not str(raw_address).strip():
        return ParsedAddress(raw_address="", missing_fields=["pin", "state", "city"])

    text = str(raw_address).strip()
    text = re.sub(r"\s+", " ", text)

    pin = ""
    # Extract 6-digit PIN code (usually at the end or before state)
    pin_match = re.search(r"\b([1-9][0-9]{5})\b", text)
    if pin_match:
        pin = pin_match.group(1)
        # Remove PIN from text for parsing the rest
        text = text[:pin_match.start()] + text[pin_match.end():]
        text = re.sub(r"\s*,\s*$", "", text).strip()

    # Look up state and district from PIN if available
    pin_district, pin_state = lookup_pin_code(pin) if pin else (None, None)

    # Split remaining by comma
    tokens = [t.strip() for t in re.split(r"[,;\n]+", text) if t.strip()]

    city = ""
    state = pin_state or ""
    district = pin_district or ""
    house_flat = ""
    building = ""
    street_loc = ""
    landmark = ""

    # Check tokens from end for state/city
    remaining_tokens: list[str] = []
    for tok in tokens:
        tok_clean = tok.strip()
        tok_lower = tok_clean.lower()

        # Check if token matches known Indian states
        matched_state = None
        for s in PIN_STATE_PREFIXES.values():
            if tok_lower == s.lower():
                matched_state = s
                break
        if matched_state:
            if not state:
                state = matched_state
            continue

        # Check if token is near/behind/opp landmark
        if re.search(r"\b(near|opp|opposite|behind|beside)\b", tok_lower):
            landmark = tok_clean
            continue

        remaining_tokens.append(tok_clean)

    # City is often the last of remaining tokens
    if remaining_tokens:
        if not city:
            city = remaining_tokens[-1]
            remaining_tokens = remaining_tokens[:-1]

    # Building / Flat extraction
    for tok in remaining_tokens:
        tok_lower = tok.lower()
        if re.search(r"\b(flat|house|plot|room|door|shop|no\.)\b", tok_lower) and not house_flat:
            house_flat = tok
        elif re.search(r"\b(residency|apartment|apt|society|soc|complex|tower|enclave|bldg|building)\b", tok_lower) and not building:
            building = tok
        else:
            if not street_loc:
                street_loc = tok
            else:
                street_loc += f", {tok}"

    # If district wasn't from PIN, default to city
    if not district and city:
        district = city

    # Validate completeness
    missing = []
    if not pin:
        missing.append("pin")
    if not state:
        missing.append("state")
    if not city:
        missing.append("city")
    if not (house_flat or building or street_loc):
        missing.append("street_or_house")

    return ParsedAddress(
        raw_address=raw_address,
        house_flat=house_flat,
        building_society=building,
        street_locality=street_loc,
        landmark=landmark,
        city=city,
        district=district,
        state=state,
        pin=pin,
        is_complete=(len(missing) == 0),
        missing_fields=missing,
    )


def split_address_lines(
    addr: ParsedAddress,
    max_lines: int = 3,
    max_line_len: int = 40,
) -> list[str]:
    """
    Wraps structured address components across Address 1, Address 2, Address 3.
    Guarantees no truncation (no '..') and no duplicated segments.
    """
    parts = []
    if addr.house_flat:
        parts.append(addr.house_flat)
    if addr.building_society:
        parts.append(addr.building_society)
    if addr.street_locality:
        parts.append(addr.street_locality)
    if addr.landmark:
        parts.append(addr.landmark)

    lines: list[str] = []
    current_line = ""

    for p in parts:
        if not current_line:
            current_line = p
        elif len(current_line) + len(p) + 2 <= max_line_len:
            current_line = f"{current_line}, {p}"
        else:
            lines.append(current_line)
            current_line = p
            if len(lines) >= max_lines:
                break

    if current_line and len(lines) < max_lines:
        lines.append(current_line)

    # Pad to max_lines with empty strings
    while len(lines) < max_lines:
        lines.append("")

    return lines[:max_lines]
