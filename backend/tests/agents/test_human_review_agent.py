"""
tests/agents/test_human_review_agent.py
-----------------------------------------
Isolated tests for human_review_agent, including:
- Basic flag creation (legacy tests preserved)
- Guidance block integration (item #11): GuidanceBlock presence,
  term_help glossary lookups, action_hint content
"""

from app.agents.human_review_agent import human_review_agent
from app.graph.state import initial_state


def state_with_failed_validation() -> dict:
    s = dict(initial_state("test-session", "stub_form.pdf"))
    s["schema_source"] = "registry"
    s["supplied_docs"] = [{"path": "stub.pdf", "doc_type": "aadhaar", "total_pages": 1, "pages_processed": [0]}]
    s["validation_results"] = [
        {"field_name": "pan_number", "status": "failed", "reason": "PAN is missing.", "schema_source": "registry"}
    ]
    return s


# ── Legacy / preserved tests ─────────────────────────────────────────────────

def test_human_review_creates_flags():
    state = state_with_failed_validation()
    result = human_review_agent(state)
    assert len(result["human_review_flags"]) > 0


def test_human_review_flag_messages_are_actionable():
    state = state_with_failed_validation()
    result = human_review_agent(state)
    for flag in result["human_review_flags"]:
        msg = flag.get("message") if isinstance(flag, dict) else flag.message
        assert msg and len(msg) > 10, "Flag message must be substantive"


def test_human_review_increments_retry_count():
    state = state_with_failed_validation()
    state["retry_count"] = 2
    result = human_review_agent(state)
    assert result["retry_count"] == 3


def test_human_review_clears_error():
    state = state_with_failed_validation()
    state["error"] = "some transient error"
    result = human_review_agent(state)
    assert result.get("error") is None


def test_human_review_appends_route_history():
    state = state_with_failed_validation()
    result = human_review_agent(state)
    assert "human_review_agent" in result["route_history"]


# ── New tests: guidance block integration (item #11) ──────────────────────────

def test_flag_has_guidance_block_for_validation_failure():
    """Each failed-validation flag must carry a GuidanceBlock (not None)."""
    state = state_with_failed_validation()
    result = human_review_agent(state)
    flag = result["human_review_flags"][0]
    guidance = flag.get("guidance") if isinstance(flag, dict) else flag.guidance
    assert guidance is not None, "GuidanceBlock must be attached to validation failure flags"


def test_guidance_block_has_summary_and_action_hint():
    """GuidanceBlock.summary and .action_hint must be non-empty strings."""
    state = state_with_failed_validation()
    result = human_review_agent(state)
    flag = result["human_review_flags"][0]
    guidance = flag["guidance"] if isinstance(flag, dict) else flag.guidance
    assert isinstance(guidance, dict) or hasattr(guidance, "summary")
    summary = guidance.get("summary", "") if isinstance(guidance, dict) else guidance.summary
    action_hint = guidance.get("action_hint", "") if isinstance(guidance, dict) else guidance.action_hint
    assert len(summary) > 5, "GuidanceBlock.summary must be descriptive"
    assert len(action_hint) > 5, "GuidanceBlock.action_hint must tell user what to do"


def test_guidance_term_help_populated_for_known_terms():
    """When the field label contains a glossary term (e.g. 'PAN'), term_help must be set."""
    s = dict(initial_state("session-glossary", "form.pdf"))
    s["schema_source"] = "registry"
    s["supplied_docs"] = [{"path": "doc.pdf", "doc_type": "pan", "total_pages": 1, "pages_processed": [0]}]
    s["validation_results"] = [
        {
            "field_name": "PAN Number",  # Label contains "PAN" — a glossary term
            "status": "failed",
            "reason": "PAN format is invalid.",
            "schema_source": "registry",
        }
    ]
    result = human_review_agent(s)
    flag = result["human_review_flags"][0]
    guidance = flag["guidance"] if isinstance(flag, dict) else flag.guidance
    assert guidance is not None
    term_help = guidance.get("term_help", "") if isinstance(guidance, dict) else guidance.term_help
    assert "PAN" in term_help.upper(), (
        "term_help must include a glossary entry for 'PAN' when it appears in the field label"
    )


def test_guidance_term_help_empty_for_unknown_terms():
    """When no glossary terms appear in the label, term_help should be empty."""
    s = dict(initial_state("session-unknown", "form.pdf"))
    s["schema_source"] = "registry"
    s["supplied_docs"] = [{"path": "doc.pdf", "doc_type": "other", "total_pages": 1, "pages_processed": [0]}]
    s["validation_results"] = [
        {
            "field_name": "Applicant Full Name",  # No glossary term here
            "status": "failed",
            "reason": "Name is missing.",
        }
    ]
    result = human_review_agent(s)
    flag = result["human_review_flags"][0]
    guidance = flag["guidance"] if isinstance(flag, dict) else flag.guidance
    assert guidance is not None
    term_help = guidance.get("term_help", "") if isinstance(guidance, dict) else guidance.term_help
    assert term_help == "", (
        "term_help must be empty when no glossary-known terms appear in the label"
    )


def test_non_field_flags_have_no_guidance():
    """Error-state and no-docs flags must have guidance=None (not a GuidanceBlock)."""
    s = dict(initial_state("session-error", "form.pdf"))
    s["schema_source"] = "unknown"
    s["error"] = "Pipeline crashed unexpectedly."
    s["validation_results"] = []
    s["supplied_docs"] = []
    s["required_docs"] = [{"doc_type": "aadhaar", "display_name": "Aadhaar Card"}]
    result = human_review_agent(s)
    flag = result["human_review_flags"][0]
    guidance = flag.get("guidance") if isinstance(flag, dict) else flag.guidance
    assert guidance is None, "Non-field flags (error/missing-docs) must have guidance=None"
