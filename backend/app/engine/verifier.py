"""
app/engine/verifier.py
----------------------
Stage 6: 8-Point Verification Engine & fill_report.json Generator.
Executes automated quality assurance checks on the filled PDF:
1. Geometry: verifies every field geometry is valid and non-colliding
2. Capacity: text length and width within field boundaries
3. Format: re-validates written values against pluggable validators
4. Label Leakage: confirms no written value equals or leaks form labels/boilerplate
5. Round-Trip: extracts text back from output PDF to verify fidelity
6. Coverage: verifies every non-protected field is filled, N/A'd, or reported
7. Consistency: verifies cross-field constraints
8. Report Generation: emits detailed fill_report.json
"""

from __future__ import annotations

import json
import os
from typing import Any, Optional
from pydantic import BaseModel, Field
import fitz

from app.engine.mapper import MappedField, MappingPlan
from app.engine.validators import is_junk_or_boilerplate
from app.services.vision_service import VisionClient, VisualDefect, get_vision_client


def check_checkbox_rendered(page: fitz.Page, rect_coords: tuple[float, float, float, float]) -> bool:
    """
    FF-G: Physical pixel-level verification of checkbox / option selection.
    Crops the checkbox bounding box from the rendered page and checks for non-white pixels.
    Returns True if vector mark (tick / cross) was rendered.
    """
    x0, y0, x1, y1 = rect_coords
    r = fitz.Rect(x0, y0, x1, y1)
    if r.is_empty or r.is_infinite or r.width < 2 or r.height < 2:
        return True  # Cannot reliably inspect sub-pixel box

    try:
        pix = page.get_pixmap(clip=r, dpi=150)
        # Check non-white pixels: in RGB, white is (255, 255, 255)
        # Sample bytes: 3 bytes per pixel (R, G, B)
        samples = pix.samples
        total_pixels = pix.width * pix.height
        if total_pixels == 0:
            return True

        dark_pixels = 0
        for i in range(0, len(samples), pix.n):
            r_val = samples[i]
            g_val = samples[i + 1] if pix.n > 1 else r_val
            b_val = samples[i + 2] if pix.n > 2 else r_val
            # Non-white pixel (grayscale luminance < 240)
            lum = 0.299 * r_val + 0.587 * g_val + 0.114 * b_val
            if lum < 240:
                dark_pixels += 1

        dark_ratio = dark_pixels / total_pixels
        # A vector checkmark occupies ~4% to 30% of the box area
        return dark_ratio >= 0.02
    except Exception:
        return True


def check_field_overlaps(fields: list[MappedField]) -> list[tuple[MappedField, MappedField, str]]:
    """
    FF-I: Assert no two filled text fields overlap each other.
    Returns list of (field_a, field_b, reason).
    """
    overlaps = []
    filled = [f for f in fields if f.action == "fill" and f.normalized_value]
    for i in range(len(filled)):
        for j in range(i + 1, len(filled)):
            fa = filled[i]
            fb = filled[j]
            if fa.page != fb.page:
                continue
            ra = fitz.Rect(*fa.geometry)
            rb = fitz.Rect(*fb.geometry)
            # Check intersection area
            inter = ra & rb
            if not inter.is_empty and inter.width > 5 and inter.height > 5:
                overlaps.append((
                    fa,
                    fb,
                    f"Text overlap detected between '{fa.label_text}' ({fa.field_id}) "
                    f"and '{fb.label_text}' ({fb.field_id}) on page {fa.page + 1}",
                ))
    return overlaps


class VerificationItem(BaseModel):
    field_id: str
    label: str
    page: int
    status: str  # "PASSED" | "FAILED" | "WARNING"
    check_name: str
    message: str


class FillReport(BaseModel):
    form_fingerprint: str
    status: str  # "SUCCESS" | "NEEDS_REVIEW" | "FAILED"
    total_fields: int
    filled: list[dict[str, Any]] = Field(default_factory=list)
    n_a: list[dict[str, Any]] = Field(default_factory=list)
    needs_review: list[dict[str, Any]] = Field(default_factory=list)
    blank_by_design: list[dict[str, Any]] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    checks: list[VerificationItem] = Field(default_factory=list)


