"""
tests/golden/test_regression_gate.py
--------------------------------------
FF-L: Regression gate for the two golden forms.

Every defect row from the MASTER PROMPT v2 evidence table is covered here.
CI must never regress: these tests must always pass after the fixes.

Negative strings that must NEVER appear in rendered output:
- "Engine No:" inside an address value
- "Date of Birth" as a standalone field value
- ".." or "…" as a suffix
- "| Statement of Account" in any value
- "security markings" in any value
- "terms" as a standalone word
- "NMSHK3XC2L4P567890" (18-char invalid VIN)
- "123456789012" accepted as valid Aadhaar
- "ABCDE1234F" accepted as valid PAN
"""

from __future__ import annotations

import json
import os
import pytest

# ── Module imports ────────────────────────────────────────────────────────────

from app.engine.value_sanitizer import sanitize_value, strip_pipe_junk
from app.engine.validators import (
    format_indian_currency,
    is_placeholder_value,
    validate_aadhaar,
    validate_aadhaar_strict,
    validate_ifsc,
    validate_ifsc_strict,
    validate_pan,
    validate_pan_strict,
    validate_vin,
    validate_vin_strict,
    validate_mobile_strict,
    validate_pin_strict,
)
from app.engine.normalizers import (
    calculate_field_fit,
    check_no_truncation,
    format_field_value,
)

GOLDEN_DIR = os.path.dirname(__file__)


# ── Golden input files ────────────────────────────────────────────────────────

def test_golden_files_exist():
    """Both golden input JSON files must be present."""
    assert os.path.exists(os.path.join(GOLDEN_DIR, "form20_input.json"))
    assert os.path.exists(os.path.join(GOLDEN_DIR, "home_loan_input.json"))


def test_golden_form20_input_loads():
    with open(os.path.join(GOLDEN_DIR, "form20_input.json"), encoding="utf-8") as f:
        data = json.load(f)
    assert data["form_type"] == "RTO_FORM_20"
    assert "applicant" in data
    assert "vehicle" in data


def test_golden_home_loan_input_loads():
    with open(os.path.join(GOLDEN_DIR, "home_loan_input.json"), encoding="utf-8") as f:
        data = json.load(f)
    assert data["form_type"] == "HOME_LOAN_APPLICATION"
    assert "applicant" in data
    assert "loan" in data


# ── FF-A: Value hygiene / label-leak regression ───────────────────────────────

class TestNegativeRegressionStrings:
    """
    These exact strings from the defect evidence must NEVER pass sanitize_value().
    """

    def test_engine_no_in_address_rejected(self):
        """F20-1: Label text 'Engine No:' must never leak into an address field."""
        bad = "Vadodara, Gujarat, Engine No:"
        result, reason = sanitize_value(bad, field_type="text", field_label="Permanent Address")
        assert result is None, f"Expected rejection but got: {result!r} — {reason}"

    def test_date_of_birth_as_value_rejected(self):
        """HL-1: Literal 'Date of Birth' must never be written as a value."""
        result, reason = sanitize_value("Date of Birth", field_type="text")
        assert result is None, f"Expected rejection but got: {result!r}"

    def test_truncation_suffix_rejected(self):
        """HL-3/HL-4: Values ending in '..' or '…' are forbidden."""
        for bad in ["Flat No. 302, Shreeji Residency, Nea..", "Nexbr..", "Pearl.."]:
            result, reason = sanitize_value(bad, field_type="text")
            assert result is None, f"Truncated value should be rejected: {bad!r}"

    def test_pipe_statement_of_account_rejected(self):
        """HL-11: '| Statement of Account' contamination must be stripped/rejected."""
        bad = "UNBK0001234 | Statement of Account"
        # For IFSC typed field, extracts token but IFSC validation will reject UNBK
        result, reason = sanitize_value(bad, field_type="ifsc")
        # Either None (rejected) or only the IFSC token without the pipe garbage
        if result is not None:
            assert "Statement of Account" not in result
            assert "|" not in result

    def test_security_markings_fragment_rejected(self):
        """HL-12: OCR fragment 's design, hologram, or security markings.' rejected."""
        bad = "s design, hologram, or security markings."
        result, reason = sanitize_value(bad, field_type="text")
        assert result is None, f"Fragment should be rejected: {bad!r}"

    def test_standalone_terms_rejected(self):
        """F20-2: Standalone junk token 'terms' must be rejected."""
        result, reason = sanitize_value("terms", field_type="text")
        assert result is None, f"'terms' should be rejected as junk"

    def test_label_equals_value_rejected(self):
        """General: value that equals a form label must be rejected."""
        result, reason = sanitize_value(
            "Date of Birth",
            field_type="text",
            form_label_tokens={"Date of Birth", "Full Name", "Mobile No"},
        )
        assert result is None

    def test_mid_word_fragment_rejected(self):
        """HL-12: OCR mid-word fragment starting lowercase rejected."""
        result, reason = sanitize_value("s design, hologram", field_type="text")
        assert result is None


