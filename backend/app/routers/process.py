"""
routers/process.py
-------------------
Triggers a graph run for a session and returns the resulting state.
Generates output PDF and JSON manifest upon successful completion.
"""

from __future__ import annotations

import json
import os
import uuid
from glob import glob
from typing import Any, Optional
import pymupdf
from fastapi import APIRouter, Depends, HTTPException, Response
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.db.models import Application, UserProfile
from app.db.session import get_db
from app.engine.cli import run_form_fill_pipeline
from app.graph.build_graph import get_graph
from app.graph.state import initial_state
from app.routers.auth import get_current_user, verify_session_access
from app.services import pdf_service, storage_service
from app.services.audit_service import sync_graph_route_audit
import time

router = APIRouter(dependencies=[Depends(get_current_user)])


class ProcessRequest(BaseModel):
    session_id: str
    stub_mode: bool = False
    execution_mode: str = "offline"


class ProcessResponse(BaseModel):
    session_id: str
    route_history: list[str]
    human_review_flags: list[dict]
    validation_results: list[dict]
    manifest: list[dict]
    schema_source: str
    output_pdf_path: Optional[str] = None
    output_pdf_url: Optional[str] = None
    manifest_url: Optional[str] = None
    extracted_fields: dict[str, Any] = {}


class EngineFillRequest(BaseModel):
    session_id: Optional[str] = None
    pdf_path: Optional[str] = None
    profile_data: dict[str, Any] = Field(default_factory=dict)
    sample_mode: bool = False


class EngineFillResponse(BaseModel):
    session_id: str
    status: str
    output_pdf_path: str
    output_pdf_url: Optional[str] = None
    fill_report_path: str
    fill_report_url: Optional[str] = None
    total_fields: int
    filled_count: int
    needs_review_count: int
    n_a_count: int
    triage: dict[str, Any]
    report: dict[str, Any]


