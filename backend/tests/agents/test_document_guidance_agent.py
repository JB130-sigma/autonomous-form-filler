"""
tests/agents/test_document_guidance_agent.py
---------------------------------------------
Isolated tests for document_guidance_agent stub.
"""

from app.agents.document_guidance_agent import document_guidance_agent
from app.agents.form_type_agent import form_type_agent
from app.graph.state import initial_state


def ckyc_state() -> dict:
    """State after form_type_agent has run (CKYC match)."""
    s = dict(initial_state("test-session", "stub_form.pdf"))
    s.update(form_type_agent(s))
    return s


def test_document_guidance_populates_required_docs():
    state = ckyc_state()
    result = document_guidance_agent(state)
    docs = result["required_docs"]
    assert len(docs) >= 1


def test_document_guidance_all_docs_have_reasons():
    state = ckyc_state()
    result = document_guidance_agent(state)
    for doc in result["required_docs"]:
        reason = doc.reason if hasattr(doc, "reason") else doc.get("reason", "")
        assert reason and reason.strip()
        assert "required" != reason.strip().lower(), "Must not be bare 'required'"


def test_document_guidance_is_idempotent():
    """If required_docs already set, should return them unchanged."""
    state = ckyc_state()
    first  = document_guidance_agent(state)
    state["required_docs"] = first["required_docs"]
    second = document_guidance_agent(state)
    assert len(second["required_docs"]) == len(first["required_docs"])


def test_document_guidance_appends_route_history():
    state = ckyc_state()
    state["route_history"] = ["orchestrator", "form_type_agent", "orchestrator"]
    result = document_guidance_agent(state)
    assert "document_guidance_agent" in result["route_history"]
