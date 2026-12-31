"""
tests/agents/test_map_agent.py
--------------------------------
Isolated tests for real map_agent.
"""

from app.agents.map_agent import map_agent
from app.graph.state import initial_state


def state_ready_for_mapping() -> dict:
    s = dict(initial_state("test-session", "stub_form.pdf"))
    s["schema_source"] = "registry"
    s["form_schema"] = {
        "key_fields": ["applicant_name", "dob", "aadhaar_number", "pan_number"]
    }
    s["cumulative_fields"] = {
        "applicant_name": "Rajesh Sharma",
        "dob": "15/08/1985",
        "aadhaar_number": "123456789012",
        # pan_number is None/absent
    }
    return s


def test_map_agent_returns_mapped_fields():
    state = state_ready_for_mapping()
    result = map_agent(state)
    assert isinstance(result["mapped_fields"], dict)
    assert len(result["mapped_fields"]) > 0
    assert result["mapped_fields"]["applicant_name"] == "Rajesh Sharma"


def test_map_agent_manifest_has_schema_source():
    state = state_ready_for_mapping()
    result = map_agent(state)
    assert len(result["manifest"]) > 0
    for entry in result["manifest"]:
        src = entry.get("schema_source") if isinstance(entry, dict) else entry.schema_source
        assert src in ("registry", "inferred", "unknown")


def test_map_agent_null_fields_marked_needs_review():
    state = state_ready_for_mapping()
    result = map_agent(state)
    pan_entry = next((e for e in result["manifest"] if e["field_name"] == "pan_number"), None)
    assert pan_entry is not None
    assert pan_entry["value"] is None
    assert pan_entry["needs_review"] is True


def test_map_agent_appends_route_history():
    state = state_ready_for_mapping()
    result = map_agent(state)
    assert "map_agent" in result["route_history"]
