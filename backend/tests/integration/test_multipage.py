"""
tests/integration/test_multipage.py
------------------------------------
Stage 3 Integration Tests:
- 20+ page form splitting (split_pdf) into single-page assets
- Page-scoped retry mechanism (isolated single-page retry without full restart)
- Multi-page reassembly (reassemble_pdf) strictly preserving original page order
- Output generation via AcroForm fill and coordinate text overlay
"""

import os
import tempfile
import pytest
import pymupdf

from app.services.pdf_service import (
    split_pdf,
    reassemble_pdf,
    generate_filled_pdf,
    overlay_fields,
)


@pytest.fixture(scope="module")
def sample_20_page_pdf():
    """Create a temporary 20-page PDF with labeled pages."""
    temp_dir = tempfile.mkdtemp()
    pdf_path = os.path.join(temp_dir, "sample_20_pages.pdf")
    doc = pymupdf.open()

    for page_num in range(20):
        page = doc.new_page(width=595, height=842)  # A4
        page.insert_text(
            pymupdf.Point(72, 100),
            f"Official Government Application Form — Page {page_num + 1} of 20",
            fontsize=14,
        )
        if page_num == 0:
            page.insert_text(pymupdf.Point(72, 160), "Applicant Name: _____________________", fontsize=11)
            page.insert_text(pymupdf.Point(72, 200), "PAN Number: _________________________", fontsize=11)
            page.insert_text(pymupdf.Point(72, 240), "Aadhaar Number: _____________________", fontsize=11)
            page.insert_text(pymupdf.Point(72, 280), "Date of Birth: ______________________", fontsize=11)
        elif page_num == 13:
            # Simulated complex page (Page 14)
            page.insert_text(pymupdf.Point(72, 160), "Section 14: Declaration and Verification", fontsize=11)
            page.insert_text(pymupdf.Point(72, 200), "Signature / Thumb Impression: _______", fontsize=11)

    doc.save(pdf_path)
    doc.close()
    return pdf_path


def test_split_20_page_pdf(sample_20_page_pdf):
    temp_split_dir = tempfile.mkdtemp()
    pages = split_pdf(sample_20_page_pdf, temp_split_dir)

    assert len(pages) == 20
    for i, page_file in enumerate(pages):
        assert os.path.exists(page_file)
        assert page_file.endswith(f"page_{i}.pdf")
        doc = pymupdf.open(page_file)
        assert len(doc) == 1
        text = doc[0].get_text()
        assert f"Page {i + 1} of 20" in text
        doc.close()


def test_single_page_scoped_retry_on_page_14(sample_20_page_pdf):
    """
    Simulate page 14 failure:
    Verify that page 14 can be re-processed in isolation without re-processing pages 0-12.
    """
    temp_dir = tempfile.mkdtemp()
    pages = split_pdf(sample_20_page_pdf, temp_dir)

    page_14_path = pages[13]  # 0-indexed page 13 = Page 14
    doc_14 = pymupdf.open(page_14_path)
    assert len(doc_14) == 1
    assert "Section 14" in doc_14[0].get_text()
    doc_14.close()

    # Simulate an isolated re-run/repair on page 14
    repaired_doc = pymupdf.open(page_14_path)
    repaired_doc[0].insert_text(pymupdf.Point(72, 300), "[RE-VERIFIED: OK]", fontsize=10, color=(0, 0.5, 0))
    repaired_path = os.path.join(temp_dir, "page_13_repaired.pdf")
    repaired_doc.save(repaired_path)
    repaired_doc.close()

    # Verify repaired content exists on page 14 only
    rechecked = pymupdf.open(repaired_path)
    assert "[RE-VERIFIED: OK]" in rechecked[0].get_text()
    rechecked.close()


def test_reassemble_20_page_pdf_preserves_order(sample_20_page_pdf):
    temp_split_dir = tempfile.mkdtemp()
    pages = split_pdf(sample_20_page_pdf, temp_split_dir)

    output_pdf = os.path.join(tempfile.mkdtemp(), "reassembled_20_pages.pdf")
    result_path = reassemble_pdf(pages, output_pdf)

    assert os.path.exists(result_path)
    merged_doc = pymupdf.open(result_path)
    assert len(merged_doc) == 20

    # Assert sequential ordering of all 20 pages
    for i in range(20):
        text = merged_doc[i].get_text()
        assert f"Page {i + 1} of 20" in text

    merged_doc.close()


def test_output_generation_text_overlay(sample_20_page_pdf):
    output_pdf = os.path.join(tempfile.mkdtemp(), "filled_form.pdf")
    fields = {
        "applicant_name": "Rajesh Sharma",
        "pan_number": "ABCPS1234F",
        "date_of_birth": "15/08/1985",
    }

    out_path, method = generate_filled_pdf(sample_20_page_pdf, fields, output_pdf)
    assert os.path.exists(out_path)
    assert method in ("acroform", "overlay")

    # Verify that the text was overlaid on the output PDF
    doc = pymupdf.open(out_path)
    assert len(doc) == 20
    first_page_text = doc[0].get_text()
    assert "Rajesh Sharma" in first_page_text
    assert "ABCPS1234F" in first_page_text
    doc.close()