@router.post("/run", response_model=ProcessResponse)
def run_process(
    req: ProcessRequest,
    db: Session = Depends(get_db),
    current_user: dict[str, Any] = Depends(get_current_user),
):
    """
    Trigger the LangGraph orchestrator run for the given session.
    Loads uploaded files, runs graph, generates filled PDF and JSON manifest.
    """
    storage_service.validate_session_id(req.session_id)
    app_record = verify_session_access(db, req.session_id, current_user)
    graph = get_graph()
    upload_dir, output_dir = storage_service.ensure_session_dirs(req.session_id)

    # 1. Retrieve session record
    target_form_path = app_record.target_form_path if app_record else None

    # Fallback to search uploads directory if not in DB
    if not target_form_path or not os.path.exists(target_form_path):
        form_files = glob(os.path.join(upload_dir, "form_*"))
        if form_files:
            target_form_path = form_files[0]
        else:
            target_form_path = os.path.join(upload_dir, "target_form.pdf")

    state = initial_state(
        session_id=req.session_id,
        target_form_path=target_form_path,
    )

    # 2. Discover uploaded supporting documents in uploads/{session_id}/docs/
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
    elif req.stub_mode:
        state["supplied_docs"] = [
            {
                "path": "stub_aadhaar.pdf",
                "doc_type": None,
                "total_pages": 1,
                "pages_processed": [],
            }
        ]
        state["total_pages"] = 1

    # 3. Invoke LangGraph
    if req.execution_mode in ("offline", "online"):
        state["execution_mode"] = req.execution_mode  # type: ignore[assignment]
    t0 = time.perf_counter()
    config = {"configurable": {"thread_id": req.session_id}}
    result = graph.invoke(state, config=config)
    duration_ms = round((time.perf_counter() - t0) * 1000.0, 2)

    sync_graph_route_audit(
        db,
        application_id=req.session_id,
        owner_username=current_user.get("username"),
        route_history=result.get("route_history", []),
        inference_confidence=float(result.get("inference_confidence", 1.0)),
        retry_count=int(result.get("retry_count", 0)),
        error_msg=result.get("error"),
        has_review_flags=bool(result.get("human_review_flags")),
        total_duration_ms=duration_ms,
    )

    # 4. Generate filled PDF & Manifest if mapped_fields produced
    mapped_fields = result.get("mapped_fields", {})
    manifest = result.get("manifest", [])
    output_pdf_path = None
    output_pdf_url = None
    manifest_url = None

    # Merge all extracted clean cumulative fields with mapped_fields so no field is left blank
    cum_fields = result.get("cumulative_fields", {})
    extracted_clean = {k: v for k, v in cum_fields.items() if not k.startswith("_") and v is not None}
    if not manifest and (extracted_clean or mapped_fields):
        from app.agents.map_agent import build_draft_manifest
        manifest = build_draft_manifest(result)

    fields_to_fill = dict(extracted_clean)
    fields_to_fill.update({k: v for k, v in mapped_fields.items() if v is not None})

    if fields_to_fill and target_form_path and os.path.exists(target_form_path):
        output_pdf_path = storage_service.get_output_path(req.session_id, "filled_application.pdf")
        pdf_service.generate_filled_pdf(target_form_path, fields_to_fill, output_pdf_path)
        output_pdf_url = f"/api/v1/process/download/{req.session_id}"

        # Save manifest
        manifest_path = storage_service.get_output_path(req.session_id, "manifest.json")
        with open(manifest_path, "w", encoding="utf-8") as f:
            json.dump(manifest, f, indent=2)
        manifest_url = f"/api/v1/process/manifest/{req.session_id}"

    # 5. Update DB record if present
    if app_record:
        app_record.route_history = result.get("route_history", [])
        if manifest:
            app_record.manifest_json = json.dumps(manifest)
        if output_pdf_path:
            app_record.output_pdf_path = output_pdf_path
        app_record.status = "completed" if not result.get("human_review_flags") else "review_required"
        db.commit()

    # 6. Auto-save extracted verified fields to persistent UserProfile
    if extracted_clean:
        owner_username = current_user.get("username") or "dev-user"
        try:
            profile = db.query(UserProfile).filter_by(owner_username=owner_username).first()
            merged: dict[str, Any] = {}
            if profile and profile.fields_json:
                loaded = json.loads(profile.fields_json)
                if isinstance(loaded, dict):
                    merged = loaded
            for k, v in extracted_clean.items():
                if v is not None and str(v).strip() != "":
                    merged[str(k)] = v
            if profile is None:
                profile = UserProfile(owner_username=owner_username, fields_json=json.dumps(merged))
                db.add(profile)
            else:
                profile.fields_json = json.dumps(merged)
            db.commit()
        except Exception:
            db.rollback()

    return ProcessResponse(
        session_id=req.session_id,
        route_history=result.get("route_history", []),
        human_review_flags=result.get("human_review_flags", []),
        validation_results=result.get("validation_results", []),
        manifest=manifest,
        schema_source=result.get("schema_source", "unknown"),
        output_pdf_path=output_pdf_path,
        output_pdf_url=output_pdf_url,
        manifest_url=manifest_url,
        extracted_fields=extracted_clean,
    )


@router.get("/history")
def get_processing_history(
    db: Session = Depends(get_db),
    current_user: dict[str, Any] = Depends(get_current_user),
):
    """List processing sessions owned by the current user for history & session recovery."""
    uname = current_user.get("username")
    records = (
        db.query(Application)
        .filter_by(owner_username=uname)
        .order_by(Application.updated_at.desc())
        .limit(25)
        .all()
    )
    return {
        "sessions": [
            {
                "session_id": r.session_id,
                "form_type": r.form_type,
                "schema_source": r.schema_source,
                "status": r.status,
                "total_pages": r.total_pages,
                "has_output_pdf": bool(r.output_pdf_path and os.path.exists(r.output_pdf_path)),
                "updated_at": r.updated_at.isoformat() if r.updated_at else None,
            }
            for r in records
        ]
    }


@router.get("/download/{session_id}")
def download_filled_pdf(
    session_id: str,
    db: Session = Depends(get_db),
    current_user: dict[str, Any] = Depends(get_current_user),
):
    """Download the generated filled application PDF."""
    storage_service.validate_session_id(session_id)
    verify_session_access(db, session_id, current_user)
    pdf_path = storage_service.get_output_path(session_id, "filled_application.pdf")
    if not os.path.exists(pdf_path):
        raise HTTPException(status_code=404, detail="Filled PDF not found for this session.")
    return FileResponse(pdf_path, media_type="application/pdf", filename=f"filled_{session_id}.pdf")


