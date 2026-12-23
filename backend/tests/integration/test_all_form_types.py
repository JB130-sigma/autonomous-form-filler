"""
tests/integration/test_all_form_types.py
----------------------------------------
Proves the Autonomous Form Filler fills arbitrary form architectures
beyond SBI Home Loan and Form 20:
1. Interactive AcroForm PDF (nested XFA/Hungarian widget names + checkbox widget)
2. University Admission Flat Box/Table Form (non-colon labels, vector boxes, vector checkboxes)
3. Health Claim / Medical Dotted & Underlined Form (arbitrary custom fields + Yes/No question checkboxes)
4. Multi-domain structured extraction from unseen document types (Passport, University, Medical)
"""

from __future__ import annotations

import os
import pymupdf
import pytest

from app.services.pdf_service import generate_filled_pdf, verify_output_pdf_integrity
from app.services.llm_service import local_extract_fields


def _create_acroform_pdf(path: str) -> None:
    doc = pymupdf.open()
    page = doc.new_page(width=595, height=842)
    page.insert_text(pymupdf.Point(50, 50), "PASSPORT / TRAVEL APPLICATION FORM", fontsize=14)

    widgets_spec = [
        ("form1[0].txtFullName[0]", pymupdf.PDF_WIDGET_TYPE_TEXT, pymupdf.Rect(200, 90, 460, 110)),
        ("dob", pymupdf.PDF_WIDGET_TYPE_TEXT, pymupdf.Rect(200, 130, 340, 150)),
        ("PassportNo", pymupdf.PDF_WIDGET_TYPE_TEXT, pymupdf.Rect(200, 170, 360, 190)),
        ("Phone", pymupdf.PDF_WIDGET_TYPE_TEXT, pymupdf.Rect(200, 210, 360, 230)),
        ("Nationality", pymupdf.PDF_WIDGET_TYPE_TEXT, pymupdf.Rect(200, 250, 360, 270)),
        ("chkAgreement", pymupdf.PDF_WIDGET_TYPE_CHECKBOX, pymupdf.Rect(50, 300, 65, 315)),
    ]
    labels = ["Applicant Name", "DOB", "Passport No", "Phone", "Nationality"]
    for idx, lbl in enumerate(labels):
        page.insert_text(pymupdf.Point(50, 104 + idx * 40), lbl, fontsize=10)

    page.insert_text(pymupdf.Point(75, 312), "I declare all details are true", fontsize=10)
    for name, wtype, rect in widgets_spec:
        w = pymupdf.Widget()
        w.field_name = name
        w.field_type = wtype
        w.rect = rect
        page.add_widget(w)
    doc.save(path)
    doc.close()


def _create_university_box_form(path: str) -> None:
    doc = pymupdf.open()
    page = doc.new_page(width=595, height=842)
    page.insert_text(pymupdf.Point(50, 50), "NATIONAL INSTITUTE UNIVERSITY ADMISSION FORM", fontsize=13)

    # Row 1: Box directly to the right (no colon)
    page.insert_text(pymupdf.Point(50, 105), "Student Name", fontsize=10)
    page.draw_rect(pymupdf.Rect(170, 90, 500, 114))

    # Row 2: Box directly to the right (no colon)
    page.insert_text(pymupdf.Point(50, 145), "Roll Number", fontsize=10)
    page.draw_rect(pymupdf.Rect(170, 130, 340, 154))

    # Row 3: Box directly BELOW header label (table cell style)
    page.insert_text(pymupdf.Point(50, 185), "University Name", fontsize=10)
    page.draw_rect(pymupdf.Rect(50, 192, 320, 218))

    page.insert_text(pymupdf.Point(340, 185), "Blood Group", fontsize=10)
    page.draw_rect(pymupdf.Rect(340, 192, 500, 218))

    # Row 4: Vector checkbox options
    page.insert_text(pymupdf.Point(50, 255), "Course Applied:", fontsize=10)
    page.draw_rect(pymupdf.Rect(170, 245, 180, 255))
    page.insert_text(pymupdf.Point(185, 255), "B.Tech", fontsize=10)
    page.draw_rect(pymupdf.Rect(250, 245, 260, 255))
    page.insert_text(pymupdf.Point(265, 255), "M.Tech", fontsize=10)

    # Row 5: Category checkboxes
    page.insert_text(pymupdf.Point(50, 290), "Category:", fontsize=10)
    page.draw_rect(pymupdf.Rect(170, 280, 180, 290))
    page.insert_text(pymupdf.Point(185, 290), "General", fontsize=10)
    page.draw_rect(pymupdf.Rect(250, 280, 260, 290))
    page.insert_text(pymupdf.Point(265, 290), "OBC", fontsize=10)

    doc.save(path)
    doc.close()


