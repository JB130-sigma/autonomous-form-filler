"""
tests/engine/test_visual_qa.py
------------------------------
Tests for Verifier Stage 8 (Visual QA via VisionClient interface):
- Clean page passes visual QA with status PASSED
- Vision client returning defects flags failures and sets report status FAILED
- Offline fallback behavior when API keys are absent
"""

import os
import fitz
import pytest

from app.engine.mapper import MappedField, MappingPlan
from app.engine.renderer import render_filled_pdf
from app.engine.verifier import verify_filled_pdf
from app.services.vision_service import (
    CloudVisionClient,
    LocalVisionStub,
    VisionClient,
    VisualDefect,
    get_vision_client,
)


@pytest.fixture
def filled_sample_pdf(tmp_path):
    """Generates a small test PDF with one rendered field."""
    blank_path = str(tmp_path / "blank.pdf")
    filled_path = str(tmp_path / "filled.pdf")

    doc = fitz.open()
    page = doc.new_page(width=400, height=300)
    page.draw_rect(fitz.Rect(50, 50, 250, 80), color=(0, 0, 0), width=1)
    doc.save(blank_path)
    doc.close()

    plan = MappingPlan(
        form_fingerprint="test_fp_visual",
        total_fields=1,
        fields=[
            MappedField(
                field_id="field_name",
                page=0,
                label_text="Applicant Name",
                semantic_type="person.full_name",
                field_type="box",
                action="fill",
                raw_value="Aarav Sharma",
                normalized_value="AARAV SHARMA",
                font_size=10.0,
                geometry=(50.0, 50.0, 250.0, 80.0),
                source_document="user_data",
                confidence=0.95,
            )
        ],
    )
    render_filled_pdf(blank_path, filled_path, plan)
    return filled_path, plan


def test_clean_page_passes_visual_qa(filled_sample_pdf):
    pdf_path, plan = filled_sample_pdf
    client = LocalVisionStub()
    report = verify_filled_pdf(pdf_path, plan, vision_client=client)

    v_checks = [c for c in report.checks if c.check_name == "visual_qa"]
    assert len(v_checks) > 0
    assert any(c.status == "PASSED" for c in v_checks)
    assert report.status == "SUCCESS"


def test_mock_client_returning_defects_flags_correctly(filled_sample_pdf):
    pdf_path, plan = filled_sample_pdf

    mock_defect = VisualDefect(
        field_id="field_name",
        defect_type="overlapping",
        severity="FAILED",
        message="Text collides with bottom border of bounding box.",
    )
    client = LocalVisionStub(injected_defects=[mock_defect])
    report = verify_filled_pdf(pdf_path, plan, vision_client=client)

    v_checks = [c for c in report.checks if c.check_name == "visual_qa"]
    failed_v = [c for c in v_checks if c.status == "FAILED"]
    assert len(failed_v) == 1
    assert failed_v[0].field_id == "field_name"
    assert "collides" in failed_v[0].message
    assert report.status == "FAILED"
    assert any("field_name" in w for w in report.warnings)


def test_offline_fallback_works():
    # Cloud client with empty API key must return empty defects and not crash
    cloud_client = CloudVisionClient(provider="openai", api_key="")
    defects = cloud_client.inspect_page_crop(b"fake_image_bytes", [{"field_id": "f1"}])
    assert defects == []

    # Factory falls back to LocalVisionStub when no API key is provided
    client = get_vision_client(provider="openai")
    assert isinstance(client, LocalVisionStub)
