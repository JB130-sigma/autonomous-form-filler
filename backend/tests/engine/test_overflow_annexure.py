"""
tests/engine/test_overflow_annexure.py
--------------------------------------
Tests for repeating table overflow detection and Annexure continuation page generation:
- 10 employment history records mapped into a 3-row form table
- Allocation of fitting rows to form page and remaining 7 rows to Annexure A
- Physical rendering of Annexure continuation page onto output PDF
- Annexure layout, headers, and reference fingerprint validation
"""

import os
import fitz
import pytest

from app.engine.canonical_profile import CanonicalProfile, build_canonical_profile_from_dict
from app.engine.field_detector import FieldDefinition, FormSchema
from app.engine.mapper import Annexure, MappedField, MappingPlan, map_schema_to_profile
from app.engine.renderer import render_filled_pdf


@pytest.fixture
def blank_pdf(tmp_path):
    """Generates a temporary blank single-page PDF."""
    path = str(tmp_path / "blank_table_form.pdf")
    doc = fitz.open()
    page = doc.new_page(width=595, height=842)
    # Draw table outline for 3 rows
    for i in range(3):
        y = 200 + (i * 40)
        page.draw_rect(fitz.Rect(50, y, 545, y + 30), color=(0.4, 0.4, 0.4), width=1)
        page.insert_text(fitz.Point(55, y - 5), f"Employment Row {i+1}:", fontsize=8)
    doc.save(path)
    doc.close()
    return path


def test_repeat_table_overflow_10_jobs_in_3_rows(blank_pdf, tmp_path):
    """
    Test scenario:
    - 3-row form table for employment history
    - 10 jobs provided in profile
    - 3 jobs filled onto form, 7 jobs moved to Annexure A
    - Output PDF grows from 1 to 2 pages with Annexure A rendered
    """
    # 1. Build FormSchema with 3 rows in repeat_group 'employment_history'
    fields = [
        FieldDefinition(
            id=f"emp_row_{i}",
            page=0,
            label_text=f"Employer {i+1}",
            field_type="line",
            geometry=(50.0, float(200 + i * 40), 545.0, float(230 + i * 40)),
            capacity_width=450.0,
            repeat_group="employment_history",
        )
        for i in range(3)
    ]
    schema = FormSchema(
        form_fingerprint="form_repeat_table_test",
        version="1.0",
        total_pages=1,
        fields=fields,
    )

    # 2. Build profile with 10 employment records
    ten_jobs = [
        {"employer": f"Tech Corp {i}", "designation": f"Software Engineer {i}", "experience": f"{i} years"}
        for i in range(1, 11)
    ]
    profile = CanonicalProfile()
    profile.set_value("employment_history", ten_jobs)

    # 3. Map schema to profile
    plan = map_schema_to_profile(schema, profile)

    # Verify form fields
    assert len(plan.fields) == 3
    # First two fields filled normally
    assert "tech corp 1" in plan.fields[0].normalized_value.lower()
    assert "tech corp 2" in plan.fields[1].normalized_value.lower()
    assert "tech corp 3" in plan.fields[2].normalized_value.lower()

    # Third field has overflow reason
    assert plan.fields[2].reason is not None
    assert "overflow" in plan.fields[2].reason.lower()

    # Verify annexure structure
    assert len(plan.annexures) == 1
    ann = plan.annexures[0]
    assert ann.annexure_id == "Annexure A"
    assert len(ann.rows) == 7  # 10 - 3 = 7 overflow records
    assert ann.headers == ["Employer", "Designation", "Experience"]
    assert ann.rows[0][0] == "Tech Corp 4"
    assert ann.rows[6][0] == "Tech Corp 10"

    # 4. Render filled PDF with Annexure
    output_pdf = str(tmp_path / "filled_with_annexure.pdf")
    render_filled_pdf(blank_pdf, output_pdf, plan)

    # 5. Verify PDF output has continuation page
    out_doc = fitz.open(output_pdf)
    assert len(out_doc) == 2  # Original page + Annexure page

    # Inspect page 1 (Annexure page)
    annex_text = out_doc[1].get_text("text")
    assert "ANNEXURE A" in annex_text
    assert "Tech Corp 4" in annex_text
    assert "Tech Corp 10" in annex_text
    out_doc.close()


def test_single_field_list_overflow(blank_pdf, tmp_path):
    """Ensure a list passed to a non-repeat field moves extra items to Annexure A."""
    schema = FormSchema(
        form_fingerprint="single_field_overflow",
        version="1.0",
        total_pages=1,
        fields=[
            FieldDefinition(
                id="previous_residences",
                page=0,
                label_text="Previous Residences",
                field_type="box",
                geometry=(50.0, 100.0, 500.0, 150.0),
                capacity_width=450.0,
            )
        ],
    )

    profile = CanonicalProfile()
    profile.set_value("previous_residences", ["Flat 101, Mumbai", "House 42, Delhi", "Villa 9, Bangalore"])

    plan = map_schema_to_profile(schema, profile)
    assert len(plan.annexures) == 1
    assert len(plan.annexures[0].rows) == 2  # 3 - 1 = 2
    assert "overflow" in plan.fields[0].reason.lower()

    output_pdf = str(tmp_path / "residences_annexure.pdf")
    render_filled_pdf(blank_pdf, output_pdf, plan)

    doc = fitz.open(output_pdf)
    assert len(doc) == 2
    doc.close()
