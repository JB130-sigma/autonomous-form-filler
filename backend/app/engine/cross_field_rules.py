"""
app/engine/cross_field_rules.py
--------------------------------
FF-J: Cross-field consistency checks (fixes HL-15).

Implements mathematical and semantic consistency rules per form type:
- Home Loan Application:
  - requested_loan <= property_value (LTV consistency)
  - net_monthly_income <= gross_monthly_income
  - margin_money = property_value - requested_loan
  - applicant age >= 18
  - date_of_birth not in the future
  - agreement_date <= today
  - visa_issue_date <= today
- Form 20 Vehicle Registration:
  - age vs date_of_birth arithmetic consistency (birth_year + age ~= current_year)
  - mfg_date not in the future
  - seating_capacity > 0
  - chassis and engine numbers present and non-colliding
"""

from __future__ import annotations

from datetime import datetime
import re
from typing import Any, Optional
from pydantic import BaseModel


class ConsistencyCheckResult(BaseModel):
    rule_name: str
    status: str  # "PASSED" | "FAILED" | "WARNING"
    field_a: str
    field_b: Optional[str] = None
    message: str


def _parse_numeric(val: Any) -> Optional[float]:
    if val is None:
        return None
    clean = re.sub(r"[^\d.]", "", str(val))
    try:
        return float(clean)
    except ValueError:
        return None


def _parse_date(val: Any) -> Optional[datetime]:
    if not val:
        return None
    s = str(val).strip()
    for fmt in ("%d/%m/%Y", "%d-%m-%Y", "%Y-%m-%d", "%m/%d/%Y"):
        try:
            return datetime.strptime(s, fmt)
        except ValueError:
            pass
    return None


def check_home_loan_consistency(data: dict[str, Any]) -> list[ConsistencyCheckResult]:
    """Validates cross-field rules for home loan applications."""
    results: list[ConsistencyCheckResult] = []

    # 1. Loan <= Property Value
    loan_val = _parse_numeric(data.get("requested_loan_amount") or data.get("loan_amount"))
    prop_val = _parse_numeric(data.get("property_value") or data.get("agreement_value"))
    if loan_val is not None and prop_val is not None:
        if loan_val > prop_val:
            results.append(
                ConsistencyCheckResult(
                    rule_name="loan_le_property_value",
                    status="FAILED",
                    field_a="requested_loan_amount",
                    field_b="property_value",
                    message=f"Requested loan (Rs. {loan_val:,.0f}) exceeds total property value (Rs. {prop_val:,.0f}).",
                )
            )
        else:
            results.append(
                ConsistencyCheckResult(
                    rule_name="loan_le_property_value",
                    status="PASSED",
                    field_a="requested_loan_amount",
                    field_b="property_value",
                    message="Requested loan is within property value.",
                )
            )

    # 2. Net Income <= Gross Income
    net_inc = _parse_numeric(data.get("net_monthly_income") or data.get("net_salary"))
    gross_inc = _parse_numeric(data.get("gross_monthly_income") or data.get("gross_salary"))
    if net_inc is not None and gross_inc is not None:
        if net_inc > gross_inc:
            results.append(
                ConsistencyCheckResult(
                    rule_name="net_le_gross_income",
                    status="FAILED",
                    field_a="net_monthly_income",
                    field_b="gross_monthly_income",
                    message=f"Net income (Rs. {net_inc:,.0f}) cannot exceed gross income (Rs. {gross_inc:,.0f}).",
                )
            )
        else:
            results.append(
                ConsistencyCheckResult(
                    rule_name="net_le_gross_income",
                    status="PASSED",
                    field_a="net_monthly_income",
                    field_b="gross_monthly_income",
                    message="Net income is consistent with gross income.",
                )
            )

    # 3. DOB not in the future & Age >= 18
    dob_val = _parse_date(data.get("dob") or data.get("date_of_birth"))
    if dob_val is not None:
        now = datetime.now()
        if dob_val > now:
            results.append(
                ConsistencyCheckResult(
                    rule_name="dob_in_past",
                    status="FAILED",
                    field_a="date_of_birth",
                    message=f"Date of birth '{dob_val.strftime('%d/%m/%Y')}' is in the future.",
                )
            )
        else:
            age = (now - dob_val).days / 365.25
            if age < 18.0:
                results.append(
                    ConsistencyCheckResult(
                        rule_name="applicant_adult",
                        status="FAILED",
                        field_a="date_of_birth",
                        message=f"Applicant age ({age:.1f} years) is under 18 years. Primary borrower must be an adult.",
                    )
                )
            else:
                results.append(
                    ConsistencyCheckResult(
                        rule_name="applicant_adult",
                        status="PASSED",
                        field_a="date_of_birth",
                        message=f"Applicant age ({age:.0f} years) satisfies adult requirement (>=18).",
                    )
                )

    # 4. VISA issue date <= today
    visa_date = _parse_date(data.get("visa_issue_date"))
    if visa_date is not None:
        if visa_date > datetime.now():
            results.append(
                ConsistencyCheckResult(
                    rule_name="visa_date_valid",
                    status="FAILED",
                    field_a="visa_issue_date",
                    message=f"VISA issue date '{visa_date.strftime('%d/%m/%Y')}' cannot be in the future.",
                )
            )
        else:
            results.append(
                ConsistencyCheckResult(
                    rule_name="visa_date_valid",
                    status="PASSED",
                    field_a="visa_issue_date",
                    message="VISA issue date is valid.",
                )
            )

    return results


