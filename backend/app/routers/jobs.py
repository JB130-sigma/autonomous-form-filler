"""
routers/jobs.py
----------------
Async background job queue for long-running form-fill operations.

Provides:
  POST /api/v1/jobs/submit  - Submit a fill job; returns job_id immediately.
  GET  /api/v1/jobs/status/{job_id} - Poll job status (pending|running|done|error).
  GET  /api/v1/jobs/result/{job_id} - Retrieve the completed result payload.

Jobs run in a FastAPI background task (thread pool). State is stored in-memory
(suitable for single-process deployments). For multi-process/k8s deployments,
a Redis or DB-backed queue is the next step (see IMPROVEMENTS.md).
"""

from __future__ import annotations

import json
import os
import threading
import uuid
from datetime import datetime, timezone
from enum import Enum
from glob import glob
from typing import Any, Optional

import pymupdf
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.db.models import Application, JobRecord
from app.db.session import SessionLocal, get_db
from app.graph.build_graph import get_graph
from app.graph.state import initial_state
from app.routers.auth import get_current_user, verify_session_access
from app.services import pdf_service, storage_service

# ── Router ────────────────────────────────────────────────────────────────────
router = APIRouter(dependencies=[Depends(get_current_user)])

# ── In-memory cache backed by SQLite JobRecord table ──────────────────────────
_JOB_STORE: dict[str, dict[str, Any]] = {}
_JOB_LOCK = threading.Lock()


def _persist_job(job_dict: dict[str, Any]) -> None:
    """Write-through job state to SQLite JobRecord so jobs survive server restarts."""
    db: Session = SessionLocal()
    try:
        rec = db.query(JobRecord).filter_by(job_id=job_dict["job_id"]).first()
        result_str = json.dumps(job_dict.get("result")) if job_dict.get("result") is not None else None
        status_val = job_dict["status"].value if isinstance(job_dict["status"], Enum) else str(job_dict["status"])
        if rec is None:
            rec = JobRecord(
                job_id=job_dict["job_id"],
                session_id=job_dict["session_id"],
                owner_username=job_dict.get("owner_username"),
                status=status_val,
                submitted_at=job_dict["submitted_at"],
                started_at=job_dict.get("started_at"),
                finished_at=job_dict.get("finished_at"),
                progress_note=job_dict.get("progress_note"),
                error_detail=job_dict.get("error_detail"),
                result_json=result_str,
            )
            db.add(rec)
        else:
            rec.status = status_val
            rec.started_at = job_dict.get("started_at")
            rec.finished_at = job_dict.get("finished_at")
            rec.progress_note = job_dict.get("progress_note")
            rec.error_detail = job_dict.get("error_detail")
            if result_str is not None:
                rec.result_json = result_str
        db.commit()
    except Exception:
        db.rollback()
    finally:
        db.close()


def _load_job(job_id: str, db: Session) -> Optional[dict[str, Any]]:
    """Lookup job from memory cache or SQLite JobRecord table."""
    with _JOB_LOCK:
        cached = _JOB_STORE.get(job_id)
        if cached:
            return dict(cached)
    rec = db.query(JobRecord).filter_by(job_id=job_id).first()
    if not rec:
        return None
    loaded = {
        "job_id": rec.job_id,
        "session_id": rec.session_id,
        "owner_username": rec.owner_username,
        "status": JobStatus(rec.status) if rec.status in JobStatus.__members__ else rec.status,
        "submitted_at": rec.submitted_at,
        "started_at": rec.started_at,
        "finished_at": rec.finished_at,
        "progress_note": rec.progress_note,
        "error_detail": rec.error_detail,
        "result": json.loads(rec.result_json) if rec.result_json else None,
    }
    with _JOB_LOCK:
        _JOB_STORE[job_id] = loaded
    return dict(loaded)


class JobStatus(str, Enum):
    pending  = "pending"
    running  = "running"
    done     = "done"
    error    = "error"


class JobSubmitRequest(BaseModel):
    session_id: str = Field(..., description="Active session ID from a prior form upload")
    stub_mode:  bool = Field(False, description="Run in stub mode without real agents")


class JobSubmitResponse(BaseModel):
    job_id:     str
    session_id: str
    status:     str = "pending"
    submitted_at: str


class JobStatusResponse(BaseModel):
    job_id:      str
    session_id:  str
    status:      str
    submitted_at: str
    started_at:  Optional[str] = None
    finished_at: Optional[str] = None
    progress_note: Optional[str] = None
    error_detail:  Optional[str] = None


class JobResultResponse(BaseModel):
    job_id:      str
    session_id:  str
    status:      str
    route_history: list[str] = []
    schema_source: str = "unknown"
    human_review_flags: list[dict] = []
    output_pdf_url:   Optional[str] = None
    manifest_url:     Optional[str] = None
    manifest:         list[dict] = []
    extracted_fields: dict[str, Any] = {}


# ── Background worker ─────────────────────────────────────────────────────────

