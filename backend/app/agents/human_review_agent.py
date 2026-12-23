"""
agents/human_review_agent.py
-----------------------------
Surfaces issues that require user attention in plain language.

When reached, the graph is paused (checkpointed) and the user is shown the
review flags. The graph resumes when the user provides input via the review
endpoint.

Enhancement (item #11): Now calls guidance.py to generate per-field
  structured guidance blocks (summary, action_hint, term_help) attached
  directly to each ReviewFlag as a GuidanceBlock. This lets the UI and
  fill_report.json surface *why* a field wasn't filled and what to do.

AGENT_RULES compliance:
  - rule 6: every ReviewFlag has a specific, actionable message.
  - Does NOT swallow failures — surfaces them with severity + reason.
  - retry_count is incremented to prevent infinite loops (orchestrator
    caps at MAX_PAGE_RETRIES and routes to END if exceeded).
  - Guidance is pulled from the static TERM_GLOSSARY only — zero hallucination.
"""

from __future__ import annotations

from app.engine.guidance import build_field_guidance, explain_terms_in_label
from app.graph.state import AgentState
from app.schemas.agent_io import (
    GuidanceBlock,
    ReviewFlag,
    ReviewSeverity,
    SchemaSource,
    ValidationStatus,
)


def _make_guidance(
    label: str,
    action: str,
    reason: str | None,
    semantic_type: str | None = None,
    normalized_value: str | None = None,
) -> GuidanceBlock:
    """Delegate to engine/guidance.py and wrap result in GuidanceBlock."""
    raw = build_field_guidance(
        label=label,
        action=action,
        reason=reason,
        semantic_type=semantic_type,
        normalized_value=normalized_value,
    )
    return GuidanceBlock(
        summary=raw.get("summary", ""),
        action_hint=raw.get("action_hint", ""),
        term_help=raw.get("term_help", ""),
    )


def human_review_agent(state: AgentState) -> dict:
    """
    Collects all unresolved issues and surfaces them as ReviewFlags.

    Each flag for a specific field now carries a GuidanceBlock produced
    by guidance.py: plain-English summary, next-step action hint, and
    automatic glossary lookups for any hard terms in the field label.

    Returns a partial AgentState update with:
      - human_review_flags : list[ReviewFlag] (existing + new)
      - retry_count        : incremented
      - route_history      : appended
    """
    route_history = list(state.get("route_history", []))
    route_history.append("human_review_agent")

    existing_flags: list = list(state.get("human_review_flags", []))
    validation_results = state.get("validation_results", [])
    schema_source = state.get("schema_source", "unknown")
    source_enum = (
        SchemaSource(schema_source)
        if schema_source in SchemaSource.__members__
        else SchemaSource.unknown
    )
    retry_count = state.get("retry_count", 0)

    new_flags: list[dict] = []

    # ── Build flags from failed validation results ─────────────────────────
    for vr in validation_results:
        status = vr.get("status") if isinstance(vr, dict) else getattr(vr, "status", None)
        if status == ValidationStatus.failed or status == "failed":
            field = (
                vr.get("field_name") if isinstance(vr, dict) else getattr(vr, "field_name", "unknown")
            )
            reason = (
                vr.get("reason") if isinstance(vr, dict) else getattr(vr, "reason", "Validation failed.")
            )
            sem_type = (
                vr.get("semantic_type") if isinstance(vr, dict) else getattr(vr, "semantic_type", None)
            )

            guidance = _make_guidance(
                label=field,
                action="needs_review",
                reason=reason,
                semantic_type=sem_type,
            )

            base_message = (
                f"Action required for field '{field}': {reason} "
                f"Please upload the correct document or correct the value and resubmit."
            )
            # Append guidance summary if it adds context beyond the base message
            if guidance.summary and guidance.summary not in base_message:
                message = f"{base_message}\n\nGuidance: {guidance.summary}"
                if guidance.action_hint:
                    message += f"\n{guidance.action_hint}"
            else:
                message = base_message

            flag = ReviewFlag(
                severity=ReviewSeverity.blocking,
                field_name=field,
                message=message,
                schema_source=source_enum,
                guidance=guidance,
            )
            new_flags.append(flag.model_dump())

    # ── Error state (no specific validation failure) ───────────────────────
    error = state.get("error")
    if error and not new_flags:
        flag = ReviewFlag(
            severity=ReviewSeverity.blocking,
            message=f"An error occurred during processing: {error}. Please try again or contact support.",
            schema_source=source_enum,
            guidance=None,
        )
        new_flags.append(flag.model_dump())

    # ── No supplied docs yet ───────────────────────────────────────────────
    supplied_docs = state.get("supplied_docs", [])
    if not supplied_docs and not new_flags:
        required_docs = state.get("required_docs", [])
        docs_list = ", ".join(
            d.get("display_name", d.get("doc_type", "document"))
            if isinstance(d, dict)
            else d.display_name
            for d in required_docs
        )
        flag = ReviewFlag(
            severity=ReviewSeverity.blocking,
            message=(
                f"No supporting documents have been uploaded yet. "
                f"Please upload the following to proceed: {docs_list}."
            ),
            schema_source=source_enum,
            guidance=None,
        )
        new_flags.append(flag.model_dump())

    all_flags = existing_flags + new_flags

    return {
        "human_review_flags": all_flags,
        "retry_count":        retry_count + 1,
        "route_history":      route_history,
        "error":              None,  # clear error after surfacing
    }
