"""
tests/agents/test_doc_classify_agent.py
-----------------------------------------
Isolated tests for real doc_classify_agent.
"""

from app.agents.doc_classify_agent import doc_classify_agent
from app.graph.state import initial_state
from tests.fixtures.sample_docs import (
    SAMPLE_AADHAAR_TEXT_BILINGUAL,
    SAMPLE_PAN_TEXT,
    SAMPLE_DISCHARGE_SUMMARY_TEXT,
)


def state_with_ocr(ocr_text: str, path: str = "doc.pdf") -> dict:
    s = dict(initial_state("test-session", "target.pdf"))
    s["supplied_docs"] = [
        {"path": path, "doc_type": None, "total_pages": 1, "pages_processed": [0]}
    ]
    s["current_doc_index"] = 0
    s["cumulative_fields"] = {
        "_ocr_0_page_0": {"raw_text": ocr_text, "confidence": 0.95}
    }
    return s


def test_doc_classify_identifies_aadhaar():
    state = state_with_ocr(SAMPLE_AADHAAR_TEXT_BILINGUAL, "doc_aadhaar.pdf")
    result = doc_classify_agent(state)
    assert result["supplied_docs"][0]["doc_type"] == "aadhaar"


def test_doc_classify_identifies_pan():
    state = state_with_ocr(SAMPLE_PAN_TEXT, "doc_pan.pdf")
    result = doc_classify_agent(state)
    assert result["supplied_docs"][0]["doc_type"] == "pan"


def test_doc_classify_identifies_discharge_summary():
    state = state_with_ocr(SAMPLE_DISCHARGE_SUMMARY_TEXT, "discharge.pdf")
    result = doc_classify_agent(state)
    assert result["supplied_docs"][0]["doc_type"] == "discharge_summary"


def test_doc_classify_no_doc_returns_error():
    s = dict(initial_state("s", "f.pdf"))
    result = doc_classify_agent(s)
    assert result.get("error") is not None


def test_doc_classify_appends_route_history():
    state = state_with_ocr(SAMPLE_PAN_TEXT)
    result = doc_classify_agent(state)
    assert "doc_classify_agent" in result["route_history"]
