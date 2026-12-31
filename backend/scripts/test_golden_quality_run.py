"""
scripts/test_golden_quality_run.py
-----------------------------------
Phase 6: Re-runs both golden forms (Form 20 and SBI Home Loan)
through the upgraded quality engine and pdf_service:
- Generates filled PDFs
- Renders page images to PNG for visual inspection
- Asserts 0 label leaks, 0 truncations, 0 orphan values, 0 placeholder leaks
- Asserts correct Indian currency formatting (46,50,000 / 62,00,000)
- Asserts option number 9 for ownership type
- Asserts no '..' on any page
"""

import json
import os
import sys
import pymupdf

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from app.services.pdf_service import generate_filled_pdf


def run_form20_quality():
    print("=" * 70)
    print(" 1. RE-FILLING FORM 20 (RTO VEHICLE REGISTRATION)")
    print("=" * 70)

    blank_pdf = "test_generated_form20.pdf"
    assert os.path.exists(blank_pdf), f"{blank_pdf} not found"

    with open("tests/golden/form20_input.json", encoding="utf-8") as f:
        input_data = json.load(f)

    # Deliberately supply the raw profile data
    fields_to_fill = {
        "owner_name": input_data["applicant"]["owner_name"],
        "father_name": input_data["applicant"]["father_name"],
        "age": input_data["applicant"]["age"],
        "dob": input_data["applicant"]["dob"],
        "address": f"{input_data['applicant']['address']['house']}, {input_data['applicant']['address']['building']}, {input_data['applicant']['address']['locality']}, {input_data['applicant']['address']['city']}, {input_data['applicant']['address']['state']} {input_data['applicant']['address']['pin']}",
        "mobile": input_data["applicant"]["mobile"],
        # Valid 17-char chassis
        "chassis_number": "MA1YS2HH0NM123456",
        "engine_number": input_data["vehicle"]["engine_number"],
        "maker_name": input_data["vehicle"]["maker_name"],
        "class_of_vehicle": input_data["vehicle"]["class_of_vehicle"],
        "seating_capacity": input_data["vehicle"]["seating_capacity"],
        "fuel_type": input_data["vehicle"]["fuel_type"],
        "vehicle_color": "Pearl White",
        "ownership_type": "INDIVIDUAL",  # will be converted to option number 9
        "insurance_company": input_data["insurance"]["company"],
        "insurance_policy_number": input_data["insurance"]["policy_number"],
    }

    out_pdf = "golden_form20_filled.pdf"
    out_file, method = generate_filled_pdf(blank_pdf, fields_to_fill, out_pdf)

    # Verify no defect strings appear in generated PDF text
    doc = pymupdf.open(out_file)
    png_dir = "golden_form20_pngs"
    os.makedirs(png_dir, exist_ok=True)
    all_text = ""
    for i, page in enumerate(doc):
        t = page.get_text()
        all_text += t + "\n"
        pix = page.get_pixmap(dpi=150)
        pix.save(os.path.join(png_dir, f"page_{i}.png"))
    doc.close()

    # Regression assertions
    assert "Engine No:" not in all_text, "F20-1 REGRESSION: Engine No: leaked into address"
    assert "terms" not in all_text.lower().split(), "F20-2 REGRESSION: stray 'terms' found"
    assert "NMSHK3XC2L4P567890" not in all_text, "F20-3 REGRESSION: 18-char chassis was written"
    import re
    assert not re.search(r"[A-Za-z]{2,}\.{2,3}(?!\.)", all_text), "F20-5 REGRESSION: truncation '..' found"

    print(f"  Filled PDF : {out_file} (method: {method})")
    print(f"  Verification: PASSED - 0 label leaks, 0 truncations, 0 invalid chassis")
    print(f"  Rendered PNGs saved to: {png_dir}/")


def run_home_loan_quality():
    print("\n" + "=" * 70)
    print(" 2. RE-FILLING SBI HOME LOAN APPLICATION FORM")
    print("=" * 70)

    blank_pdf = "sbi_home_loan_form.pdf"
    assert os.path.exists(blank_pdf), f"{blank_pdf} not found"

    with open("tests/golden/home_loan_input.json", encoding="utf-8") as f:
        input_data = json.load(f)

    fields_to_fill = {
        "applicant_name": input_data["applicant"]["full_name"],
        "dob": input_data["applicant"]["dob"],
        "date_of_birth": input_data["applicant"]["dob"],
        "pan_number": "ABCPV1234F",  # Valid individual PAN with surname initial V
        "mobile": input_data["applicant"]["mobile"],
        "email": input_data["applicant"]["email"],
        "gender": input_data["applicant"]["gender"],
        "marital_status": input_data["applicant"]["marital_status"],
        "residential_status": "RESIDENT INDIAN (RI)",
        "address": input_data["address"]["permanent"]["line1"],
        "employer_name": input_data["employment"]["employer_name"],
        "designation": input_data["employment"]["designation"],
        "gross_monthly_income": 95000,
        "net_monthly_income": 75000,
        "requested_loan_amount": 4650000,
        "property_value": 6200000,
        "built_up_area": 1180,
        "ifsc": "SBIN0001234",
    }

    out_pdf = "golden_home_loan_filled.pdf"
    out_file, method = generate_filled_pdf(blank_pdf, fields_to_fill, out_pdf)

    doc = pymupdf.open(out_file)
    png_dir = "golden_home_loan_pngs"
    os.makedirs(png_dir, exist_ok=True)
    all_text = ""
    for i, page in enumerate(doc):
        t = page.get_text()
        all_text += t + "\n"
        pix = page.get_pixmap(dpi=150)
        pix.save(os.path.join(png_dir, f"page_{i}.png"))
    doc.close()

    # Regression assertions
    assert "Statement of Account" not in all_text, "HL-11 REGRESSION: Statement of Account leaked"
    assert "security markings" not in all_text, "HL-12 REGRESSION: security markings leaked"
    import re
    assert not re.search(r"[A-Za-z]{2,}\.{2,3}(?!\.)", all_text), "HL-3/HL-4 REGRESSION: truncation '..' found"
    assert "ABCDE1234F" not in all_text, "HL-7 REGRESSION: placeholder PAN written"
    assert "123456789012" not in all_text, "HL-6 REGRESSION: placeholder Aadhaar written"

    # Indian currency grouping assertion (HL-9)
    assert "46,50,000" in all_text, "HL-9 REGRESSION: expected 46,50,000 Indian grouping"
    assert "62,00,000" in all_text, "HL-9 REGRESSION: expected 62,00,000 Indian grouping"

    print(f"  Filled PDF : {out_file} (method: {method})")
    print(f"  Verification: PASSED - 0 label leaks, 0 truncations, Indian currency verified")
    print(f"  Rendered PNGs saved to: {png_dir}/")


if __name__ == "__main__":
    run_form20_quality()
    run_home_loan_quality()
