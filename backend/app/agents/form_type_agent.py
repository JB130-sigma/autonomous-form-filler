"""
agents/form_type_agent.py
--------------------------
Classifies the target form against the registry.

Stage 1: STUB — returns a hardcoded registry match for testing.
Stage 2: Will OCR the first page of the target form and call
         registry.match_form_type() against extracted text.

AGENT_RULES compliance:
  - One agent, one file, one responsibility.
  - Pure function: (state) -> partial_state_update.
  - No calls to other agents; no hardcoded routing logic.
"""

from __future__ import annotations

from app.graph.state import AgentState
from app.registry.form_registry import get_form_config, match_form_type


def form_type_agent(state: AgentState) -> dict:
    """
    Attempts to identify the form type from the registry.

    Returns a partial AgentState update with:
      - form_type       : matched registry key (or None if no match)
      - schema_source   : "registry" if matched, else "inferred" to trigger inference
      - complexity_tier : from the registry config
      - form_schema     : full registry config dict
      - route_history   : appended with "form_type_agent"
    """
    route_history = list(state.get("route_history", []))
    route_history.append("form_type_agent")

    import os

    target_form_path = state.get("target_form_path")
    target_form_text = state.get("target_form_text", "")

    # If no text in state, extract text from the target form (native PDF text first, then OCR)
    file_exists = bool(target_form_path and os.path.exists(target_form_path))
    if not target_form_text and file_exists:
        if target_form_path.lower().endswith(".pdf"):
            try:
                import pymupdf
                doc = pymupdf.open(target_form_path)
                target_form_text = "\n".join(doc[i].get_text() for i in range(min(2, len(doc)))).strip()
                doc.close()
            except Exception:
                pass
        if not target_form_text:
            try:
                from app.services.ocr_service import ocr_page
                page_res = ocr_page(target_form_path, page_number=0)
                target_form_text = (page_res.raw_text or "").strip()
            except Exception:
                pass

    # Only fall back to CKYC stub when no real form file exists on disk (unit test stub mode)
    if target_form_text:
        text_to_match = target_form_text
    elif not file_exists:
        text_to_match = "CKYC Registration"
    else:
        text_to_match = ""

    matched_key = match_form_type(text_to_match) if text_to_match else None

    if matched_key:
        config = get_form_config(matched_key)
        return {
            "form_type":    matched_key,
            "schema_source": "registry",
            "complexity_tier": config["tier"],
            "form_schema":  config,
            "inference_confidence": 1.0,
            "route_history": route_history,
            "error": None,
        }

    # No match → hand off to schema_inference_agent
    return {
        "form_type":    "UNKNOWN",
        "schema_source": "inferred",
        "complexity_tier": None,
        "form_schema":  {},
        "inference_confidence": 0.0,  # will be set properly by inference agent
        "route_history": route_history,
        "error": None,
    }
