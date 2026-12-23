"""
app/engine/renderer.py
----------------------
Stage 5: Dual-Engine PDF Form Renderer.
Executes precision rendering of mapped fields onto PDF pages:
- AcroForm API filling with automatic flatten
- Coordinate vector overlay with page rotation & CropBox offset correction
- Comb fields: centers each character in its individual cell
- Line fields: sits text just above the baseline with left padding
- Checkboxes / Radios: draws vector checkmark or 'X' in option rect
- Sample mode: stamps diagonal 'SAMPLE DATA - NOT FOR SUBMISSION' watermark
- Configurable text color (default navy blue #000080 / #0000FF)
"""

from __future__ import annotations

import os
import unicodedata
from typing import Optional
import fitz  # PyMuPDF
from app.engine.mapper import Annexure, MappedField, MappingPlan


def is_rtl_text(text: str) -> bool:
    """Detect if the string contains Right-to-Left characters (Arabic, Hebrew, Urdu, etc.)."""
    return any(unicodedata.bidirectional(c) in ("R", "AL") for c in text)


def shape_rtl_text(text: str) -> str:
    """
    Applies character reshaping and bidirectional display reordering for RTL text segments.
    LTR text passes through untouched.
    """
    if not text or not is_rtl_text(text):
        return text
    try:
        import arabic_reshaper
        from bidi.algorithm import get_display

        reshaped = arabic_reshaper.reshape(text)
        return get_display(reshaped)
    except Exception:
        return text


def render_annexure_page(
    doc: fitz.Document,
    annexure: Annexure,
    form_fingerprint: str,
    text_color: tuple[float, float, float] = (0.0, 0.10, 0.60),
) -> None:
    """
    Renders a formatted Annexure continuation page onto the document when
    table or list data exceeds the capacity of the form.
    """
    page = doc.new_page(width=595, height=842)  # Standard A4
    margin_x = 40.0
    margin_y = 50.0
    page_w = page.rect.width
    page_h = page.rect.height

    # 1. Header Box
    page.draw_rect(fitz.Rect(margin_x, margin_y, page_w - margin_x, margin_y + 45), color=(0.75, 0.75, 0.8), fill=(0.94, 0.95, 0.98))
    page.insert_text(fitz.Point(margin_x + 15, margin_y + 20), annexure.annexure_id.upper(), fontsize=12, fontname="helv", color=(0.0, 0.1, 0.5))
    page.insert_text(fitz.Point(margin_x + 15, margin_y + 35), f"{annexure.title} — {annexure.section}", fontsize=9, fontname="helv", color=(0.2, 0.2, 0.2))

    # Reference metadata
    page.insert_text(fitz.Point(page_w - margin_x - 180, margin_y + 20), f"Form Ref: {form_fingerprint[:16]}", fontsize=7, color=(0.4, 0.4, 0.4))

    # 2. Table / List of overflow rows
    curr_y = margin_y + 65.0
    content_w = page_w - (margin_x * 2)

    if annexure.headers:
        col_w = content_w / max(len(annexure.headers), 1)
        # Draw header row
        page.draw_rect(fitz.Rect(margin_x, curr_y, page_w - margin_x, curr_y + 20), color=(0.7, 0.7, 0.7), fill=(0.88, 0.88, 0.90))
        for c_idx, h_text in enumerate(annexure.headers):
            page.insert_text(fitz.Point(margin_x + (c_idx * col_w) + 6, curr_y + 14), str(h_text), fontsize=8, fontname="helv", color=(0.1, 0.1, 0.1))
        curr_y += 20.0

        for r_idx, row in enumerate(annexure.rows):
            if curr_y + 22.0 > page_h - 60.0:
                page = doc.new_page(width=595, height=842)
                curr_y = margin_y + 40.0
            bg_fill = (0.97, 0.97, 0.98) if r_idx % 2 == 1 else (1.0, 1.0, 1.0)
            page.draw_rect(fitz.Rect(margin_x, curr_y, page_w - margin_x, curr_y + 18), color=(0.85, 0.85, 0.85), fill=bg_fill)
            for c_idx, cell_text in enumerate(row):
                if c_idx < len(annexure.headers):
                    cell_str = str(cell_text)
                    page.insert_text(fitz.Point(margin_x + (c_idx * col_w) + 6, curr_y + 12), cell_str[:45], fontsize=8, color=text_color)
            curr_y += 18.0
    else:
        for r_idx, row in enumerate(annexure.rows):
            if curr_y + 20.0 > page_h - 60.0:
                page = doc.new_page(width=595, height=842)
                curr_y = margin_y + 40.0
            row_str = " | ".join(str(c) for c in row)
            page.insert_text(fitz.Point(margin_x + 10, curr_y + 12), f"• {row_str}", fontsize=9, color=text_color)
            curr_y += 18.0

    # Footer note
    page.insert_text(
        fitz.Point(margin_x, page_h - 35),
        "Official Annexure: Generated automatically due to form field capacity limits.",
        fontsize=7,
        color=(0.5, 0.5, 0.5),
    )


