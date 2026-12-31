"""
services/scanned_form_filler.py
-------------------------------
Universal OCR + OpenCV filling engine for scanned PDFs and image-based forms
(JPG / PNG / scanned PDF pages with no native text layer).

When PyMuPDF finds zero native text on a page, this module:
  1. Renders the page to a numpy BGR image.
  2. Runs RapidOCR to locate every printed label & checkbox option with exact bounding boxes.
  3. Uses OpenCV row/contour detection to find the blank input region or comb-box grid
     immediately to the right of each matched label.
  4. Draws values cleanly in PDF coordinates without overwriting printed labels,
     signatures, stamps, or photographs.
"""

from __future__ import annotations

import logging
import re
from typing import Any, Optional

import pymupdf

logger = logging.getLogger(__name__)

_PROTECTED_TERMS = (
    "signature",
    "thumb",
    "finger impression",
    "photograph",
    "stamp",
    "seal",
    "office use",
    "for office",
)

# Normalized label -> ordered candidate keys in field_values
_OCR_LABEL_TO_KEYS: list[tuple[tuple[str, ...], tuple[str, ...]]] = [
    (("aadhaar number", "aadhaarnumber", "aadhar number", "uid number"), ("aadhaar_number", "aadhaar", "aadhaar_no")),
    (("name of the certifier", "certifier name", "nameofthecertifier", "name of certifier"), ("name_of_the_certifier", "certifier_name")),
    (("full name", "fullname", "applicant name", "name of applicant", "candidate name", "student name", "resident name"), ("full_name", "applicant_name", "name")),
    (("c/o", "care of", "father name", "fathers name", "father's name", "s/o", "d/o", "w/o"), ("c_o", "care_of", "father_name", "spouse_name")),
    (("house no", "houseno", "bldg", "apt", "flat no"), ("house_no_bldg_apt", "house_no", "house", "flat_no")),
    (("street", "road", "lane"), ("street_road_lane", "street")),
    (("landmark",), ("landmark",)),
    (("area", "locality", "sector"), ("area_locality_sector", "locality", "area")),
    (("village town city", "villagetowncity", "town city", "city name"), ("village_town_city", "city", "town")),
    (("post office", "postoffice"), ("post_office",)),
    (("district",), ("district",)),
    (("state",), ("state",)),
    (("pin code", "pincode", "postal code", "zip code"), ("pin_code", "pincode", "postal_code")),
    (("date of birth", "dateofbirth", "dob", "birth date"), ("date_of_birth", "dob")),
    (("designation",), ("designation",)),
    (("contact number", "contactnumber", "mobile number", "mobile no", "phone number", "phone no"), ("contact_number", "mobile", "phone", "mobile_number")),
    (("address",), ("address", "permanent_address", "residential_address")),
    (("email", "e-mail"), ("email", "email_id")),
    (("pan", "pan number", "pan no"), ("pan_number", "pan", "pan_no")),
    (("ifsc", "ifsc code"), ("ifsc_code", "ifsc")),
    (("account number", "account no", "a/c no"), ("bank_account_number", "account_number", "account_no")),
]

_STOP_TOKENS = {"of", "the", "a", "an", "for", "to", "in", "by", "no", "number", "and", "or", "details"}
_ROLE_TOKENS = {"certifier", "father", "mother", "spouse", "nominee", "guardian", "employer", "bank", "branch", "course", "college", "university"}


