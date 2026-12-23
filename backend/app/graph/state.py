"""
graph/state.py
--------------
AgentState TypedDict — the single source of truth shared across all nodes.

AGENT_RULES compliance:
  - All fields are typed; agents return *partial* dicts that LangGraph merges.
  - No business logic lives here — only type definitions.
  - Side effects (DB writes) are not triggered from state updates.
"""

from __future__ import annotations

from typing import Any, Literal, TypedDict

from app.schemas.agent_io import (
    ManifestEntry,
    RequiredDoc,
    ReviewFlag,
    SuppliedDoc,
    ValidationResult,
)


class AgentState(TypedDict, total=False):
    """
    Shared state for the LangGraph graph.

    Every field is Optional (total=False) — agents only write the fields
    they are responsible for.  The orchestrator reads whichever fields it
    needs to route the next step.
    """

    # ── Session identity ──────────────────────────────────────────────────
    session_id: str
    """Ties this graph run to the Application DB record."""

    # ── Form identification ────────────────────────────────────────────────
    target_form_path: str
    """Absolute path to the uploaded blank target form (PDF or image)."""

    form_type: str | None
    """
    Registry key (e.g. "CKYC") once classified; None until form_type_agent runs.
    """

    schema_source: Literal["registry", "inferred", "unknown"]
    """
    'registry'  → schema came from form_registry.py
    'inferred'  → schema was reasoned by schema_inference_agent
    'unknown'   → form_type_agent has not run yet
    """

    complexity_tier: int | None
    """1-4 as defined in FORM_REGISTRY_REFERENCE.md; None until classified."""

    # ── Schema / inference ────────────────────────────────────────────────
    inference_confidence: float
    """
    0.0–1.0.  Below INFERENCE_CONFIDENCE_THRESHOLD → escalate to cloud LLM.
    Default 1.0 for registry-matched forms (no inference needed).
    """

    form_schema: dict[str, Any]
    """
    Loaded from form_registry.py for known forms, or built by
    schema_inference_agent for unknown ones.
    """

    # ── Document checklist ────────────────────────────────────────────────
    required_docs: list[RequiredDoc]
    """
    List of required supporting documents WITH the plain-language reason
    WHY each is needed for this specific form.
    """

    supplied_docs: list[SuppliedDoc]
    """Supporting documents uploaded by the user so far."""

    # ── Per-page OCR / extraction loop ────────────────────────────────────
    current_page: int
    """
    Index (0-based) of the page currently being processed in the
    OCR → classify → extract loop.
    """

    total_pages: int
    """Total pages across all supplied supporting documents."""

    current_doc_index: int
    """Index into supplied_docs for the document currently being processed."""

    # ── Field accumulation ────────────────────────────────────────────────
    cumulative_fields: dict[str, Any]
    """
    Merged extracted fields across ALL processed pages and documents.
    Each agent in the extraction loop ADDS to this dict (never replaces).
    """

    # ── Validation & mapping ──────────────────────────────────────────────
    validation_results: list[ValidationResult]
    """Per-field pass/fail results with plain-language reasons."""

    confidence_decision: dict[str, Any]
    """Decision record produced by decision_agent (continue | human_review | online_preview)."""

    execution_mode: Literal["offline", "online"]
    """Execution mode for form filling: offline PDF/image vs online Playwright."""

    mapped_fields: dict[str, Any]
    """Final form-field → value mapping, ready for PDF filling."""

    # ── Human review ──────────────────────────────────────────────────────
    human_review_flags: list[ReviewFlag]
    """Issues that need user attention before/after the graph can proceed."""

    # ── Control flow ──────────────────────────────────────────────────────
    retry_count: int
    """Per-page retry counter. Reset to 0 when advancing to a new page."""

    route_history: list[str]
    """Every node name visited, in order — useful for debugging and audit."""

    # ── Output ────────────────────────────────────────────────────────────
    output_pdf_path: str | None
    """Path to the final filled PDF once map_agent + pdf_service complete."""

    manifest: list[ManifestEntry]
    """JSON manifest entries: field, value, source_doc, confidence, schema_source."""

    # ── Error propagation ─────────────────────────────────────────────────
    error: str | None
    """Last error message, if any.  Presence routes the orchestrator to human_review_agent."""


def initial_state(session_id: str, target_form_path: str) -> AgentState:
    """
    Return a fully-initialised AgentState with safe defaults.
    Use this as the input to graph.invoke().
    """
    return AgentState(
        session_id=session_id,
        target_form_path=target_form_path,
        form_type=None,
        schema_source="unknown",
        complexity_tier=None,
        inference_confidence=1.0,
        form_schema={},
        required_docs=[],
        supplied_docs=[],
        current_page=0,
        total_pages=0,
        current_doc_index=0,
        cumulative_fields={},
        validation_results=[],
        confidence_decision={},
        execution_mode="offline",
        mapped_fields={},
        human_review_flags=[],
        retry_count=0,
        route_history=[],
        output_pdf_path=None,
        manifest=[],
        error=None,
    )
