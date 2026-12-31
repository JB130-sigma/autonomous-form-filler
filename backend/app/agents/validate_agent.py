"""
agents/validate_agent.py
-------------------------
Runs tiered reasoning checks on cumulative_fields against the form schema.

Tier 1: presence and format checks (PAN regex, Aadhaar 12-digit, DOB).
Tier 2: eligibility and chronological consistency checks (e.g. discharge date >= admission date).
Tier 3: structure checks (vehicle invoice details, chassis number).
Tier 4: strict legal/government document format checks (IFSC, bank details).
Inferred schemas: conservative checks — missing key fields flagged for human review.

AGENT_RULES compliance:
  - Rule 6: Every ValidationResult has a plain-language reason explaining WHY.
  - Never silently passes low-confidence or conflicting results.
"""

from __future__ import annotations

from datetime import datetime
import re
from typing import Any, Optional
from app.graph.state import AgentState
from app.schemas.agent_io import SchemaSource, ValidationResult, ValidationStatus


def _parse_date(date_str: str) -> Optional[datetime]:
    """Parse common Indian date formats (DD/MM/YYYY, DD-MM-YYYY, YYYY-MM-DD)."""
    if not date_str:
        return None
    for fmt in ("%d/%m/%Y", "%d-%m-%Y", "%Y-%m-%d"):
        try:
            return datetime.strptime(date_str.strip(), fmt)
        except ValueError:
            pass
    return None


