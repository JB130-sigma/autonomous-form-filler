"""
app/routers/audit.py
--------------------
Authenticated REST endpoints for retrieving structured, redacted agent/model
runtime audit logs and error history per user or per application session.
"""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.db.models import AuditEvent
from app.db.session import get_db
from app.routers.auth import _is_dev_or_test, get_current_user, verify_session_access
from app.services.audit_service import serialize_audit_event
from app.services import storage_service

router = APIRouter()


@router.get("/events")
def list_user_audit_events(
    limit: int = Query(50, ge=1, le=200),
    db: Session = Depends(get_db),
    current_user: dict[str, Any] = Depends(get_current_user),
):
    """Return recent redacted audit events owned by the authenticated user."""
    username = current_user.get("username")
    q = db.query(AuditEvent)
    if not (_is_dev_or_test() and username == "dev-user"):
        q = q.filter(AuditEvent.owner_username == username)
    rows = q.order_by(AuditEvent.id.desc()).limit(limit).all()
    return {"events": [serialize_audit_event(r) for r in rows]}


@router.get("/{session_id}")
def get_session_audit_trail(
    session_id: str,
    db: Session = Depends(get_db),
    current_user: dict[str, Any] = Depends(get_current_user),
):
    """Return ordered, redacted agent execution & decision audit events for a session."""
    storage_service.validate_session_id(session_id)
    verify_session_access(db, session_id, current_user)
    rows = (
        db.query(AuditEvent)
        .filter(AuditEvent.application_id == session_id)
        .order_by(AuditEvent.id.asc())
        .all()
    )
    return {
        "session_id": session_id,
        "count": len(rows),
        "events": [serialize_audit_event(r) for r in rows],
    }
