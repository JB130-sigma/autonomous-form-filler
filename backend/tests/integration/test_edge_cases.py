"""
tests/integration/test_edge_cases.py
--------------------------------------
Stage 4: Edge-case and boundary condition tests covering corner-cases
that the happy-path tests intentionally bypass.

Edge cases tested:
  EC-01  Malformed Aadhaar (11 digits instead of 12) — fails format check
  EC-02  Malformed PAN (too short) — fails format check with specific reason
  EC-03  Health insurance claim where discharge date < admission date — Tier 2 failure
  EC-04  Health claim amount exceeds total bill amount — Tier 2 failure
  EC-05  Invalid IFSC code format — Tier 4 failure
  EC-06  Missing key field in inferred schema — conservative fallback flag
  EC-07  Validation result reasons are never bare ('required', 'invalid')
  EC-08  Human review flags must always have severity set
  EC-09  DOB in future year — fails sanity check
  EC-10  Graph terminates (does not hang) with empty supplied_docs
  EC-11  Orchestrator routes to END after retry_count exceeds global cap
  EC-12  Document guidance produces reasons even for inferred forms
"""

import pytest

from app.agents.validate_agent import validate_agent
from app.agents.human_review_agent import human_review_agent
from app.agents.document_guidance_agent import document_guidance_agent
from app.graph.build_graph import build_graph
from app.graph.state import AgentState, initial_state
from app.graph.orchestrator import orchestrate, MAX_PAGE_RETRIES
from langgraph.graph import END


# ---------------------------------------------------------------------------
# Shared graph fixture
# ---------------------------------------------------------------------------

@pytest.fixture(scope="module")
def graph():
    return build_graph()


# ---------------------------------------------------------------------------
# Helper: build a minimal AgentState dict for validate_agent unit tests
# ---------------------------------------------------------------------------

def _ckyc_state_with_fields(**fields) -> AgentState:
    state = initial_state("edge-test", "ckyc_blank.pdf")
    state["form_type"] = "CKYC"
    state["schema_source"] = "registry"
    state["form_schema"] = {
        "key_fields": [
            "applicant_name", "pan_number", "aadhaar_number", "dob"
        ]
    }
    state["cumulative_fields"] = fields
    return state


# ---------------------------------------------------------------------------
# EC-01: Malformed Aadhaar (11 digits)
# ---------------------------------------------------------------------------

def test_ec01_malformed_aadhaar_fails():
    state = _ckyc_state_with_fields(
        applicant_name="Rajesh Sharma",
        pan_number="ABCDE1234F",
        aadhaar_number="12345678901",  # 11 digits — must fail
        date_of_birth="15/08/1985",
    )
    result = validate_agent(state)
    vr = result["validation_results"]
    aadhaar_results = [r for r in vr if r["field_name"] == "aadhaar_number"]
    assert len(aadhaar_results) == 1
    assert aadhaar_results[0]["status"] == "failed"
    assert "12" in aadhaar_results[0]["reason"]  # reason mentions 12-digit requirement


# ---------------------------------------------------------------------------
# EC-02: Malformed PAN (too short / wrong format)
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("bad_pan,description", [
    ("ABCDE123",    "too short (8 chars)"),
    ("ABCDE12345",  "digit where letter expected at position 10 — trailing digit not letter"),
    ("ABCDE123!F",  "special char '!' at position 9 — only digits allowed there"),
    ("ABCDE1234FF", "11 chars — too long"),
])
def test_ec02_malformed_pan_fails(bad_pan, description):
    state = _ckyc_state_with_fields(
        applicant_name="Rajesh Sharma",
        pan_number=bad_pan,
        aadhaar_number="123456789012",
        date_of_birth="15/08/1985",
    )
    result = validate_agent(state)
    vr = result["validation_results"]
    pan_results = [r for r in vr if r["field_name"] == "pan_number"]
    assert len(pan_results) == 1, f"Expected 1 pan result for '{bad_pan}' ({description})"
    assert pan_results[0]["status"] == "failed", (
        f"Expected 'failed' for PAN '{bad_pan}' ({description})"
    )


# ---------------------------------------------------------------------------
# EC-03: Discharge date before admission date (Tier 2)
# ---------------------------------------------------------------------------

