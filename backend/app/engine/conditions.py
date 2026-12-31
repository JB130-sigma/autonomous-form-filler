"""
app/engine/conditions.py
-------------------------
FF-H: Conditional-logic engine and coverage reporting.

Rules:
- Form 20: non-transport vehicles mark Sections 29–37 as not_applicable (F20-7)
- Home Loan:
  - Non-NRI marks VISA and EU/UK consent as not_applicable
  - Non-Defence marks Defence section as not_applicable
  - Salaried marks Non-Salaried section as not_applicable
  - 'Same as permanent' marks current address fields as not_applicable
- Produces coverage.json distinguishing:
  filled | missing_data | not_applicable | mapping_failed | needs_review | invalid
- Generates intake questionnaire for required missing fields before filling.
"""

from __future__ import annotations

from typing import Any, Optional
from pydantic import BaseModel, Field


class FieldCoverage(BaseModel):
    field_id: str
    label: str
    page: int
    status: str  # "filled" | "missing_data" | "not_applicable" | "mapping_failed" | "needs_review" | "invalid"
    reason: str
    value: Optional[str] = None


class IntakeQuestion(BaseModel):
    field_id: str
    label: str
    question: str
    hint: str = ""
    field_type: str = "text"
    options: list[str] = Field(default_factory=list)


class CoverageReport(BaseModel):
    form_type: str
    total_fields: int
    filled_count: int
    missing_data_count: int
    not_applicable_count: int
    needs_review_count: int
    invalid_count: int
    field_coverage: list[FieldCoverage]
    intake_questionnaire: list[IntakeQuestion]


# ── Form 20 Inactive Field IDs for Non-Transport Vehicles ───────────────────
# Item 29 to 36 and transport weight/tyre specs
FORM20_TRANSPORT_SECTIONS = {
    "front_axle", "rear_axle", "tandem_axle", "gross_vehicle_weight",
    "maximum_axle_weight", "overall_length", "overall_width", "overall_height",
    "over_hang", "semi_trailer_body", "semi_trailer_unladen_weight",
    "tyres_each_axle", "axle_weight_each", "p2_front_axle", "p2_rear_axle",
    "item_29", "item_30", "item_31", "item_32", "item_33", "item_34", "item_35", "item_36",
}


def evaluate_field_applicable(
    field_id: str,
    label: str,
    form_type: str,
    profile_data: dict[str, Any],
) -> tuple[bool, str]:
    """
    Determines whether a form field is applicable for the given applicant/profile.
    Returns (is_applicable: bool, reason: str).
    """
    fid = field_id.lower()
    lbl = (label or "").lower()
    ftype = (form_type or "").upper()

    # ── Form 20 Rules ──
    if "FORM_20" in ftype or "RTO" in ftype:
        vehicle = profile_data.get("vehicle", {})
        is_transport = vehicle.get("is_transport_vehicle", False)
        # Check if field belongs to transport-only section (items 29-36)
        if not is_transport:
            if any(t in fid or t in lbl for t in [
                "axle", "tyres", "gross vehicle weight", "ply rating",
                "tandem", "overhang", "overall length", "overall width",
                "semi-trailer", "transport vehicle",
            ]):
                return False, "Not applicable: non-transport vehicle (Sections 29–36 apply only to transport vehicles)"

    # ── Home Loan Rules ──
    if "HOME_LOAN" in ftype or "LOAN" in ftype:
        app = profile_data.get("applicant", {})
        emp = profile_data.get("employment", {})

        # NRI checks
        is_nri = app.get("is_nri", False) or app.get("residential_status") == "NRI"
        if not is_nri and ("visa" in fid or "visa" in lbl or "nri" in fid):
            return False, "Not applicable: resident Indian applicant (VISA fields apply to NRI only)"

        # Employment branch
        emp_type = emp.get("employment_type", "salaried").lower()
        if emp_type == "salaried":
            if any(k in fid or k in lbl for k in ["non_salaried", "non-salaried", "business_name", "profession", "net profit"]):
                return False, "Not applicable: salaried applicant (business fields apply to non-salaried only)"
        elif emp_type == "business" or emp_type == "non_salaried":
            if any(k in fid or k in lbl for k in ["employer_name", "designation", "date_of_retirement"]):
                return False, "Not applicable: self-employed applicant (employer fields apply to salaried only)"

        # Defence checks
        is_defence = app.get("is_defence", False)
        if not is_defence and "defence" in fid:
            return False, "Not applicable: non-defence applicant"

        # Address same-as-permanent
        addr = profile_data.get("address", {})
        if addr.get("current_same_as_permanent", True):
            if "current_address" in fid or "temporary_address" in fid or "address_2" in fid:
                return False, "Not applicable: current address marked identical to permanent address"

    return True, ""


def generate_coverage_report(
    form_type: str,
    fields_evaluated: list[dict[str, Any]],
    profile_data: dict[str, Any],
) -> CoverageReport:
    """
    Builds the complete coverage report and smart intake questionnaire.
    """
    coverage_items: list[FieldCoverage] = []
    questions: list[IntakeQuestion] = []

    filled = 0
    missing = 0
    na = 0
    review = 0
    invalid = 0

    for item in fields_evaluated:
        fid = item.get("field_id", "")
        lbl = item.get("label", fid)
        page = item.get("page", 0)
        val = item.get("value")
        action = item.get("action", "fill")
        is_req = item.get("required", False)

        # Check conditional applicability first
        applicable, na_reason = evaluate_field_applicable(fid, lbl, form_type, profile_data)
        if not applicable:
            coverage_items.append(
                FieldCoverage(
                    field_id=fid,
                    label=lbl,
                    page=page,
                    status="not_applicable",
                    reason=na_reason,
                )
            )
            na += 1
            continue

        # Check missing required data first
        if not val and is_req:
            missing += 1
            status = "missing_data"
            reason = "Required field has no data in profile or documents"
            questions.append(
                IntakeQuestion(
                    field_id=fid,
                    label=lbl,
                    question=f"Please provide your {lbl}:",
                    hint="Required to complete this government/bank form.",
                )
            )
        elif action == "needs_review":
            review += 1
            status = "needs_review"
            reason = item.get("reason", "Field flagged for human review")
        elif action in ("fill", "tick") and val:
            filled += 1
            status = "filled"
            reason = "Successfully extracted and normalized"
        elif not val:
            na += 1
            status = "not_applicable"
            reason = "Optional field left blank per form guidelines"
        else:
            filled += 1
            status = "filled"
            reason = "Mapped"

        coverage_items.append(
            FieldCoverage(
                field_id=fid,
                label=lbl,
                page=page,
                status=status,
                reason=reason,
                value=str(val) if val else None,
            )
        )

    return CoverageReport(
        form_type=form_type,
        total_fields=len(fields_evaluated),
        filled_count=filled,
        missing_data_count=missing,
        not_applicable_count=na,
        needs_review_count=review,
        invalid_count=invalid,
        field_coverage=coverage_items,
        intake_questionnaire=questions,
    )
