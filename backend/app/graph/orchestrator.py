"""
graph/orchestrator.py
---------------------
Routing node — the single place where "what happens next" is decided.

AGENT_RULES compliance (rule 3):
  - This is the ONLY place in the codebase where routing logic lives.
  - No agent file may call another agent directly.
  - Every conditional edge in build_graph.py points here first.

The orchestrator is a pure function:
  (state: AgentState) -> str   (next node name, or END sentinel)

Priority order (checked top-to-bottom, first match wins):
  1. error present                          → human_review_agent
  2. form_type is None                      → form_type_agent
  3. schema_source == "unknown"             → form_type_agent (should not happen, safety net)
  4. schema_source == "inferred" and
     form_schema is empty                   → schema_inference_agent
  5. required_docs list is empty            → document_guidance_agent
  6. no supplied_docs                       → human_review_agent
     (user hasn't uploaded any docs yet —
      guidance already shown, wait for docs)
  7. more pages to process (OCR loop)       → ocr_agent
  8. current page OCR done, not classified  → doc_classify_agent
  9. classified, not extracted              → extract_agent
  10. extracted, needs translation          → translate_agent
  11. all pages done, not validated         → validate_agent
  12. validated (any failures)              → human_review_agent
  13. validated (all passed), not mapped    → map_agent
  14. mapped, no output yet                 → END  (output step handled by FastAPI layer)
  Fallback                                  → human_review_agent
"""

from __future__ import annotations

import os

from langgraph.graph import END

from app.graph.state import AgentState

# ── Constants ─────────────────────────────────────────────────────────────────

NODE_FORM_TYPE_AGENT       = "form_type_agent"
NODE_SCHEMA_INFERENCE      = "schema_inference_agent"
NODE_DOCUMENT_GUIDANCE     = "document_guidance_agent"
NODE_OCR                   = "ocr_agent"
NODE_DOC_CLASSIFY          = "doc_classify_agent"
NODE_EXTRACT               = "extract_agent"
NODE_TRANSLATE             = "translate_agent"
NODE_VALIDATE              = "validate_agent"
NODE_DECISION              = "decision_agent"
NODE_MAP                   = "map_agent"
NODE_HUMAN_REVIEW          = "human_review_agent"

_INFERENCE_THRESHOLD = float(os.getenv("INFERENCE_CONFIDENCE_THRESHOLD", "0.70"))

# Maximum retries for a single page before escalating to human review
MAX_PAGE_RETRIES = 3


def orchestrate(state: AgentState) -> str:
    """
    Pure routing function.  Returns the name of the next node to execute.

    This function must remain pure — no side effects, no DB calls.
    """
    # Read all state variables first (retry_count must be read before the guard)
    form_type    = state.get("form_type")
    schema_source = state.get("schema_source", "unknown")
    form_schema  = state.get("form_schema", {})
    required_docs = state.get("required_docs", [])
    supplied_docs = state.get("supplied_docs", [])
    current_page = state.get("current_page", 0)
    total_pages  = state.get("total_pages", 0)
    current_doc_index = state.get("current_doc_index", 0)
    cumulative_fields = state.get("cumulative_fields", {})
    validation_results = state.get("validation_results", [])
    mapped_fields = state.get("mapped_fields", {})
    retry_count  = state.get("retry_count", 0)
    inference_confidence = state.get("inference_confidence", 1.0)

    # 1. Hard error — always surface immediately
    if state.get("error"):
        return NODE_HUMAN_REVIEW

    # Global retry guard — prevent infinite loops if retries exhausted globally
    if retry_count >= MAX_PAGE_RETRIES * 2:
        return END  # type: ignore[return-value]

    # 2. Form not yet identified
    if form_type is None:
        return NODE_FORM_TYPE_AGENT

    # 3. Form identified but schema still needs inference
    if schema_source in ("unknown", "inferred") and not form_schema:
        return NODE_SCHEMA_INFERENCE

    # 4. Required docs checklist not yet built
    if not required_docs:
        return NODE_DOCUMENT_GUIDANCE

    # 5. No supporting docs uploaded yet — cannot proceed, await user
    if not supplied_docs:
        return NODE_HUMAN_REVIEW

    # ── OCR / extraction loop ────────────────────────────────────────────
    # Determine whether there are still pages/docs to process.
    docs_exhausted = current_doc_index >= len(supplied_docs)

    if not docs_exhausted:
        current_doc: dict = supplied_docs[current_doc_index]  # type: ignore[index]
        doc_total_pages: int = current_doc.get("total_pages", 1)  # type: ignore[union-attr]
        pages_processed: list[int] = current_doc.get("pages_processed", [])  # type: ignore[union-attr]

        # 6. Per-page retry guard
        if retry_count >= MAX_PAGE_RETRIES:
            return NODE_HUMAN_REVIEW

        # 7. Pages remain in current document
        if len(pages_processed) < doc_total_pages:
            return NODE_OCR

        # If current doc is fully OCR'd, advance to doc classify if not typed
        doc_type = current_doc.get("doc_type")  # type: ignore[union-attr]
        if doc_type is None:
            return NODE_DOC_CLASSIFY

        # 8. Extraction: check if this doc's fields are in cumulative_fields
        # Use a sentinel key to track per-doc extraction completion
        extraction_done_key = f"_extracted_{current_doc_index}"
        if extraction_done_key not in cumulative_fields:
            return NODE_EXTRACT

        # 9. Translation: check if translation flag is set
        needs_translation_key = f"_needs_translation_{current_doc_index}"
        if cumulative_fields.get(needs_translation_key):
            return NODE_TRANSLATE

        # All processing for this doc is done — note: advancing current_doc_index
        # is done by extract_agent/translate_agent in their partial state update.

    # ── Post-extraction ──────────────────────────────────────────────────

    # 10. All docs processed — run validation if not done
    if not validation_results:
        return NODE_VALIDATE

    # 11. Run Confidence & Decision agent once after validation completes
    confidence_decision = state.get("confidence_decision") or {}
    if not confidence_decision:
        return NODE_DECISION

    # 12. Validation has failures, conflicts, or low-confidence → human review
    failed = [r for r in validation_results if getattr(r, "status", None) == "failed"
              or (isinstance(r, dict) and r.get("status") == "failed")]
    if failed or confidence_decision.get("decision") == "human_review":
        if retry_count >= 1:
            return END  # type: ignore[return-value]
        return NODE_HUMAN_REVIEW

    # 13. Inferred schema and confidence below threshold → extra human review
    if schema_source == "inferred" and inference_confidence < _INFERENCE_THRESHOLD:
        if retry_count >= 1:
            return END  # type: ignore[return-value]
        return NODE_HUMAN_REVIEW

    # 14. Validation passed — map fields if not yet done
    if not mapped_fields:
        return NODE_MAP

    # 15. Everything done — signal END
    return END  # type: ignore[return-value]
