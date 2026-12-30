"""
services/pdf_service.py
------------------------
Universal PDF form-filling engine supporting:
- Multi-page splitting (up to 20+ pages) into isolated single-page assets
- Reassembly into a single multi-page PDF preserving original page order
- Dual output generation:
  1. AcroForm fill (for interactive PDFs)
  2. Smart coordinate text overlay (for flat/scanned PDFs via PyMuPDF):
     - Support for both colon-terminated labels and non-colon dotted line forms (e.g. Form 20)
     - Accurate alignment on dotted lines, underlines, and form fill boxes
     - High-visibility vector tick marks (✓) on checkboxes and multiple choice items
     - Automatic text fitting and overflow protection
"""

from __future__ import annotations

import json
import logging
import os
import re
from typing import Any, Optional
import pymupdf

from app.engine.value_sanitizer import sanitize_value
from app.engine.validators import (
    format_indian_currency,
    validate_aadhaar_strict,
    validate_pan_strict,
    validate_ifsc_strict,
    validate_vin_strict,
    is_placeholder_value,
)

logger = logging.getLogger(__name__)

_IMAGE_EXTENSIONS = (".png", ".jpg", ".jpeg", ".jfif", ".webp", ".gif", ".bmp", ".tif", ".tiff")


def is_image_path(path: str) -> bool:
    return path.lower().endswith(_IMAGE_EXTENSIONS)


def ensure_pdf_path(path: str) -> str:
    """
    Normalize uploaded blank forms: raster images become single-page PDFs
    so splitting, OCR, and overlay engines share one code path.
    """
    if not is_image_path(path):
        return path
    if not os.path.exists(path):
        return path

    pdf_path = os.path.splitext(path)[0] + ".pdf"
    if os.path.abspath(pdf_path) == os.path.abspath(path):
        pdf_path = path + ".pdf"

    try:
        doc = pymupdf.open(path)
        try:
            doc.save(pdf_path)
        finally:
            doc.close()
    except Exception:
        # Fallback to Pillow for formats PyMuPDF doesn't natively decode (e.g. WebP, GIF, multi-page TIFF)
        from PIL import Image, ImageSequence
        with Image.open(path) as img:
            frames = [frame.convert("RGB") for frame in ImageSequence.Iterator(img)]
            if not frames:
                raise
            frames[0].save(pdf_path, "PDF", save_all=True, append_images=frames[1:])
    return pdf_path


# ═══════════════════════════════════════════════════════════════════════════
# 1. PDF SPLITTING & REASSEMBLY
# ═══════════════════════════════════════════════════════════════════════════

def split_pdf(pdf_path: str, output_dir: str) -> list[str]:
    """
    Split a multi-page PDF into individual single-page PDF files.
    Preserves page order and returns list of single-page file paths.
    """
    if not os.path.exists(pdf_path):
        return []

    os.makedirs(output_dir, exist_ok=True)
    doc = pymupdf.open(pdf_path)
    page_paths: list[str] = []

    try:
        for i in range(len(doc)):
            single_page_doc = pymupdf.open()
            single_page_doc.insert_pdf(doc, from_page=i, to_page=i)
            page_file = os.path.join(output_dir, f"page_{i}.pdf")
            single_page_doc.save(page_file)
            single_page_doc.close()
            page_paths.append(page_file)
    finally:
        doc.close()

    return page_paths


def reassemble_pdf(page_paths: list[str], output_path: str) -> str:
    """
    Merge a list of single-page PDFs back into one multi-page PDF
    in exact sequential order.
    """
    os.makedirs(os.path.dirname(os.path.abspath(output_path)), exist_ok=True)
    merged_doc = pymupdf.open()

    try:
        for page_file in page_paths:
            if os.path.exists(page_file):
                page_doc = pymupdf.open(page_file)
                merged_doc.insert_pdf(page_doc)
                page_doc.close()

        merged_doc.save(output_path)
    finally:
        merged_doc.close()

    return output_path


# ═══════════════════════════════════════════════════════════════════════════
# 2. ACROFORM FILL (Interactive PDF forms)
# ═══════════════════════════════════════════════════════════════════════════

_ACROFORM_SYNONYMS: dict[str, tuple[str, ...]] = {
    "full_name": ("applicant_name", "name", "owner_name", "student_name", "candidate_name", "patient_name", "customer_name", "taxpayer_name", "employee_name", "claimant_name", "insured_name", "borrower_name"),
    "applicant_name": ("full_name", "name", "owner_name", "student_name", "candidate_name", "patient_name", "borrower_name"),
    "date_of_birth": ("dob", "birth_date", "birthdate"),
    "dob": ("date_of_birth", "birth_date", "birthdate"),
    "mobile": ("phone", "phone_number", "mobile_number", "contact_no", "contact_number", "telephone", "tel"),
    "phone": ("mobile", "phone_number", "mobile_number", "contact_no", "contact_number", "telephone"),
    "email": ("email_id", "email_address", "e_mail"),
    "pincode": ("pin_code", "pin", "postal_code", "zip", "zip_code"),
    "pan_number": ("pan", "pan_no", "tax_id"),
    "aadhaar_number": ("aadhaar", "aadhar", "uid", "uid_no", "national_id"),
    "address": ("residential_address", "permanent_address", "current_address", "full_address"),
    "bank_account_number": ("account_number", "account_no"),
    "ifsc_code": ("ifsc",),
    "passport_number": ("passport_no", "passport"),
}


def _normalize_widget_key(raw_name: str) -> str:
    """Normalize AcroForm field name (strip XFA paths/indices/Hungarian prefixes, CamelCase -> snake_case)."""
    leaf = re.sub(r"\[\d+\]$", "", (raw_name or "").split(".")[-1].strip())
    leaf = re.sub(r"^(?:txt|fld|edt|chk|rad|cbo)(?=[A-Z_])", "", leaf)
    leaf = re.sub(r"([a-z0-9])([A-Z])", r"\1_\2", leaf)
    return re.sub(r"[^a-z0-9]+", "_", leaf.lower()).strip("_")


def fill_acroform(pdf_path: str, field_values: dict[str, Any], output_path: str) -> tuple[str, bool]:
    """
    Probe and fill interactive AcroForm fields in a PDF (text, choice, checkbox, radio).
    Returns (output_path, True) if interactive fields were found and filled,
    or (output_path, False) if no interactive fields exist or none matched.
    """
    if not os.path.exists(pdf_path):
        return output_path, False

    os.makedirs(os.path.dirname(os.path.abspath(output_path)), exist_ok=True)
    enriched = _enrich_field_values(
        {k: v for k, v in field_values.items() if v is not None and not str(k).startswith("_")}
    )
    # Build lookup map including canonical synonyms
    lookup: dict[str, Any] = {}
    for k, v in enriched.items():
        if v is None or str(v).strip() == "" or is_placeholder_value(str(v)):
            continue
        nk = _normalize_widget_key(str(k))
        if nk:
            lookup.setdefault(nk, v)
            for syn in _ACROFORM_SYNONYMS.get(nk, ()):
                lookup.setdefault(syn, v)

    doc = pymupdf.open(pdf_path)
    has_form_fields = False
    filled_count = 0
    sig_type = getattr(pymupdf, "PDF_WIDGET_TYPE_SIGNATURE", -1)
    chk_type = getattr(pymupdf, "PDF_WIDGET_TYPE_CHECKBOX", -2)
    rad_type = getattr(pymupdf, "PDF_WIDGET_TYPE_RADIOBUTTON", -3)

    try:
        for page in doc:
            for widget in page.widgets():
                has_form_fields = True
                if widget.field_type == sig_type:
                    continue
                w_norm = _normalize_widget_key(widget.field_name or "")
                w_label_norm = _normalize_widget_key(getattr(widget, "field_label", "") or "")
                matched_val = None
                for probe in (w_norm, w_label_norm):
                    if not probe:
                        continue
                    if probe in lookup:
                        matched_val = lookup[probe]
                        break
                    for lk, lv in lookup.items():
                        if len(lk) >= 3 and len(probe) >= 3 and (lk == probe or f"_{lk}_" in f"_{probe}_" or f"_{probe}_" in f"_{lk}_"):
                            matched_val = lv
                            break
                    if matched_val is not None:
                        break

                if matched_val is None:
                    continue

                try:
                    if widget.field_type in (chk_type, rad_type):
                        m_str = str(matched_val).strip().lower()
                        on_val = str(widget.on_state() or "Yes")
                        if m_str in ("yes", "true", "1", "on", on_val.lower()) or m_str == w_norm.replace("_", " "):
                            widget.field_value = on_val
                            widget.update()
                            filled_count += 1
                    else:
                        widget.field_value = str(matched_val)
                        widget.update()
                        filled_count += 1
                except Exception:
                    continue

        if has_form_fields and filled_count > 0:
            doc.save(output_path)
            return output_path, True
    finally:
        doc.close()

    return output_path, False


# ═══════════════════════════════════════════════════════════════════════════
# 3. DRAWING HELPERS (Tick marks, Clean text insertion)
# ═══════════════════════════════════════════════════════════════════════════

def draw_tick(page: pymupdf.Page, x: float, y: float, size: float = 10.0, color=(0, 0.15, 0.7)):
    """Draw a clean, crisp vector tick mark (✓) centered around (x, y)."""
    p1 = pymupdf.Point(x - size * 0.4, y - size * 0.1)
    p2 = pymupdf.Point(x - size * 0.1, y + size * 0.35)
    p3 = pymupdf.Point(x + size * 0.5, y - size * 0.45)
    page.draw_line(p1, p2, color=color, width=1.6, overlay=True)
    page.draw_line(p2, p3, color=color, width=1.6, overlay=True)