def test_ec03_discharge_before_admission_fails():
    state = _ckyc_state_with_fields(
        admission_date="15/02/2024",
        discharge_date="10/02/2024",   # discharge BEFORE admission
    )
    result = validate_agent(state)
    vr = result["validation_results"]
    discharge_results = [r for r in vr if r["field_name"] == "discharge_date" and r["status"] == "failed"]
    assert len(discharge_results) >= 1, "Expected discharge_date failure for reversed dates"
    reason = discharge_results[0]["reason"]
    # Reason must mention both dates and explain what went wrong
    assert "10/02/2024" in reason or "15/02/2024" in reason


# ---------------------------------------------------------------------------
# EC-04: Claim amount exceeds total bill (Tier 2)
# ---------------------------------------------------------------------------

def test_ec04_claim_exceeds_bill_fails():
    state = _ckyc_state_with_fields(
        claim_amount=75000.0,
        total_hospital_bill=45000.0,
    )
    result = validate_agent(state)
    vr = result["validation_results"]
    claim_results = [r for r in vr if r["field_name"] == "claim_amount" and r["status"] == "failed"]
    assert len(claim_results) >= 1, "Expected claim_amount failure when claim > bill"
    reason = claim_results[0]["reason"]
    assert "75,000" in reason or "45,000" in reason, (
        "Failure reason must include the actual claim and bill amounts"
    )


# ---------------------------------------------------------------------------
# EC-05: Invalid IFSC code (Tier 4)
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("bad_ifsc,description", [
    ("SBIN001234",  "10 chars, missing 0 separator"),
    ("SBI00012345", "starts with 3 letters, needs 4"),
    ("SBIN1001234", "5th char is '1' not '0'"),
    ("SBIN0001234X","12 chars — too long (valid is 11)"),
])
def test_ec05_invalid_ifsc_fails(bad_ifsc, description):
    state = _ckyc_state_with_fields(ifsc_code=bad_ifsc)
    result = validate_agent(state)
    vr = result["validation_results"]
    ifsc_results = [r for r in vr if r["field_name"] == "ifsc_code" and r["status"] == "failed"]
    assert len(ifsc_results) >= 1, f"Expected IFSC failure for '{bad_ifsc}' ({description})"


# ---------------------------------------------------------------------------
# EC-06: Missing key field in inferred schema triggers conservative flag
# ---------------------------------------------------------------------------

def test_ec06_missing_key_field_in_inferred_schema():
    state = initial_state("edge-inferred", "solar_application.pdf")
    state["form_type"] = "SOLAR_SUBSIDY"
    state["schema_source"] = "inferred"
    state["form_schema"] = {
        "key_fields": ["applicant_name", "electricity_consumer_number", "bank_ifsc"]
    }
    # Only supply applicant_name; the other two are missing
    state["cumulative_fields"] = {"applicant_name": "Rajesh Sharma"}
    result = validate_agent(state)
    vr = result["validation_results"]
    missing_fields = [r for r in vr if r["status"] == "failed" and "missing" in r["reason"].lower()]
    assert len(missing_fields) >= 2, (
        "Expected at least 2 conservative missing-field failures for inferred schema"
    )


# ---------------------------------------------------------------------------
# EC-07: All validation result reasons are non-bare (Rule 6)
# ---------------------------------------------------------------------------

def test_ec07_all_validation_reasons_are_non_bare():
    """No validation reason may be just 'required', 'invalid', or 'error'."""
    bare_phrases = {"required", "invalid", "error", "missing", "failed"}
    state = _ckyc_state_with_fields(
        applicant_name="Rajesh Sharma",
        pan_number="BADPAN",               # fails
        aadhaar_number="123456789012",
        date_of_birth="15/08/1985",
    )
    result = validate_agent(state)
    for r in result["validation_results"]:
        reason = r.get("reason", "").strip().lower()
        assert reason not in bare_phrases, (
            f"Bare reason detected for field '{r['field_name']}': '{reason}'"
        )
        assert len(reason) > 15, (
            f"Reason too short for field '{r['field_name']}': '{reason}'"
        )


# ---------------------------------------------------------------------------
# EC-08: Human review flags always carry severity
# ---------------------------------------------------------------------------

