"""
tests/agents/test_ocr_agent.py
--------------------------------
Isolated tests for real ocr_agent.
"""

from app.agents.ocr_agent import ocr_agent
from app.graph.state import initial_state
from tests.fixtures.sample_docs import SAMPLE_AADHAAR_TEXT_BILINGUAL


def state_with_doc(mock_text: str = None) -> dict:
    s = dict(initial_state("test-session", "stub_form.pdf"))
    doc_info = {
        "path": "sample_aadhaar.pdf",
        "doc_type": None,
        "total_pages": 1,
        "pages_processed": [],
    }
    if mock_text:
        doc_info["mock_text"] = mock_text

    s["supplied_docs"] = [doc_info]
    s["total_pages"] = 1
    s["current_doc_index"] = 0
    s["current_page"] = 0
    return s


def test_ocr_agent_processes_single_page_with_text():
    state = state_with_doc(mock_text=SAMPLE_AADHAAR_TEXT_BILINGUAL)
    result = ocr_agent(state)
    ocr_key = "_ocr_0_page_0"
    assert ocr_key in result["cumulative_fields"]
    assert "Rajesh Sharma" in result["cumulative_fields"][ocr_key]["raw_text"]
    assert result["cumulative_fields"][ocr_key]["confidence"] >= 0.70


def test_ocr_agent_advances_current_page():
    state = state_with_doc()
    result = ocr_agent(state)
    assert result["current_page"] == 1


def test_ocr_agent_marks_page_processed():
    state = state_with_doc()
    result = ocr_agent(state)
    updated_doc = result["supplied_docs"][0]
    pages = updated_doc.get("pages_processed", [])
    assert 0 in pages


def test_ocr_agent_no_doc_returns_error():
    state = dict(initial_state("s", "f.pdf"))
    result = ocr_agent(state)
    assert result.get("error") is not None


def test_ocr_agent_appends_route_history():
    state = state_with_doc()
    result = ocr_agent(state)
    assert "ocr_agent" in result["route_history"]