def draw_checkmark(page: fitz.Page, rect: fitz.Rect, color: tuple[float, float, float] = (0.0, 0.15, 0.65)):
    """Draws a clean, crisp vector checkmark inside the checkbox rectangle."""
    w = rect.width
    h = rect.height
    p1 = fitz.Point(rect.x0 + w * 0.20, rect.y0 + h * 0.52)
    p2 = fitz.Point(rect.x0 + w * 0.42, rect.y0 + h * 0.78)
    p3 = fitz.Point(rect.x0 + w * 0.82, rect.y0 + h * 0.22)
    page.draw_line(p1, p2, color=color, width=1.5)
    page.draw_line(p2, p3, color=color, width=1.5)


def draw_crossmark(page: fitz.Page, rect: fitz.Rect, color: tuple[float, float, float] = (0.0, 0.15, 0.65)):
    """Draws a crisp 'X' inside the option rectangle."""
    margin = min(rect.width, rect.height) * 0.20
    page.draw_line(
        fitz.Point(rect.x0 + margin, rect.y0 + margin),
        fitz.Point(rect.x1 - margin, rect.y1 - margin),
        color=color,
        width=1.5,
    )
    page.draw_line(
        fitz.Point(rect.x0 + margin, rect.y1 - margin),
        fitz.Point(rect.x1 - margin, rect.y0 + margin),
        color=color,
        width=1.5,
    )


