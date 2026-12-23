"""
agents/document_guidance_agent.py
-----------------------------------
Generates the live checklist of required supporting documents with
plain-language reasons WHY each is needed.

Stage 1: STUB — copies required_docs from form_schema (already set by
         form_type_agent or schema_inference_agent) and adds them to state.
Stage 2: Will generate richer contextual reasons using the LLM for
         inferred schemas where registry reasons are not available.

AGENT_RULES compliance:
  - rule 6: every user-facing message has a specific reason — never "required".
  - required_docs list comes from registry (doc_reason field) or LLM output;
    never fabricated.
"""

from __future__ import annotations

from app.graph.state import AgentState
from app.schemas.agent_io import RequiredDoc, SchemaSource


def document_guidance_agent(state: AgentState) -> dict:
    """
    Builds (or confirms) the required_docs checklist.

    If required_docs is already populated (from form_schema), passes through.
    Otherwise extracts from form_schema and marks schema_source on each entry.

    Returns a partial AgentState update with:
      - required_docs  : list[RequiredDoc] with reasons
      - route_history  : appended
    """
    route_history = list(state.get("route_history", []))
    route_history.append("document_guidance_agent")

    existing = state.get("required_docs", [])
    if existing:
        # Already populated (e.g. by schema_inference_agent)
        return {"required_docs": existing, "route_history": route_history}

    form_schema   = state.get("form_schema", {})
    schema_source = state.get("schema_source", "unknown")
    source_enum   = SchemaSource(schema_source) if schema_source in SchemaSource.__members__ else SchemaSource.unknown

    raw_docs: list[dict] = form_schema.get("required_docs", [])

    required_docs: list[RequiredDoc] = []
    for doc in raw_docs:
        required_docs.append(
            RequiredDoc(
                doc_type=doc.get("doc_type", "other"),
                display_name=doc.get("display_name", doc.get("doc_type", "Document")),
                reason=doc.get("reason", "[No reason provided — please verify]"),
                schema_source=source_enum,
            )
        )

    # ── STUB fallback: if form_schema has no required_docs ─────────────────
    if not required_docs:
        required_docs = [
            RequiredDoc(
                doc_type="aadhaar",
                display_name="Aadhaar Card",
                reason="[STUB] Placeholder — real reasons will be populated from the registry or LLM.",
                schema_source=SchemaSource.unknown,
            )
        ]

    return {
        "required_docs": required_docs,
        "route_history": route_history,
    }
