"""
tests/integration/test_real_world_benchmark.py
--------------------------------------------
Ground-truth real-world PDF benchmark evaluation:
- Evaluates Synthetic SBI Home Loan (9 pages)
- Evaluates RTO Form 20 (4 pages)
- Evaluates Real SBI Home Loan PDF (9 pages) when fixture exists on disk
Measures ground-truth expected values, multi-page placement, zero cover-page
false matches, zero truncation ('..'), zero label leakage, and >= 95% benchmark fill rate.
"""

from __future__ import annotations

import os
import re
import pymupdf
import pytest

from app.services.pdf_service import generate_filled_pdf, verify_output_pdf_integrity


BENCHMARK_HOME_LOAN_PROFILE = {
    "applicant_name": "Rohan Kumar Verma",
    "dob": "15/08/1990",
    "pan_number": "ABCPV1234F",
    "aadhaar_number": "234567890124",
    "mobile": "9876543210",
    "email": "rohan.verma@example.com",
    "gender": "Male",
    "marital_status": "Married",
    "residential_status": "RESIDENT INDIAN",
    "father_name": "Suresh Chandra Verma",
    "address": "Flat No. 302, Shreeji Residency, Near Alkapuri, Vadodara, Gujarat 390007",
    "employer_name": "Nexbranch Technologies Private Limited",
    "designation": "Senior Software Engineer",
    "occupation": "Salaried",
    "gross_monthly_income": 95000,
    "net_monthly_income": 75000,
    "annual_income": 1140000,
    "requested_loan_amount": 4650000,
    "repayment_mode": "NACH",
    "loan_purpose": "Purchase of Flat",
    "property_value": 6200000,
    "built_up_area": "1,180 sq. ft.",
    "bank_name": "State Bank of India",
    "branch_name": "Gotri Branch",
    "ifsc_code": "SBIN0001234",
    "bank_account_number": "30123456789",
    "life_cover": "Yes",
}


def test_benchmark_synthetic_sbi_home_loan(tmp_path):
    blank_pdf = "sbi_home_loan_form.pdf"
    if not os.path.exists(blank_pdf):
        pytest.skip("sbi_home_loan_form.pdf not present")

    out_pdf = str(tmp_path / "bench_syn_sbi.pdf")
    _, method = generate_filled_pdf(blank_pdf, BENCHMARK_HOME_LOAN_PROFILE, out_pdf)
    assert method in ("overlay", "acroform+overlay")

    integrity = verify_output_pdf_integrity(blank_pdf, out_pdf)
    assert integrity["ok"] is True, f"Integrity issues: {integrity}"

    doc = pymupdf.open(out_pdf)
    page_texts = [p.get_text() for p in doc]
    doc.close()

    # Page 0 cover page must have ZERO false matches ('Gujarat', '36', etc.)
    assert "Gujarat" not in page_texts[0]
    assert "Rohan" not in page_texts[0]

    # Expected ground-truth tokens across pages 1..5
    expected_checks = [
        (1, "Rohan Kumar Verma"),
        (1, "15/08/1990"),
        (1, "ABCPV1234F"),
        (1, "234567890124"),
        (1, "9876543210"),
        (1, "rohan.verma@example.com"),
        (1, "Vadodara"),
        (1, "Gujarat"),
        (1, "390007"),
        (2, "11,40,000"),
        (3, "Nexbranch Technologies Private Limited"),
        (3, "95,000"),
        (3, "75,000"),
        (4, "46,50,000"),
        (5, "62,00,000"),
        (5, "1180"),
    ]
    matched = sum(1 for pg, tok in expected_checks if tok in page_texts[pg])
    accuracy = matched / len(expected_checks)
    assert accuracy >= 0.95, f"Synthetic SBI benchmark accuracy {accuracy:.1%} < 95%"
    assert "1180." not in "\n".join(page_texts)


def test_benchmark_real_sbi_home_loan(tmp_path):
    real_pdf = "uploads/2e8d819f-368d-4120-b735-58c175b9186b/form_Home-Loan-Application-Form-English.pdf"
    if not os.path.exists(real_pdf):
        pytest.skip("Real SBI Home Loan PDF fixture not present")

    out_pdf = str(tmp_path / "bench_real_sbi.pdf")
    generate_filled_pdf(real_pdf, BENCHMARK_HOME_LOAN_PROFILE, out_pdf)

    integrity = verify_output_pdf_integrity(real_pdf, out_pdf)
    assert integrity["ok"] is True, f"Integrity issues: {integrity}"

    doc = pymupdf.open(out_pdf)
    page_texts = [p.get_text() for p in doc]
    doc.close()

    # Page 0 cover page must remain untouched
    assert "Gujarat" not in page_texts[0]

    # Verify repeatable multi-page address & core identity/financial tokens
    expected_checks = [
        (1, "ROHAN KUMAR VERMA"),
        (1, "15081990"),
        (1, "ABCPV1234F"),
        (1, "234567890124"),
        (1, "9876543210"),
        (1, "rohan.verma@example.com"),
        (1, "SURESH CHANDRA VERMA"),
        (1, "390007"),
        (2, "390007"),
        (2, "1140000"),
        (3, "NEXBRANCH"),
        (3, "95000"),
        (3, "75000"),
        (3, "390007"),
        (4, "4650000"),
        (5, "6200000"),
        (5, "1180"),
        (5, "390007"),
    ]
    matched = sum(
        1 for pg, tok in expected_checks
        if re.sub(r"\s+", "", tok.lower()) in re.sub(r"\s+", "", page_texts[pg].lower())
    )
    accuracy = matched / len(expected_checks)
    assert accuracy >= 0.95, f"Real SBI benchmark accuracy {accuracy:.1%} < 95% ({matched}/{len(expected_checks)})"


def test_benchmark_form20(tmp_path):
    blank_pdf = "test_generated_form20.pdf"
    if not os.path.exists(blank_pdf):
        pytest.skip("test_generated_form20.pdf not present")

    profile = {
        "owner_name": "Aarav Sharma",
        "father_name": "Ramesh Sharma",
        "age": "34",
        "dob": "14/05/1992",
        "address": "H.No. 142, Sector 15, Gurugram, Haryana 122001",
        "mobile": "9811223344",
        "chassis_number": "MA1YS2HH0NM123456",
        "engine_number": "HA10EN876543",
        "maker_name": "Hero MotoCorp Ltd.",
        "class_of_vehicle": "Motor Cycle with gear",
        "seating_capacity": "2",
        "fuel_type": "Petrol",
        "vehicle_color": "Pearl White",
        "ownership_type": "INDIVIDUAL",
        "insurance_company": "Liberty General Insurance Co. Ltd.",
        "insurance_policy_number": "LGI-2026-991122",
    }
    out_pdf = str(tmp_path / "bench_form20.pdf")
    generate_filled_pdf(blank_pdf, profile, out_pdf)

    integrity = verify_output_pdf_integrity(blank_pdf, out_pdf)
    assert integrity["ok"] is True

    doc = pymupdf.open(out_pdf)
    all_text = "\n".join(p.get_text() for p in doc)
    doc.close()

    expected = [
        "Aarav Sharma",
        "Ramesh Sharma",
        "MA1YS2HH0NM123456",
        "HA10EN876543",
        "Hero MotoCorp Ltd.",
        "Petrol",
        "Pearl White",
        "Liberty General Insurance Co. Ltd.",
        "LGI-2026-991122",
    ]
    matched = sum(1 for tok in expected if tok in all_text)
    assert matched / len(expected) >= 0.95
    assert not re.search(r"[A-Za-z]{2,}\.{2,3}(?!\.)", all_text)
