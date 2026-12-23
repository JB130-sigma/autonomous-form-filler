"""
tests/agents/test_form_type_agent.py
-------------------------------------
Isolated test for form_type_agent.
No graph boot required — call the function directly with a fixture dict.
"""

import pytest
from app.agents.form_type_agent import form_type_agent
from app.graph.state import initial_state


def base_state() -> dict:
    return dict(initial_state("test-session", "stub_form.pdf"))


def test_form_type_agent_returns_registry_match():
    """Stub always matches CKYC — verify state update structure."""
    state = base_state()
    result = form_type_agent(state)

    assert result["form_type"] == "CKYC"
    assert result["schema_source"] == "registry"
    assert result["complexity_tier"] == 1
    assert isinstance(result["form_schema"], dict)
    assert result["form_schema"]["key_fields"]  # non-empty
    assert "form_type_agent" in result["route_history"]
    assert result["error"] is None


def test_form_type_agent_appends_route_history():
    state = base_state()
    state["route_history"] = ["orchestrator"]
    result = form_type_agent(state)
    assert result["route_history"] == ["orchestrator", "form_type_agent"]


def test_form_type_agent_sets_inference_confidence_1_for_registry():
    state = base_state()
    result = form_type_agent(state)
    assert result["inference_confidence"] == 1.0