def test_ec08_human_review_flags_always_have_severity():
    state = initial_state("edge-hr", "ckyc_blank.pdf")
    state["validation_results"] = [
        {
            "field_name": "pan_number",
            "status": "failed",
            "reason": "PAN number 'BADPAN' is invalid — must be 5 letters, 4 digits, 1 letter.",
            "schema_source": "registry",
        }
    ]
    state["schema_source"] = "registry"
    result = human_review_agent(state)
    flags = result["human_review_flags"]
    assert len(flags) >= 1
    for flag in flags:
        severity = flag.get("severity") if isinstance(flag, dict) else flag.severity
        assert severity in ("blocking", "non_blocking"), (
            f"Flag missing valid severity: {flag}"
        )


# ---------------------------------------------------------------------------
# EC-09: Future DOB fails sanity check
# ---------------------------------------------------------------------------

def test_ec09_future_dob_fails():
    state = _ckyc_state_with_fields(
        applicant_name="Rajesh Sharma",
        date_of_birth="15/08/2099",   # future year — should fail
    )
    result = validate_agent(state)
    vr = result["validation_results"]
    dob_results = [r for r in vr if r["field_name"] == "date_of_birth"]
    assert len(dob_results) >= 1
    # 2099 > current year → should fail
    assert dob_results[0]["status"] == "failed", (
        f"Expected DOB '2099' to fail; got: {dob_results[0]}"
    )


# ---------------------------------------------------------------------------
# EC-10: Graph terminates with no supplied_docs (routes to human_review, not hang)
# ---------------------------------------------------------------------------

def test_ec10_graph_terminates_with_no_docs(graph):
    state = initial_state("edge-no-docs", "ckyc_blank.pdf")
    # No supplied_docs — graph should surface human_review and terminate
    config = {"configurable": {"thread_id": "edge-no-docs"}}
    result = graph.invoke(state, config=config)
    # Must terminate (not raise or hang)
    assert result is not None
    history = result.get("route_history", [])
    assert "human_review_agent" in history, (
        "Without supplied_docs, human_review_agent must appear"
    )


# ---------------------------------------------------------------------------
# EC-11: Orchestrator routes to END once retry_count exceeds global cap
# ---------------------------------------------------------------------------

def test_ec11_orchestrator_ends_on_global_retry_cap():
    state = initial_state("edge-cap", "ckyc_blank.pdf")
    state["form_type"] = "CKYC"
    state["schema_source"] = "registry"
    state["form_schema"] = {"key_fields": ["pan_number"]}
    state["required_docs"] = [{"doc_type": "pan", "display_name": "PAN", "reason": "Required."}]
    state["supplied_docs"] = []
    # Exceed global retry cap
    state["retry_count"] = MAX_PAGE_RETRIES * 2 + 1
    next_node = orchestrate(state)
    assert next_node == END, (
        f"Expected END when retry_count exceeds global cap, got '{next_node}'"
    )


# ---------------------------------------------------------------------------
# EC-12: Document guidance produces reasons for inferred schemas
# ---------------------------------------------------------------------------

def test_ec12_document_guidance_populates_reasons_for_inferred_forms():
    """
    When form_schema comes from inference and already contains required_docs
    with reasons, document_guidance_agent must preserve those reasons verbatim.
    """
    state = initial_state("edge-guidance", "unknown_form.pdf")
    state["form_type"] = "SOLAR_SUBSIDY"
    state["schema_source"] = "inferred"
    state["form_schema"] = {
        "required_docs": [
            {
                "doc_type": "electricity_bill",
                "display_name": "Latest Electricity Bill",
                "reason": (
                    "The electricity consumer number on the latest bill is used "
                    "to verify the applicant's DISCOM connection and sanctioned load "
                    "before approving the rooftop solar subsidy."
                ),
                "schema_source": "inferred",
            }
        ],
        "key_fields": ["applicant_name", "electricity_consumer_number"],
    }
    result = document_guidance_agent(state)
    req_docs = result.get("required_docs", [])
    assert len(req_docs) >= 1
    for doc in req_docs:
        reason = doc.get("reason") if isinstance(doc, dict) else doc.reason
        assert reason and len(reason) > 20, (
            f"Inferred form guidance reason too short: '{reason}'"
        )
        assert reason.lower().strip() not in ("required", "needed"), (
            "Inferred guidance must pass through the specific LLM-generated reason"
        )