@router.get("/manifest/{session_id}")
def download_manifest(
    session_id: str,
    db: Session = Depends(get_db),
    current_user: dict[str, Any] = Depends(get_current_user),
):
    """Download the output manifest JSON."""
    storage_service.validate_session_id(session_id)
    verify_session_access(db, session_id, current_user)
    manifest_path = storage_service.get_output_path(session_id, "manifest.json")
    if not os.path.exists(manifest_path):
        raise HTTPException(status_code=404, detail="Manifest not found for this session.")
    return FileResponse(manifest_path, media_type="application/json", filename=f"manifest_{session_id}.json")


@router.post("/engine-fill", response_model=EngineFillResponse)
def engine_fill(
    req: EngineFillRequest,
    db: Session = Depends(get_db),
    current_user: dict[str, Any] = Depends(get_current_user),
):
    """
    Triggers the 7-stage engine pipeline programmatically.
    Takes an existing session_id with an uploaded target form, or a pdf_path strictly inside UPLOAD_DIR.
    """
    session_id = req.session_id or str(uuid.uuid4())
    storage_service.validate_session_id(session_id)
    app_record = verify_session_access(db, session_id, current_user)
    upload_dir, output_dir = storage_service.ensure_session_dirs(session_id)

    target_pdf = None
    if req.pdf_path:
        if not storage_service.is_within_directory(req.pdf_path, storage_service.UPLOAD_DIR):
            raise HTTPException(
                status_code=403,
                detail="Access denied: pdf_path must reside within the approved upload storage directory.",
            )
        if os.path.exists(req.pdf_path):
            target_pdf = os.path.realpath(req.pdf_path)

    if not target_pdf:
        if app_record and app_record.target_form_path and os.path.exists(app_record.target_form_path):
            target_pdf = app_record.target_form_path
        else:
            form_files = glob(os.path.join(upload_dir, "form_*")) or glob(os.path.join(upload_dir, "*.pdf"))
            if form_files:
                target_pdf = form_files[0]

    if not target_pdf or not os.path.exists(target_pdf):
        raise HTTPException(status_code=400, detail="Form PDF not found. Provide a valid 'pdf_path' or upload a form.")

    output_pdf = storage_service.get_output_path(session_id, "engine_filled.pdf")
    report_json = storage_service.get_output_path(session_id, "fill_report.json")

    try:
        res = run_form_fill_pipeline(
            pdf_path=target_pdf,
            profile=req.profile_data,
            output_path=output_pdf,
            sample_mode=req.sample_mode,
            report_path=report_json,
        )
    except Exception:
        raise HTTPException(status_code=500, detail="Engine pipeline failed while processing the PDF.")

    if not app_record:
        app_record = Application(
            session_id=session_id,
            owner_username=current_user.get("username"),
            target_form_path=target_pdf,
            output_pdf_path=output_pdf,
            status="completed" if res["status"] == "SUCCESS" else "review_required",
        )
        db.add(app_record)
    else:
        app_record.output_pdf_path = output_pdf
        app_record.status = "completed" if res["status"] == "SUCCESS" else "review_required"
    db.commit()

    return EngineFillResponse(
        session_id=session_id,
        status=res["status"],
        output_pdf_path=output_pdf,
        output_pdf_url=f"/api/v1/process/download-engine/{session_id}",
        fill_report_path=report_json,
        fill_report_url=f"/api/v1/process/report/{session_id}",
        total_fields=res["total_fields"],
        filled_count=res["filled_count"],
        needs_review_count=res["needs_review_count"],
        n_a_count=res["n_a_count"],
        triage=res["triage"],
        report=res.get("report", {}),
    )


@router.get("/download-engine/{session_id}")
def download_engine_pdf(
    session_id: str,
    db: Session = Depends(get_db),
    current_user: dict[str, Any] = Depends(get_current_user),
):
    """Download the engine-generated filled PDF."""
    storage_service.validate_session_id(session_id)
    verify_session_access(db, session_id, current_user)
    pdf_path = storage_service.get_output_path(session_id, "engine_filled.pdf")
    if not os.path.exists(pdf_path):
        raise HTTPException(status_code=404, detail="Engine filled PDF not found for this session.")
    return FileResponse(pdf_path, media_type="application/pdf", filename=f"engine_filled_{session_id}.pdf")


