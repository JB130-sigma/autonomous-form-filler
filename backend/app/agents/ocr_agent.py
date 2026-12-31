"""
agents/ocr_agent.py
--------------------
Runs OCR on a single page of a supporting document using ocr_service.

AGENT_RULES compliance:
  - Rule 1: Offline-first. Never makes external network calls.
  - Rule 7: Processes strictly ONE page per call — never the whole document.
  - Rule 4: One file, one responsibility (OCR only).
"""

from __future__ import annotations

from app.graph.state import AgentState
from app.schemas.agent_io import OCRPageResult
from app.services.ocr_service import ocr_page


def ocr_agent(state: AgentState) -> dict:
    """
    OCRs the current page of the current document.
    Advances current_page by 1 and merges OCR result into state.
    """
    route_history = list(state.get("route_history", []))
    route_history.append("ocr_agent")

    supplied_docs     = state.get("supplied_docs", [])
    current_doc_index = state.get("current_doc_index", 0)
    current_page      = state.get("current_page", 0)
    cumulative_fields = dict(state.get("cumulative_fields", {}))
    low_confidence_pages = list(state.get("low_confidence_pages", []))

    if not supplied_docs or current_doc_index >= len(supplied_docs):
        return {
            "error": "ocr_agent: no supplied document to process",
            "route_history": route_history,
        }

    current_doc = supplied_docs[current_doc_index]
    doc_path    = current_doc.get("path", "stub_doc.pdf") if isinstance(current_doc, dict) else current_doc.path
    page_number = current_page

    # Check if mock text was explicitly provided in doc for tests
    mock_text = current_doc.get("mock_text") if isinstance(current_doc, dict) else getattr(current_doc, "mock_text", None)
    if mock_text:
        ocr_result = OCRPageResult(
            doc_path=doc_path,
            page_number=page_number,
            raw_text=mock_text,
            confidence=0.95,
            bboxes=[],
            language_detected="en",
        )
    else:
        # Call the real single-page OCR service
        ocr_result = ocr_page(doc_path=doc_path, page_number=page_number)

    # Track low confidence pages (< 0.70 threshold)
    if ocr_result.confidence < 0.70:
        low_confidence_pages.append(f"{doc_path}:page_{page_number}")

    # Store raw OCR result keyed by doc and page
    ocr_key = f"_ocr_{current_doc_index}_page_{page_number}"
    cumulative_fields[ocr_key] = ocr_result.model_dump()

    # Mark this page as processed in supplied_docs
    updated_docs = []
    for i, doc in enumerate(supplied_docs):
        if isinstance(doc, dict):
            d = dict(doc)
        else:
            d = doc.model_dump()
        if i == current_doc_index:
            pages = list(d.get("pages_processed", []))
            if page_number not in pages:
                pages.append(page_number)
            d["pages_processed"] = pages
        updated_docs.append(d)

    return {
        "current_page":         current_page + 1,
        "cumulative_fields":    cumulative_fields,
        "supplied_docs":        updated_docs,
        "low_confidence_pages": low_confidence_pages,
        "route_history":        route_history,
        "error":                None,
    }
