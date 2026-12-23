"""
tests/agents/test_translate_agent.py
--------------------------------------
Isolated tests for real translate_agent.
"""

from app.agents.translate_agent import translate_agent
from app.graph.state import initial_state


def state_needing_translation() -> dict:
    s = dict(initial_state("test-session", "target_form.pdf"))
    s["current_doc_index"] = 0
    s["cumulative_fields"] = {
        "applicant_name": "राजेश शर्मा",
        "city": "जयपुर",
        "_needs_translation_0": True,
    }
    return s


def test_translate_agent_normalizes_hindi_to_english():
    state = state_needing_translation()
    result = translate_agent(state)
    cum = result["cumulative_fields"]
    assert cum["applicant_name"] == "Rajesh Sharma"
    assert cum["city"] == "Jaipur"


def test_translate_agent_clears_translation_flag():
    state = state_needing_translation()
    result = translate_agent(state)
    assert result["cumulative_fields"].get("_needs_translation_0") is False


def test_translate_agent_appends_route_history():
    state = state_needing_translation()
    result = translate_agent(state)
    assert "translate_agent" in result["route_history"]


def test_translate_agent_no_error():
    state = state_needing_translation()
    result = translate_agent(state)
    assert result.get("error") is None