def draw_tick_in_rect(page: pymupdf.Page, rect: pymupdf.Rect, color=(0, 0.15, 0.7)):
    """Draw a tick mark neatly inside a checkbox rectangle."""
    # Clear inside checkbox box first to erase any pre-printed empty bracket or prompt
    inset = pymupdf.Rect(rect.x0 + 1.0, rect.y0 + 1.0, rect.x1 - 1.0, rect.y1 - 1.0)
    page.draw_rect(inset, color=None, fill=(1, 1, 1), overlay=True)
    margin = 2.0
    p1 = pymupdf.Point(rect.x0 + margin, rect.y0 + rect.height * 0.55)
    p2 = pymupdf.Point(rect.x0 + rect.width * 0.38, rect.y1 - margin)
    p3 = pymupdf.Point(rect.x1 - margin, rect.y0 + margin)
    page.draw_line(p1, p2, color=color, width=1.6, overlay=True)
    page.draw_line(p2, p3, color=color, width=1.6, overlay=True)


def find_comb_boxes_near(page: pymupdf.Page, anchor: pymupdf.Rect) -> list[pymupdf.Rect]:
    """
    Search for a horizontal sequence of adjacent character boxes (comb cells)
    associated with a field label anchor (either on the same row, or immediately below).
    """
    drawings = page.get_drawings() or []
    rects = [
        d["rect"] for d in drawings
        if d.get("rect") and 7.0 <= d["rect"].width <= 32.0 and 7.0 <= d["rect"].height <= 32.0
    ]
    if not rects:
        return []

    def _cluster_boxes(box_list: list[pymupdf.Rect]) -> list[list[pymupdf.Rect]]:
        box_list.sort(key=lambda b: b.x0)
        dedup = []
        for b in box_list:
            if not dedup or abs(b.x0 - dedup[-1].x0) > 3 or abs(b.y0 - dedup[-1].y0) > 3:
                dedup.append(b)
        clusters = []
        curr = []
        for b in dedup:
            if not curr:
                curr.append(b)
                continue
            prev = curr[-1]
            if -2.0 <= b.x0 - prev.x1 < 8.0:
                curr.append(b)
            else:
                if len(curr) >= 2:
                    clusters.append(curr)
                curr = [b]
        if len(curr) >= 2:
            clusters.append(curr)
        return clusters

    # 1. Try same row as anchor (within 7pt vertically)
    same_row = [r for r in rects if abs(r.y0 - anchor.y0) < 7.0 and r.x0 >= anchor.x0 - 5.0]
    clusters = _cluster_boxes(same_row)
    if clusters:
        return min(clusters, key=lambda c: abs(c[0].x0 - anchor.x1))

    # 2. Try row immediately below anchor (e.g. within 18pt below anchor.y1)
    below_row = [r for r in rects if 0.0 <= r.y0 - anchor.y1 < 18.0 and r.x0 >= anchor.x0 - 20.0]
    clusters_below = _cluster_boxes(below_row)
    if clusters_below:
        return min(clusters_below, key=lambda c: abs(c[0].x0 - anchor.x0))

    return []


def fill_comb_boxes(
    page: pymupdf.Page,
    boxes: list[pymupdf.Rect],
    value: str,
    color=(0, 0.12, 0.65),
) -> bool:
    """
    Place each character centered inside its respective comb box.
    Clears the inside of each box first to erase any placeholder text (D, M, Y, dots, etc.).
    """
    if not boxes or not value:
        return False

    val_str = str(value).strip()
    # Check if value is a date
    if len(boxes) == 8 and ("/" in val_str or "-" in val_str):
        # Format DDMMYYYY
        chars = list(re.sub(r"[^0-9]", "", val_str))
    elif re.match(r"^[\d,.\s]+$", val_str) and any(c.isdigit() for c in val_str):
        # Numeric / currency amount in comb boxes: strip commas and symbols so digits only occupy cells
        chars = list(re.sub(r"[^\d.]", "", val_str))
    else:
        chars = list(val_str.upper())

    for idx, b in enumerate(boxes):
        if idx >= len(chars):
            break
        ch = chars[idx]
        if ch == " ":
            # Leave cell empty between words
            inset = pymupdf.Rect(b.x0 + 1.0, b.y0 + 1.0, b.x1 - 1.0, b.y1 - 1.0)
            page.draw_rect(inset, color=None, fill=(1, 1, 1), overlay=True)
            continue

        # 1. Clear inside of cell
        inset = pymupdf.Rect(b.x0 + 1.0, b.y0 + 1.0, b.x1 - 1.0, b.y1 - 1.0)
        page.draw_rect(inset, color=None, fill=(1, 1, 1), overlay=True)

        # 2. Compute exact optical center
        fs = min(9.0, b.height * 0.72)
        cw = fs * 0.55
        cx = b.x0 + (b.width - cw) / 2.0
        cy = b.y1 - (b.height - fs) / 2.0 - 1.0

        # 3. Insert character in foreground overlay
        if not ch or not ch.strip():
            continue
        page.insert_text(
            pymupdf.Point(cx, cy),
            ch,
            fontsize=fs,
            color=color,
            fontname="helv",
            overlay=True,
        )

    return True


def _find_dotted_fill_region(
    page: pymupdf.Page,
    anchor: pymupdf.Rect,
    default_x: Optional[float] = None,
) -> tuple[float, float, float, Optional[pymupdf.Rect]]:
    """
    Find the actual blank fill region for a dotted-line or underline form field.

    Strategy (in order):
    1. Find dotted text word(s) '........' on the same row as the anchor label.
       Use their x0 as fill start, their y0+height*0.85 as baseline, their width as avail_w.
    2. Find a vector horizontal underline on the same row (for underline-style forms).
       Place text just above the line.
    3. Fallback: place to the right of anchor using default_x if given.

    Returns (x_pos, y_pos, avail_width, erase_rect).
    erase_rect is the full zone that should be blanked before writing (to clear old fills).
    """
    # ── 1. Dotted text on same row ──────────────────────────────────────────
    words = page.get_text('words')  # (x0, y0, x1, y1, "word", block, line, word_idx)
    anchor_mid = (anchor.y0 + anchor.y1) / 2.0
    row_tol = max(8.0, (anchor.y1 - anchor.y0) * 0.70)
    # Same row = vertical midpoint within row_tol of anchor midpoint (never grab next row's line)
    dot_words = [
        w for w in words
        if re.match(r'^[._]{3,}$', w[4])
        and abs(((w[1] + w[3]) / 2.0) - anchor_mid) <= row_tol
        and w[0] >= anchor.x0 - 5
    ]
    if dot_words:
        # Sort by vertical closeness to anchor first, then leftmost x0
        dot_words.sort(key=lambda w: (round(abs(((w[1] + w[3]) / 2.0) - anchor_mid), 1), w[0]))
        best_mid = (dot_words[0][1] + dot_words[0][3]) / 2.0
        same_row_dots = sorted(
            [w for w in dot_words if abs(((w[1] + w[3]) / 2.0) - best_mid) <= 4.0],
            key=lambda w: w[0],
        )
        dw = same_row_dots[0]
        x_start = dw[0]                          # left edge of dotted zone
        dot_height = dw[3] - dw[1]               # height of dot row
        y_base = dw[1] + dot_height * 0.80       # baseline 80% down the cell
        # Full width spans all adjacent dotted words on this row
        x_end = max(dw[2], same_row_dots[-1][2] if len(same_row_dots) > 1 else dw[2])
        avail_w = max(x_end - x_start, 40.0)
        # Erase rect covers from dotted zone start to right page edge
        # to clear any old fills placed anywhere on this row to the right
        erase_rect = pymupdf.Rect(x_start - 1, dw[1] - 1, page.rect.width - 5, dw[3] + 1)
        return x_start + 1.0, y_base, avail_w - 4.0, erase_rect

    # ── 2. Vector underline on same row ────────────────────────────────────
    drawings = page.get_drawings() or []
    h_lines = [
        d['rect'] for d in drawings
        if d.get('rect')
        and d['rect'].height < 3
        and d['rect'].width > 30
        and abs(d['rect'].y0 - anchor.y1) <= max(6.0, (anchor.y1 - anchor.y0) * 0.5)
        and d['rect'].x0 >= anchor.x0 - 5
    ]
    if h_lines:
        h_lines.sort(key=lambda r: (round(abs(r.y0 - anchor.y1), 1), r.x0))
        best = h_lines[0]
        # Text sits just above the underline; erase the zone above the line
        erase_rect = pymupdf.Rect(best.x0, best.y0 - 12, best.x1, best.y0 + 1)
        return best.x0 + 2.0, best.y0 - 1.5, best.width - 6.0, erase_rect

    # ── 2.5 Clean Empty Vector Box / Table Cell (to right or directly below) ──
    box_rect = _find_blank_input_box(page, anchor)
    if box_rect is not None:
        bx = box_rect.x0 + 3.0
        by = box_rect.y1 - max(2.5, (box_rect.height - 9.5) * 0.35)
        avail_bw = max(box_rect.width - 6.0, 36.0)
        erase_b = pymupdf.Rect(box_rect.x0 + 1.0, box_rect.y0 + 1.0, box_rect.x1 - 1.0, box_rect.y1 - 1.0)
        return bx, by, avail_bw, erase_b

    # ── 3. Fallback: to the right of anchor ────────────────────────────────
    x_start = (default_x if default_x is not None else anchor.x1 + 8.0)
    y_base = anchor.y1 - 2.0
    avail_w = page.rect.width - x_start - 20.0
    # Erase a reasonably sized zone to the right of the label
    erase_rect = pymupdf.Rect(x_start - 2, anchor.y0 - 1, x_start + avail_w + 4, anchor.y1 + 1)
    return x_start, y_base, max(avail_w, 40.0), erase_rect


