"""
tests/agents/test_validate_agent.py
-------------------------------------
Isolated tests for real validate_agent.
"""

from app.agents.validate_agent import validate_agent
from app.graph.state import initial_state


def state_ready_for_validation() -> dict:
    s = dict(initial_state("test-session", "stub_form.pdf"))
    s["schema_source"] = "registry"
    s["form_schema"] = {"key_fields": ["applicant_name", "aadhaar_number", "pan_number"]}
    s["cumulative_fields"] = {
        "applicant_name": "Rajesh Sharma",
        "aadhaar_number": "123456789012",
        # pan_number deliberately absent → should fail validation
    }
    return s


def test_validate_agent_returns_results():
    state = state_ready_for_validation()
    result = validate_agent(state)
    assert len(result["validation_results"]) > 0


def test_validate_agent_has_at_least_one_failure():
    state = state_ready_for_validation()
    result = validate_agent(state)
    statuses = [r.get("status") if isinstance(r, dict) else r.status
                for r in result["validation_results"]]
    assert "failed" in statuses


def test_validate_agent_all_reasons_non_empty():
    state = state_ready_for_validation()
    result = validate_agent(state)
    for r in result["validation_results"]:
        reason = r.get("reason") if isinstance(r, dict) else r.reason
        assert reason and reason.strip()
        assert reason.strip().lower() not in ("invalid", "required", "failed")


def test_validate_agent_health_claim_chronological_failure():
    state = dict(initial_state("test-session", "health_claim.pdf"))
    state["tier"] = 2
    state["cumulative_fields"] = {
        "applicant_name": "Rajesh Sharma",
        "admission_date": "15/01/2024",
        "discharge_date": "10/01/2024",  # earlier than admission
    }
    result = validate_agent(state)
    dis_res = next((r for r in result["validation_results"] if r["field_name"] == "discharge_date"), None)
    assert dis_res is not None
    assert dis_res["status"] == "failed"
    assert "cannot be earlier" in dis_res["reason"].lower()


def test_validate_agent_health_claim_amount_exceeded_failure():
    state = dict(initial_state("test-session", "health_claim.pdf"))
    state["tier"] = 2
    state["cumulative_fields"] = {
        "applicant_name": "Rajesh Sharma",
        "claim_amount": 75000.0,
        "total_hospital_bill": 50000.0,  # claim exceeds bill
    }
    result = validate_agent(state)
    amt_res = next((r for r in result["validation_results"] if r["field_name"] == "claim_amount"), None)
    assert amt_res is not None
    assert amt_res["status"] == "failed"
    assert "exceeds total billed amount" in amt_res["reason"].lower()


def test_validate_agent_appends_route_history():
    state = state_ready_for_validation()
    result = validate_agent(state)
    assert "validate_agent" in result["route_history"]