_STAGE_LABELS = {
    "form_type_agent": "Identifying target form type…",
    "schema_inference_agent": "Inferring unknown form schema…",
    "document_guidance_agent": "Building document checklist…",
    "ocr_agent": "Running OCR on document page…",
    "doc_classify_agent": "Classifying supporting document…",
    "extract_agent": "Extracting structured entities…",
    "translate_agent": "Normalizing regional language text…",
    "validate_agent": "Validating extracted fields…",
    "decision_agent": "Evaluating confidence and routing decision…",
    "human_review_agent": "Preparing review items…",
    "map_agent": "Mapping fields onto form schema…",
}


def _update_job(job_id: str, **fields: Any) -> None:
    with _JOB_LOCK:
        if job_id in _JOB_STORE:
            _JOB_STORE[job_id].update(fields)
            snapshot = dict(_JOB_STORE[job_id])
        else:
            snapshot = None
    if snapshot:
        _persist_job(snapshot)


def _run_job(job_id: str, session_id: str, stub_mode: bool) -> None:
    """
    Execute the LangGraph pipeline in a background thread.
    Updates _JOB_STORE and SQLite JobRecord atomically throughout.
    """
    _update_job(
        job_id,
        status=JobStatus.running,
        started_at=datetime.now(timezone.utc).isoformat(),
        progress_note="Initializing processing pipeline…",
    )

    db: Session = SessionLocal()
    try:
        upload_dir = storage_service.get_session_upload_dir(session_id)
        app_record = db.query(Application).filter_by(session_id=session_id).first()
        target_form_path = app_record.target_form_path if app_record else None

        if not target_form_path or not os.path.exists(target_form_path):
            form_files = glob(os.path.join(upload_dir, "form_*"))
            target_form_path = form_files[0] if form_files else None

        if not target_form_path or not os.path.exists(target_form_path):
            raise FileNotFoundError(f"Target form not found for session {session_id}")

        state = initial_state(session_id=session_id, target_form_path=target_form_path)

        doc_files = glob(os.path.join(upload_dir, "docs", "*"))
        discovered_docs = []
        for df in doc_files:
            p_count = 1
            if df.lower().endswith(".pdf"):
                try:
                    d = pymupdf.open(df)
                    p_count = len(d)
                    d.close()
                except Exception:
                    pass
            discovered_docs.append({
                "path": df,
                "doc_type": None,
                "total_pages": p_count,
                "pages_processed": [],
            })

        if discovered_docs:
            state["supplied_docs"] = discovered_docs
            state["total_pages"] = sum(d["total_pages"] for d in discovered_docs)
        elif stub_mode:
            state["supplied_docs"] = [{"path": "stub.pdf", "doc_type": None, "total_pages": 1, "pages_processed": []}]
            state["total_pages"] = 1

        _update_job(job_id, progress_note="Executing multi-agent workflow…")

        graph = get_graph()
        config = {"configurable": {"thread_id": session_id}}
        if type(graph).__name__ == "CompiledStateGraph":
            for update in graph.stream(state, config=config, stream_mode="updates"):
                if isinstance(update, dict):
                    for node_name in update.keys():
                        if node_name in _STAGE_LABELS:
                            _update_job(job_id, progress_note=_STAGE_LABELS[node_name])
            snap = graph.get_state(config)
            result = dict(snap.values) if snap and snap.values else {}
        else:
            result = graph.invoke(state, config=config)

        # Build output
        _update_job(job_id, progress_note="Generating filled PDF and manifest…")
        mapped_fields = result.get("mapped_fields", {})
        manifest = result.get("manifest", [])
        cum_fields = result.get("cumulative_fields", {})
        extracted_clean = {k: v for k, v in cum_fields.items() if not k.startswith("_") and v is not None}
        if not manifest and (extracted_clean or mapped_fields):
            from app.agents.map_agent import build_draft_manifest
            manifest = build_draft_manifest(result)
        fields_to_fill = dict(extracted_clean)
        fields_to_fill.update({k: v for k, v in mapped_fields.items() if v is not None})

        output_pdf_url = None
        manifest_url   = None

        if fields_to_fill and target_form_path and os.path.exists(target_form_path):
            output_pdf_path = storage_service.get_output_path(session_id, "filled_application.pdf")
            pdf_service.generate_filled_pdf(target_form_path, fields_to_fill, output_pdf_path)
            output_pdf_url = f"/api/v1/process/download/{session_id}"

            manifest_path = storage_service.get_output_path(session_id, "manifest.json")
            with open(manifest_path, "w", encoding="utf-8") as mf:
                json.dump(manifest, mf, indent=2)
            manifest_url = f"/api/v1/process/manifest/{session_id}"

        has_flags = bool(result.get("human_review_flags"))
        if app_record:
            app_record.route_history = result.get("route_history", [])
            if output_pdf_url:
                app_record.output_pdf_path = storage_service.get_output_path(session_id, "filled_application.pdf")
            app_record.status = "review_required" if has_flags else "completed"
            db.commit()

        try:
            from app.services.audit_service import sync_graph_route_audit
            sync_graph_route_audit(
                db,
                application_id=session_id,
                owner_username=app_record.owner_username if app_record else None,
                route_history=result.get("route_history", []),
                execution_id=job_id,
                inference_confidence=float(result.get("inference_confidence", 1.0)),
                retry_count=int(result.get("retry_count", 0)),
                error_msg=result.get("error"),
                has_review_flags=has_flags,
            )
        except Exception:
            pass

        result_payload = {
            "route_history":       result.get("route_history", []),
            "schema_source":       result.get("schema_source", "unknown"),
            "human_review_flags":  [
                f.model_dump() if hasattr(f, "model_dump") else f
                for f in result.get("human_review_flags", [])
            ],
            "output_pdf_url":  output_pdf_url,
            "manifest_url":    manifest_url,
            "manifest":        manifest if isinstance(manifest, list) else [],
            "extracted_fields": extracted_clean,
        }

        _update_job(
            job_id,
            status=JobStatus.done,
            finished_at=datetime.now(timezone.utc).isoformat(),
            progress_note="Review required." if has_flags else "Pipeline completed successfully.",
            result=result_payload,
        )

    except Exception as exc:
        _update_job(
            job_id,
            status=JobStatus.error,
            finished_at=datetime.now(timezone.utc).isoformat(),
            error_detail=str(exc),
            progress_note="Job failed.",
        )
    finally:
        db.close()