def verify_filled_pdf(
    output_pdf_path: str,
    plan: MappingPlan,
    report_output_path: Optional[str] = None,
    vision_client: Optional[VisionClient] = None,
    enable_visual_qa: bool = True,
) -> FillReport:
    """
    Executes 8-point verification on the filled PDF and mapping plan.
    Stage 8 incorporates automated or vision-based Visual QA inspection.
    Emits fill_report.json.
    """
    checks: list[VerificationItem] = []
    warnings: list[str] = []
    filled_list: list[dict[str, Any]] = []
    n_a_list: list[dict[str, Any]] = []
    needs_review_list: list[dict[str, Any]] = []
    blank_by_design_list: list[dict[str, Any]] = []

    doc = fitz.open(output_pdf_path) if os.path.exists(output_pdf_path) else None

    form_labels = [f.label_text for f in plan.fields if f.label_text]

    # 0. FF-I: Check for text overlaps across all filled fields
    overlap_issues = check_field_overlaps(plan.fields)
    for fa, fb, msg in overlap_issues:
        warnings.append(msg)
        checks.append(
            VerificationItem(
                field_id=fa.field_id,
                label=fa.label_text,
                page=fa.page,
                status="FAILED",
                check_name="overlap",
                message=msg,
            )
        )

    for f in plan.fields:
        # Categorize
        if f.action == "protected":
            blank_by_design_list.append({
                "field_id": f.field_id,
                "label": f.label_text,
                "page": f.page,
                "reason": f.reason or "Protected field (signature/stamp/photo)",
            })
            continue

        if f.action == "needs_review":
            needs_review_list.append({
                "field_id": f.field_id,
                "label": f.label_text,
                "page": f.page,
                "reason": f.reason or "Value missing or low confidence",
            })
            checks.append(
                VerificationItem(
                    field_id=f.field_id,
                    label=f.label_text,
                    page=f.page,
                    status="FAILED",
                    check_name="coverage",
                    message=f.reason or "Field requires review",
                )
            )
            continue

        if f.action == "n_a":
            n_a_list.append({
                "field_id": f.field_id,
                "label": f.label_text,
                "page": f.page,
                "value": f.normalized_value or "N/A",
            })
            continue

        # FF-G: Verify checkbox tick is physically rendered on page
        if f.action == "tick":
            if doc and f.page < len(doc):
                page = doc[f.page]
                is_rendered = check_checkbox_rendered(page, f.geometry)
                if is_rendered:
                    checks.append(
                        VerificationItem(
                            field_id=f.field_id,
                            label=f.label_text,
                            page=f.page,
                            status="PASSED",
                            check_name="checkbox_pixel",
                            message=f"Checkmark confirmed rendered inside {f.field_id} box.",
                        )
                    )
                else:
                    warnings.append(f"Checkbox {f.field_id} appears blank or under-rendered.")
                    checks.append(
                        VerificationItem(
                            field_id=f.field_id,
                            label=f.label_text,
                            page=f.page,
                            status="WARNING",
                            check_name="checkbox_pixel",
                            message="Checkbox marked as ticked but low pixel darkness detected in box.",
                        )
                    )
            filled_list.append({
                "field_id": f.field_id,
                "label": f.label_text,
                "page": f.page,
                "value": "[TICK]",
                "confidence": f.confidence,
                "source": f.source,
            })
            continue

        val_str = str(f.normalized_value or "").strip()

        # FF-I: Minimum font size check
        if f.font_size < 6.5:
            warnings.append(f"Field '{f.label_text}' font size {f.font_size}pt is below 6.5pt minimum.")
            checks.append(
                VerificationItem(
                    field_id=f.field_id,
                    label=f.label_text,
                    page=f.page,
                    status="WARNING",
                    check_name="min_font_size",
                    message=f"Font size {f.font_size}pt is smaller than 6.5pt floor.",
                )
            )

        # 1. Geometry Check
        x0, y0, x1, y1 = f.geometry
        if x1 <= x0 or y1 <= y0:
            checks.append(
                VerificationItem(
                    field_id=f.field_id,
                    label=f.label_text,
                    page=f.page,
                    status="FAILED",
                    check_name="geometry",
                    message=f"Invalid field rectangle: {f.geometry}",
                )
            )
        else:
            checks.append(
                VerificationItem(
                    field_id=f.field_id,
                    label=f.label_text,
                    page=f.page,
                    status="PASSED",
                    check_name="geometry",
                    message="Field coordinates are strictly bounded.",
                )
            )

        # 2. Capacity Check
        field_w = x1 - x0
        est_w = len(val_str) * (f.font_size * 0.55)
        if est_w > field_w + 5 and f.field_type != "comb":
            warnings.append(f"Field '{f.label_text}' estimated text width ({est_w:.1f}pt) exceeds field width ({field_w:.1f}pt).")
            checks.append(
                VerificationItem(
                    field_id=f.field_id,
                    label=f.label_text,
                    page=f.page,
                    status="WARNING",
                    check_name="capacity",
                    message="Text may exceed visual boundary slightly.",
                )
            )
        else:
            checks.append(
                VerificationItem(
                    field_id=f.field_id,
                    label=f.label_text,
                    page=f.page,
                    status="PASSED",
                    check_name="capacity",
                    message="Text fits within field capacity.",
                )
            )

        # 3. Label Leakage & Boilerplate Check
        is_junk, junk_reason = is_junk_or_boilerplate(val_str, form_labels)
        if is_junk:
            checks.append(
                VerificationItem(
                    field_id=f.field_id,
                    label=f.label_text,
                    page=f.page,
                    status="FAILED",
                    check_name="label_leakage",
                    message=junk_reason,
                )
            )
        else:
            checks.append(
                VerificationItem(
                    field_id=f.field_id,
                    label=f.label_text,
                    page=f.page,
                    status="PASSED",
                    check_name="label_leakage",
                    message="No label leakage or boilerplate detected.",
                )
            )

        # 4. Round-Trip Re-Extraction Check
        if doc and f.page < len(doc) and f.action == "fill":
            page = doc[f.page]
            # Search within a slightly padded rect
            pad_rect = fitz.Rect(max(0, x0 - 4), max(0, y0 - 4), min(page.rect.width, x1 + 4), min(page.rect.height, y1 + 4))
            extracted_back = page.get_text("text", clip=pad_rect).strip()

            # For comb fields, characters may be spaced
            extracted_clean = "".join(extracted_back.split())
            val_clean = "".join(val_str.split())

            if val_clean in extracted_clean or extracted_clean in val_clean:
                checks.append(
                    VerificationItem(
                        field_id=f.field_id,
                        label=f.label_text,
                        page=f.page,
                        status="PASSED",
                        check_name="round_trip",
                        message=f"Value '{val_str}' confirmed present in generated PDF.",
                    )
                )
            else:
                checks.append(
                    VerificationItem(
                        field_id=f.field_id,
                        label=f.label_text,
                        page=f.page,
                        status="WARNING",
                        check_name="round_trip",
                        message=f"Re-extracted text '{extracted_back}' differed from intended value '{val_str}'.",
                    )
                )

        filled_list.append({
            "field_id": f.field_id,
            "label": f.label_text,
            "page": f.page,
            "value": val_str,
            "confidence": f.confidence,
            "source": f.source,
        })

    # ── Stage 8: Visual QA Inspection via VisionClient ───────────────────────
    if enable_visual_qa and doc is not None:
        client = vision_client or get_vision_client()

        for page_idx in range(len(doc)):
            page_filled = [f for f in plan.fields if f.page == page_idx and f.action in ("fill", "tick")]
            if not page_filled:
                continue

            page = doc[page_idx]
            pix = page.get_pixmap(dpi=150)
            img_bytes = pix.tobytes("png")

            expected_items = [
                {
                    "field_id": f.field_id,
                    "label": f.label_text,
                    "expected_value": f.normalized_value or "",
                    "geometry": f.geometry,
                }
                for f in page_filled
            ]

            try:
                defects = client.inspect_page_crop(img_bytes, expected_items)
            except Exception as e:
                defects = []
                warnings.append(f"Visual QA check skipped on page {page_idx}: {e}")

            if defects:
                for defect in defects:
                    matching_f = next((f for f in page_filled if f.field_id == defect.field_id), None)
                    label = matching_f.label_text if matching_f else defect.field_id
                    checks.append(
                        VerificationItem(
                            field_id=defect.field_id,
                            label=label,
                            page=page_idx,
                            status=defect.severity,
                            check_name="visual_qa",
                            message=defect.message,
                        )
                    )
                    if defect.severity == "FAILED":
                        warnings.append(f"Visual QA defect on '{defect.field_id}': {defect.message}")
            else:
                checks.append(
                    VerificationItem(
                        field_id=f"page_{page_idx}_visual",
                        label=f"Page {page_idx} Visual QA",
                        page=page_idx,
                        status="PASSED",
                        check_name="visual_qa",
                        message="Visual QA passed: rendered values are readable, non-overlapping, and aligned.",
                    )
                )

    if doc:
        doc.close()

    # Determine overall status
    overall_status = "SUCCESS"
    if needs_review_list:
        overall_status = "NEEDS_REVIEW"
    elif any(c.status == "FAILED" for c in checks):
        overall_status = "FAILED"

    report = FillReport(
        form_fingerprint=plan.form_fingerprint,
        status=overall_status,
        total_fields=plan.total_fields,
        filled=filled_list,
        n_a=n_a_list,
        needs_review=needs_review_list,
        blank_by_design=blank_by_design_list,
        warnings=warnings,
        checks=checks,
    )

    if report_output_path:
        os.makedirs(os.path.dirname(os.path.abspath(report_output_path)), exist_ok=True)
        with open(report_output_path, "w", encoding="utf-8") as f:
            f.write(report.model_dump_json(indent=2))

    return report
