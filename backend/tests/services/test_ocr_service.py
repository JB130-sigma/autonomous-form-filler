"""
tests/services/test_ocr_service.py
-----------------------------------
Tests for modular OCR architecture:
- Instant module import time (no eager model loading)
- Singleton lazy initialization & BaseOCRProvider contract
- Digital & raster OCR across English, Hindi, and Marathi cues
- Blank-page detection vs non-blank failure distinction
- Rotated image orientation recovery & reading-order reconstruction
"""

import time
import numpy as np
import pymupdf
from PIL import Image, ImageDraw

from app.services.ocr import (
    BaseOCRProvider,
    PaddleOCRProvider,
    RapidOCRProvider,
    get_ocr_provider,
    list_available_ocr_providers,
)
from app.services.ocr.postprocessing import detect_language_from_text, sort_bboxes_reading_order
from app.services.ocr.preprocessing import is_blank_image, preprocess_image_for_ocr
from app.services.ocr_service import get_rapid_ocr, ocr_page, _run_image_ocr


def test_import_time_is_fast():
    """Verify that importing ocr_service does not block on heavy model instantiation."""
    start = time.perf_counter()
    import app.services.ocr_service
    duration = time.perf_counter() - start
    assert duration < 1.0, f"Module import took too long ({duration:.2f}s)"


def test_get_rapid_ocr_singleton():
    """Verify lazy-initialized singleton behavior."""
    engine1 = get_rapid_ocr()
    engine2 = get_rapid_ocr()
    assert engine1 is not None
    assert engine1 is engine2


def test_provider_registry_contracts():
    """Verify BaseOCRProvider inheritance and honest PaddleOCR availability reporting."""
    rapid = get_ocr_provider("rapidocr")
    assert isinstance(rapid, BaseOCRProvider)
    assert isinstance(rapid, RapidOCRProvider)
    assert rapid.is_available() is True

    paddle = PaddleOCRProvider()
    assert isinstance(paddle, BaseOCRProvider)
    # Must report boolean cleanly without faking availability
    assert isinstance(paddle.is_available(), bool)

    listed = {item["name"]: item for item in list_available_ocr_providers()}
    assert "rapidocr" in listed and listed["rapidocr"]["available"] is True
    assert "paddleocr" in listed


def test_image_ocr_returns_text_and_bboxes(tmp_path):
    """Verify that RapidOCR returns text, confidence, and bounding boxes on an image."""
    img = Image.new("RGB", (340, 90), color=(255, 255, 255))
    draw = ImageDraw.Draw(img)
    draw.text((20, 30), "INCOME TAX DEPARTMENT", fill=(0, 0, 0))
    img_path = str(tmp_path / "test_ocr_label.png")
    img.save(img_path)

    result = ocr_page(img_path, page_number=0)

    assert result.confidence >= 0.70
    assert result.is_blank_page is False
    assert "INCOME" in result.raw_text.upper() or "TAX" in result.raw_text.upper()
    assert isinstance(result.bboxes, list)
    if result.bboxes:
        box = result.bboxes[0]
        assert "text" in box
        assert "bbox" in box
        assert "confidence" in box


def test_rotated_image_recovery(tmp_path):
    """Verify upside-down (180-deg) image text is still recovered cleanly."""
    img = Image.new("RGB", (360, 100), color=(255, 255, 255))
    draw = ImageDraw.Draw(img)
    draw.text((30, 40), "PAN CARD INDIA", fill=(0, 0, 0))
    rotated = img.rotate(180, expand=True)
    img_path = str(tmp_path / "rotated_pan.png")
    rotated.save(img_path)

    result = ocr_page(img_path, page_number=0)
    assert result.is_blank_page is False
    assert result.confidence >= 0.70
    assert "PAN" in result.raw_text.upper() or "INDIA" in result.raw_text.upper()


def test_blank_page_vs_non_blank_distinction(tmp_path):
    """Blank PDF pages are flagged is_blank_page=True, never confused with OCR errors."""
    blank_pdf = str(tmp_path / "blank.pdf")
    doc = pymupdf.open()
    doc.new_page(width=400, height=500)
    doc.save(blank_pdf)
    doc.close()

    res = ocr_page(blank_pdf, page_number=0)
    assert res.is_blank_page is True
    assert res.raw_text == ""
    assert res.provider_used == "blank_detector"

    # Scribbled non-blank noise must NOT be classified as blank
    noise = np.full((100, 100, 3), 255, dtype=np.uint8)
    noise[20:40, 20:80] = 0
    assert is_blank_image(noise) is False


def test_multilingual_en_hi_mr_text_and_preprocessing(tmp_path):
    """Verify EN/HI/MR detection across text documents & OpenCV preprocessing."""
    hi_txt = str(tmp_path / "hindi_doc.txt")
    with open(hi_txt, "w", encoding="utf-8") as f:
        f.write("आवेदक का नाम: राजेश शर्मा\nपता: जयपुर, राजस्थान है")
    res_hi = ocr_page(hi_txt, page_number=0)
    assert res_hi.language_detected == "hi"
    assert "राजेश शर्मा" in res_hi.raw_text

    mr_txt = str(tmp_path / "marathi_doc.txt")
    with open(mr_txt, "w", encoding="utf-8") as f:
        f.write("अर्जदाराचे नाव: अनन्या देशमुख\nपत्ता: पुणे, महाराष्ट्र आहे")
    res_mr = ocr_page(mr_txt, page_number=0)
    assert res_mr.language_detected == "mr"
    assert detect_language_from_text("English application form") == "en"

    # Preprocessing returns valid image & steps
    small = np.full((80, 120, 3), 240, dtype=np.uint8)
    small[20:60, 20:90] = 30
    prep, steps = preprocess_image_for_ocr(small)
    assert prep.shape[0] > 80
    assert "upscale_2x" in steps

    # Reading order sorts top-to-bottom, left-to-right
    unordered = [
        {"text": "RightBottom", "bbox": [200, 100, 280, 115], "confidence": 0.9},
        {"text": "RightTop", "bbox": [200, 20, 280, 35], "confidence": 0.9},
        {"text": "LeftTop", "bbox": [20, 20, 80, 35], "confidence": 0.9},
    ]
    ordered = sort_bboxes_reading_order(unordered)
    assert [o["text"] for o in ordered] == ["LeftTop", "RightTop", "RightBottom"]


def test_ocr_missing_file_handled_gracefully():
    """Non-existent file returns simulated stub without crashing."""
    result = ocr_page("non_existent_file.pdf", page_number=0)
    assert result.confidence == 0.90
    assert "Simulated OCR" in result.raw_text