# ── FF-E: Validator hard/soft tier tests ─────────────────────────────────────

class TestAadhaarStrictValidation:
    """HL-6 coverage."""

    def test_sequential_aadhaar_hard_fail(self):
        """123456789012 must be HARD FAIL (starts with 1, sequential)."""
        hard, soft, reason = validate_aadhaar_strict("123456789012")
        assert hard is True, f"Expected hard fail, got: hard={hard} reason={reason}"

    def test_starts_with_zero_hard_fail(self):
        """Aadhaar starting with 0 must be HARD FAIL."""
        hard, soft, reason = validate_aadhaar_strict("023456789012")
        assert hard is True

    def test_starts_with_one_hard_fail(self):
        """Aadhaar starting with 1 must be HARD FAIL."""
        hard, soft, reason = validate_aadhaar_strict("123456789012")
        assert hard is True

    def test_repeated_digit_aadhaar_hard_fail(self):
        """111111111111 must be HARD FAIL."""
        hard, soft, reason = validate_aadhaar_strict("111111111111")
        assert hard is True

    def test_wrong_length_aadhaar_hard_fail(self):
        """Non-12-digit number must be HARD FAIL."""
        hard, soft, reason = validate_aadhaar_strict("12345")
        assert hard is True

    def test_verhoeff_fail_aadhaar_hard_fail(self):
        """Aadhaar that fails Verhoeff checksum must be HARD FAIL."""
        # 234567890125 starts with 2 (OK) but has wrong Verhoeff checksum
        hard, soft, reason = validate_aadhaar_strict("234567890125")
        assert hard is True, f"Expected hard fail (bad Verhoeff), got: {reason}"

    def test_old_validate_aadhaar_still_works(self):
        """Existing validate_aadhaar() function still returns ValidationResult."""
        result = validate_aadhaar("234567890121")
        assert hasattr(result, "is_valid")


class TestPanStrictValidation:
    """HL-7 coverage."""

    def test_placeholder_pan_hard_fail(self):
        """ABCDE1234F is a known placeholder — HARD FAIL."""
        hard, soft, reason = validate_pan_strict("ABCDE1234F")
        assert hard is True, f"Expected hard fail: {reason}"

    def test_invalid_4th_char_hard_fail(self):
        """4th char D is not in VALID_PAN_4TH_CHARS — HARD FAIL."""
        hard, soft, reason = validate_pan_strict("ABCDE1234F")
        assert hard is True

    def test_wrong_format_hard_fail(self):
        """Wrong format PAN must be HARD FAIL."""
        hard, soft, reason = validate_pan_strict("ABC123456")
        assert hard is True

    def test_valid_pan_passes(self):
        """Valid PAN with correct format should pass."""
        hard, soft, reason = validate_pan_strict("ABCPK1234F")
        assert hard is False, f"Should pass: {reason}"


class TestVinStrictValidation:
    """F20-3 coverage."""

    def test_18_char_vin_hard_fail(self):
        """NMSHK3XC2L4P567890 is 18 chars — HARD FAIL."""
        hard, soft, reason = validate_vin_strict("NMSHK3XC2L4P567890")
        assert hard is True, f"Expected hard fail: {reason}"

    def test_contains_invalid_char_hard_fail(self):
        """VIN with I, O, or Q must be HARD FAIL."""
        hard, soft, reason = validate_vin_strict("MA1YS2IH0NM123456")  # contains I
        assert hard is True

    def test_valid_17_char_vin_passes(self):
        """Valid 17-char VIN with Indian WMI passes."""
        hard, soft, reason = validate_vin_strict("MA1YS2HH0NM123456")
        assert hard is False, f"Should pass: {reason}"

    def test_old_validate_vin_still_works(self):
        """Existing validate_vin() still works."""
        result = validate_vin("MA1YS2HH0NM123456")
        assert result.is_valid is True


class TestIfscStrictValidation:
    """HL-11 coverage."""

    def test_polluted_ifsc_hard_fail(self):
        """IFSC polluted with pipe and text must be HARD FAIL."""
        hard, soft, reason = validate_ifsc_strict("UNBK0001234 | Statement of Account")
        assert hard is True, f"Expected hard fail: {reason}"

    def test_unknown_bank_code_hard_fail(self):
        """UNBK is not a real RBI bank code — HARD FAIL."""
        hard, soft, reason = validate_ifsc_strict("UNBK0001234")
        assert hard is True, f"Expected hard fail (UNBK not in KNOWN_BANK_CODES): {reason}"

    def test_valid_ifsc_passes(self):
        """Known bank SBIN IFSC passes."""
        hard, soft, reason = validate_ifsc_strict("SBIN0001234")
        assert hard is False, f"Should pass: {reason}"

    def test_valid_hdfc_ifsc_passes(self):
        """HDFC IFSC passes."""
        hard, soft, reason = validate_ifsc_strict("HDFC0001234")
        assert hard is False, f"Should pass: {reason}"