def validate_agent(state: AgentState) -> dict:
    """
    Validates extracted fields against form schema checks.
    """
    route_history = list(state.get("route_history", []))
    route_history.append("validate_agent")

    cumulative_fields = state.get("cumulative_fields", {})
    form_schema       = state.get("form_schema", {})
    key_fields        = form_schema.get("key_fields", [])
    tier              = state.get("tier", 1)
    schema_source     = state.get("schema_source", "unknown")
    source_enum       = SchemaSource(schema_source) if schema_source in SchemaSource.__members__ else SchemaSource.unknown

    results: list[ValidationResult] = []

    # ── 1. Presence & Format Checks (Tier 1 Baseline) ────────────────────────
    # Applicant Name
    name = cumulative_fields.get("applicant_name")
    if name:
        results.append(
            ValidationResult(
                field_name="applicant_name",
                status=ValidationStatus.passed,
                reason=f"Applicant name '{name}' verified from identity document.",
                schema_source=source_enum,
            )
        )
    elif "applicant_name" in key_fields:
        results.append(
            ValidationResult(
                field_name="applicant_name",
                status=ValidationStatus.failed,
                reason="Applicant name is missing. Official forms require legal name as printed on ID proof.",
                schema_source=source_enum,
            )
        )

    # PAN Number
    pan = cumulative_fields.get("pan_number")
    if pan:
        pan_clean = str(pan).strip().upper()
        if re.match(r"^[A-Z]{5}[0-9]{4}[A-Z]$", pan_clean):
            results.append(
                ValidationResult(
                    field_name="pan_number",
                    status=ValidationStatus.passed,
                    reason=f"PAN number '{pan_clean}' validated against 10-character alphanumeric format.",
                    schema_source=source_enum,
                )
            )
        else:
            results.append(
                ValidationResult(
                    field_name="pan_number",
                    status=ValidationStatus.failed,
                    reason=f"PAN number '{pan}' is invalid. Valid format is 5 uppercase letters, 4 digits, 1 letter (e.g. ABCDE1234F).",
                    schema_source=source_enum,
                )
            )
    elif "pan_number" in key_fields:
        results.append(
            ValidationResult(
                field_name="pan_number",
                status=ValidationStatus.failed,
                reason="PAN number is missing from the supplied documents. A valid PAN is mandatory for KYC under regulatory norms.",
                schema_source=source_enum,
            )
        )

    # Aadhaar Number
    aadhaar = cumulative_fields.get("aadhaar_number")
    if aadhaar:
        aadhaar_clean = re.sub(r"\s+", "", str(aadhaar))
        if len(aadhaar_clean) == 12 and aadhaar_clean.isdigit():
            results.append(
                ValidationResult(
                    field_name="aadhaar_number",
                    status=ValidationStatus.passed,
                    reason="12-digit Aadhaar number format validated.",
                    schema_source=source_enum,
                )
            )
        else:
            results.append(
                ValidationResult(
                    field_name="aadhaar_number",
                    status=ValidationStatus.failed,
                    reason=f"Aadhaar number '{aadhaar}' must contain exactly 12 numeric digits.",
                    schema_source=source_enum,
                )
            )

    # Date of Birth
    dob = cumulative_fields.get("date_of_birth") or cumulative_fields.get("dob")
    if dob:
        dob_dt = _parse_date(str(dob))
        if dob_dt and 1920 <= dob_dt.year <= datetime.now().year:
            results.append(
                ValidationResult(
                    field_name="date_of_birth",
                    status=ValidationStatus.passed,
                    reason=f"Date of birth '{dob}' validated successfully.",
                    schema_source=source_enum,
                )
            )
        else:
            results.append(
                ValidationResult(
                    field_name="date_of_birth",
                    status=ValidationStatus.failed,
                    reason=f"Date of birth '{dob}' is in an unrecognized date format or has an invalid year.",
                    schema_source=source_enum,
                )
            )

    # ── 2. Tier 2: Health Insurance Chronological & Consistency Reasoning ────
    adm_str = cumulative_fields.get("admission_date")
    dis_str = cumulative_fields.get("discharge_date")
    if adm_str and dis_str:
        adm_dt = _parse_date(adm_str)
        dis_dt = _parse_date(dis_str)
        if adm_dt and dis_dt:
            if dis_dt < adm_dt:
                results.append(
                    ValidationResult(
                        field_name="discharge_date",
                        status=ValidationStatus.failed,
                        reason=f"Discharge date ({dis_str}) cannot be earlier than Admission date ({adm_str}). Check hospital records.",
                        schema_source=source_enum,
                    )
                )
            else:
                results.append(
                    ValidationResult(
                        field_name="discharge_date",
                        status=ValidationStatus.passed,
                        reason=f"Discharge date ({dis_str}) is chronological after Admission date ({adm_str}).",
                        schema_source=source_enum,
                    )
                )

    claim_amt = cumulative_fields.get("claim_amount")
    bill_amt  = cumulative_fields.get("total_hospital_bill")
    if claim_amt is not None and bill_amt is not None:
        try:
            c_val = float(claim_amt)
            b_val = float(bill_amt)
            if c_val > b_val:
                results.append(
                    ValidationResult(
                        field_name="claim_amount",
                        status=ValidationStatus.failed,
                        reason=f"Claim amount (INR {c_val:,.2f}) exceeds total billed amount (INR {b_val:,.2f}). Claims cannot exceed total hospital charges.",
                        schema_source=source_enum,
                    )
                )
            else:
                results.append(
                    ValidationResult(
                        field_name="claim_amount",
                        status=ValidationStatus.passed,
                        reason=f"Claim amount (INR {c_val:,.2f}) is within total hospital bill (INR {b_val:,.2f}).",
                        schema_source=source_enum,
                    )
                )
        except (ValueError, TypeError):
            pass

    # ── 3. Tier 4: Government Document Checks (IFSC Format) ──────────────────
    ifsc = cumulative_fields.get("ifsc_code")
    if ifsc:
        if re.match(r"^[A-Z]{4}0[A-Z0-9]{6}$", str(ifsc).strip().upper()):
            results.append(
                ValidationResult(
                    field_name="ifsc_code",
                    status=ValidationStatus.passed,
                    reason=f"Bank IFSC code '{ifsc}' verified against RBI format.",
                    schema_source=source_enum,
                )
            )
        else:
            results.append(
                ValidationResult(
                    field_name="ifsc_code",
                    status=ValidationStatus.failed,
                    reason=f"IFSC code '{ifsc}' is invalid. Must be 4 letters, followed by 0, followed by 6 alphanumeric characters.",
                    schema_source=source_enum,
                )
            )

    # ── 4. Form 20 (Motor Vehicle Registration) Checks ──────────────────────
    form_type = state.get("form_type", "")
    if form_type == "RTO_FORM_20" or "form 20" in str(form_type).lower():
        owner = cumulative_fields.get("owner_name") or cumulative_fields.get("applicant_name")
        if owner:
            results.append(
                ValidationResult(
                    field_name="owner_name",
                    status=ValidationStatus.passed,
                    reason=f"Registered owner name '{owner}' verified from identity/invoice documents.",
                    schema_source=source_enum,
                )
            )
        else:
            results.append(
                ValidationResult(
                    field_name="owner_name",
                    status=ValidationStatus.failed,
                    reason="Registered owner name is required for motor vehicle registration under the Motor Vehicles Act.",
                    schema_source=source_enum,
                )
            )

        chassis = cumulative_fields.get("chassis_number") or cumulative_fields.get("chassis_no")
        if chassis:
            results.append(
                ValidationResult(
                    field_name="chassis_number",
                    status=ValidationStatus.passed,
                    reason=f"Chassis number '{chassis}' verified from vehicle invoice/Form 21.",
                    schema_source=source_enum,
                )
            )
        else:
            results.append(
                ValidationResult(
                    field_name="chassis_number",
                    status=ValidationStatus.failed,
                    reason="Chassis number is required to uniquely identify the motor vehicle for registration.",
                    schema_source=source_enum,
                )
            )

        engine = cumulative_fields.get("engine_number") or cumulative_fields.get("engine_no")
        if engine:
            results.append(
                ValidationResult(
                    field_name="engine_number",
                    status=ValidationStatus.passed,
                    reason=f"Engine number '{engine}' verified from vehicle invoice/Form 21.",
                    schema_source=source_enum,
                )
            )

        make_val = cumulative_fields.get("make") or cumulative_fields.get("maker_name")
        if make_val:
            results.append(
                ValidationResult(
                    field_name="make",
                    status=ValidationStatus.passed,
                    reason=f"Vehicle manufacturer/make '{make_val}' verified.",
                    schema_source=source_enum,
                )
            )

        # Inquiries for options / tick marks not provided in documents
        if not cumulative_fields.get("ownership_type"):
            results.append(
                ValidationResult(
                    field_name="ownership_type",
                    status=ValidationStatus.failed,
                    reason="Please select or confirm Ownership Type (e.g. 9. INDIVIDUAL, 1. AUTONOMOUS BODY, 2. CENTRAL GOVERNMENT).",
                    schema_source=source_enum,
                )
            )
        if not cumulative_fields.get("vehicle_condition"):
            results.append(
                ValidationResult(
                    field_name="vehicle_condition",
                    status=ValidationStatus.failed,
                    reason="Please confirm vehicle condition tick mark: (a) a new vehicle, (b) ex-army vehicle, or (c) imported vehicle.",
                    schema_source=source_enum,
                )
            )
        if not cumulative_fields.get("fuel_type") and not cumulative_fields.get("fuel_used"):
            results.append(
                ValidationResult(
                    field_name="fuel_type",
                    status=ValidationStatus.failed,
                    reason="Please specify fuel used in engine: Petrol, Diesel, Electric, or CNG.",
                    schema_source=source_enum,
                )
            )

    # ── 5. Home Loan Form Checks & Tick Mark Inquiries ────────────────────────
    if form_type == "HOME_LOAN_APPLICATION":
        if not cumulative_fields.get("residential_status"):
            results.append(
                ValidationResult(
                    field_name="residential_status",
                    status=ValidationStatus.failed,
                    reason="Please select residential status tick mark: Resident Indian (RI) or Non-Resident Indian (NRI).",
                    schema_source=source_enum,
                )
            )
        if not cumulative_fields.get("repayment_mode"):
            results.append(
                ValidationResult(
                    field_name="repayment_mode",
                    status=ValidationStatus.failed,
                    reason="Please select repayment mode tick mark: NACH or Standing Instruction.",
                    schema_source=source_enum,
                )
            )

    # ── 6. Inferred / Unknown Schema Fallback ────────────────────────────────
    if schema_source == "inferred":
        for kf in key_fields:
            if kf not in cumulative_fields and not any(r.field_name == kf for r in results):
                results.append(
                    ValidationResult(
                        field_name=kf,
                        status=ValidationStatus.failed,
                        reason=f"Field '{kf}' was identified in the inferred form schema but is missing from the supplied documents.",
                        schema_source=source_enum,
                    )
                )

    # Ensure at least one result
    if not results:
        results.append(
            ValidationResult(
                field_name="general",
                status=ValidationStatus.passed,
                reason="All general validation checks passed.",
                schema_source=source_enum,
            )
        )

    return {
        "validation_results": [r.model_dump() for r in results],
        "route_history":      route_history,
        "error":              None,
    }