@router.get("/report/{session_id}")
def download_fill_report(
    session_id: str,
    db: Session = Depends(get_db),
    current_user: dict[str, Any] = Depends(get_current_user),
):
    """Download the engine fill report JSON."""
    storage_service.validate_session_id(session_id)
    verify_session_access(db, session_id, current_user)
    report_path = storage_service.get_output_path(session_id, "fill_report.json")
    if not os.path.exists(report_path):
        raise HTTPException(status_code=404, detail="Fill report not found for this session.")
    return FileResponse(report_path, media_type="application/json", filename=f"fill_report_{session_id}.json")


@router.get("/preview-metadata/{session_id}")
def get_preview_metadata(
    session_id: str,
    db: Session = Depends(get_db),
    current_user: dict[str, Any] = Depends(get_current_user),
):
    """
    Returns detected form schema fields, bounding boxes, and total pages for layout inspection.
    """
    storage_service.validate_session_id(session_id)
    app_record = verify_session_access(db, session_id, current_user)
    upload_dir = storage_service.get_session_upload_dir(session_id)
    target_form_path = app_record.target_form_path if app_record else None

    if not target_form_path or not os.path.exists(target_form_path):
        form_files = glob(os.path.join(upload_dir, "form_*"))
        if form_files:
            target_form_path = form_files[0]
        else:
            target_form_path = os.path.join(upload_dir, "target_form.pdf")

    if not os.path.exists(target_form_path):
        raise HTTPException(status_code=404, detail="Target form not found for session.")

    from app.engine.field_detector import discover_form_schema
    schema = discover_form_schema(target_form_path)

    return {
        "session_id": session_id,
        "form_fingerprint": schema.form_fingerprint,
        "total_pages": schema.total_pages,
        "fields": [
            {
                "id": f.id,
                "page": f.page,
                "label_text": f.label_text,
                "field_type": f.field_type,
                "geometry": f.geometry,
                "max_chars": f.max_chars,
                "is_protected": f.is_protected,
                "semantic_type": f.semantic_type,
            }
            for f in schema.fields
        ],
    }


@router.get("/preview-page/{session_id}/{page_num}")
def get_preview_page(
    session_id: str,
    page_num: int,
    db: Session = Depends(get_db),
    current_user: dict[str, Any] = Depends(get_current_user),
):
    """
    Renders an annotated PNG review overlay for a single page of the target form.
    Draws detected field boxes, IDs, and types over the form.
    """
    storage_service.validate_session_id(session_id)
    app_record = verify_session_access(db, session_id, current_user)
    upload_dir = storage_service.get_session_upload_dir(session_id)
    target_form_path = app_record.target_form_path if app_record else None

    if not target_form_path or not os.path.exists(target_form_path):
        form_files = glob(os.path.join(upload_dir, "form_*"))
        if form_files:
            target_form_path = form_files[0]
        else:
            target_form_path = os.path.join(upload_dir, "target_form.pdf")

    if not os.path.exists(target_form_path):
        raise HTTPException(status_code=404, detail="Target form not found for session.")

    import fitz
    from app.engine.field_detector import discover_form_schema
    schema = discover_form_schema(target_form_path)

    doc = fitz.open(target_form_path)
    total_pages = len(doc)
    if page_num < 0 or page_num >= total_pages:
        doc.close()
        raise HTTPException(status_code=400, detail=f"Page number {page_num} out of range (0..{total_pages - 1}).")

    page = doc[page_num]
    page_fields = [f for f in schema.fields if f.page == page_num]

    # Draw bounding boxes and field identifiers directly onto page canvas
    for f in page_fields:
        x0, y0, x1, y1 = f.geometry
        r = fitz.Rect(x0, y0, x1, y1)
        color = (0.8, 0, 0) if f.is_protected else ((0, 0.6, 0) if f.field_type == "checkbox" else (0, 0.2, 0.8))
        page.draw_rect(r, color=color, width=1.5)
        page.insert_text(
            fitz.Point(x0 + 1, max(y0 - 2, 8)),
            f"{f.id} [{f.field_type}]",
            fontsize=7,
            color=color,
        )

    pix = page.get_pixmap(dpi=150)
    png_bytes = pix.tobytes("png")
    doc.close()

    return Response(content=png_bytes, media_type="image/png")

