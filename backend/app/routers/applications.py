"""
app/routers/applications.py
---------------------------
Authenticated REST endpoints for full Application lifecycle management:
  - POST   /api/v1/applications              : create a tracked session
  - GET    /api/v1/applications              : list user's own applications
  - DELETE /api/v1/applications/{session_id} : delete files + DB records (owner only)
  - POST   /api/v1/applications/retention/cleanup : prune user's expired applications
"""

from __future__ import annotations

import os
import shutil
import uuid
from datetime import datetime, timedelta, timezone
from glob import glob
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.db.models import Application, AuditEvent, GraphThreadState, JobRecord, OnlineFormRun
from app.db.session import get_db
from app.routers.auth import _is_dev_or_test, get_current_user, verify_session_access
from app.services import storage_service

router = APIRouter(dependencies=[Depends(get_current_user)])


class CreateApplicationRequest(BaseModel):
    form_type: str | None = None


def _delete_session_resources(db: Session, session_id: str) -> None:
    """Safely remove session files inside approved storage dirs and related DB records."""
    upload_dir = os.path.realpath(storage_service.get_session_upload_dir(session_id))
    output_dir = os.path.realpath(os.path.join(storage_service.OUTPUT_DIR, session_id))
    if storage_service.is_within_directory(upload_dir, storage_service.UPLOAD_DIR) and os.path.isdir(upload_dir):
        shutil.rmtree(upload_dir, ignore_errors=True)
    if storage_service.is_within_directory(output_dir, storage_service.OUTPUT_DIR) and os.path.isdir(output_dir):
        shutil.rmtree(output_dir, ignore_errors=True)

    db.query(AuditEvent).filter_by(application_id=session_id).delete()
    db.query(OnlineFormRun).filter_by(session_id=session_id).delete()
    db.query(JobRecord).filter_by(session_id=session_id).delete()
    db.query(GraphThreadState).filter_by(thread_id=session_id).delete()
    db.query(Application).filter_by(session_id=session_id).delete()


@router.post("", status_code=201)
def create_application(
    req: CreateApplicationRequest | None = None,
    db: Session = Depends(get_db),
    current_user: dict[str, Any] = Depends(get_current_user),
):
    session_id = str(uuid.uuid4())
    storage_service.ensure_session_dirs(session_id)
    app_row = Application(
        session_id=session_id,
        owner_username=current_user.get("username"),
        form_type=req.form_type if req else None,
        status="created",
    )
    db.add(app_row)
    db.commit()
    return {
        "session_id": session_id,
        "status": app_row.status,
        "owner_username": app_row.owner_username,
        "created_at": app_row.created_at.isoformat() if app_row.created_at else None,
    }


@router.get("")
def list_applications(
    db: Session = Depends(get_db),
    current_user: dict[str, Any] = Depends(get_current_user),
):
    uname = current_user.get("username")
    q = db.query(Application)
    if not (_is_dev_or_test() and uname == "dev-user"):
        q = q.filter(Application.owner_username == uname)
    rows = q.order_by(Application.updated_at.desc()).limit(50).all()
    items = []
    for r in rows:
        up_dir = storage_service.get_session_upload_dir(r.session_id)
        docs = glob(os.path.join(up_dir, "docs", "*")) if os.path.isdir(up_dir) else []
        items.append({
            "session_id": r.session_id,
            "form_type": r.form_type,
            "schema_source": r.schema_source,
            "status": r.status,
            "total_pages": r.total_pages,
            "uploaded_doc_count": len(docs),
            "has_output_pdf": bool(r.output_pdf_path and os.path.exists(r.output_pdf_path)),
            "created_at": r.created_at.isoformat() if r.created_at else None,
            "updated_at": r.updated_at.isoformat() if r.updated_at else None,
        })
    return {"applications": items}


@router.delete("/{session_id}")
def delete_application(
    session_id: str,
    db: Session = Depends(get_db),
    current_user: dict[str, Any] = Depends(get_current_user),
):
    storage_service.validate_session_id(session_id)
    app_row = verify_session_access(db, session_id, current_user)
    if not app_row:
        raise HTTPException(status_code=404, detail="Application session not found.")
    _delete_session_resources(db, session_id)
    db.commit()
    return {"deleted": True, "session_id": session_id}


@router.post("/retention/cleanup")
def cleanup_expired_applications(
    retention_days: int = Query(default=int(os.getenv("DOCUMENT_RETENTION_DAYS", "30")), ge=0, le=3650),
    db: Session = Depends(get_db),
    current_user: dict[str, Any] = Depends(get_current_user),
):
    """Remove applications & uploaded artifacts older than retention_days owned by current user."""
    cutoff = datetime.now(timezone.utc) - timedelta(days=retention_days)
    uname = current_user.get("username")
    q = db.query(Application).filter(Application.updated_at <= cutoff)
    if not (_is_dev_or_test() and uname == "dev-user"):
        q = q.filter(Application.owner_username == uname)
    expired = q.all()
    deleted_ids = [row.session_id for row in expired]
    for sid in deleted_ids:
        _delete_session_resources(db, sid)
    db.commit()
    return {"deleted_count": len(deleted_ids), "deleted_sessions": deleted_ids, "retention_days": retention_days}
