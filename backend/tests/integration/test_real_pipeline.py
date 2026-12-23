"""
tests/integration/test_real_pipeline.py
----------------------------------------
Stage 2 End-to-End Integration Tests:
1. Complete real multi-document pipeline (Aadhaar + PAN) through OCR, classification,
   extraction, Devanagari translation, validation, and field mapping to manifest.
2. Unknown form pipeline demonstrating Dynamic Schema Inference, sensible checklist
   generation with explicit reasons, and schema_source="inferred" tracking.
"""

import pytest
from app.graph.build_graph import build_graph
from app.graph.state import initial_state
from tests.fixtures.sample_docs import (
    SAMPLE_AADHAAR_TEXT_BILINGUAL,
    SAMPLE_PAN_TEXT,
    SAMPLE_UNKNOWN_FORM_SOLAR,
)


@pytest.fixture(scope="module")
def graph():
    return build_graph()


def test_full_pipeline_with_real_documents(graph):
    """
    Test end-to-end pipeline with complete documents:
    - Form matches CKYC (Tier 1)
    - Doc 1: Aadhaar (bilingual, triggers translation)
    - Doc 2: PAN (valid format)
    - Passes all validation checks
    - Field mapping runs and builds manifest
    """
    state = initial_state("real-doc-session", "ckyc_blank.pdf")
    state["supplied_docs"] = [
        {
            "path": "sample_aadhaar.pdf",
            "doc_type": None,
            "total_pages": 1,
            "pages_processed": [],
            "mock_text": SAMPLE_AADHAAR_TEXT_BILINGUAL,
        },
        {
            "path": "sample_pan.pdf",
            "doc_type": None,
            "total_pages": 1,
            "pages_processed": [],
            "mock_text": SAMPLE_PAN_TEXT,
        },
    ]
    state["total_pages"] = 2

    config = {"configurable": {"thread_id": "real-doc-session"}}
    result = graph.invoke(state, config=config)

    history = result.get("route_history", [])
    print("\nFull Pipeline Route History:", history)

    # Verify key agents executed
    assert "form_type_agent" in history
    assert "document_guidance_agent" in history
    assert "ocr_agent" in history
    assert "doc_classify_agent" in history
    assert "extract_agent" in history
    assert "translate_agent" in history
    assert "validate_agent" in history
    assert "map_agent" in history

    # Check extracted values
    cum = result.get("cumulative_fields", {})
    assert cum.get("applicant_name", "").upper() == "RAJESH SHARMA"
    assert cum.get("pan_number") == "ABCDE1234F"
    assert cum.get("aadhaar_number") == "123456789012"

    # Check validation passed
    vr = result.get("validation_results", [])
    failed = [r for r in vr if (isinstance(r, dict) and r.get("status") == "failed")]
    assert len(failed) == 0, f"Expected all validation checks to pass, got: {failed}"

    # Check manifest
    manifest = result.get("manifest", [])
    assert len(manifest) >= 3
    for entry in manifest:
        assert entry["schema_source"] == "registry"


def test_unknown_form_schema_inference_pipeline(graph):
    """
    Test Day 2.5: A form NOT in the registry:
    - Falls through to schema_inference_agent
    - Produces a sensible checklist with explicit reasons
    - Schema source is marked 'inferred'
    """
    state = initial_state("unknown-form-session", "solar_application.pdf")
    state["target_form_text"] = SAMPLE_UNKNOWN_FORM_SOLAR
    # Form type is unknown, not matched in registry
    state["form_type"] = "UNKNOWN"
    state["schema_source"] = "inferred"

    config = {"configurable": {"thread_id": "unknown-form-session"}}
    result = graph.invoke(state, config=config)

    history = result.get("route_history", [])
    assert "schema_inference_agent" in history
    assert result.get("schema_source") == "inferred"

    # Check generated checklist
    req_docs = result.get("required_docs", [])
    assert len(req_docs) >= 2
    for doc in req_docs:
        reason = doc.get("reason") if isinstance(doc, dict) else doc.reason
        assert reason and len(reason) > 10
        assert reason.lower() != "required"