def insert_clean_text(
    page: pymupdf.Page,
    x: float,
    y: float,
    text: str,
    max_width: float = 200.0,
    fontsize: float = 9.5,
    clear_background: bool = True,
    color=(0, 0.12, 0.65),  # High-visibility navy
):
    """
    Insert text at (x, y), ensuring high visibility.
    Always clears dots / lines underneath using a clean white background box in overlay stream.
    """
    text_clean = str(text).strip()
    if not text_clean:
        return

    # Calculate approximate text width
    char_w = fontsize * 0.52
    approx_w = len(text_clean) * char_w

    # For long multi-part text (such as full residential addresses), split across lines if it exceeds width
    # and has commas/spaces, rather than cutting or excessively shrinking
    is_address_like = ("," in text_clean or " " in text_clean) and len(text_clean) > 35
    if is_address_like and approx_w > max_width * 1.2:
        parts = [p.strip() for p in text_clean.split(",") if p.strip()]
        if len(parts) >= 2:
            mid = len(parts) // 2
            line1 = ", ".join(parts[:mid]) + ","
            line2 = ", ".join(parts[mid:])
            line_height = fontsize + 2.5
            insert_clean_text(page, x, y, line1, max_width=max_width, fontsize=fontsize, clear_background=clear_background, color=color)
            insert_clean_text(page, x, y + line_height, line2, max_width=max_width, fontsize=fontsize, clear_background=clear_background, color=color)
            return

    # Automatically downscale font if text exceeds max_width
    if approx_w > max_width and max_width > 40:
        fontsize = max(6.5, min(fontsize, max_width / (len(text_clean) * 0.52)))
        char_w = fontsize * 0.52
        approx_w = len(text_clean) * char_w

    # FF-B: Truncation is strictly forbidden — apply abbreviations and scaling, never append '..'
    if approx_w > max_width and max_width > 30:
        abbrev_map = {
            "LIMITED": "LTD",
            "PRIVATE": "PVT",
            "ROAD": "RD",
            "STREET": "ST",
            "SECTOR": "SEC",
            "APARTMENT": "APT",
            "RESIDENCY": "RESCY",
            "BUILDING": "BLDG",
            "SOCIETY": "SOC",
        }
        for full, abb in abbrev_map.items():
            text_clean = re.sub(rf"\b{full}\b", abb, text_clean, flags=re.IGNORECASE)
        # Re-scale font down to 6.5 minimum
        fontsize = max(6.5, min(fontsize, max_width / (len(text_clean) * 0.52)))
        char_w = fontsize * 0.52
        approx_w = len(text_clean) * char_w

    if clear_background:
        # Clear a region wide enough to erase the full fill zone (not just text width)
        # Use max_width as the erase width so the entire dotted zone is blanked
        erase_w = max(approx_w + 3, max_width)
        bg_rect = pymupdf.Rect(x - 2, y - fontsize * 0.92, x + erase_w + 3, y + fontsize * 0.28)
        page.draw_rect(bg_rect, color=None, fill=(1, 1, 1), overlay=True)

    if not text_clean or not text_clean.strip():
        return
    page.insert_text(
        pymupdf.Point(x, y),
        text_clean,
        fontsize=fontsize,
        color=color,
        fontname="helv",
        overlay=True,
    )


# ═══════════════════════════════════════════════════════════════════════════
# 4. SMART FORM OVERLAY ENGINE
# ═══════════════════════════════════════════════════════════════════════════