def _norm(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", (s or "").lower()).strip()


def _is_placeholder(val: Any) -> bool:
    s = str(val or "").strip().upper()
    return not s or s in ("N/A", "NA", "NIL", "NONE", "NULL", "ABCDE1234F", "123456789012")


def _lookup_value_for_ocr_label(
    label_text: str,
    values: dict[str, Any],
    in_certifier_section: bool = False,
) -> tuple[Optional[str], Optional[str]]:
    """
    Match a noisy OCR label (e.g. 'AadhaarNumber:', 'House No./Bldg./Apt:')
    to the best (matched_key, value) in values. Enforces section/role separation
    so 'Address:' inside Certifier's Details prefers certifier_address.
    """
    low_lbl = _norm(label_text)
    if not low_lbl or len(low_lbl) < 2:
        return None, None
    if any(p in low_lbl for p in _PROTECTED_TERMS):
        return None, None

    # Special-case section-aware Address and Contact Number in Certifier section
    if in_certifier_section:
        if "address" in low_lbl:
            for k in ("certifier_address", "office_address", "address"):
                if k in values and not _is_placeholder(values[k]):
                    return k, str(values[k]).strip()
        if "contact" in low_lbl or "mobile" in low_lbl or "phone" in low_lbl:
            for k in ("contact_number", "certifier_contact", "mobile", "phone"):
                if k in values and not _is_placeholder(values[k]):
                    return k, str(values[k]).strip()
        if "name" in low_lbl and "certifier" in low_lbl:
            for k in ("name_of_the_certifier", "certifier_name"):
                if k in values and not _is_placeholder(values[k]):
                    return k, str(values[k]).strip()

    # Build normalized lookup of available values
    norm_vals: dict[str, tuple[str, str]] = {}
    for k, v in values.items():
        if str(k).startswith("_") or _is_placeholder(v):
            continue
        nk = _norm(str(k))
        if nk:
            norm_vals[nk] = (str(k), str(v).strip())

    # Guard against "Village Panchayat Head or Mukhiya" or checkbox option rows being treated as text fields
    if any(t in low_lbl for t in ("panchayat", "mukhiya", "gazetted", "councilor", "tehsildar", "shelter")):
        return None, None

    # 1. Known OCR alias table (handles glued OCR words like 'AadhaarNumber')
    compact_lbl = low_lbl.replace(" ", "")
    for triggers, candidate_keys in _OCR_LABEL_TO_KEYS:
        matched_trigger = False
        for t in triggers:
            t_norm = _norm(t)
            t_comp = t_norm.replace(" ", "")
            # Short triggers (<= 3 chars like 'c/o', 'pan', 'dob') require exact word match
            if len(t_comp) <= 3:
                if t_norm == low_lbl or re.search(rf"(?<![a-z0-9]){re.escape(t_norm)}(?![a-z0-9])", low_lbl):
                    matched_trigger = True
                    break
            elif t_norm in low_lbl or t_comp in compact_lbl:
                matched_trigger = True
                break
        if matched_trigger:
            # Guard against "Name of the Certifier" matching generic "full name"
            if "certifier" in low_lbl and candidate_keys[0] == "full_name":
                continue
            if "father" in low_lbl and candidate_keys[0] == "full_name":
                continue
            for ck in candidate_keys:
                nck = _norm(ck)
                if nck in norm_vals:
                    return norm_vals[nck]
                # Try direct exact key
                if ck in values and not _is_placeholder(values[ck]):
                    return ck, str(values[ck]).strip()

    # 2. Universal normalized token overlap fallback for arbitrary forms
    lbl_toks = {t for t in low_lbl.split() if t and t not in _STOP_TOKENS}
    if not lbl_toks:
        return None, None
    lbl_roles = lbl_toks & _ROLE_TOKENS

    best_score = 0.0
    best_pair: tuple[Optional[str], Optional[str]] = (None, None)
    for nk, (orig_k, str_v) in norm_vals.items():
        k_toks = {t for t in nk.split() if t and t not in _STOP_TOKENS}
        if not k_toks:
            continue
        if (k_toks & _ROLE_TOKENS) != lbl_roles:
            continue
        if k_toks == lbl_toks:
            return orig_k, str_v
        overlap = len(lbl_toks & k_toks)
        if overlap == 0:
            continue
        score = overlap / float(len(lbl_toks | k_toks))
        if score >= 0.55 and score > best_score:
            best_score = score
            best_pair = (orig_k, str_v)

    return best_pair


def _find_input_region_right_of_label(
    gray_img,
    lbl_box: tuple[float, float, float, float],
) -> tuple[float, float, float, float]:
    """
    Detect the horizontal blank input box/band immediately to the right of an OCR label
    using edge density so text lands inside the form box and never overlaps photos/stamps.
    Returns (x0, y0, x1, y1) in pixel coordinates.
    """
    import numpy as np

    h, w = gray_img.shape[:2]
    _, ly0, lx1, ly1 = lbl_box
    lh = max(12.0, ly1 - ly0)
    mid_y = int(max(0, min(h - 1, (ly0 + ly1) / 2.0)))

    # Typical Indian form left-label column ends around 24% of page width
    start_x = int(max(lx1 + 10, w * 0.242))
    # Scan rightwards along the row band to find where the input box starts and stops
    y_top = int(max(0, mid_y - max(6, lh * 0.45)))
    y_bot = int(min(h, mid_y + max(6, lh * 0.45)))

    # Avoid running into a dark-bordered side block like Photograph / Signature box on the right
    # Check for vertical dark separator lines between 55% and 94% width that surround text blocks
    right_limit = int(w * 0.935)
    # Estimate white/light background area immediately right of start_x
    band = gray_img[y_top:y_bot, start_x:right_limit]
    if band.size > 0:
        # Look for dense printed text blocks inside the right half (e.g. "Resident's Recent Colour Photograph")
        col_dark = np.mean(band < 175, axis=0)
        # Smooth in 18px windows to distinguish solid text clusters from thin comb grid lines
        win = 18
        if len(col_dark) > win * 2:
            smooth = np.convolve(col_dark, np.ones(win) / win, mode="same")
            for idx in range(int(len(smooth) * 0.45), len(smooth)):
                if smooth[idx] > 0.22:
                    right_limit = start_x + max(40, idx - 12)
                    break

    return float(start_x), float(y_top), float(right_limit), float(y_bot)


def _draw_tick(page: pymupdf.Page, rect: pymupdf.Rect) -> None:
    """Draw a crisp vector check mark inside rect."""
    x0, y0, x1, y1 = rect.x0, rect.y0, rect.x1, rect.y1
    w, h = x1 - x0, y1 - y0
    p1 = pymupdf.Point(x0 + w * 0.20, y0 + h * 0.55)
    p2 = pymupdf.Point(x0 + w * 0.42, y0 + h * 0.78)
    p3 = pymupdf.Point(x0 + w * 0.82, y0 + h * 0.24)
    shape = page.new_shape()
    shape.draw_line(p1, p2)
    shape.draw_line(p2, p3)
    shape.finish(color=(0.04, 0.14, 0.48), width=1.6, lineCap=1, lineJoin=1)
    shape.commit(overlay=True)


def fill_scanned_page_with_ocr(
    page: pymupdf.Page,
    field_values: dict[str, Any],
    dpi: int = 150,
) -> int:
    """
    Fill a scanned/image-only PDF page using RapidOCR label localization + OpenCV
    input region detection. Returns the number of fields/checkboxes placed.
    """
    if not field_values:
        return 0

    try:
        import cv2
        import numpy as np
        from rapidocr_onnxruntime import RapidOCR
    except Exception as exc:
        logger.warning("[ScannedFormFiller] OCR/OpenCV unavailable: %s", exc)
        return 0

    pix = page.get_pixmap(dpi=dpi)
    img_arr = np.frombuffer(pix.samples, dtype=np.uint8).reshape(pix.height, pix.width, pix.n)
    if pix.n == 4:
        bgr = cv2.cvtColor(img_arr, cv2.COLOR_RGBA2BGR)
    elif pix.n == 3:
        bgr = cv2.cvtColor(img_arr, cv2.COLOR_RGB2BGR)
    else:
        bgr = cv2.cvtColor(img_arr, cv2.COLOR_GRAY2BGR)
    gray = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)

    sx = page.rect.width / float(pix.width)
    sy = page.rect.height / float(pix.height)

    ocr = RapidOCR()
    results, _ = ocr(bgr)
    if not results:
        return 0

    # Sort top-to-bottom so we can track sections (e.g. Certifier's Details)
    ocr_items = []
    for box, text, conf in results:
        if not text or float(conf) < 0.45:
            continue
        xs = [p[0] for p in box]
        ys = [p[1] for p in box]
        ocr_items.append((min(xs), min(ys), max(xs), max(ys), text.strip()))
    ocr_items.sort(key=lambda t: (t[1], t[0]))

    # Detect Y coordinate of Certifier section header if present
    certifier_y = 999999.0
    for x0, y0, x1, y1, txt in ocr_items:
        if "certifier" in txt.lower() and "detail" in txt.lower():
            certifier_y = y0
            break

    # Collect desired checkbox values (lowercased)
    checkbox_wants: set[str] = set()
    for k, v in field_values.items():
        if str(k).startswith("_") or _is_placeholder(v):
            continue
        vs = _norm(str(v))
        if vs and len(vs) <= 40:
            checkbox_wants.add(vs)

    placed_count = 0
    used_row_keys: set[tuple[int, str]] = set()
    text_color = (0.04, 0.12, 0.46)

    for lx0, ly0, lx1, ly1, txt in ocr_items:
        txt_clean = txt.strip()
        txt_low = _norm(txt_clean)
        if not txt_low or txt_low in ("", "口"):
            continue

        # ── 1. Checkbox options (e.g. Resident, Update Request, Gazetted Officer - Group A) ──
        if txt_low in checkbox_wants and len(txt_low) >= 4:
            # Skip if this is just a full-sentence header or field label ending with ':'
            if not txt_clean.endswith(":") and len(txt_clean) <= 42:
                tick_px_x0 = max(4.0, lx0 - 20.0)
                tick_px_y0 = ly0 + 1.0
                tick_rect = pymupdf.Rect(
                    tick_px_x0 * sx,
                    tick_px_y0 * sy,
                    (tick_px_x0 + 14.0) * sx,
                    (tick_px_y0 + 14.0) * sy,
                )
                _draw_tick(page, tick_rect)
                placed_count += 1
                continue

        # Skip labels that are NOT in the left column (headers, right-side boxes, notes)
        if lx0 > pix.width * 0.25 or ly0 < pix.height * 0.10 or ly0 > pix.height * 0.80:
            continue
        if any(p in txt_low for p in _PROTECTED_TERMS):
            continue
        if "certifier" in txt_low and "detail" in txt_low:
            continue
        if "certify" in txt_low and "above" in txt_low:
            continue

        in_certifier = ly0 >= certifier_y
        matched_key, val_str = _lookup_value_for_ocr_label(txt_clean, field_values, in_certifier_section=in_certifier)
        if not matched_key or not val_str:
            continue

        row_bucket = int(round(ly0 / 18.0))
        if (row_bucket, matched_key) in used_row_keys:
            continue

        # Find input box right of the OCR label
        rx0, ry0, rx1, ry1 = _find_input_region_right_of_label(gray, (lx0, ly0, lx1, ly1))
        pdf_x0 = rx0 * sx
        pdf_x1 = rx1 * sx
        pdf_y0 = ry0 * sy
        pdf_y1 = ry1 * sy
        avail_w = max(40.0, pdf_x1 - pdf_x0 - 10.0)

        # Format Aadhaar/PIN/DOB cleanly in uppercase block style and fit strictly inside box width
        display_val = val_str.upper()
        font_size = 8.8
        while font_size > 5.5 and pymupdf.get_text_length(display_val, fontname="helv", fontsize=font_size) > avail_w:
            font_size -= 0.4
        if pymupdf.get_text_length(display_val, fontname="helv", fontsize=font_size) > avail_w:
            # Truncate cleanly on word boundary if still wider than physical box
            while len(display_val) > 4 and pymupdf.get_text_length(display_val, fontname="helv", fontsize=font_size) > avail_w:
                display_val = display_val[:-1]

        baseline_y = pdf_y1 - max(2.0, (pdf_y1 - pdf_y0 - font_size) * 0.35)
        page.insert_text(
            pymupdf.Point(pdf_x0 + 4.0, baseline_y),
            display_val,
            fontsize=font_size,
            color=text_color,
            fontname="helv",
            overlay=True,
        )
        used_row_keys.add((row_bucket, matched_key))
        placed_count += 1

    logger.info("[ScannedFormFiller] Placed %d field(s)/checkbox(es) on scanned page via RapidOCR.", placed_count)
    return placed_count