class TestPlaceholderDetection:

    def test_known_placeholder_aadhaar(self):
        assert is_placeholder_value("123456789012") is True

    def test_known_placeholder_pan(self):
        assert is_placeholder_value("ABCDE1234F") is True

    def test_known_placeholder_phone(self):
        assert is_placeholder_value("9999999999") is True

    def test_real_value_not_placeholder(self):
        assert is_placeholder_value("9876543210") is False


# ── FF-B: No-truncation tests ─────────────────────────────────────────────────

class TestNoTruncation:
    """HL-3, HL-4, F20-5 coverage."""

    def test_check_no_truncation_passes_clean(self):
        assert check_no_truncation("Nexbranch Technologies") is True

    def test_check_no_truncation_fails_dotdot(self):
        assert check_no_truncation("Nexbr..") is False

    def test_check_no_truncation_fails_ellipsis(self):
        assert check_no_truncation("Flat No. 302, Shreeji Residency, Nea…") is False

    def test_calculate_field_fit_never_clips(self):
        """FF-B: calculate_field_fit must NEVER return a clipped/truncated string."""
        long_text = "Nexbranch Technologies Private Limited Senior Software Engineer"
        narrow_width = 50.0  # very narrow field
        result, font = calculate_field_fit(long_text, field_width=narrow_width)
        # Either None (caller should use annexure) or abbreviated — never clipped with ..
        if result is not None:
            assert check_no_truncation(result), f"Truncated value slipped through: {result!r}"
            # Must NOT be a raw clip of the original
            assert not result.endswith(".."), f"Dotdot suffix found: {result!r}"

    def test_calculate_field_fit_returns_none_for_overflow(self):
        """When nothing fits, must return None (not a truncated string)."""
        impossibly_long = "A" * 300
        result, font = calculate_field_fit(impossibly_long, field_width=30.0)
        assert result is None, f"Expected None for overflow, got: {result!r}"

    def test_short_text_fits(self):
        """Short text fits without modification."""
        result, font = calculate_field_fit("Rajesh", field_width=200.0)
        assert result == "RAJESH" or result == "Rajesh"  # may or may not uppercase


# ── FF-F: Indian locale formatting ───────────────────────────────────────────

class TestIndianLocaleFormatting:
    """HL-9, HL-10 coverage."""

    def test_format_indian_currency_46_lakh(self):
        """4650000 → '46,50,000'"""
        assert format_indian_currency(4650000) == "46,50,000"

    def test_format_indian_currency_11_lakh(self):
        """1140000 → '11,40,000'"""
        assert format_indian_currency(1140000) == "11,40,000"

    def test_format_indian_currency_62_lakh(self):
        """6200000 → '62,00,000'"""
        assert format_indian_currency(6200000) == "62,00,000"

    def test_format_indian_currency_small(self):
        """Small amounts under 1000."""
        assert format_indian_currency(500) == "500"

    def test_format_indian_currency_crore(self):
        """10000000 → '1,00,00,000' (one crore)."""
        result = format_indian_currency(10000000)
        assert result == "1,00,00,000"

    def test_format_field_value_area_with_unit_in_label(self):
        """HL-10: when label says (Sq Ft), value must NOT include 'sq ft'."""
        result = format_field_value("area", "1180 sq. ft.", unit_in_label=True)
        assert "sq" not in result.lower(), f"Unit duplicated: {result}"
        assert "1180" in result

    def test_format_field_value_area_without_unit(self):
        """When label does NOT have unit, include it."""
        result = format_field_value("area", "1180", unit_in_label=False)
        assert "sq" in result.lower() or "1180" in result

    def test_format_field_value_phone_no_91_prefix(self):
        """Phone should not have +91 unless form shows country code box."""
        result = format_field_value("phone", "+919876543210", country_code_in_form=False)
        assert not result.startswith("+91"), f"Should strip +91: {result}"
        assert "9876543210" in result

    def test_format_field_value_currency(self):
        """Currency uses Indian grouping."""
        result = format_field_value("currency", 4650000)
        assert result == "46,50,000"

    def test_format_field_value_id_strips_spaces(self):
        """IDs like Aadhaar / PAN / IFSC must have spaces stripped."""
        result = format_field_value("id", "SBIN 0001234")
        assert " " not in result


# ── Strip pipe junk ───────────────────────────────────────────────────────────

class TestStripPipeJunk:
    def test_strips_statement_of_account(self):
        result = strip_pipe_junk("UNBK0001234 | Statement of Account")
        assert result == "UNBK0001234"

    def test_no_pipe_unchanged(self):
        result = strip_pipe_junk("SBIN0001234")
        assert result == "SBIN0001234"

    def test_multiple_pipes_takes_first_alphanumeric(self):
        result = strip_pipe_junk("CODE123 | Header | Subheader")
        assert result == "CODE123"
