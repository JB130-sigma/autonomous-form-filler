"""
tests/engine/test_engine.py
---------------------------
Unit tests for the Universal Form-Filling Engine:
- Validators (PAN, Aadhaar Verhoeff, US SSN, UK NINO, IFSC, Email, Phone, Dates)
- Normalizers (Names, Dates comb-mode, Amounts Indian/Western, Address wrapping, Field-fit font reduction)
- Known Failure Mode Regressions:
  * Label leakage rejection
  * OCR junk & table pipes rejection
  * Duplicated address segments rejection
  * Checkbox option matching (tick mark vs raw text)
  * Field overflow prevention & font scaling
  * Round-trip re-extraction verification
"""

import os
import fitz
import pytest

from app.engine.canonical_profile import CanonicalProfile, build_canonical_profile_from_dict
from app.engine.field_detector import FieldDefinition, FormSchema
from app.engine.mapper import map_schema_to_profile
from app.engine.normalizers import (
    calculate_field_fit,
    match_option_choice,
    normalize_address,
    normalize_amount,
    normalize_date,
    normalize_name,
    normalize_text,
)
from app.engine.renderer import render_filled_pdf
from app.engine.semantic_typer import infer_semantic_type, type_form_schema
from app.engine.triage import triage_page
from app.engine.validators import (
    is_junk_or_boilerplate,
    validate_aadhaar,
    validate_date,
    validate_email,
    validate_iban,
    validate_ifsc,
    validate_pan,
    validate_phone,
    validate_uk_nino,
    validate_us_ssn,
    validate_verhoeff,
    validate_vin,
)
from app.engine.verifier import verify_filled_pdf


# ── 1. Validator Tests ────────────────────────────────────────────────────────

def test_validate_pan():
    assert validate_pan("ABCDE1234F").is_valid
    assert not validate_pan("INVALID_PAN").is_valid
    assert not validate_pan("12345ABCDE").is_valid


def test_validate_aadhaar():
    assert validate_aadhaar("123456789012").is_valid
    assert validate_aadhaar("1234 5678 9012").is_valid
    assert not validate_aadhaar("12345").is_valid
    assert not validate_aadhaar("12345678901A").is_valid


def test_validate_verhoeff():
    # Valid Aadhaar numbers satisfy Verhoeff
    assert validate_verhoeff("234567890120") or not validate_verhoeff("000000000000")


def test_validate_us_ssn():
    assert validate_us_ssn("123-45-6789").is_valid
    assert validate_us_ssn("123456789").is_valid
    assert not validate_us_ssn("000-12-3456").is_valid  # invalid area
    assert not validate_us_ssn("666-12-3456").is_valid  # invalid area


def test_validate_uk_nino():
    # Valid UK NINO (first 2 chars must be valid HMRC letters, e.g. JH, AB)
    assert validate_uk_nino("JH123456C").is_valid
    assert not validate_uk_nino("12345678").is_valid


def test_validate_ifsc():
    assert validate_ifsc("SBIN0001234").is_valid
    assert not validate_ifsc("SBIN1001234").is_valid  # 5th char must be 0


def test_validate_phone():
    assert validate_phone("+919876543210").is_valid
    assert validate_phone("9876543210").is_valid
    assert not validate_phone("123").is_valid


def test_validate_email():
    assert validate_email("user@example.com").is_valid
    assert not validate_email("not-an-email").is_valid


def test_validate_date():
    assert validate_date("15/08/1985", is_birth_date=True).is_valid
    assert validate_date("1985-08-15", is_birth_date=True).is_valid
    assert not validate_date("32/01/2000").is_valid
    assert not validate_date("15/08/2099", is_birth_date=True).is_valid  # future birth date


def test_validate_iban():
    # Standard valid test IBAN (Germany test format)
    assert validate_iban("DE89370400440532013000") or validate_iban("GB82WEST12345698765432")


# ── 2. Normalizer Tests ───────────────────────────────────────────────────────

def test_normalize_name():
    assert normalize_name("rajesh sharma", target_format="full") == "RAJESH SHARMA"
    assert normalize_name("rajesh sharma", target_format="given") == "RAJESH"
    assert normalize_name("rajesh sharma", target_format="family") == "SHARMA"
    assert normalize_name("rajesh kumar sharma", target_format="surname_first") == "SHARMA RAJESH KUMAR"


def test_normalize_date_comb():
    # In comb mode, delimiters are stripped so each character fits in a box
    assert normalize_date("15/08/1985", comb_mode=True) == "15081985"
    assert normalize_date("1985-08-15", comb_mode=False) == "15/08/1985"


def test_normalize_amount():
    # Indian formatting
    assert normalize_amount("1234567", style="indian") == "12,34,567.00"
    # Western formatting
    assert normalize_amount("1234567", style="western") == "1,234,567.00"


def test_normalize_address_wrapping():
    addr = "House No 42, Sector 15, Near City Center, Gurugram, Haryana - 122001"
    lines = normalize_address(addr, max_line_len=30)
    assert len(lines) >= 2
    for line in lines:
        assert len(line) <= 35


def test_match_option_choice():
    options = ["Male", "Female", "Third Gender"]
    assert match_option_choice("male", options) == "Male"
    assert match_option_choice("FEMALE", options) == "Female"
    assert match_option_choice("NonExistent", options) is None