# Master Label Mapping Dictionary
# Covers Form 20, Home Loan, CKYC, Health Claim, Education, EPF, and General forms
LABEL_CONFIGS = [
    # ── Form 20 (Motor Vehicle Registration) ─────────────────────────────────
    {
        "field": "owner_name",
        "aliases": ["applicant_name", "name", "full_name"],
        "searches": [
            "Full Name of person to be registered as Registered owner",
            "Full Name of person to be registered",
            "Name of person to be registered",
        ],
        "default_x": 420,
        "max_w": 130,
        "is_dotted_row": True,
    },
    {
        "field": "father_name",
        "aliases": [],
        "searches": [
            "Son/Wife/Daughter of",
            "Name of Father:",
            "Father's Name:",
            "Father Name:",
        ],
        "default_x": 240,
        "max_w": 180,
        "is_dotted_row": False,
    },
    {
        "field": "age",
        "aliases": ["applicant_age"],
        "searches": [
            "Age of person to be registered as Registered owner",
            "Age of person to be registered",
            "Age:",
        ],
        "default_x": 420,
        "max_w": 80,
        "is_dotted_row": True,
    },
    {
        "field": "address_line1",
        "aliases": [],
        "searches": [
            "Current Address Line 1:",
            "Address Line 1:",
            "Address 1:",
        ],
        "default_x": 220,
        "max_w": 220,
        "is_dotted_row": False,
    },
    {
        "field": "address_line2",
        "aliases": [],
        "searches": [
            "Address Line 2:",
            "Address 2:",
        ],
        "default_x": 220,
        "max_w": 220,
        "is_dotted_row": False,
    },
    {
        "field": "address_line3",
        "aliases": [],
        "searches": [
            "Address Line 3:",
            "Address 3:",
        ],
        "default_x": 220,
        "max_w": 220,
        "is_dotted_row": False,
    },
    {
        "field": "address",
        "aliases": ["permanent_address"],
        "searches": [
            "Permanent address",
            "Residential Address:",
            "Residential / Permanent Address:",
        ],
        "default_x": 420,
        "max_w": 135,
        "is_dotted_row": True,
    },
    {
        "field": "temporary_address",
        "aliases": [],
        "searches": [
            "Temporary address/Official address, if any",
            "Temporary address",
        ],
        "default_x": 420,
        "max_w": 130,
        "is_dotted_row": True,
    },
    {
        "field": "city",
        "aliases": [],
        "searches": ["City:"],
        "default_x": None,
        "max_w": 140,
        "is_dotted_row": False,
    },
    {
        "field": "district",
        "aliases": ["city"],
        "searches": ["District:"],
        "default_x": None,
        "max_w": 140,
        "is_dotted_row": False,
    },
    {
        "field": "state",
        "aliases": ["state_name"],
        "searches": ["State:"],
        "default_x": None,
        "max_w": 140,
        "is_dotted_row": False,
    },
    {
        "field": "pincode",
        "aliases": ["pin_code", "postal_code", "pin"],
        "searches": ["Pin Code:", "PIN:", "Pincode:"],
        "default_x": None,
        "max_w": 90,
        "is_dotted_row": False,
    },
    {
        "field": "country",
        "aliases": [],
        "searches": ["Country:"],
        "default_x": None,
        "max_w": 110,
        "is_dotted_row": False,
    },
    {
        "field": "ownership_type",
        "aliases": [],
        "searches": [
            "Ownership type",
        ],
        "default_x": 420,
        "max_w": 120,
        "is_dotted_row": True,
    },
    {
        "field": "duration_of_stay",
        "aliases": [],
        "searches": [
            "Duration of stay at the present address",
            "Duration of stay",
        ],
        "default_x": 420,
        "max_w": 120,
        "is_dotted_row": True,
    },
    {
        "field": "mobile",
        "aliases": ["mobile_number", "phone"],
        "searches": [
            "Mobile number of the owner of the vehicle",
            "Mobile number",
            "Mobile:",
            "Mobile No.:",
            "Mobile No:",
        ],
        "default_x": 420,
        "max_w": 120,
        "is_dotted_row": True,
    },
    {
        "field": "pan_number",
        "aliases": ["pan"],
        "searches": [
            "PAN number (optional)",
            "PAN number",
            "PAN Number:",
            "PAN No:",
            "PAN:",
        ],
        "default_x": 420,
        "max_w": 120,
        "is_dotted_row": True,
    },
    {
        "field": "place_of_birth",
        "aliases": ["city"],
        "searches": [
            "Place of birth",
            "Place:",
        ],
        "default_x": 420,
        "max_w": 120,
        "is_dotted_row": True,
    },
    {
        "field": "dealer_name",
        "aliases": [],
        "searches": [
            "Name and address of the Dealer or Manufacturer from whom",
            "Name and address of the Dealer",
            "Dealer:",
        ],
        "default_x": 420,
        "max_w": 135,
        "is_dotted_row": True,
    },
    {
        "field": "class_of_vehicle",
        "aliases": ["vehicle_type"],
        "searches": [
            "Class of vehicle (if motor cycle, whether with or without gear)",
            "Class of vehicle",
        ],
        "default_x": 420,
        "max_w": 130,
        "is_dotted_row": True,
    },
    {
        "field": "type_of_body",
        "aliases": [],
        "searches": [
            "Type of body",
        ],
        "default_x": 420,
        "max_w": 120,
        "is_dotted_row": True,
    },
    {
        "field": "type_of_vehicle",
        "aliases": ["vehicle_type"],
        "searches": [
            "Type of vehicle",
        ],
        "default_x": 420,
        "max_w": 120,
        "is_dotted_row": True,
    },
    {
        "field": "maker_name",
        "aliases": ["make", "manufacturer"],
        "searches": [
            "Maker’s name",
            "Maker's name",
            "Maker:",
            "Manufacturer:",
        ],
        "default_x": 420,
        "max_w": 130,
        "is_dotted_row": True,
    },
    {
        "field": "mfg_date",
        "aliases": ["month_year_mfg"],
        "searches": [
            "Month and year of manufacture",
            "Month and year",
        ],
        "default_x": 420,
        "max_w": 100,
        "is_dotted_row": True,
    },
    {
        "field": "chassis_number",
        "aliases": ["chassis_no"],
        "searches": [
            "Chassis No. (Affix Pencil print)",
            "Chassis No.",
            "Chassis No:",
            "Chassis Number:",
        ],
        "default_x": 420,
        "max_w": 130,
        "is_dotted_row": True,
    },
    {
        "field": "engine_number",
        "aliases": ["engine_no"],
        "searches": [
            "Engine Number or Motor Number in case of Battery",
            "Engine Number or Motor Number",
            "Engine Number:",
            "Engine No:",
        ],
        "default_x": 420,
        "max_w": 130,
        "is_dotted_row": True,
    },
    {
        "field": "seating_capacity",
        "aliases": [],
        "searches": [
            "Seating capacity (including driver)",
            "Seating capacity",
        ],
        "default_x": 420,
        "max_w": 60,
        "is_dotted_row": True,
    },
    {
        "field": "fuel_type",
        "aliases": ["fuel_used"],
        "searches": [
            "Fuel used in the engine",
            "Fuel used",
            "Fuel:",
        ],
        "default_x": 420,
        "max_w": 100,
        "is_dotted_row": True,
    },
    {
        "field": "vehicle_color",
        "aliases": ["color"],
        "searches": [
            "Colour or colours of body wings and front end",
            "Colour or colours",
            "Colour:",
            "Color:",
        ],
        "default_x": 420,
        "max_w": 100,
        "is_dotted_row": True,
    },
    {
        "field": "insurance_policy_number",
        "aliases": ["policy_number", "policy_no"],
        "searches": [
            "Insurance Certificate or Cover Note No.",
            "Cover Note No.",
            "Cover Note",
            "Policy Number:",
            "Policy No:",
        ],
        "default_x": 420,
        "max_w": 120,
        "is_dotted_row": True,
    },
    {
        "field": "insurance_company",
        "aliases": [],
        "searches": [
            "(Name of company)",
            "Insurance Company:",
        ],
        "default_x": 420,
        "max_w": 140,
        "is_dotted_row": True,
    },
    {
        "field": "purchase_price",
        "aliases": ["sale_amount", "prescribed_fee"],
        "searches": [
            "I have paid the prescribed fee of Rs.",
            "prescribed fee of Rs.",
        ],
        "default_x": 280,
        "max_w": 80,
        "is_dotted_row": False,
    },

    # ── Home Loan & Banking Forms ────────────────────────────────────────────
    {
        "field": "spouse_name",
        "aliases": [],
        "searches": [
            "Name of Spouse:",
            "Spouse's Name:",
            "Spouse’s Name:",
        ],
        "default_x": None,
        "max_w": 180,
        "is_dotted_row": False,
    },
    {
        "field": "applicant_name",
        "aliases": ["owner_name", "name", "full_name"],
        "searches": [
            "Applicant Name:",
            "Name:",
            "Full Name:",
            "Patient Name:",
            "Signature of Applicant",
        ],
        "default_x": None,
        "max_w": 200,
        "is_dotted_row": False,
    },
    {
        "field": "date_of_birth",
        "aliases": ["dob"],
        "searches": [
            "Date of Birth:",
            "DOB:",
        ],
        "default_x": None,
        "max_w": 100,
        "is_dotted_row": False,
    },
    {
        "field": "aadhaar_number",
        "aliases": ["aadhaar", "uid"],
        "searches": [
            "Aadhaar / UID No:",
            "Aadhaar/UID No.",
            "Aadhaar/UID No",
            "Aadhaar No:",
            "Aadhaar:",
            "UID:",
        ],
        "default_x": None,
        "max_w": 120,
        "is_dotted_row": False,
    },
    {
        "field": "email",
        "aliases": [],
        "searches": [
            "Email:",
            "E-mail:",
            "Email ID:",
        ],
        "default_x": None,
        "max_w": 180,
        "is_dotted_row": False,
    },
    {
        "field": "annual_income",
        "aliases": ["household_annual_income"],
        "searches": [
            "Household Annual Income:",
            "Annual Income:",
        ],
        "default_x": None,
        "max_w": 120,
        "is_dotted_row": False,
    },
    {
        "field": "employer_name",
        "aliases": ["company_name"],
        "searches": [
            "Employer’s Name:",
            "Employer's Name:",
            "Employer Name:",
            "Company Name:",
        ],
        "default_x": None,
        "max_w": 180,
        "is_dotted_row": False,
    },
    {
        "field": "designation",
        "aliases": ["occupation"],
        "searches": [
            "Designation:",
            "Occupation:",
        ],
        "default_x": None,
        "max_w": 150,
        "is_dotted_row": False,
    },
    {
        "field": "gross_monthly_income",
        "aliases": [],
        "searches": [
            "Gross Monthly income:",
            "Gross Monthly Income:",
            "Gross Salary:",
        ],
        "default_x": None,
        "max_w": 100,
        "is_dotted_row": False,
    },
    {
        "field": "net_monthly_income",
        "aliases": [],
        "searches": [
            "Net Monthly Income:",
            "Net Salary:",
        ],
        "default_x": None,
        "max_w": 100,
        "is_dotted_row": False,
    },
    {
        "field": "requested_loan_amount",
        "aliases": ["loan_amount"],
        "searches": [
            "Requested Loan Amount:",
            "Loan Amount:",
        ],
        "default_x": None,
        "max_w": 120,
        "is_dotted_row": False,
    },
    {
        "field": "property_value",
        "aliases": [],
        "searches": [
            "Property Value / Total Cost:",
            "Property Value:",
            "Amount as per Agreement to Sale:",
        ],
        "default_x": None,
        "max_w": 120,
        "is_dotted_row": False,
    },
    {
        "field": "property_address",
        "aliases": [],
        "searches": [
            "Property Address:",
        ],
        "default_x": None,
        "max_w": 200,
        "is_dotted_row": False,
    },
    {
        "field": "built_up_area",
        "aliases": [],
        "searches": [
            "Super Built-up Area (Sq Ft):",
            "Built up area (Sq Ft):",
            "Super built-up area",
            "Built-up Area:",
        ],
        "default_x": None,
        "max_w": 120,
        "is_dotted_row": False,
    },
    {
        "field": "seller_name",
        "aliases": [],
        "searches": [
            "NAME OF SELLER/ BUILDER",
            "Seller:",
        ],
        "default_x": None,
        "max_w": 180,
        "is_dotted_row": False,
    },
    {
        "field": "agreement_date",
        "aliases": ["invoice_date"],
        "searches": [
            "Date of Agreement to Sale:",
            "Date of Agreement:",
        ],
        "default_x": None,
        "max_w": 100,
        "is_dotted_row": False,
    },
    {
        "field": "tenure_months",
        "aliases": ["tenure"],
        "searches": [
            "Tenure (Months):",
            "Tenure:",
        ],
        "default_x": None,
        "max_w": 90,
        "is_dotted_row": False,
    },
    {
        "field": "project_name",
        "aliases": [],
        "searches": [
            "Project Name (If applicable):",
            "Project Name:",
        ],
        "default_x": None,
        "max_w": 180,
        "is_dotted_row": False,
    },
    {
        "field": "property_type",
        "aliases": [],
        "searches": [
            "Property Type:",
        ],
        "default_x": None,
        "max_w": 180,
        "is_dotted_row": False,
    },
    {
        "field": "collateral_value",
        "aliases": [],
        "searches": [
            "Collateral Value:",
        ],
        "default_x": None,
        "max_w": 120,
        "is_dotted_row": False,
    },
    {
        "field": "bank_name",
        "aliases": [],
        "searches": [
            "BANK NAME",
            "Bank Name:",
        ],
        "default_x": None,
        "max_w": 180,
        "is_dotted_row": False,
    },
    {
        "field": "branch_name",
        "aliases": [],
        "searches": [
            "BRANCH NAME",
            "Branch Name:",
            "Branch:",
        ],
        "default_x": None,
        "max_w": 150,
        "is_dotted_row": False,
    },
    {
        "field": "ifsc_code",
        "aliases": ["ifsc"],
        "searches": [
            "IFSC CODE",
            "IFSC Code:",
            "IFSC:",
        ],
        "default_x": None,
        "max_w": 120,
        "is_dotted_row": False,
    },
    {
        "field": "bank_account_number",
        "aliases": ["account_number"],
        "searches": [
            "ACCOUNT NUMBER",
            "ACCOUNT NO.",
            "Account Number:",
        ],
        "default_x": None,
        "max_w": 150,
        "is_dotted_row": False,
    },
    {
        "field": "admission_date",
        "aliases": [],
        "searches": [
            "Date of Admission:",
            "Admission Date:",
        ],
        "default_x": None,
        "max_w": 100,
        "is_dotted_row": False,
    },
    {
        "field": "discharge_date",
        "aliases": [],
        "searches": [
            "Date of Discharge:",
            "Discharge Date:",
        ],
        "default_x": None,
        "max_w": 100,
        "is_dotted_row": False,
    },
    {
        "field": "claim_amount",
        "aliases": [],
        "searches": [
            "Claim Amount:",
            "Amount Claimed:",
        ],
        "default_x": None,
        "max_w": 100,
        "is_dotted_row": False,
    },
    {
        "field": "total_hospital_bill",
        "aliases": [],
        "searches": [
            "Total Hospital Bill Amount:",
            "Total Amount:",
        ],
        "default_x": None,
        "max_w": 100,
        "is_dotted_row": False,
    },
]


def _get_val(field_values: dict[str, Any], field_name: str, aliases: list[str]) -> Optional[str]:
    """Retrieve value from field_values considering aliases."""
    if field_name in field_values and field_values[field_name]:
        v = str(field_values[field_name]).strip()
        if v:
            return v
    for alt in aliases:
        if alt in field_values and field_values[alt]:
            v = str(field_values[alt]).strip()
            if v:
                return v
    return None


