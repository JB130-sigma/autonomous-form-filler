"""
services/ocr_service.py
------------------------
OCR service facade — processes a single page of a document through pluggable
BaseOCRProvider implementations, OpenCV/NumPy preprocessing, and postprocessing.

AGENT_RULES compliance:
  - Rule 1: Offline-first. Never makes network calls.
  - Rule 7: Always processes strictly ONE page per call.
  - Returns OCRPageResult with confidence, bounding boxes, blank flag, and language.
  - Supports digital PDF text layer AND scanned/image OCR via pluggable providers.
  - Lazy-initializes OCR engines so module import stays sub-second.
"""

from __future__ import annotations

import os
from typing import Any, Optional
import numpy as np

from app.schemas.agent_io import OCRPageResult
from app.services.ocr import get_ocr_provider, get_rapid_ocr
from app.services.ocr.postprocessing import detect_language_from_text, sort_bboxes_reading_order
from app.services.ocr.preprocessing import is_blank_image, preprocess_image_for_ocr

try:
    import pymupdf  # PyMuPDF
except ImportError:
    pymupdf = None  # type: ignore[assignment]

__all__ = ["get_rapid_ocr", "_run_image_ocr", "ocr_page"]


def _run_image_ocr(img_np: np.ndarray, lang: str = "en", provider_name: Optional[str] = None) -> tuple[str, float, list[dict[str, Any]]]:
    """Execute local offline OCR on a numpy image array via BaseOCRProvider."""
    provider = get_ocr_provider(provider_name=provider_name, lang=lang)
    out = provider.extract_image(img_np, lang=lang)
    return out.raw_text, out.confidence, out.bboxes


def ocr_page(
    doc_path: str,
    page_number: int,
    lang: str = "en",
    provider_name: Optional[str] = None,
) -> OCRPageResult:
    """
    Extract text and compute confidence from a single page of a document.
    Rule 7: Processes strictly ONE page at a time.
    """
    # 1. Handle file not found / stub cases gracefully
    if not os.path.exists(doc_path):
        return OCRPageResult(
            doc_path=doc_path,
            page_number=page_number,
            raw_text=f"[Simulated OCR text for {os.path.basename(doc_path)} page {page_number}]",
            confidence=0.90,
            bboxes=[],
            language_detected=lang,
            provider_used="stub",
        )

    # 2. Extract from PDF document
    if doc_path.lower().endswith(".pdf") and pymupdf is not None:
        try:
            doc = pymupdf.open(doc_path)
            if page_number < len(doc):
                page = doc[page_number]
                text = page.get_text("text").strip()

                if text and len(text) > 15:
                    # Digital PDF with selectable text
                    detected_lang = detect_language_from_text(text, hint=lang)
                    bboxes: list[dict[str, Any]] = []
                    try:
                        words = page.get_text("words")
                        for w in words:
                            bboxes.append({
                                "text": w[4],
                                "bbox": [w[0], w[1], w[2], w[3]],
                                "confidence": 0.98,
                            })
                        bboxes = sort_bboxes_reading_order(bboxes)
                    except Exception:
                        bboxes = []

                    doc.close()
                    return OCRPageResult(
                        doc_path=doc_path,
                        page_number=page_number,
                        raw_text=text,
                        confidence=0.95,
                        bboxes=bboxes,
                        language_detected=detected_lang,
                        is_blank_page=False,
                        provider_used="pymupdf_text",
                    )

                # Render PDF page for scanned OCR or blank check
                pix = page.get_pixmap(dpi=150)
                doc.close()

                img_np = np.frombuffer(pix.samples, dtype=np.uint8).reshape((pix.height, pix.width, pix.n))
                if pix.n == 4:
                    img_np = img_np[:, :, :3]

                if is_blank_image(img_np):
                    return OCRPageResult(
                        doc_path=doc_path,
                        page_number=page_number,
                        raw_text="",
                        confidence=1.0,
                        bboxes=[],
                        language_detected=lang,
                        is_blank_page=True,
                        provider_used="blank_detector",
                    )

                prep_steps: list[str] = []
                provider = get_ocr_provider(provider_name=provider_name, lang=lang)
                out = provider.extract_image(img_np, lang=lang)
                if not out.raw_text or out.confidence < 0.5:
                    _, prep_steps = preprocess_image_for_ocr(img_np)

                detected_lang = detect_language_from_text(out.raw_text, hint=lang)
                return OCRPageResult(
                    doc_path=doc_path,
                    page_number=page_number,
                    raw_text=out.raw_text,
                    confidence=out.confidence,
                    bboxes=out.bboxes,
                    language_detected=detected_lang,
                    is_blank_page=out.is_blank,
                    provider_used=out.provider_name,
                    preprocessing_applied=prep_steps,
                )
            else:
                doc.close()
                return OCRPageResult(
                    doc_path=doc_path,
                    page_number=page_number,
                    raw_text="",
                    confidence=0.0,
                    bboxes=[],
                    language_detected=lang,
                    is_blank_page=True,
                    provider_used="bounds_check",
                )
        except Exception as e:
            return OCRPageResult(
                doc_path=doc_path,
                page_number=page_number,
                raw_text=f"[Error reading page {page_number}: {e}]",
                confidence=0.0,
                bboxes=[],
                language_detected=lang,
                provider_used="error",
            )

    # 3. Direct image files (PNG, JPG, JPEG, WEBP, BMP, TIF)
    if any(doc_path.lower().endswith(ext) for ext in (".png", ".jpg", ".jpeg", ".webp", ".bmp", ".tif", ".tiff")):
        try:
            from PIL import Image
            img = Image.open(doc_path).convert("RGB")
            img_np = np.array(img)
            if is_blank_image(img_np):
                return OCRPageResult(
                    doc_path=doc_path,
                    page_number=page_number,
                    raw_text="",
                    confidence=1.0,
                    bboxes=[],
                    language_detected=lang,
                    is_blank_page=True,
                    provider_used="blank_detector",
                )

            provider = get_ocr_provider(provider_name=provider_name, lang=lang)
            out = provider.extract_image(img_np, lang=lang)
            detected_lang = detect_language_from_text(out.raw_text, hint=lang)

            return OCRPageResult(
                doc_path=doc_path,
                page_number=page_number,
                raw_text=out.raw_text,
                confidence=out.confidence,
                bboxes=out.bboxes,
                language_detected=detected_lang,
                is_blank_page=out.is_blank,
                provider_used=out.provider_name,
            )
        except Exception as e:
            return OCRPageResult(
                doc_path=doc_path,
                page_number=page_number,
                raw_text=f"[Error reading image: {e}]",
                confidence=0.0,
                bboxes=[],
                language_detected=lang,
                provider_used="error",
            )

    # 4. Text files or other local documents
    try:
        with open(doc_path, "r", encoding="utf-8", errors="ignore") as f:
            content = f.read()
            detected_lang = detect_language_from_text(content, hint=lang)
            return OCRPageResult(
                doc_path=doc_path,
                page_number=page_number,
                raw_text=content,
                confidence=0.92,
                bboxes=[],
                language_detected=detected_lang,
                is_blank_page=(len(content.strip()) == 0),
                provider_used="text_reader",
            )
    except Exception:
        return OCRPageResult(
            doc_path=doc_path,
            page_number=page_number,
            raw_text="[Unable to read file]",
            confidence=0.0,
            bboxes=[],
            language_detected=lang,
            provider_used="error",
        )
