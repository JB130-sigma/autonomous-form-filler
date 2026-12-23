"""
tests/services/test_llm_service.py
-----------------------------------
Tests for Item #1: Real LLM configuration, health checking, and unreachable fallback behavior:
- check_ollama_health() returns True on 200, False on connection error.
- local_infer_schema sets llm_available=False when Ollama is unreachable.
- schema_inference_agent adds visible ReviewFlag warning when llm_available=False.
"""

from unittest.mock import patch
import pytest
from app.services.llm_service import check_ollama_health, local_infer_schema
from app.agents.schema_inference_agent import schema_inference_agent
from app.graph.state import initial_state


def test_check_ollama_health_success():
    """Verify health check returns True on HTTP 200."""
    with patch("httpx.Client.get") as mock_get:
        mock_get.return_value.status_code = 200
        assert check_ollama_health() is True


def test_check_ollama_health_failure():
    """Verify health check returns False when server is down or errors."""
    with patch("httpx.Client.get") as mock_get:
        mock_get.side_effect = Exception("Connection refused")
        assert check_ollama_health() is False


def test_local_infer_schema_offline_sets_llm_unavailable():
    """When LLM is unreachable, schema must have llm_available=False and fallback warning."""
    with patch("app.services.llm_service._call_ollama", return_value=None), \
         patch("app.services.llm.get_llm_provider") as mock_p:
        mock_p.return_value.health_check.return_value = False
        schema = local_infer_schema("Application for Solar Rooftop connection")
        assert schema.llm_available is False
        assert "LLM Unavailable" in schema.reasoning


def test_schema_inference_agent_surfaces_warning_when_llm_unavailable():
    """When LLM is unavailable, schema_inference_agent must emit a ReviewFlag warning."""
    with patch("app.services.llm_service._call_ollama", return_value=None), \
         patch("app.services.llm.get_llm_provider") as mock_p, \
         patch("app.agents.schema_inference_agent.is_cloud_available", return_value=False):
        mock_p.return_value.health_check.return_value = False
        state = dict(initial_state("session-123", "form.pdf"))
        state["target_form_text"] = "Non-registry form text with Name and DOB"
        # Clear cache to force inference call
        with patch("app.agents.schema_inference_agent.load_inferred_schema", return_value=None):
            result = schema_inference_agent(state)

        assert result["llm_available"] is False
        flags = result["human_review_flags"]
        assert len(flags) > 0
        warning = flags[-1]
        assert "unreachable" in warning["message"].lower() or "offline" in warning["message"].lower()


def test_local_extract_fields_does_not_match_income_tax_as_employer():
    """'Inc' inside 'Income Tax Department' must not be extracted as employer_name."""
    from unittest.mock import MagicMock
    from app.services.llm_service import local_extract_fields

    pan_text = (
        "PERMANENT ACCOUNT NUMBER CARD\n"
        "Permanent Account Number: ABCDE1234F\n"
        "Name: Rohan Kumar Verma\n"
        "Date of Birth: 14/06/1990\n"
        "Income Tax Department\n"
    )
    salary_text = (
        "Nexbridge Software Solutions Pvt. Ltd.\n"
        "Designation: Senior Software Engineer\n"
        "Gross Monthly Income: Rs. 95,000\n"
    )
    mock_provider = MagicMock()
    mock_provider.health_check.return_value = False
    with patch("app.services.llm.get_llm_provider", return_value=mock_provider):
        pan_res = local_extract_fields(pan_text)
        sal_res = local_extract_fields(salary_text)

    assert "employer_name" not in pan_res
    assert sal_res.get("employer_name") == "Nexbridge Software Solutions Pvt. Ltd."
