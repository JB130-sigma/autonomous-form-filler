"""
tests/agents/test_extract_agent.py
------------------------------------
Isolated tests for real extract_agent.
"""

from app.agents.extract_agent import extract_agent
from app.graph.state import initial_state
from tests.fixtures.sample_docs import (
    SAMPLE_AADHAAR_TEXT_BILINGUAL,
    SAMPLE_PAN_TEXT,
    SAMPLE_DISCHARGE_SUMMARY_TEXT,
)


def state_ready_for_extraction(ocr_text: str = SAMPLE_AADHAAR_TEXT_BILINGUAL) -> dict:
    s = dict(initial_state("test-session", "target_form.pdf"))
    s["supplied_docs"] = [
        {"path": "aadhaar.pdf", "doc_type": "aadhaar", "total_pages": 1, "pages_processed": [0]}
    ]
    s["current_doc_index"] = 0
    s["cumulative_fields"] = {"_ocr_0_page_0": {"raw_text": ocr_text}}
    return s


def test_extract_agent_extracts_aadhaar_and_dob():
    state = state_ready_for_extraction(SAMPLE_AADHAAR_TEXT_BILINGUAL)
    result = extract_agent(state)
    cum = result["cumulative_fields"]
    assert cum.get("aadhaar_number") == "123456789012"
    assert "15/08/1985" in str(cum.get("date_of_birth"))
    assert "Rajesh Sharma" in str(cum.get("applicant_name"))


def test_extract_agent_detects_translation_need_for_devanagari():
    state = state_ready_for_extraction(SAMPLE_AADHAAR_TEXT_BILINGUAL)
    result = extract_agent(state)
    assert result["cumulative_fields"].get("_needs_translation_0") is True


def test_extract_agent_extracts_pan_number():
    state = state_ready_for_extraction(SAMPLE_PAN_TEXT)
    result = extract_agent(state)
    assert result["cumulative_fields"].get("pan_number") == "ABCDE1234F"


def test_extract_agent_extracts_hospital_summary_fields():
    state = state_ready_for_extraction(SAMPLE_DISCHARGE_SUMMARY_TEXT)
    result = extract_agent(state)
    cum = result["cumulative_fields"]
    assert cum.get("admission_date") == "10/01/2024"
    assert cum.get("discharge_date") == "14/01/2024"
    assert cum.get("claim_amount") == 45000.0


def test_extract_agent_marks_extraction_done():
    state = state_ready_for_extraction()
    result = extract_agent(state)
    assert result["cumulative_fields"].get("_extracted_0") is True


def test_extract_agent_advances_doc_index():
    state = state_ready_for_extraction(SAMPLE_PAN_TEXT)
    result = extract_agent(state)
    assert result["current_doc_index"] == 1


def test_extract_agent_resets_page_counter():
    state = state_ready_for_extraction()
    state["current_page"] = 5
    result = extract_agent(state)
    assert result["current_page"] == 0


def test_extract_agent_no_doc_returns_error():
    s = dict(initial_state("s", "f.pdf"))
    result = extract_agent(s)
    assert result.get("error") is not None