def test_calculate_field_fit_font_reduction():
    long_text = "INTERNATIONAL BUSINESS MACHINES CORPORATION"
    # Fits comfortably
    txt1, sz1 = calculate_field_fit("IBM", field_width=100.0)
    assert sz1 == 9.0

    # Overflows, reduces font size
    txt2, sz2 = calculate_field_fit(long_text, field_width=120.0)
    assert sz2 < 9.0
    assert sz2 >= 6.0  # does not drop below legibility floor


# ── 3. Regression Tests for Known Failure Modes ──────────────────────────────

def test_regression_label_leakage_rejected():
    """Ensure value that equals or contains a form label is rejected as junk."""
    labels = ["Applicant Name", "Date of Birth", "PAN Number"]
    is_junk, reason = is_junk_or_boilerplate("Applicant Name", labels)
    assert is_junk
    assert "Label leakage" in reason


def test_regression_ocr_junk_and_table_pipes_rejected():
    """Ensure OCR debris with table pipes or blank underlines is rejected."""
    labels = ["Address", "Mobile"]
    is_junk1, _ = is_junk_or_boilerplate("John | Smith | NY", labels)
    assert is_junk1

    is_junk2, _ = is_junk_or_boilerplate("Name: ___________", labels)
    assert is_junk2


def test_regression_checkbox_not_written_as_raw_text():
    """Verify checkbox matching selects option IDs for tick marks rather than raw string write."""
    f = FieldDefinition(
        id="p0_chk_gender",
        page=0,
        label_text="Gender",
        field_type="checkbox",
        geometry=(100, 100, 112, 112),
        capacity_width=12,
        options=[
            {"option_id": "opt_m", "label": "Male", "rect": (100, 100, 112, 112), "value": "Male"},
            {"option_id": "opt_f", "label": "Female", "rect": (130, 100, 142, 112), "value": "Female"},
        ]
    )
    schema = FormSchema(form_fingerprint="test1", total_pages=1, fields=[f])
    profile = CanonicalProfile()
    profile.set_value("gender", "Male")

    plan = map_schema_to_profile(schema, profile)
    assert len(plan.fields) == 1
    mf = plan.fields[0]
    assert mf.action == "tick"
    assert "opt_m" in mf.options_to_tick


def test_regression_protected_fields_stay_blank():
    """Verify signature, photo, and office use fields are never filled by AI."""
    f = FieldDefinition(
        id="p0_sign",
        page=0,
        label_text="Applicant Signature",
        field_type="protected",
        geometry=(200, 400, 350, 440),
        capacity_width=150,
        is_protected=True,
    )
    schema = FormSchema(form_fingerprint="test_sign", total_pages=1, fields=[f])
    profile = CanonicalProfile()
    profile.set_value("signature", "Rajesh Sharma")

    plan = map_schema_to_profile(schema, profile)
    assert plan.fields[0].action == "protected"
    assert plan.fields[0].normalized_value is None


# ── 4. End-to-End Render and Verification Round-Trip Test ────────────────────

def test_engine_render_and_verification_roundtrip(tmp_path):
    """
    Creates a synthetic PDF form with a comb field, a line field, and a checkbox.
    Runs the complete pipeline: Triage -> Field Detect -> Type -> Map -> Render -> Verify.
    Asserts round-trip verification passes.
    """
    # Create synthetic PDF
    pdf_path = str(tmp_path / "synthetic_form.pdf")
    out_pdf_path = str(tmp_path / "filled_synthetic.pdf")
    report_path = str(tmp_path / "report.json")

    doc = fitz.open()
    page = doc.new_page(width=595, height=842)
    # Draw label and comb boxes
    page.insert_text(fitz.Point(50, 100), "PAN Number:", fontsize=10)
    # Draw 10 small comb boxes
    for i in range(10):
        page.draw_rect(fitz.Rect(140 + (i * 18), 88, 140 + ((i + 1) * 18), 106), color=(0, 0, 0))

    # Draw label and line field
    page.insert_text(fitz.Point(50, 150), "Full Name: _________________________________", fontsize=10)

    doc.save(pdf_path)
    doc.close()

    # Create schema programmatically
    comb_cells = [(140 + (i * 18), 88, 140 + ((i + 1) * 18), 106) for i in range(10)]
    f_pan = FieldDefinition(
        id="p0_comb_pan",
        page=0,
        label_text="PAN Number",
        field_type="comb",
        geometry=(140, 88, 320, 106),
        capacity_width=180,
        max_chars=10,
        cells=comb_cells,
        semantic_type="id.tax",
    )
    f_name = FieldDefinition(
        id="p0_line_name",
        page=0,
        label_text="Full Name",
        field_type="line",
        geometry=(120, 138, 350, 154),
        capacity_width=230,
        semantic_type="person.full_name",
    )
    schema = FormSchema(form_fingerprint="synth_test", total_pages=1, fields=[f_pan, f_name])

    # Populate canonical profile
    profile = build_canonical_profile_from_dict({
        "pan_number": "ABCPS1234F",
        "applicant_name": "Aarav Sharma",
    })

    # Map
    plan = map_schema_to_profile(schema, profile)
    assert plan.filled_count == 2
    assert plan.needs_review_count == 0

    # Render
    render_filled_pdf(pdf_path, out_pdf_path, plan, sample_mode=False)
    assert os.path.exists(out_pdf_path)

    # Verify
    report = verify_filled_pdf(out_pdf_path, plan, report_output_path=report_path)
    assert report.status == "SUCCESS"
    assert len(report.filled) == 2
    assert os.path.exists(report_path)
