"""
tests/agents/test_schema_inference_agent.py
--------------------------------------------
Isolated tests for real schema_inference_agent.
"""

from app.agents.schema_inference_agent import schema_inference_agent
from app.graph.state import initial_state
from tests.fixtures.sample_docs import SAMPLE_UNKNOWN_FORM_SOLAR


def base_state(form_text: str = None) -> dict:
    s = dict(initial_state("test-session", "unknown_form.pdf"))
    s["form_type"] = "UNKNOWN"
    s["schema_source"] = "inferred"
    if form_text:
        s["target_form_text"] = form_text
    return s


def test_schema_inference_returns_inferred_source():
    result = schema_inference_agent(base_state())
    assert result["schema_source"] == "inferred"


def test_schema_inference_confidence_range():
    result = schema_inference_agent(base_state())
    assert 0.0 <= result["inference_confidence"] <= 1.0


def test_schema_inference_required_docs_have_reasons():
    result = schema_inference_agent(base_state())
    for doc in result["required_docs"]:
        reason = doc.reason if hasattr(doc, "reason") else doc.get("reason", "")
        assert reason, "Every required doc must have a non-empty reason"
        assert reason != "required", "Reason must not be the bare word 'required'"


def test_schema_inference_infers_solar_subsidy_form():
    state = base_state(form_text=SAMPLE_UNKNOWN_FORM_SOLAR)
    result = schema_inference_agent(state)
    assert result["schema_source"] == "inferred"
    schema = result["form_schema"]
    assert "Solar" in schema["form_name"] or "Surya" in schema["form_name"]
    doc_types = [d.get("doc_type") for d in result["required_docs"]]
    assert "electricity_bill" in doc_types or "aadhaar" in doc_types


def test_schema_inference_caches_in_schema_store():
    state1 = base_state(form_text="Custom Scheme Form with ID and Income proof required.")
    res1 = schema_inference_agent(state1)
    state2 = base_state(form_text="Custom Scheme Form with ID and Income proof required.")
    res2 = schema_inference_agent(state2)
    assert res1["form_schema"]["form_name"] == res2["form_schema"]["form_name"]


def test_schema_inference_appends_route_history():
    state = base_state()
    state["route_history"] = ["orchestrator", "form_type_agent", "orchestrator"]
    result = schema_inference_agent(state)
    assert "schema_inference_agent" in result["route_history"]
