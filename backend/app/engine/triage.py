"""
app/engine/triage.py
--------------------
Stage 0: Document Triage.
Automatically inspects each page of any input PDF to determine:
- Page layout mode: 'acroform', 'flat_vector', or 'scanned_image'
- Page dimensions, MediaBox, CropBox, and rotation (/Rotate)
- Presence of RTL or non-Latin scripts (Devanagari, Arabic, CJK, etc.)
- Multi-column layout hints
- Protected / encrypted status
- Decorative backgrounds or watermarks to ignore
"""

from __future__ import annotations

import re
from typing import Any, Literal
from pydantic import BaseModel, Field
import fitz  # PyMuPDF


class PageTriage(BaseModel):
    page_number: int
    strategy: Literal["acroform", "flat_vector", "scanned_image"]
    width: float
    height: float
    rotation: int  # 0, 90, 180, 270
    cropbox_offset: tuple[float, float] = (0.0, 0.0)  # (x0, y0) offset
    has_widgets: bool = False
    widget_count: int = 0
    text_char_count: int = 0
    drawing_count: int = 0
    image_count: int = 0
    detected_scripts: list[str] = Field(default_factory=list)
    is_rtl: bool = False
    is_multi_column: bool = False
    has_fullpage_background: bool = False


class DocumentTriage(BaseModel):
    total_pages: int
    is_encrypted: bool
    can_modify: bool
    overall_strategy: Literal["acroform", "flat_vector", "scanned_image", "hybrid"]
    pages: list[PageTriage]
    form_fingerprint: str  # Hash of text + geometry for caching


def _detect_scripts(text: str) -> list[str]:
    """Detect presence of non-Latin or complex scripts in text."""
    scripts = set()
    if re.search(r"[\u0900-\u097F]", text):
        scripts.add("devanagari")
    if re.search(r"[\u0600-\u06FF]", text):
        scripts.add("arabic")
    if re.search(r"[\u4E00-\u9FFF]", text):
        scripts.add("cjk")
    if re.search(r"[\u0A80-\u0AFF]", text):
        scripts.add("gujarati")
    if re.search(r"[\u0B80-\u0BFF]", text):
        scripts.add("tamil")
    if re.search(r"[\u0400-\u04FF]", text):
        scripts.add("cyrillic")
    if re.search(r"[a-zA-Z]", text):
        scripts.add("latin")
    return sorted(list(scripts))


def triage_page(page: fitz.Page, page_num: int) -> PageTriage:
    """Triage a single page of a PDF document."""
    rect = page.rect
    crop = page.cropbox
    crop_offset = (crop.x0, crop.y0)
    rotation = page.rotation

    # Check for AcroForm interactive widgets
    widgets = list(page.widgets())
    widget_count = len(widgets)
    has_widgets = widget_count > 0

    # Check text layer
    text = page.get_text("text") or ""
    text_char_count = len(text.strip())
    detected_scripts = _detect_scripts(text)
    is_rtl = "arabic" in detected_scripts or "hebrew" in detected_scripts

    # Check drawings (vector rects/lines)
    drawings = page.get_drawings() or []
    drawing_count = len(drawings)

    # Check raster images
    images = page.get_images() or []
    image_count = len(images)

    # Detect multi-column text layout
    is_multi_column = False
    blocks = page.get_text("blocks") or []
    if len(blocks) >= 4:
        x_centers = [(b[0] + b[2]) / 2.0 for b in blocks if len(b) >= 4]
        if x_centers:
            median_x = rect.width / 2.0
            left_col = sum(1 for x in x_centers if x < median_x - 40)
            right_col = sum(1 for x in x_centers if x > median_x + 40)
            if left_col >= 2 and right_col >= 2:
                is_multi_column = True

    # Detect full-page decorative background
    has_fullpage_background = False
    for d in drawings[:5]:
        r = d.get("rect")
        if r and abs(r.width - rect.width) < 10 and abs(r.height - rect.height) < 10:
            has_fullpage_background = True
            break

    # Determine strategy
    if has_widgets and widget_count >= 2:
        strategy: Literal["acroform", "flat_vector", "scanned_image"] = "acroform"
    elif text_char_count > 40 or drawing_count >= 3:
        strategy = "flat_vector"
    else:
        strategy = "scanned_image"

    return PageTriage(
        page_number=page_num,
        strategy=strategy,
        width=rect.width,
        height=rect.height,
        rotation=rotation,
        cropbox_offset=crop_offset,
        has_widgets=has_widgets,
        widget_count=widget_count,
        text_char_count=text_char_count,
        drawing_count=drawing_count,
        image_count=image_count,
        detected_scripts=detected_scripts,
        is_rtl=is_rtl,
        is_multi_column=is_multi_column,
        has_fullpage_background=has_fullpage_background,
    )


def triage_document(pdf_path: str) -> DocumentTriage:
    """Triage entire PDF document across all pages."""
    import hashlib

    doc = fitz.open(pdf_path)
    is_encrypted = doc.is_encrypted
    can_modify = not doc.permissions == 0 if hasattr(doc, "permissions") else True

    pages: list[PageTriage] = []
    strategies: set[str] = set()
    hasher = hashlib.sha256()

    for i, page in enumerate(doc):
        pt = triage_page(page, i)
        pages.append(pt)
        strategies.add(pt.strategy)
        # Add page sample to fingerprint
        hasher.update(page.get_text("text")[:500].encode("utf-8", errors="ignore"))
        hasher.update(str(page.rect).encode())

    overall: Literal["acroform", "flat_vector", "scanned_image", "hybrid"]
    if len(strategies) == 1:
        overall = list(strategies)[0]  # type: ignore[assignment]
    else:
        overall = "hybrid"

    fingerprint = hasher.hexdigest()[:16]
    doc.close()

    return DocumentTriage(
        total_pages=len(pages),
        is_encrypted=is_encrypted,
        can_modify=can_modify,
        overall_strategy=overall,
        pages=pages,
        form_fingerprint=fingerprint,
    )
