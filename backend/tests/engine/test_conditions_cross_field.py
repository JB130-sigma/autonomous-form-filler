"""
tests/engine/test_conditions_cross_field.py
--------------------------------------------
FF-H & FF-J: Tests for conditional-branching logic, coverage reporting,
and cross-field consistency rules.

Covers:
- F20-7: Non-transport vehicle marks sections 29–36 as not_applicable
- HL-15: Cross-field consistency (loan <= property, net <= gross, age >= 18)
- F20-6 / HL-14: Coverage report distinguishes missing data from mapping failures
- Smart intake questionnaire generation
"""

import pytest
from app.engine.conditions import (
    evaluate_field_applicable,
    generate_coverage_report,
)
from app.engine.cross_field_rules import (
    validate_cross_field_consistency,
    check_home_loan_consistency,
    check_form20_consistency,
)


class TestForm20Conditions:
    """F20-7: Non-transport vehicle particulars must be skipped/marked N/A."""

    def test_non_transport_skips_axle_and_tyres(self):
        profile = {"vehicle": {"is_transport_vehicle": False}}
        applicable, reason = evaluate_field_applicable(
            field_id="front_axle",
            label="Number, description and size of tyres on front axle",
            form_type="RTO_FORM_20",
            profile_data=profile,
        )
        assert applicable is False
        assert "non-transport" in reason.lower()

    def test_non_transport_skips_gross_vehicle_weight(self):
        profile = {"vehicle": {"is_transport_vehicle": False}}
        applicable, reason = evaluate_field_applicable(
            field_id="gross_vehicle_weight",
            label="Gross vehicle weight as certified by manufacturer",
            form_type="RTO_FORM_20",
            profile_data=profile,
        )
        assert applicable is False

    def test_transport_vehicle_requires_axle(self):
        profile = {"vehicle": {"is_transport_vehicle": True}}
        applicable, reason = evaluate_field_applicable(
            field_id="front_axle",
            label="Front axle weight",
            form_type="RTO_FORM_20",
            profile_data=profile,
        )
        assert applicable is True


class TestHomeLoanConditions:
    """HL-14: Branching conditions for NRI, Salaried, Defence."""

    def test_non_nri_skips_visa(self):
        profile = {"applicant": {"is_nri": False}}
        applicable, reason = evaluate_field_applicable(
            field_id="visa_no",
            label="VISA Number",
            form_type="HOME_LOAN_APPLICATION",
            profile_data=profile,
        )
        assert applicable is False
        assert "nri" in reason.lower()

    def test_salaried_skips_business_fields(self):
        profile = {"employment": {"employment_type": "salaried"}}
        applicable, reason = evaluate_field_applicable(
            field_id="non_salaried_business_name",
            label="Business Name",
            form_type="HOME_LOAN_APPLICATION",
            profile_data=profile,
        )
        assert applicable is False

    def test_same_as_permanent_skips_current_address(self):
        profile = {"address": {"current_same_as_permanent": True}}
        applicable, reason = evaluate_field_applicable(
            field_id="current_address_line1",
            label="Current Address Line 1",
            form_type="HOME_LOAN_APPLICATION",
            profile_data=profile,
        )
        assert applicable is False


class TestCoverageReportGeneration:
    """F20-6 / HL-14: coverage.json and questionnaire."""

    def test_coverage_distinguishes_missing_vs_na(self):
        fields = [
            {"field_id": "owner_name", "label": "Full Name", "value": "Rajesh Sharma", "action": "fill"},
            {"field_id": "mobile", "label": "Mobile Number", "value": None, "action": "needs_review", "required": True},
            {"field_id": "front_axle", "label": "Front Axle Weight", "value": None, "required": False},
        ]
        profile = {"vehicle": {"is_transport_vehicle": False}}
        cov = generate_coverage_report("RTO_FORM_20", fields, profile)

        assert cov.filled_count == 1
        assert cov.missing_data_count == 1
        assert cov.not_applicable_count == 1
        assert len(cov.intake_questionnaire) == 1
        assert cov.intake_questionnaire[0].field_id == "mobile"


class TestCrossFieldConsistency:
    """HL-15: Cross-field consistency checks."""

    def test_loan_exceeds_property_fails(self):
        data = {
            "requested_loan_amount": 7000000,
            "property_value": 6200000,
        }
        res = check_home_loan_consistency(data)
        loan_chk = [r for r in res if r.rule_name == "loan_le_property_value"][0]
        assert loan_chk.status == "FAILED"

    def test_loan_within_property_passes(self):
        data = {
            "requested_loan_amount": 4650000,
            "property_value": 6200000,
        }
        res = check_home_loan_consistency(data)
        loan_chk = [r for r in res if r.rule_name == "loan_le_property_value"][0]
        assert loan_chk.status == "PASSED"

    def test_net_exceeds_gross_fails(self):
        data = {
            "gross_monthly_income": 80000,
            "net_monthly_income": 95000,
        }
        res = check_home_loan_consistency(data)
        inc_chk = [r for r in res if r.rule_name == "net_le_gross_income"][0]
        assert inc_chk.status == "FAILED"

    def test_minor_applicant_fails(self):
        # DOB 2015 -> ~11 years old
        data = {"date_of_birth": "15/08/2015"}
        res = check_home_loan_consistency(data)
        age_chk = [r for r in res if r.rule_name == "applicant_adult"][0]
        assert age_chk.status == "FAILED"

    def test_form20_age_dob_mismatch_fails(self):
        data = {
            "age": 41,
            "dob": "15/08/2005",  # 2005 would make them ~21, not 41
        }
        res = check_form20_consistency(data)
        age_chk = [r for r in res if r.rule_name == "age_dob_consistency"][0]
        assert age_chk.status == "FAILED"