def sanitize_pdf_streams(doc: pymupdf.Document) -> bool:
    """
    Remove previous fill overlay content streams from an already-filled PDF.
    This restores original blank form state before rendering new answers.
    Detects overlay streams added by earlier runs (/helv font, 0 .12 .65 RGB, 0 .15 .7 tick marks).
    """
    modified = False
    for page in doc:
        contents = page.get_contents()
        if not contents or len(contents) <= 1:
            continue
        keep_xrefs = []
        for x in contents:
            try:
                s = doc.xref_stream(x).decode('latin1', errors='ignore')
                # Remove ONLY our own blue/tick overlay streams — never strip /helv from blank forms
                if '0 .12 .65' in s or '0 .15 .7' in s:
                    continue
                keep_xrefs.append(x)
            except Exception:
                keep_xrefs.append(x)
        if len(keep_xrefs) < len(contents) and keep_xrefs:
            ref_str = '[ ' + ' '.join(f'{x} 0 R' for x in keep_xrefs) + ' ]'
            doc.xref_set_key(page.xref, 'Contents', ref_str)
            modified = True
    return modified


def _erase_dotted_zones(page: pymupdf.Page) -> None:
    """
    Erase dotted placeholder lines ('........', '..............', etc.) so new text
    lands on clean, blank white space.
    Uses clean foreground overlay rectangles over only the dotted portions.
    """
    words = page.get_text('words')
    for w in words:
        x0, y0, x1, y1, txt, _, _, _ = w
        if re.match(r'^[._]{3,}$', txt):
            # Only erase the dots themselves to prevent clipping neighboring labels
            erase_rect = pymupdf.Rect(x0, y0, x1, y1)
            page.draw_rect(erase_rect, color=None, fill=(1, 1, 1), overlay=True)


_REPEATABLE_FIELDS = {
    "applicant_name", "address", "address_line1", "address_line2", "address_line3",
    "city", "district", "state", "pincode", "country",
    "mobile", "email", "bank_name", "branch_name", "ifsc_code", "bank_account_number",
}


def _enrich_field_values(clean_values: dict[str, Any]) -> dict[str, Any]:
    """Derive address lines, city/district/state/pincode, and country from address when missing."""
    enriched = dict(clean_values)
    raw_addr = enriched.get("address") or enriched.get("permanent_address")
    if raw_addr and isinstance(raw_addr, str):
        try:
            from app.engine.address_parser import parse_indian_address, split_address_lines
            parsed = parse_indian_address(raw_addr)
            lines = split_address_lines(parsed, max_lines=3, max_line_len=41)
            if not enriched.get("address_line1") and lines[0]:
                enriched["address_line1"] = lines[0]
            if not enriched.get("address_line2") and lines[1]:
                l1 = str(enriched.get("address_line1", "")).lower()
                if lines[1].lower() not in l1:
                    enriched["address_line2"] = lines[1]
            if not enriched.get("address_line3") and lines[2]:
                enriched["address_line3"] = lines[2]
            if not enriched.get("city") and parsed.city:
                enriched["city"] = parsed.city
            if not enriched.get("district") and parsed.district:
                enriched["district"] = parsed.district
            if not enriched.get("state") and parsed.state:
                enriched["state"] = parsed.state
            if not enriched.get("pincode") and parsed.pin:
                enriched["pincode"] = parsed.pin
        except Exception:
            pass
    if (enriched.get("pincode") or enriched.get("state")) and not enriched.get("country"):
        enriched["country"] = "INDIA"
    return enriched


def _is_isolated_label_match(page: pymupdf.Page, rect: pymupdf.Rect, query: str) -> bool:
    """Verify short/single-word matches are not inside a longer word (e.g. 'age' in 'Page', 'state' in 'STATE BANK')."""
    line_words = [
        w for w in page.get_text("words")
        if abs(((w[1] + w[3]) / 2.0) - ((rect.y0 + rect.y1) / 2.0)) < 6.0
    ]
    line_words.sort(key=lambda w: w[0])
    line_txt = " ".join(w[4] for w in line_words)
    if not line_txt:
        return True
    q_clean = query.strip().rstrip(":").strip()
    if "state bank of india" in line_txt.lower() or re.search(r"\bpage\s+\d+\s+of\s+\d+", line_txt, re.I):
        return False
    # Multi-word / punctuated phrases are already specific; only enforce word boundary on simple word/phrase tokens
    if " " in q_clean or "(" in q_clean or ")" in q_clean:
        return True
    if not re.search(rf"(?<![A-Za-z0-9]){re.escape(q_clean)}(?![A-Za-z0-9])", line_txt, re.IGNORECASE):
        return False
    # Prevent bare generic "Name:" from stealing qualified labels like "Course Name:", "Father Name:", "Bank Name:"
    if q_clean.lower() == "name":
        prev_words = [
            w for w in line_words
            if w[2] <= rect.x0 + 2.0 and w[4].strip() and not re.match(r"^[0-9.)\-–•]+$", w[4].strip())
        ]
        if prev_words:
            prev_tok = re.sub(r"[^a-z]", "", prev_words[-1][4].lower())
            _NON_APPLICANT_NAME_QUALIFIERS = {
                "father", "fathers", "mother", "mothers", "spouse", "wife", "husband",
                "nominee", "guardian", "employer", "company", "organization", "org",
                "bank", "branch", "course", "college", "school", "university", "institute",
                "hospital", "doctor", "dealer", "seller", "builder", "insurer", "scheme",
                "project", "department", "dept", "city", "village", "town", "district",
                "state", "product", "model", "policy", "document", "witness", "co", "guarantor",
            }
            if prev_tok in _NON_APPLICANT_NAME_QUALIFIERS:
                return False
    return True


def _find_blank_input_box(page: pymupdf.Page, anchor: pymupdf.Rect) -> Optional[pymupdf.Rect]:
    """Find an empty bordered input box / table cell immediately to the right or below a label anchor."""
    drawings = page.get_drawings() or []
    words = page.get_text("words")
    ay_mid = (anchor.y0 + anchor.y1) / 2.0
    candidates: list[tuple[float, pymupdf.Rect]] = []
    for d in drawings:
        r = d.get("rect")
        if not r:
            continue
        if not (13.0 <= r.height <= 36.0 and 45.0 <= r.width <= page.rect.width * 0.78):
            continue
        r_ymid = (r.y0 + r.y1) / 2.0
        # Same row immediately to the right
        same_row = abs(r_ymid - ay_mid) < 12.0 and (anchor.x1 - 5.0 <= r.x0 <= anchor.x1 + 160.0)
        # Cell directly underneath a header label
        below_cell = (anchor.y1 - 2.0 <= r.y0 <= anchor.y1 + 14.0) and abs(r.x0 - anchor.x0) < 40.0
        if not (same_row or below_cell):
            continue
        # Ensure cell does not already contain pre-printed non-dot label words (nor overlap anchor)
        if r.intersects(anchor):
            continue
        inside_words = [
            w for w in words
            if (w[0] + w[2]) / 2.0 >= r.x0 and (w[0] + w[2]) / 2.0 <= r.x1
            and (w[1] + w[3]) / 2.0 >= r.y0 and (w[1] + w[3]) / 2.0 <= r.y1
            and not re.match(r"^[._\-\s]+$", w[4])
        ]
        if inside_words:
            continue
        dist = (r.x0 - anchor.x1) if same_row else (r.y0 - anchor.y1 + 20.0)
        candidates.append((dist, r))
    if not candidates:
        return None
    candidates.sort(key=lambda t: t[0])
    return candidates[0][1]


def _has_blank_fill_target(page: pymupdf.Page, anchor: pymupdf.Rect) -> bool:
    """Return True if a label anchor has comb boxes, dotted/underline text, horizontal line, or empty input box nearby."""
    if len(find_comb_boxes_near(page, anchor)) >= 2:
        return True
    words = page.get_text("words")
    for w in words:
        if (re.match(r"^[._]{3,}$", w[4]) or re.search(r"[._]{4,}$", w[4])) and (abs(w[1] - anchor.y0) < 14 or abs(w[1] - anchor.y1) < 14) and w[0] >= anchor.x0 - 5:
            return True
    drawings = page.get_drawings() or []
    for d in drawings:
        r = d.get("rect")
        if r and r.height < 3 and r.width > 25 and (abs(r.y0 - anchor.y0) < 14 or abs(r.y0 - anchor.y1) < 14) and r.x0 >= anchor.x0 - 5:
            return True
    if _find_blank_input_box(page, anchor) is not None:
        return True
    return False


