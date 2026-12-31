"""
tests/engine/test_rtl_rendering.py
----------------------------------
Tests for bidirectional RTL text detection and shaping in the PDF renderer:
- Script detection (Arabic, Hebrew, Urdu vs Latin/Indic)
- Arabic character reshaping and BiDi visual ordering
- Rendering RTL text fields onto a PDF document
"""

import os
import fitz
import pytest

from app.engine.mapper import MappedField, MappingPlan
from app.engine.renderer import is_rtl_text, render_filled_pdf, shape_rtl_text


def test_is_rtl_text_detection():
    # Arabic / Urdu
    assert is_rtl_text("محمد") is True
    assert is_rtl_text("احمد خان") is True
    assert is_rtl_text("اسلام علیکم") is True

    # Hebrew
    assert is_rtl_text("שלום") is True

    # Latin / Numbers
    assert is_rtl_text("John Doe") is False
    assert is_rtl_text("123456") is False
    assert is_rtl_text("john.doe@example.com") is False

    # Indic (Devanagari is LTR)
    assert is_rtl_text("राजेश कुमार") is False
    assert is_rtl_text("தமிழ்") is False


def test_shape_rtl_text():
    # Non-RTL text is untouched
    english = "Jane Doe"
    assert shape_rtl_text(english) == english

    hindi = "सुनील शर्मा"
    assert shape_rtl_text(hindi) == hindi

    empty = ""
    assert shape_rtl_text(empty) == empty

    # RTL text is reshaped and bi-directional display ordered
    arabic_text = "محمد"
    shaped = shape_rtl_text(arabic_text)
    assert shaped != ""
    assert len(shaped) == len(arabic_text)
    # Visual display string should differ from raw logical stream due to glyph shaping & bidi
    assert shaped != arabic_text


def test_render_filled_pdf_with_rtl(tmp_path):
    """Test full PDF rendering pipeline with an RTL Urdu/Arabic field."""
    input_pdf = str(tmp_path / "blank_form.pdf")
    output_pdf = str(tmp_path / "filled_form.pdf")

    # Create dummy blank PDF
    doc = fitz.open()
    page = doc.new_page(width=595, height=842)
    page.draw_rect(fitz.Rect(50, 100, 300, 130), color=(0, 0, 0), width=1)
    doc.save(input_pdf)
    doc.close()

    # Create plan with RTL text field
    plan = MappingPlan(
        form_fingerprint="rtl_test",
        total_fields=1,
        fields=[
            MappedField(
                field_id="applicant_name",
                page=0,
                label_text="Applicant Name",
                semantic_type="person.full_name",
                field_type="box",
                action="fill",
                raw_value="محمد خان",
                normalized_value="محمد خان",
                font_size=10.0,
                geometry=(50.0, 100.0, 300.0, 130.0),
                source_document="user_payload",
                confidence=0.98,
            )
        ],
    )

    result_path = render_filled_pdf(input_pdf, output_pdf, plan)
    assert os.path.exists(result_path)

    # Verify output PDF has text content on page 0
    out_doc = fitz.open(result_path)
    assert len(out_doc) == 1
    page_text = out_doc[0].get_text("text")
    assert len(page_text.strip()) > 0
    out_doc.close()
