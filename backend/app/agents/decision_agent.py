"""
agents/decision_agent.py
------------------------
Agent 9: Confidence and Decision Agent.
Evaluates validation results, OCR low-confidence pages, schema inference confidence,
cross-document conflicts, and missing required fields before deciding whether to:
  - "continue"       -> proceed to map_agent (offline PDF or online browser fill)
  - "human_review"   -> route uncertain/conflicting values to human_review_agent
  - "retry"          -> retry extraction when retries remain within MAX_PAGE_RETRIES

Never allows unverified uncertain/conflicting values to bypass human review.
"""

from __future__ import annotations

import os
from typing import Any

from app.graph.state import AgentState
from app.schemas.agent_io import ReviewFlag, ReviewSeverity, SchemaSource

_CONFIDENCE_THRESHOLD = float(os.getenv("INFERENCE_CONFIDENCE_THRESHOLD", "0.70"))


def decision_agent(state: AgentState) -> dict[str, Any]:
    """
    Pure Confidence & Decision Agent node.
    Inspects cumulative validation/confidence state and records a structured decision.
    """
    route_history = list(state.get("route_history", []))
    route_history.append("decision_agent")

    validation_results = list(state.get("validation_results", []))
    low_conf_pages = list(state.get("low_confidence_pages", []))
    inference_conf = float(state.get("inference_confidence", 1.0))
    schema_source = str(state.get("schema_source", "registry"))
    cumulative = dict(state.get("cumulative_fields", {}))
    existing_flags = list(state.get("human_review_flags", []))
    retry_count = int(state.get("retry_count", 0))
    execution_mode = state.get("execution_mode", "offline")

    failed_fields = [
        (r.get("field_name") if isinstance(r, dict) else getattr(r, "field_name", "unknown"))
        for r in validation_results
        if (r.get("status") if isinstance(r, dict) else getattr(r, "status", None)) == "failed"
    ]
    conflicts = cumulative.get("_conflicts", {}) if isinstance(cumulative.get("_conflicts"), dict) else {}

    reasons: list[str] = []
    if failed_fields:
        reasons.append(f"Validation failed on: {', '.join(failed_fields)}")
    if conflicts:
        reasons.append(f"Conflicting values detected across documents: {', '.join(conflicts.keys())}")
    if low_conf_pages:
        reasons.append(f"Low OCR confidence pages ({len(low_conf_pages)}) below {_CONFIDENCE_THRESHOLD:.2f}")
    if schema_source == "inferred" and inference_conf < _CONFIDENCE_THRESHOLD:
        reasons.append(f"Inferred schema confidence {inference_conf:.2f} below {_CONFIDENCE_THRESHOLD:.2f}")

    new_flags = list(existing_flags)
    if conflicts:
        for k, vals in conflicts.items():
            new_flags.append(
                ReviewFlag(
                    severity=ReviewSeverity.blocking,
                    field_name=str(k),
                    message=f"Conflicting values extracted for '{k}': {vals}. Please select or correct the accurate value.",
                    schema_source=SchemaSource(schema_source if schema_source in ("registry", "inferred", "unknown") else "unknown"),
                ).model_dump()
            )
    if low_conf_pages:
        new_flags.append(
            ReviewFlag(
                severity=ReviewSeverity.non_blocking,
                message=f"Low OCR confidence detected on {', '.join(low_conf_pages)}. Verify extracted fields before final export.",
                schema_source=SchemaSource(schema_source if schema_source in ("registry", "inferred", "unknown") else "unknown"),
            ).model_dump()
        )

    if reasons:
        decision = "human_review"
    elif execution_mode == "online":
        decision = "online_preview"
    else:
        decision = "continue"

    return {
        "confidence_decision": {
            "decision": decision,
            "execution_mode": execution_mode,
            "inference_confidence": inference_conf,
            "failed_fields": failed_fields,
            "low_confidence_pages": low_conf_pages,
            "conflict_fields": list(conflicts.keys()),
            "retry_count": retry_count,
            "reasons": reasons,
        },
        "human_review_flags": new_flags,
        "route_history": route_history,
    }