# ── Endpoints ─────────────────────────────────────────────────────────────────

@router.post("/submit", response_model=JobSubmitResponse)
def submit_job(
    req: JobSubmitRequest,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
    current_user: dict[str, Any] = Depends(get_current_user),
):
    """
    Submit a background fill job for a session.
    Returns a job_id immediately; poll /status/{job_id} to check progress.
    """
    storage_service.validate_session_id(req.session_id)
    verify_session_access(db, req.session_id, current_user)
    job_id = str(uuid.uuid4())
    now_iso = datetime.now(timezone.utc).isoformat()

    job_dict = {
        "job_id":       job_id,
        "session_id":   req.session_id,
        "owner_username": current_user.get("username"),
        "status":       JobStatus.pending,
        "submitted_at": now_iso,
        "started_at":   None,
        "finished_at":  None,
        "progress_note": "Job queued.",
        "error_detail": None,
        "result":       None,
    }
    with _JOB_LOCK:
        _JOB_STORE[job_id] = job_dict
    _persist_job(job_dict)

    background_tasks.add_task(_run_job, job_id, req.session_id, req.stub_mode)

    return JobSubmitResponse(
        job_id=job_id,
        session_id=req.session_id,
        status="pending",
        submitted_at=now_iso,
    )


@router.get("/status/{job_id}", response_model=JobStatusResponse)
def get_job_status(
    job_id: str,
    db: Session = Depends(get_db),
    current_user: dict[str, Any] = Depends(get_current_user),
):
    """
    Poll the status of a submitted background job.
    Possible statuses: pending | running | done | error
    """
    job = _load_job(job_id, db)
    if not job:
        raise HTTPException(status_code=404, detail=f"Job '{job_id}' not found.")

    if job.get("owner_username") and job["owner_username"] != current_user.get("username"):
        raise HTTPException(status_code=403, detail="Access denied: job belongs to another user.")

    return JobStatusResponse(
        job_id=job["job_id"],
        session_id=job["session_id"],
        status=job["status"],
        submitted_at=job["submitted_at"],
        started_at=job.get("started_at"),
        finished_at=job.get("finished_at"),
        progress_note=job.get("progress_note"),
        error_detail=job.get("error_detail"),
    )


@router.get("/result/{job_id}", response_model=JobResultResponse)
def get_job_result(
    job_id: str,
    db: Session = Depends(get_db),
    current_user: dict[str, Any] = Depends(get_current_user),
):
    """
    Retrieve the full result payload of a completed job.
    Returns 409 if the job has not yet finished.
    """
    job = _load_job(job_id, db)
    if not job:
        raise HTTPException(status_code=404, detail=f"Job '{job_id}' not found.")

    if job.get("owner_username") and job["owner_username"] != current_user.get("username"):
        raise HTTPException(status_code=403, detail="Access denied: job belongs to another user.")

    if job["status"] not in (JobStatus.done, JobStatus.error):
        raise HTTPException(
            status_code=409,
            detail=f"Job '{job_id}' has not finished yet (status: {job['status']}). Poll /status/{job_id} first.",
        )

    result = job.get("result") or {}

    return JobResultResponse(
        job_id=job["job_id"],
        session_id=job["session_id"],
        status=job["status"],
        route_history=result.get("route_history", []),
        schema_source=result.get("schema_source", "unknown"),
        human_review_flags=result.get("human_review_flags", []),
        output_pdf_url=result.get("output_pdf_url"),
        manifest_url=result.get("manifest_url"),
        manifest=result.get("manifest", []),
        extracted_fields=result.get("extracted_fields", {}),
    )