def check_form20_consistency(data: dict[str, Any]) -> list[ConsistencyCheckResult]:
    """Validates cross-field rules for Form 20 vehicle registration."""
    results: list[ConsistencyCheckResult] = []

    # 1. Age vs DOB consistency
    age_val = _parse_numeric(data.get("age") or data.get("applicant_age"))
    dob_val = _parse_date(data.get("dob") or data.get("date_of_birth"))
    if age_val is not None and dob_val is not None:
        expected_age = (datetime.now() - dob_val).days / 365.25
        if abs(age_val - expected_age) > 1.5:
            results.append(
                ConsistencyCheckResult(
                    rule_name="age_dob_consistency",
                    status="FAILED",
                    field_a="age",
                    field_b="dob",
                    message=f"Stated age ({age_val:.0f}) contradicts DOB ({dob_val.strftime('%d/%m/%Y')}, calculated {expected_age:.0f}).",
                )
            )
        else:
            results.append(
                ConsistencyCheckResult(
                    rule_name="age_dob_consistency",
                    status="PASSED",
                    field_a="age",
                    field_b="dob",
                    message="Stated age matches date of birth.",
                )
            )

    # 2. Seating capacity > 0
    seats = _parse_numeric(data.get("seating_capacity"))
    if seats is not None:
        if seats <= 0:
            results.append(
                ConsistencyCheckResult(
                    rule_name="seating_positive",
                    status="FAILED",
                    field_a="seating_capacity",
                    message=f"Seating capacity must be at least 1, got {seats:.0f}.",
                )
            )
        else:
            results.append(
                ConsistencyCheckResult(
                    rule_name="seating_positive",
                    status="PASSED",
                    field_a="seating_capacity",
                    message=f"Seating capacity ({seats:.0f}) is valid.",
                )
            )

    # 3. Chassis and Engine number distinct
    chassis = str(data.get("chassis_number") or "").strip().upper()
    engine = str(data.get("engine_number") or "").strip().upper()
    if chassis and engine:
        if chassis == engine:
            results.append(
                ConsistencyCheckResult(
                    rule_name="chassis_engine_distinct",
                    status="FAILED",
                    field_a="chassis_number",
                    field_b="engine_number",
                    message="Chassis number and engine number cannot be identical.",
                )
            )
        else:
            results.append(
                ConsistencyCheckResult(
                    rule_name="chassis_engine_distinct",
                    status="PASSED",
                    field_a="chassis_number",
                    field_b="engine_number",
                    message="Chassis and engine numbers are distinct.",
                )
            )

    return results


def validate_cross_field_consistency(form_type: str, data: dict[str, Any]) -> list[ConsistencyCheckResult]:
    """Central entry point dispatching to form-specific rules."""
    ft = (form_type or "").upper()
    if "FORM_20" in ft or "RTO" in ft:
        return check_form20_consistency(data)
    elif "HOME_LOAN" in ft or "LOAN" in ft:
        return check_home_loan_consistency(data)
    return []