def overlay_fields(
    pdf_path: str,
    field_values: dict[str, Any],
    output_path: str,
    field_coordinates: Optional[dict[str, tuple[int, float, float]]] = None,
) -> str:
    """
    Overlay text values and tick marks onto a flat/scanned PDF form.
    Handles Form 20, SBI Home Loan, CKYC, Health Claim, and generic forms.
    """
    if not os.path.exists(pdf_path):
        doc = pymupdf.open()
        doc.new_page()
    else:
        doc = pymupdf.open(pdf_path)
        sanitize_pdf_streams(doc)

    os.makedirs(os.path.dirname(os.path.abspath(output_path)), exist_ok=True)

    clean_values = _enrich_field_values(
        {k: v for k, v in field_values.items() if v is not None and not str(k).startswith("_")}
    )

    universal_fields_by_page: dict[int, list[Any]] = {}
    if os.path.exists(pdf_path) and len(doc) <= 30:
        try:
            from app.engine.field_detector import detect_form_schema
            from app.engine.semantic_typer import classify_schema
            from app.engine.canonical_profile import profile_from_dict
            from app.engine.mapper import map_schema_to_profile

            u_schema = classify_schema(detect_form_schema(pdf_path))
            u_profile = profile_from_dict(clean_values)
            u_plan = map_schema_to_profile(u_schema, u_profile)
            for mf in u_plan.fields:
                if mf.action in ("fill", "tick") and mf.normalized_value:
                    universal_fields_by_page.setdefault(mf.page, []).append(mf)
        except Exception as exc:
            logger.debug("Universal engine fallback skipped: %s", exc)

    _UNIVERSAL_LABEL_SYNONYMS: dict[str, list[str]] = {
        "applicant_name": ["Student Name", "Candidate Name", "Patient Name", "Customer Name", "Taxpayer Name", "Employee Name", "Claimant Name", "Cardholder Name", "Subscriber Name", "Passenger Name", "Applicant's Name", "Name in Full"],
        "full_name": ["Applicant Name", "Student Name", "Candidate Name", "Patient Name", "Customer Name", "Taxpayer Name", "Employee Name", "Claimant Name", "Name of Applicant", "Name in Full", "Name"],
        "father_name": ["Father's Name", "Father Name", "Guardian Name", "Name of Father", "Parent Name", "Son/Wife/Daughter of"],
        "mother_name": ["Mother's Name", "Mother Name", "Name of Mother"],
        "date_of_birth": ["Date of Birth", "Birth Date", "DOB", "D.O.B"],
        "dob": ["Date of Birth", "Birth Date", "DOB", "D.O.B"],
        "mobile": ["Mobile No", "Mobile Number", "Phone No", "Phone Number", "Contact No", "Contact Number", "Telephone", "Tel No"],
        "phone": ["Mobile No", "Mobile Number", "Phone No", "Phone Number", "Contact No", "Telephone"],
        "pincode": ["PIN Code", "Pin Code", "Postal Code", "ZIP Code", "ZIP", "PIN"],
        "passport_number": ["Passport No", "Passport Number"],
        "roll_number": ["Roll No", "Roll Number", "Registration No"],
        "course_applied": ["Course Applied", "Course", "Programme", "Degree"],
        "university_name": ["University Name", "University", "Board / University"],
        "college_name": ["College Name", "Institution Name", "School / College"],
        "hospital_name": ["Hospital Name", "Name of Hospital"],
        "diagnosis": ["Diagnosis", "Ailment", "Nature of Illness"],
        "gstin": ["GSTIN", "GST No", "GST Number"],
        "nationality": ["Nationality"],
        "blood_group": ["Blood Group"],
        "solar_capacity": ["Pump Capacity", "Solar Capacity", "System Capacity", "Capacity"],
        "pump_capacity": ["Pump Capacity", "Solar Capacity", "System Capacity", "Capacity"],
        "bank_account_number": ["Bank Account Number", "Account Number", "Account No", "A/C No", "A/c Number"],
        "account_number": ["Bank Account Number", "Account Number", "Account No", "A/C No", "A/c Number"],
        "ifsc_code": ["IFSC Code", "IFSC", "RTGS/IFSC Code"],
        "employer_name": ["Employer Name", "Employer's Name", "Company Name", "Organization Name", "Organisation Name"],
        "annual_income": ["Annual Income", "Yearly Income", "Household Annual Income", "Total Annual Income"],
        "gross_monthly_income": ["Gross Monthly Income", "Monthly Income", "Gross Salary"],
        "net_monthly_income": ["Net Monthly Income", "Net Salary", "Take Home Salary"],
        "email": ["Email ID", "Email Address", "E-mail", "E-Mail ID", "Email"],
    }

    try:
        placed_non_repeat: set[str] = set()
        placed_anchors: set[tuple[int, int, int]] = set()

        for page_idx, page in enumerate(doc):
            placed_on_page: set[str] = set()
            placed_rects: list[pymupdf.Rect] = []

            # ── 0. Scanned / Image-only PDF Page Universal OCR Filler ─────────
            # When a JPG/PNG or scanned PDF has no native text layer, search_for()
            # finds 0 labels. Run RapidOCR + OpenCV region detection automatically.
            if len(page.get_text("words") or []) < 5:
                try:
                    from app.services.scanned_form_filler import fill_scanned_page_with_ocr
                    fill_scanned_page_with_ocr(page, clean_values)
                except Exception as exc:
                    logger.warning("[PDFOverlay] Scanned OCR fill skipped on page %d: %s", page_idx, exc)
                continue

            # Pre-collect all original label matches on this page BEFORE drawing anything
            # so inserted values never trigger self-matches in later iterations.
            pre_label_rects: dict[str, list[pymupdf.Rect]] = {}
            for cfg in LABEL_CONFIGS:
                for q in cfg["searches"]:
                    if q not in pre_label_rects:
                        pre_label_rects[q] = page.search_for(q)

            # ── 0. Pre-fill cleanup: erase ALL dotted fill zones on this page ──────
            _erase_dotted_zones(page)

            # ── 1. Explicit Coordinates (if provided) ────────────────────────
            if field_coordinates:
                for fld, (tgt_page, cx, cy) in field_coordinates.items():
                    if tgt_page == page_idx and fld not in placed_non_repeat:
                        val = clean_values.get(fld)
                        if val:
                            insert_clean_text(page, cx, cy, str(val))
                            placed_rects.append(pymupdf.Rect(cx - 2, cy - 11, cx + 150, cy + 3))
                            placed_non_repeat.add(fld)
                            placed_on_page.add(fld)

            # ── 2. Standard Field Overlay via LABEL_CONFIGS ──────────────────
            for cfg in LABEL_CONFIGS:
                f_name = cfg["field"]
                if f_name in placed_on_page:
                    continue
                if f_name not in _REPEATABLE_FIELDS and f_name in placed_non_repeat:
                    continue

                val = _get_val(clean_values, f_name, cfg.get("aliases", []))
                if not val:
                    continue

                if is_placeholder_value(str(val)):
                    continue

                ftype = "text"
                f_low = f_name.lower()
                if re.search(r"(?:^|_)pan(?:_no|_number|_card|$)", f_low):
                    ftype = "pan"
                    hard, _, _ = validate_pan_strict(str(val))
                    if hard:
                        continue
                elif re.search(r"(?:^|_)(?:aadhaar|aadhar)(?:_no|_number|$)", f_low):
                    ftype = "aadhaar"
                    hard, _, _ = validate_aadhaar_strict(str(val))
                    if hard:
                        continue
                elif re.search(r"(?:^|_)ifsc(?:_code|$)", f_low):
                    ftype = "ifsc"
                    hard, _, _ = validate_ifsc_strict(str(val))
                    if hard:
                        continue
                elif "chassis" in f_low or re.search(r"(?:^|_)vin(?:_no|_number|$)", f_low):
                    ftype = "vin"
                    hard, _, _ = validate_vin_strict(str(val))
                    if hard:
                        continue
                elif re.search(r"(?:^|_)email(?:_id|_address|$)", f_low):
                    ftype = "email"

                san_val, _ = sanitize_value(val, field_type=ftype, field_label=f_name)
                if not san_val:
                    continue
                val = san_val

                if any(m in f_name for m in ("amount", "income", "value", "price")):
                    val = format_indian_currency(val)
                elif f_name == "built_up_area":
                    val = re.sub(r"[^\d.]", "", str(val)).strip(".")
                elif f_name == "ownership_type":
                    if "INDIVIDUAL" in str(val).upper() or str(val).strip() == "9":
                        val = "9"

                for query in cfg["searches"]:
                    rects = pre_label_rects.get(query, [])
                    if not rects:
                        continue
                    if len(rects) > 1:
                        targeted = [r for r in rects if _has_blank_fill_target(page, r)]
                        if targeted:
                            rects = targeted
                    placed_any = False
                    for anchor in rects:
                        if not _is_isolated_label_match(page, anchor, query):
                            continue
                        anchor_key = (page_idx, round(anchor.x0 / 8.0), round(anchor.y0 / 8.0))
                        if anchor_key in placed_anchors:
                            continue

                        comb_boxes = find_comb_boxes_near(page, anchor)
                        if len(comb_boxes) >= 2:
                            fill_comb_boxes(page, comb_boxes, str(val))
                            placed_anchors.add(anchor_key)
                            placed_rects.append(pymupdf.Rect(comb_boxes[0].x0 - 2, comb_boxes[0].y0 - 2, comb_boxes[-1].x1 + 2, comb_boxes[-1].y1 + 2))
                            placed_any = True
                            continue

                        x_pos, y_pos, detected_w, erase_rect = _find_dotted_fill_region(
                            page, anchor, default_x=cfg.get("default_x")
                        )
                        if erase_rect:
                            page.draw_rect(erase_rect, color=None, fill=(1, 1, 1), overlay=True)

                        max_w = min(cfg.get("max_w", 180), detected_w)
                        if x_pos + max_w > page.rect.width - 20:
                            max_w = page.rect.width - x_pos - 20
                        max_w = max(max_w, 30)

                        insert_clean_text(
                            page=page,
                            x=x_pos,
                            y=y_pos,
                            text=val,
                            max_width=max_w,
                            fontsize=9.0,
                            clear_background=True,
                        )
                        placed_rects.append(pymupdf.Rect(x_pos - 2, y_pos - 11, x_pos + max_w + 2, y_pos + 3))
                        placed_anchors.add(anchor_key)
                        placed_any = True
                    if placed_any:
                        placed_on_page.add(f_name)
                        if f_name not in _REPEATABLE_FIELDS:
                            placed_non_repeat.add(f_name)
                        break

            # ── 2B. Dynamic Form Overlay (colon, non-colon, box & synonym labels) ──
            for f_key, val in clean_values.items():
                if f_key in placed_on_page:
                    continue
                if f_key not in _REPEATABLE_FIELDS and f_key in placed_non_repeat:
                    continue
                if not val or is_placeholder_value(str(val)):
                    continue

                f_key_low = str(f_key).lower()
                # Skip strict-validated sensitive types if invalid
                if re.search(r"(?:^|_)pan(?:_no|_number|_card|$)", f_key_low):
                    if validate_pan_strict(str(val))[0]:
                        continue
                elif re.search(r"(?:^|_)(?:aadhaar|aadhar)(?:_no|_number|$)", f_key_low):
                    if validate_aadhaar_strict(str(val))[0]:
                        continue
                elif re.search(r"(?:^|_)ifsc(?:_code|$)", f_key_low):
                    if validate_ifsc_strict(str(val))[0]:
                        continue
                elif "chassis" in f_key_low or re.search(r"(?:^|_)vin(?:_no|_number|$)", f_key_low):
                    if validate_vin_strict(str(val))[0]:
                        continue

                key_clean = str(f_key).replace("_", " ").strip()
                if len(key_clean) < 3:
                    continue
                base_labels = [key_clean.title(), key_clean]
                for syn in _UNIVERSAL_LABEL_SYNONYMS.get(f_key_low, []):
                    if syn not in base_labels:
                        base_labels.append(syn)
                candidates: list[str] = []
                for lbl in base_labels:
                    candidates.append(f"{lbl}:")
                    if len(lbl) >= 4:
                        candidates.append(lbl)

                placed_2b = False
                for cand in candidates:
                    rects = page.search_for(cand)
                    if not rects:
                        continue
                    targeted_2b = [r for r in rects if _has_blank_fill_target(page, r)]
                    if not targeted_2b:
                        continue
                    for target_rect in targeted_2b:
                        if not _is_isolated_label_match(page, target_rect, cand):
                            continue
                        anchor_key = (page_idx, round(target_rect.x0 / 8.0), round(target_rect.y0 / 8.0))
                        if anchor_key in placed_anchors:
                            continue

                        comb_boxes = find_comb_boxes_near(page, target_rect)
                        if len(comb_boxes) >= 2:
                            comb_bounds = pymupdf.Rect(comb_boxes[0].x0 - 2, comb_boxes[0].y0 - 2, comb_boxes[-1].x1 + 2, comb_boxes[-1].y1 + 2)
                            if any(comb_bounds.intersects(r) for r in placed_rects):
                                continue
                            fill_comb_boxes(page, comb_boxes, str(val))
                            placed_rects.append(comb_bounds)
                            placed_anchors.add(anchor_key)
                            placed_2b = True
                            break

                        cx, cy, avail_w, erase_rect = _find_dotted_fill_region(page, target_rect)
                        avail_w = max(min(avail_w, page.rect.width - cx - 20), 40)
                        dest_rect = pymupdf.Rect(cx - 2, cy - 11, cx + avail_w + 2, cy + 3)
                        if any(dest_rect.intersects(r) for r in placed_rects):
                            continue
                        if erase_rect:
                            page.draw_rect(erase_rect, color=None, fill=(1, 1, 1), overlay=True)
                        insert_clean_text(
                            page=page,
                            x=cx,
                            y=cy,
                            text=str(val),
                            max_width=avail_w,
                            fontsize=9.0,
                            clear_background=True,
                        )
                        placed_rects.append(dest_rect)
                        placed_anchors.add(anchor_key)
                        placed_2b = True
                        break
                    if placed_2b:
                        placed_on_page.add(f_key)
                        if f_key not in _REPEATABLE_FIELDS:
                            placed_non_repeat.add(f_key)
                        break

            # ── 2C. Universal Geometric Engine Fallback (unseen/table/comb/checkbox forms) ──
            page_words_for_2c = page.get_text("words")
            for mf in universal_fields_by_page.get(page_idx, []):
                m_val = str(mf.normalized_value or "").strip()
                if not m_val or is_placeholder_value(m_val):
                    continue
                lbl_low = (mf.label_text or "").lower()
                if "state bank of india" in lbl_low or re.search(r"\bpage\s+\d+\s+of\s+\d+", lbl_low):
                    continue
                mf_rect = pymupdf.Rect(*mf.geometry)
                if mf_rect.width < 4 or mf_rect.height < 4:
                    continue
                if any(mf_rect.intersects(r) for r in placed_rects):
                    continue
                # Ensure target region does not overlap non-dot existing printed text
                if mf.action == "fill" and mf.field_type != "comb":
                    inner = pymupdf.Rect(mf_rect.x0 + 2, mf_rect.y0 + 2, mf_rect.x1 - 2, mf_rect.y1 - 2)
                    printed_inside = [
                        w for w in page_words_for_2c
                        if pymupdf.Rect(w[0], w[1], w[2], w[3]).intersects(inner)
                        and not re.match(r"^[._\-\s]+$", w[4])
                    ]
                    if printed_inside:
                        continue

                if mf.action == "tick":
                    draw_tick_in_rect(page, mf_rect)
                    placed_rects.append(mf_rect)
                elif mf.field_type == "comb" and getattr(mf, "cells", None):
                    c_rects = [pymupdf.Rect(*c) for c in mf.cells]
                    fill_comb_boxes(page, c_rects, m_val)
                    placed_rects.append(mf_rect)
                else:
                    avail_w = max(mf_rect.width - 4.0, 40.0)
                    y_base = mf_rect.y1 - max(2.0, (mf_rect.height - 9.0) * 0.30)
                    insert_clean_text(
                        page=page,
                        x=mf_rect.x0 + 2.0,
                        y=y_base,
                        text=m_val,
                        max_width=avail_w,
                        fontsize=min(9.0, float(mf.font_size or 9.0)),
                        clear_background=True,
                    )
                    placed_rects.append(mf_rect)

            # ── 3. Checkboxes & Multiple Choice Tick Marks ───────────────────
            _overlay_checkboxes_and_options(page, page_idx, clean_values)

        doc.save(output_path)
    finally:
        doc.close()

    return output_path