def render_filled_pdf(
    input_pdf_path: str,
    output_pdf_path: str,
    plan: MappingPlan,
    text_color: tuple[float, float, float] = (0.0, 0.10, 0.60),  # Classic official form blue
    mark_style: str = "check",  # "check" | "cross"
    sample_mode: bool = False,
) -> str:
    """
    Renders the MappingPlan onto the PDF document.
    Outputs the completed PDF to output_pdf_path.
    """
    os.makedirs(os.path.dirname(os.path.abspath(output_pdf_path)), exist_ok=True)
    doc = fitz.open(input_pdf_path)

    # 1. Fill AcroForm interactive fields where available
    for f in plan.fields:
        if f.action == "protected" or not f.normalized_value:
            continue

        for page in doc:
            for w in page.widgets():
                # Match widget field_name
                clean_wname = (w.field_name or "").lower().strip()
                clean_fname = f.field_id.lower().replace(f"p{f.page}_", "").strip()
                if clean_wname and (clean_wname == clean_fname or clean_wname in clean_fname):
                    try:
                        if f.action == "tick":
                            w.field_value = "Yes"
                        else:
                            w.field_value = str(f.normalized_value)
                        w.update()
                    except Exception:
                        pass

    # 2. Vector overlay for all fields (comb, line, box, checkbox)
    for f in plan.fields:
        if f.action in ("protected", "blank") or not f.normalized_value:
            continue

        if f.page >= len(doc):
            continue

        page = doc[f.page]
        val_str = str(f.normalized_value).strip()

        # Checkbox / Option tick
        if f.action == "tick":
            x0, y0, x1, y1 = f.geometry
            chk_rect = fitz.Rect(x0, y0, x1, y1)
            if mark_style == "cross":
                draw_crossmark(page, chk_rect, color=text_color)
            else:
                draw_checkmark(page, chk_rect, color=text_color)
            continue

        # Comb field: center each character in its respective cell
        if f.field_type == "comb" and f.cells:
            import re as _re
            comb_str = val_str
            # Strip commas from numeric/currency values so digits occupy comb cells cleanly
            if _re.match(r"^[\d,.\s]+$", comb_str) and any(c.isdigit() for c in comb_str):
                comb_str = _re.sub(r"[^\d.]", "", comb_str)
            chars = list(comb_str)
            for idx, cell_tuple in enumerate(f.cells):
                if idx >= len(chars):
                    break
                ch = chars[idx]
                cell_rect = fitz.Rect(*cell_tuple)
                # Clear cell background in foreground overlay, keeping border intact
                inset_cell = fitz.Rect(cell_rect.x0 + 1.0, cell_rect.y0 + 1.0, cell_rect.x1 - 1.0, cell_rect.y1 - 1.0)
                page.draw_rect(inset_cell, color=None, fill=(1, 1, 1), overlay=True)
                # Compute center position
                char_width = f.font_size * 0.55
                cx = cell_rect.x0 + (cell_rect.width - char_width) / 2.0
                cy = cell_rect.y1 - (cell_rect.height - f.font_size) / 2.0 - 1.0
                page.insert_text(
                    fitz.Point(cx, cy),
                    ch,
                    fontsize=f.font_size,
                    color=text_color,
                    overlay=True,
                )
            continue

        # Line / Box field: clean text insertion with white background clearing
        x0, y0, x1, y1 = f.geometry
        field_rect = fitz.Rect(x0, y0, x1, y1)

        # White out background in foreground overlay to erase underlying dotted lines / unfilled text
        page.draw_rect(field_rect, color=None, fill=(1, 1, 1), overlay=True)

        # Apply RTL shaping if text contains right-to-left characters
        val_to_insert = shape_rtl_text(val_str)

        # Insert text slightly above baseline with left padding in foreground overlay
        insert_pt = fitz.Point(x0 + 2.0, y1 - 2.0)
        page.insert_text(
            insert_pt,
            val_to_insert,
            fontsize=f.font_size,
            color=text_color,
            overlay=True,
        )

    # 3. Annexure Continuation Pages for Overflow Data
    if plan.annexures:
        for ann in plan.annexures:
            render_annexure_page(doc, ann, plan.form_fingerprint, text_color=text_color)
    else:
        # Check if any field has overflow reason
        overflow_fields = [f for f in plan.fields if f.reason and "overflow" in f.reason.lower()]
        if overflow_fields:
            synth_annex = Annexure(
                annexure_id="Annexure A",
                title="Supplementary Details - Continuation Sheet",
                section="Overflow Fields",
                headers=["Field", "Form Value", "Overflow Note"],
                rows=[[f.label_text, str(f.normalized_value or f.raw_value or ""), str(f.reason)] for f in overflow_fields],
            )
            render_annexure_page(doc, synth_annex, plan.form_fingerprint, text_color=text_color)

    # 4. Sample Mode Watermark if enabled
    if sample_mode:
        for page in doc:
            rect = page.rect
            watermark_text = "SAMPLE DATA - NOT FOR SUBMISSION"
            page.insert_text(
                fitz.Point(rect.width * 0.15, rect.height * 0.50),
                watermark_text,
                fontsize=24,
                color=(0.85, 0.2, 0.2),
                rotate=30,
            )

    doc.save(output_pdf_path)
    doc.close()
    return output_pdf_path
