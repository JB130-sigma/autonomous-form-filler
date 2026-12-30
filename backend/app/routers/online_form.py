"""
app/routers/online_form.py
--------------------------
Authenticated REST endpoints for safe Playwright-based online web form filling:
  - POST /api/v1/online-form/inspect
  - POST /api/v1/online-form/preview-fill
  - POST /api/v1/online-form/submit  (requires explicit_user_approval=True)
  - GET  /api/v1/online-form/screenshot/{run_id}
"""

from __future__ import annotations

import json
import os
import uuid
from glob import glob
from typing import Any, Optional

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.db.models import OnlineFormRun
from app.db.session import get_db
from app.graph.build_graph import get_graph
from app.routers.auth import get_current_user, verify_session_access
from app.services import online_form_service, storage_service
from app.services.audit_service import record_audit_event

router = APIRouter(dependencies=[Depends(get_current_user)])


class OnlineInspectRequest(BaseModel):
    session_id: str
    target_url: str
    field_overrides: dict[str, Any] = Field(default_factory=dict)
    multi_step_next_selector: Optional[str] = None


class OnlinePreviewRequest(BaseModel):
    session_id: str
    target_url: str
    field_overrides: dict[str, Any] = Field(default_factory=dict)
    multi_step_next_selector: Optional[str] = None


class OnlineSubmitRequest(BaseModel):
    run_id: str
    explicit_user_approval: bool = False
    legal_declaration_approved: bool = False
    submit_selector: Optional[str] = None
    multi_step_next_selector: Optional[str] = None


def _get_session_profile(session_id: str, overrides: dict[str, Any]) -> dict[str, Any]:
    profile: dict[str, Any] = {}
    try:
        graph = get_graph()
        snap = graph.get_state({"configurable": {"thread_id": session_id}})
        if snap and snap.values:
            cum = snap.values.get("cumulative_fields") or {}
            profile.update({k: v for k, v in cum.items() if not str(k).startswith("_") and v is not None})
            profile.update({k: v for k, v in (snap.values.get("mapped_fields") or {}).items() if v is not None})
    except Exception:
        pass
    profile.update({k: v for k, v in overrides.items() if v is not None})
    return profile


@router.post("/inspect")
def inspect_online_form(
    req: OnlineInspectRequest,
    db: Session = Depends(get_db),
    current_user: dict[str, Any] = Depends(get_current_user),
):
    storage_service.validate_session_id(req.session_id)
    verify_session_access(db, req.session_id, current_user)
    try:
        online_form_service.validate_online_target_url(req.target_url)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    res = online_form_service.run_playwright_action(
        action="inspect",
        url=req.target_url,
        multi_step_next_selector=req.multi_step_next_selector,
    )
    if res.get("status") == "error":
        raise HTTPException(status_code=502, detail=res.get("error") or "Inspection failed.")

    profile = _get_session_profile(req.session_id, req.field_overrides)
    discovered = res.get("discovered_fields", [])
    suggested = online_form_service.build_dom_field_mappings(discovered, profile)
    record_audit_event(
        db,
        application_id=req.session_id,
        owner_username=current_user.get("username"),
        agent_name="online_form_agent",
        execution_status=res.get("status", "inspected"),
        metadata={"url": req.target_url, "discovered_count": len(discovered)},
    )
    return {
        "session_id": req.session_id,
        "status": res.get("status"),
        "page_title": res.get("page_title", ""),
        "discovered_fields": discovered,
        "suggested_mappings": suggested,
        "error": res.get("error"),
    }