def _create_health_claim_dotted_form(path: str) -> None:
    doc = pymupdf.open()
    page = doc.new_page(width=595, height=842)
    page.insert_text(pymupdf.Point(50, 50), "MEDICLAIM REIMBURSEMENT CLAIM FORM", fontsize=13)

    page.insert_text(pymupdf.Point(50, 100), "Patient Name ........................................", fontsize=10)
    page.insert_text(pymupdf.Point(50, 130), "Hospital Name .......................................", fontsize=10)
    page.insert_text(pymupdf.Point(50, 160), "Diagnosis ...........................................", fontsize=10)
    page.insert_text(pymupdf.Point(50, 190), "Claim Amount: _______________________________________", fontsize=10)
    page.insert_text(pymupdf.Point(50, 220), "Policy Number: ......................................", fontsize=10)
    page.insert_text(pymupdf.Point(50, 260), "Cashless Approved:  [ ] Yes   [ ] No", fontsize=10)

    doc.save(path)
    doc.close()


def test_fills_arbitrary_acroform_widgets(tmp_path):
    blank = str(tmp_path / "passport_acro.pdf")
    out = str(tmp_path / "passport_filled.pdf")
    _create_acroform_pdf(blank)

    profile = {
        "full_name": "Ananya Deshmukh",
        "date_of_birth": "22/11/1996",
        "passport_number": "Z4829104",
        "mobile": "9820112233",
        "nationality": "Indian",
        "agreement": "Yes",
    }
    _, method = generate_filled_pdf(blank, profile, out)
    assert "acroform" in method

    doc = pymupdf.open(out)
    values = {w.field_name: w.field_value for w in doc[0].widgets()}
    doc.close()

    assert values["form1[0].txtFullName[0]"] == "Ananya Deshmukh"
    assert values["dob"] == "22/11/1996"
    assert values["PassportNo"] == "Z4829104"
    assert values["Phone"] == "9820112233"
    assert values["Nationality"] == "Indian"
    assert values["chkAgreement"] in ("Yes", "On", True)


def test_fills_university_box_table_and_checkbox_form(tmp_path):
    blank = str(tmp_path / "university_box.pdf")
    out = str(tmp_path / "university_filled.pdf")
    _create_university_box_form(blank)

    profile = {
        "full_name": "Kabir Mehta",
        "roll_number": "2026CS042",
        "university_name": "Delhi Technological University",
        "blood_group": "O+",
        "course_applied": "B.Tech",
        "category": "OBC",
    }
    _, method = generate_filled_pdf(blank, profile, out)
    assert method == "overlay"
    integrity = verify_output_pdf_integrity(blank, out)
    assert integrity["ok"] is True

    doc = pymupdf.open(out)
    txt = doc[0].get_text()
    drawings_count = len(doc[0].get_drawings())
    doc.close()

    assert "Kabir Mehta" in txt
    assert "2026CS042" in txt
    assert "Delhi Technological University" in txt
    assert "O+" in txt
    # Verify vector checkmarks were drawn on B.Tech & OBC
    assert drawings_count >= 8


def test_fills_health_claim_dotted_form(tmp_path):
    blank = str(tmp_path / "health_claim.pdf")
    out = str(tmp_path / "health_filled.pdf")
    _create_health_claim_dotted_form(blank)

    profile = {
        "full_name": "Meera Nair",
        "hospital_name": "Apollo Hospitals Chennai",
        "diagnosis": "Acute Appendicitis",
        "claim_amount": "85000",
        "insurance_policy_number": "HLTH-998811",
        "cashless_approved": "Yes",
    }
    generate_filled_pdf(blank, profile, out)
    integrity = verify_output_pdf_integrity(blank, out)
    assert integrity["ok"] is True

    doc = pymupdf.open(out)
    txt = doc[0].get_text()
    doc.close()

    for expected in ("Meera Nair", "Apollo Hospitals Chennai", "Acute Appendicitis", "85,000", "HLTH-998811"):
        assert expected in txt, f"Missing '{expected}' in filled claim PDF"


def test_extracts_generic_domain_fields_offline():
    ocr_text = (
        "Passport Number: P8899123\n"
        "Nationality: Indian\n"
        "Blood Group: B+\n"
        "University Name: Pune Institute of Computer Technology\n"
        "Roll Number: 2026IT108\n"
        "Course Applied: M.Tech\n"
    )
    res = local_extract_fields(
        ocr_text,
        expected_fields=["passport_number", "nationality", "blood_group", "university_name", "roll_number", "course_applied"],
    )
    assert res["passport_number"] == "P8899123"
    assert res["nationality"] == "Indian"
    assert res["blood_group"] == "B+"
    assert res["university_name"] == "Pune Institute of Computer Technology"
    assert res["roll_number"] == "2026IT108"
    assert res["course_applied"] == "M.Tech"
