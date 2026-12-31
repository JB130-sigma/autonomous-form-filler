"""
app/services/audit_service.py
-----------------------------
Machine-readable runtime audit logger and redaction barrier.
Records execution_id, application_id, agent_name, model metadata, schema versions,
status, confidence, duration_ms, retry_count, redacted errors, and human decisions.
Never persists passwords, JWT tokens, or unmasked identity numbers (PAN/Aadhaar/Account).
"""

from __future__ import annotations

import json
import re
import uuid
from datetime import datetime, timezone
from typing import Any, Optional

from sqlalchemy.orm import Session

from app.db.models import AuditEvent

_SENSITIVE_KEY_WORDS = ("password", "secret", "token", "jwt", "api_key", "authorization", "credential")
_PAN_RE = re.compile(r"\b([A-Z]{5}[0-9]{4}[A-Z])\b")
_AADHAAR_RE = re.compile(r"\b(\d{4})[\s-]?(\d{4})[\s-]?(\d{4})\b")
_JWT_RE = re.compile(r"eyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,}")


def redact_sensitive_text(text: Optional[str]) -> Optional[str]:
    """Redact tokens, PANs, Aadhaar numbers, and passwords from free-form text."""
    if not text:
        return text
    cleaned = str(text)
    cleaned = _JWT_RE.sub("[REDACTED_JWT]", cleaned)
    cleaned = _PAN_RE.sub(lambda m: f"XXXXXX{m.group(1)[-4:]}", cleaned)
    cleaned = _AADHAAR_RE.sub(lambda m: f"XXXX-XXXX-{m.group(3)}", cleaned)
    cleaned = re.sub(
        r"(?i)(password|token|secret|api_key)\s*[:=]\s*\S+",
        r"\1=[REDACTED]",
        cleaned,
    )
    return cleaned


def redact_sensitive_dict(data: Any) -> Any:
    """Recursively redact sensitive keys and pattern values inside audit metadata."""
    if data is None:
        return None
    if isinstance(data, str):
        return redact_sensitive_text(data)
    if isinstance(data, list):
        return [redact_sensitive_dict(item) for item in data[:50]]
    if isinstance(data, dict):
        out: dict[str, Any] = {}
        for k, v in data.items():
            kl = str(k).lower()
            if any(sw in kl for sw in _SENSITIVE_KEY_WORDS):
                out[str(k)] = "[REDACTED]"
            elif any(idw in kl for idw in ("aadhaar", "pan_number", "passport", "account_number")):
                s = str(v)
                out[str(k)] = ("X" * max(len(s) - 4, 2) + s[-4:]) if len(s) >= 4 else "[REDACTED]"
            else:
                out[str(k)] = redact_sensitive_dict(v)
        return out
    return data


_AGENT_MODEL_MAP: dict[str, tuple[str, str]] = {
    "form_type_agent": ("registry_matcher+tfidf", "1.0"),
    "schema_inference_agent": ("llm_provider+heuristic", "1.0"),
    "document_guidance_agent": ("registry_guidance", "1.0"),
    "ocr_agent": ("rapidocr_onnxruntime+pymupdf", "1.4.4"),
    "doc_classify_agent": ("rule_classifier", "1.0"),
    "extract_agent": ("llm_provider+regex_extractor", "1.0"),
    "translate_agent": ("bhashini+static_devanagari+llm", "1.0"),
    "validate_agent": ("deterministic_validators_v2", "2.0"),
    "decision_agent": ("confidence_gate_v1", "1.0"),
    "map_agent": ("pdf_dual_engine+universal_mapper", "2.2"),
    "human_review_agent": ("guidance_explainer", "1.0"),
    "online_form_agent": ("playwright_chromium_runner", "1.0"),
}


def record_audit_event(
    db: Session,
    *,
    application_id: str,
    agent_name: str,
    execution_status: str = "success",
    owner_username: Optional[str] = None,
    execution_id: Optional[str] = None,
    model_identifier: Optional[str] = None,
    model_version: Optional[str] = None,
    input_schema_version: str = "1.0",
    output_schema_version: str = "1.0",
    confidence_score: Optional[float] = None,
    duration_ms: Optional[float] = None,
    retry_count: int = 0,
    error_details: Optional[str] = None,
    human_decision: Optional[str] = None,
    metadata: Optional[dict[str, Any]] = None,
    commit: bool = True,
) -> AuditEvent:
    """Persist a single redacted audit event row."""
    default_model, default_ver = _AGENT_MODEL_MAP.get(agent_name, ("system", "1.0"))
    row = AuditEvent(
        execution_id=execution_id or str(uuid.uuid4()),
        application_id=application_id,
        owner_username=owner_username,
        agent_name=agent_name,
        model_identifier=model_identifier or default_model,
        model_version=model_version or default_ver,
        input_schema_version=input_schema_version,
        output_schema_version=output_schema_version,
        execution_status=execution_status,
        confidence_score=confidence_score,
        duration_ms=duration_ms,
        retry_count=retry_count,
        error_details=redact_sensitive_text(error_details),
        human_decision=redact_sensitive_text(human_decision),
        metadata_json=json.dumps(redact_sensitive_dict(metadata or {})),
        timestamp=datetime.now(timezone.utc),
    )
    db.add(row)
    if commit:
        db.commit()
        db.refresh(row)
    return row


def sync_graph_route_audit(
    db: Session,
    *,
    application_id: str,
    owner_username: Optional[str],
    route_history: list[str],
    execution_id: Optional[str] = None,
    inference_confidence: float = 1.0,
    retry_count: int = 0,
    error_msg: Optional[str] = None,
    has_review_flags: bool = False,
    total_duration_ms: Optional[float] = None,
) -> None:
    """Record per-agent audit rows for a completed LangGraph execution."""
    exec_id = execution_id or str(uuid.uuid4())
    n_nodes = max(len(route_history), 1)
    per_node_ms = round((total_duration_ms or 0.0) / n_nodes, 2) if total_duration_ms is not None else None
    for idx, node_name in enumerate(route_history):
        is_last = idx == len(route_history) - 1
        status = "success"
        if is_last and error_msg:
            status = "failed"
        elif node_name == "human_review_agent" or (is_last and has_review_flags):
            status = "review_required"

        record_audit_event(
            db,
            execution_id=exec_id,
            application_id=application_id,
            owner_username=owner_username,
            agent_name=node_name,
            execution_status=status,
            confidence_score=inference_confidence if node_name in ("schema_inference_agent", "decision_agent") else None,
            duration_ms=per_node_ms,
            retry_count=retry_count if is_last else 0,
            error_details=error_msg if is_last and error_msg else None,
            metadata={"step_index": idx + 1, "execution_mode": "langgraph"},
            commit=False,
        )
    db.commit()


def serialize_audit_event(row: AuditEvent) -> dict[str, Any]:
    return {
        "id": row.id,
        "execution_id": row.execution_id,
        "application_id": row.application_id,
        "agent_name": row.agent_name,
        "model_identifier": row.model_identifier,
        "model_version": row.model_version,
        "input_schema_version": row.input_schema_version,
        "output_schema_version": row.output_schema_version,
        "execution_status": row.execution_status,
        "confidence_score": row.confidence_score,
        "duration_ms": row.duration_ms,
        "retry_count": row.retry_count,
        "error_details": row.error_details,
        "human_decision": row.human_decision,
        "metadata": json.loads(row.metadata_json or "{}"),
        "timestamp": row.timestamp.isoformat() if row.timestamp else None,
    }
