"""
agents/schema_inference_agent.py
---------------------------------
Infers a form schema for unknown forms using local Ollama model with
schema_store caching and gated cloud escalation.

AGENT_RULES compliance:
  - Rule 1: Offline-first local inference as default.
  - Rule 2: Cloud escalation gated behind CLOUD_LLM_API_KEY and confidence < threshold.
  - Rule 5: Inferred schemas persist to schema_store.
  - Rule 8: Inferred output is tagged with schema_source: "inferred".
"""

from __future__ import annotations

import os
from app.graph.state import AgentState
from app.registry.schema_store import load_inferred_schema, save_inferred_schema
from app.schemas.agent_io import InferredFormSchema, ReviewFlag, ReviewSeverity, SchemaSource
from app.services.llm_service import cloud_infer_schema, is_cloud_available, local_infer_schema

try:
    import pymupdf
except ImportError:
    pymupdf = None


def _get_form_text(state: AgentState) -> str:
    """Retrieve form text from state, PDF file, or sensible fallback."""
    if state.get("target_form_text"):
        return state["target_form_text"]

    form_path = state.get("target_form_path", "")
    if form_path and os.path.exists(form_path):
        if form_path.lower().endswith(".pdf") and pymupdf is not None:
            try:
                doc = pymupdf.open(form_path)
                text = "\n".join(page.get_text() for page in doc[:3])
                doc.close()
                if text.strip():
                    return text
            except Exception:
                pass
        try:
            with open(form_path, "r", encoding="utf-8", errors="ignore") as f:
                return f.read()
        except Exception:
            pass

    return "Application Form for Institutional Services. Please attach ID proof, address proof, and supporting documents."


def schema_inference_agent(state: AgentState) -> dict:
    """
    Infers required_docs, key_fields, and complexity_tier for an unknown form.
    Checks schema_store cache first; infers via local Ollama and saves back.
    """
    route_history = list(state.get("route_history", []))
    route_history.append("schema_inference_agent")

    form_text = _get_form_text(state)

    # 1. Check persistent SQLite cache in schema_store
    cached = load_inferred_schema(form_text)
    if cached:
        inferred = InferredFormSchema.model_validate(cached)
    else:
        # 2. Local LLM inference
        inferred = local_infer_schema(form_text)

        # 3. Rule 2: Cloud escalation if confidence < 0.85 and cloud API key available
        if inferred.confidence < 0.85 and is_cloud_available():
            inferred = cloud_infer_schema(form_text)

        # 4. Save to schema_store for repeated reuse
        save_inferred_schema(form_text, inferred.model_dump())

    # Ensure required_docs have schema_source: inferred
    serialized_docs = []
    for doc in inferred.required_docs:
        doc_dict = doc.model_dump()
        doc_dict["schema_source"] = SchemaSource.inferred.value
        serialized_docs.append(doc_dict)

    # If LLM was unreachable during inference, surface a non-blocking review warning
    human_review_flags = list(state.get("human_review_flags", []))
    if not getattr(inferred, "llm_available", True):
        warning_flag = ReviewFlag(
            severity=ReviewSeverity.non_blocking,
            field_name=None,
            doc_type=None,
            message=(
                "Local LLM (Ollama) is unreachable. "
                "The form schema was inferred using offline heuristic fallback. Please review the required fields."
            ),
            schema_source=SchemaSource.inferred,
        )
        human_review_flags.append(warning_flag.model_dump())

    return {
        "form_schema":          inferred.model_dump(),
        "schema_source":        "inferred",
        "inference_confidence": inferred.confidence,
        "required_docs":        serialized_docs,
        "complexity_tier":      inferred.complexity_tier,
        "tier":                 inferred.complexity_tier,
        "human_review_flags":   human_review_flags,
        "llm_available":        getattr(inferred, "llm_available", True),
        "route_history":        route_history,
        "error":                None,
    }