@router.post("/preview-fill")
def preview_online_form_fill(
    req: OnlinePreviewRequest,
    db: Session = Depends(get_db),
    current_user: dict[str, Any] = Depends(get_current_user),
):
    storage_service.validate_session_id(req.session_id)
    verify_session_access(db, req.session_id, current_user)
    try:
        online_form_service.validate_online_target_url(req.target_url)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))

    inspected = online_form_service.run_playwright_action(
        action="inspect",
        url=req.target_url,
        multi_step_next_selector=req.multi_step_next_selector,
    )
    if inspected.get("status") in ("error", "blocked_captcha_or_mfa"):
        record_audit_event(
            db,
            application_id=req.session_id,
            owner_username=current_user.get("username"),
            agent_name="online_form_agent",
            execution_status="blocked" if "blocked" in str(inspected.get("status")) else "failed",
            error_details=inspected.get("error"),
        )
        return {
            "run_id": None,
            "session_id": req.session_id,
            "status": inspected.get("status"),
            "error": inspected.get("error"),
            "filled_actions": [],
            "skipped_actions": [],
        }

    upload_dir = storage_service.get_session_upload_dir(req.session_id)
    doc_files = glob(os.path.join(upload_dir, "docs", "*"))
    profile = _get_session_profile(req.session_id, req.field_overrides)
    discovered = inspected.get("discovered_fields", [])
    mappings = online_form_service.build_dom_field_mappings(discovered, profile, doc_files=doc_files)

    run_id = str(uuid.uuid4())
    shot_path = storage_service.get_output_path(req.session_id, f"online_preview_{run_id}.png")
    preview_res = online_form_service.run_playwright_action(
        action="fill_preview",
        url=req.target_url,
        mappings=mappings,
        screenshot_path=shot_path,
        explicit_user_approval=False,
        legal_declaration_approved=False,
        multi_step_next_selector=req.multi_step_next_selector,
    )

    run_row = OnlineFormRun(
        run_id=run_id,
        session_id=req.session_id,
        owner_username=current_user.get("username"),
        target_url=req.target_url,
        status=preview_res.get("status", "preview_ready"),
        discovered_fields_json=json.dumps(discovered),
        planned_fills_json=json.dumps(mappings),
        screenshot_path=preview_res.get("screenshot_path"),
        explicit_approved=False,
        error_message=preview_res.get("error"),
    )
    db.add(run_row)
    db.commit()

    record_audit_event(
        db,
        application_id=req.session_id,
        owner_username=current_user.get("username"),
        agent_name="online_form_agent",
        execution_status=preview_res.get("status", "preview_ready"),
        error_details=preview_res.get("error"),
        metadata={"run_id": run_id, "filled_count": len(preview_res.get("filled_actions", []))},
    )

    return {
        "run_id": run_id,
        "session_id": req.session_id,
        "status": preview_res.get("status"),
        "page_title": preview_res.get("page_title", ""),
        "filled_actions": preview_res.get("filled_actions", []),
        "skipped_actions": preview_res.get("skipped_actions", []),
        "screenshot_url": f"/api/v1/online-form/screenshot/{run_id}" if preview_res.get("screenshot_path") else None,
        "error": preview_res.get("error"),
    }


@router.post("/submit")
def submit_online_form_with_approval(
    req: OnlineSubmitRequest,
    db: Session = Depends(get_db),
    current_user: dict[str, Any] = Depends(get_current_user),
):
    """Execute final online submission ONLY when explicit_user_approval=True."""
    if not req.explicit_user_approval:
        raise HTTPException(
            status_code=400,
            detail="Explicit user confirmation (explicit_user_approval=true) is required before submitting any online form.",
        )

    run_row = db.query(OnlineFormRun).filter_by(run_id=req.run_id).first()
    if not run_row:
        raise HTTPException(status_code=404, detail="Online form preview run not found.")
    verify_session_access(db, run_row.session_id, current_user)

    mappings = json.loads(run_row.planned_fills_json or "[]")
    shot_path = storage_service.get_output_path(run_row.session_id, f"online_submitted_{req.run_id}.png")
    sub_res = online_form_service.run_playwright_action(
        action="submit_approved",
        url=run_row.target_url,
        mappings=mappings,
        screenshot_path=shot_path,
        explicit_user_approval=True,
        legal_declaration_approved=req.legal_declaration_approved,
        multi_step_next_selector=req.multi_step_next_selector,
        submit_selector=req.submit_selector,
    )

    run_row.explicit_approved = True
    run_row.status = sub_res.get("status", "submitted")
    run_row.screenshot_path = sub_res.get("screenshot_path") or run_row.screenshot_path
    run_row.error_message = sub_res.get("error")
    db.commit()

    record_audit_event(
        db,
        application_id=run_row.session_id,
        owner_username=current_user.get("username"),
        agent_name="online_form_agent",
        execution_status="success" if sub_res.get("submitted") else "failed",
        human_decision=f"explicit_submit_approved={req.explicit_user_approval}, legal_approved={req.legal_declaration_approved}",
        error_details=sub_res.get("error"),
        metadata={"run_id": req.run_id, "final_url": sub_res.get("url")},
    )

    return {
        "run_id": req.run_id,
        "session_id": run_row.session_id,
        "status": sub_res.get("status"),
        "submitted": bool(sub_res.get("submitted")),
        "final_url": sub_res.get("url"),
        "page_title": sub_res.get("page_title", ""),
        "screenshot_url": f"/api/v1/online-form/screenshot/{req.run_id}",
        "error": sub_res.get("error"),
    }


@router.get("/screenshot/{run_id}")
def get_online_screenshot(
    run_id: str,
    db: Session = Depends(get_db),
    current_user: dict[str, Any] = Depends(get_current_user),
):
    run_row = db.query(OnlineFormRun).filter_by(run_id=run_id).first()
    if not run_row:
        raise HTTPException(status_code=404, detail="Run not found.")
    verify_session_access(db, run_row.session_id, current_user)
    if not run_row.screenshot_path or not os.path.exists(run_row.screenshot_path):
        raise HTTPException(status_code=404, detail="Screenshot not found.")
    return FileResponse(run_row.screenshot_path, media_type="image/png", filename=f"online_{run_id}.png")