def _overlay_checkboxes_and_options(page: pymupdf.Page, page_idx: int, field_values: dict[str, Any]):
    """
    Draw clean vector check marks (✓) on checkboxes and multiple-choice options.
    Excludes comb-box cells so character boxes are never treated as checkboxes.
    """
    # ── A. Form 20 Checkbox Options ──────────────────────────────────────────
    own_val = str(field_values.get("ownership_type", "")).upper()
    if own_val in ("INDIVIDUAL", "9", "9. INDIVIDUAL"):
        ind_r = page.search_for("INDIVIDUAL")
        if ind_r:
            box = ind_r[0]
            draw_tick(page, box.x0 - 10, box.y0 + box.height / 2, size=9.0)

    cond_val = str(field_values.get("vehicle_condition", "")).lower()
    if "new" in cond_val or cond_val in ("a", "(a)", "a new vehicle"):
        new_r = page.search_for("a new vehicle")
        if new_r:
            box = new_r[0]
            draw_tick(page, box.x0 - 10, box.y0 + box.height / 2, size=9.0)

    # ── B. General Forms (Isolated Vector Squares, excluding comb clusters) ──
    drawings = page.get_drawings()
    raw_squares = []
    for d in drawings:
        rect = d.get("rect")
        if rect and 6 <= rect.width <= 18 and 6 <= rect.height <= 18 and abs(rect.width - rect.height) < 4:
            raw_squares.append(rect)

    # Identify comb clusters (>= 3 adjacent squares on same row) so we exclude them
    raw_squares.sort(key=lambda r: (round(r.y0 / 4.0), r.x0))
    comb_keys: set[tuple[float, float]] = set()
    cluster: list[pymupdf.Rect] = []
    for sq in raw_squares:
        if not cluster:
            cluster.append(sq)
            continue
        prev = cluster[-1]
        if abs(prev.y0 - sq.y0) < 4 and abs(prev.height - sq.height) < 4 and -2 <= sq.x0 - prev.x1 <= 6:
            cluster.append(sq)
        else:
            if len(cluster) >= 3:
                for c in cluster:
                    comb_keys.add((round(c.x0, 1), round(c.y0, 1)))
            cluster = [sq]
    if len(cluster) >= 3:
        for c in cluster:
            comb_keys.add((round(c.x0, 1), round(c.y0, 1)))

    checkbox_squares = [
        sq for sq in raw_squares
        if (round(sq.x0, 1), round(sq.y0, 1)) not in comb_keys
    ]

    CHECKBOX_TARGETS = [
        ("gender", ["male", "m"], "Male"),
        ("gender", ["female", "f"], "Female"),
        ("gender", ["third gender", "transgender"], "Third Gender"),
        ("marital_status", ["married"], "Married"),
        ("marital_status", ["single", "unmarried"], "Single"),
        ("marital_status", ["divorced"], "Divorced"),
        ("marital_status", ["widowed"], "Widowed"),
        ("residential_status", ["resident indian", "ri"], "RESIDENT INDIAN"),
        ("residential_status", ["non-resident indian", "nri"], "NON-RESIDENT INDIAN"),
        ("residential_type", ["owned", "own"], "Owned"),
        ("residential_type", ["rented", "rent"], "Rented"),
        ("residential_type", ["company lease"], "Company lease"),
        ("occupation", ["salaried"], "Salaried"),
        ("employment_type", ["salaried"], "Salaried"),
        ("occupation", ["self-employed", "self employed"], "Self-Employed"),
        ("employment_type", ["self-employed", "self employed"], "Self-Employed"),
        ("occupation", ["business"], "Business"),
        ("employment_type", ["business"], "Business"),
        ("purpose", ["purchase of a new house", "purchase of flat", "flat", "purchase"], "Purchase of a new House / Flat"),
        ("purpose", ["purchase of flat", "flat", "purchase"], "Purchase of Flat"),
        ("loan_purpose", ["purchase of a new house", "purchase of flat", "flat", "purchase"], "Purchase of a new House / Flat"),
        ("loan_purpose", ["purchase of flat", "flat", "purchase"], "Purchase of Flat"),
        ("purpose", ["construction"], "Construction"),
        ("loan_purpose", ["construction"], "Construction"),
        ("purpose", ["plot"], "Plot"),
        ("loan_purpose", ["plot"], "Plot"),
        ("repayment_mode", ["nach"], "NACH"),
        ("repayment_mode", ["standing instruction"], "Standing instruction"),
        ("collateral_type", ["immovable property", "property"], "Immovable Property"),
        ("collateral_type", ["term deposit", "deposit", "fd"], "Term Deposit"),
    ]

    for f_key, match_vals, label_text in CHECKBOX_TARGETS:
        val = str(field_values.get(f_key, "")).strip().lower()
        if not val:
            continue
        # Strict word-boundary matching so 'ri' never matches 'married' and 'male' never matches 'female'
        matched = any(
            val == mv or re.search(rf"(?<![a-z]){re.escape(mv)}(?![a-z])", val)
            for mv in match_vals
        )
        if not matched:
            continue

        label_rects = page.search_for(label_text)
        if not label_rects:
            continue

        # Filter exact label match (e.g. skip 'Male' inside 'Female')
        target_label = None
        for lr in label_rects:
            if _is_isolated_label_match(page, lr, label_text):
                target_label = lr
                break
        if target_label is None:
            continue

        best_square = None
        best_dist = 999.0
        for sq in checkbox_squares:
            if abs(((sq.y0 + sq.y1) / 2.0) - ((target_label.y0 + target_label.y1) / 2.0)) < 8.0:
                dist_left = target_label.x0 - sq.x1
                dist_right = sq.x0 - target_label.x1
                if -2 <= dist_left <= 40 and dist_left < best_dist:
                    best_dist = dist_left
                    best_square = sq
                elif 0 <= dist_right <= 40 and dist_right < best_dist:
                    best_dist = dist_right
                    best_square = sq

        if best_square:
            draw_tick_in_rect(page, best_square)
        else:
            bracket_search = page.search_for(f"[ ] {label_text}")
            if bracket_search:
                b_rect = bracket_search[0]
                draw_tick(page, b_rect.x0 + 7, b_rect.y0 + b_rect.height / 2, size=9.0)

    # Question-scoped Yes/No for life_cover
    ticked_keys: set[tuple[int, int]] = set()
    lc_val = str(field_values.get("life_cover", "")).strip().lower()
    if lc_val in ("yes", "true", "y", "no", "false", "n"):
        opt_word = "Yes" if lc_val in ("yes", "true", "y") else "No"
        q_rects = page.search_for("Do you wish life cover")
        for qr in q_rects:
            for lr in page.search_for(opt_word):
                if abs(lr.y0 - qr.y0) < 10.0 and lr.x0 > qr.x1 - 5:
                    for sq in checkbox_squares:
                        if abs(sq.y0 - lr.y0) < 8.0 and -2 <= lr.x0 - sq.x1 <= 35:
                            draw_tick_in_rect(page, sq)
                            ticked_keys.add((round(sq.x0 / 6), round(sq.y0 / 6)))
                            break
                    b_search = [b for b in page.search_for(f"[ ] {opt_word}") if abs(b.y0 - qr.y0) < 10.0]
                    if b_search:
                        draw_tick(page, b_search[0].x0 + 7, b_search[0].y0 + b_search[0].height / 2, size=9.0)
                        ticked_keys.add((round(b_search[0].x0 / 6), round(b_search[0].y0 / 6)))
                    break

    # ── C. Universal Dynamic Option Checkbox Matcher (for arbitrary form types) ──
    covered_option_fields = {k for k, _, _ in CHECKBOX_TARGETS} | {"ownership_type", "vehicle_condition", "life_cover"}
    generic_skip_vals = {"yes", "no", "true", "false", "y", "n", "male", "female", "india"}
    for f_key, raw_val in field_values.items():
        if f_key in covered_option_fields or str(f_key).startswith("_") or raw_val is None:
            continue
        v_str = str(raw_val).strip()
        if not v_str or len(v_str) > 35 or is_placeholder_value(v_str):
            continue
        v_low = v_str.lower()

        # Case 1: Boolean Yes/No tied to a question matching f_key on the page
        if v_low in ("yes", "no", "true", "false"):
            opt_word = "Yes" if v_low in ("yes", "true") else "No"
            q_label = str(f_key).replace("_", " ").strip()
            if len(q_label) >= 4:
                for qr in page.search_for(q_label):
                    for lr in page.search_for(opt_word):
                        if abs(lr.y0 - qr.y0) < 12.0 and lr.x0 > qr.x1 - 10:
                            for sq in checkbox_squares:
                                tk = (round(sq.x0 / 6), round(sq.y0 / 6))
                                if tk not in ticked_keys and abs(sq.y0 - lr.y0) < 8.0 and -2 <= lr.x0 - sq.x1 <= 35:
                                    draw_tick_in_rect(page, sq)
                                    ticked_keys.add(tk)
                                    break
                            for prefix in ("[ ]", "( )", "☐"):
                                b_hits = [b for b in page.search_for(f"{prefix} {opt_word}") if abs(b.y0 - qr.y0) < 12.0]
                                if b_hits:
                                    tk = (round(b_hits[0].x0 / 6), round(b_hits[0].y0 / 6))
                                    if tk not in ticked_keys:
                                        draw_tick(page, b_hits[0].x0 + 6, b_hits[0].y0 + b_hits[0].height / 2, size=8.5)
                                        ticked_keys.add(tk)
                            break
            continue

        # Case 2: Non-boolean enum choice (e.g. "B.Tech", "OBC", "Savings", "Postgraduate", "O+")
        if v_low in generic_skip_vals or re.fullmatch(r"\d+(?:[.,]\d+)?", v_str):
            continue
        ticked_here = False
        for prefix in ("[ ]", "( )", "☐"):
            for br in page.search_for(f"{prefix} {v_str}"):
                tk = (round(br.x0 / 6), round(br.y0 / 6))
                if tk not in ticked_keys:
                    draw_tick(page, br.x0 + 6, br.y0 + br.height / 2, size=8.5)
                    ticked_keys.add(tk)
                    ticked_here = True
                    break
            if ticked_here:
                break
        if ticked_here:
            continue
        if len(v_str) >= 2:
            for lr in page.search_for(v_str):
                if not _is_isolated_label_match(page, lr, v_str):
                    continue
                for sq in checkbox_squares:
                    tk = (round(sq.x0 / 6), round(sq.y0 / 6))
                    if tk in ticked_keys:
                        continue
                    if abs(((sq.y0 + sq.y1) / 2.0) - ((lr.y0 + lr.y1) / 2.0)) < 8.0:
                        dist_l = lr.x0 - sq.x1
                        dist_r = sq.x0 - lr.x1
                        if -2 <= dist_l <= 35 or 0 <= dist_r <= 35:
                            draw_tick_in_rect(page, sq)
                            ticked_keys.add(tk)
                            ticked_here = True
                            break
                if ticked_here:
                    break


# ═══════════════════════════════════════════════════════════════════════════
# 5. DUAL-ENGINE OUTPUT GENERATOR
# ═══════════════════════════════════════════════════════════════════════════

def verify_output_pdf_integrity(source_pdf: str, output_pdf: str) -> dict[str, Any]:
    """Post-fill automated PDF sanity check (opens, matching page count, no truncation/placeholders)."""
    if not os.path.exists(output_pdf):
        return {"ok": False, "error": "Output PDF missing"}
    try:
        src = pymupdf.open(source_pdf)
        out = pymupdf.open(output_pdf)
        src_pages = len(src)
        out_pages = len(out)
        full_text = "\n".join(p.get_text() for p in out)
        src.close()
        out.close()
    except Exception as exc:
        return {"ok": False, "error": str(exc)}

    issues = []
    if out_pages != src_pages:
        issues.append(f"Page count mismatch: expected {src_pages}, got {out_pages}")
    if re.search(r"[A-Za-z]{2,}\.{2,3}(?!\.)", full_text):
        issues.append("Detected truncation ellipsis '..' in filled output")
    for ph in ("ABCDE1234F", "123456789012"):
        if ph in full_text:
            issues.append(f"Detected placeholder '{ph}' in filled output")
    return {"ok": len(issues) == 0, "pages": out_pages, "issues": issues}


def generate_filled_pdf(
    target_form_path: str,
    mapped_fields: dict[str, Any],
    output_path: str,
) -> tuple[str, str]:
    """
    Dual-engine output generator:
    1. Attempts AcroForm interactive fill when widgets match mapped fields.
    2. Always applies smart coordinate overlay on the working PDF so flat/scanned
       forms and partial AcroForm templates still receive visible values.
    Returns (output_path, method_used) where method_used is 'acroform', 'overlay',
    or 'acroform+overlay'.
    """
    working_path = ensure_pdf_path(target_form_path)
    os.makedirs(os.path.dirname(os.path.abspath(output_path)), exist_ok=True)

    acro_temp = output_path + ".acro_tmp.pdf"
    _, filled_interactive = fill_acroform(working_path, mapped_fields, acro_temp)
    overlay_source = acro_temp if filled_interactive and os.path.exists(acro_temp) else working_path

    try:
        overlay_fields(overlay_source, mapped_fields, output_path)
    finally:
        if os.path.exists(acro_temp):
            try:
                os.remove(acro_temp)
            except OSError:
                pass

    integrity = verify_output_pdf_integrity(working_path, output_path)
    if not integrity.get("ok"):
        logger.warning("[PDFVerify] Output integrity warning for %s: %s", output_path, integrity)

    if filled_interactive:
        return output_path, "acroform+overlay"
    return output_path, "overlay"


def generate_manifest_json(manifest: list[Any], output_path: str) -> str:
    """Save manifest entries list to a formatted JSON file."""
    os.makedirs(os.path.dirname(os.path.abspath(output_path)), exist_ok=True)
    serializable = []
    for item in manifest:
        if hasattr(item, "model_dump"):
            serializable.append(item.model_dump())
        elif isinstance(item, dict):
            serializable.append(item)
        else:
            serializable.append(str(item))
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(serializable, f, indent=2, default=str)
    return output_path
