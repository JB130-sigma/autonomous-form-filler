"""
routers/review.py
------------------
Endpoints for Human-in-the-Loop review:
- Retrieving active review flags with plain-language explanations
- Resolving issues (manual field correction, accepting best guesses, or re-uploading)
- Resuming graph execution from the persisted checkpointer
"""

from __future__ import annotations

import os
from typing import Any, Optional
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.db.session import get_db
from app.graph.build_graph import get_graph
from app.routers.auth import get_current_user, verify_session_access
from app.services import pdf_service, storage_service

router = APIRouter(dependencies=[Depends(get_current_user)])


class ReviewResumeRequest(BaseModel):
    session_id: str
    corrections: dict[str, Any] = {}
    accept_inferred: bool = False


class ReviewFlagsResponse(BaseModel):
    session_id: str
    has_blocking_flags: bool
    flags: list[dict]
    validation_results: list[dict]
    schema_source: str


@router.get("/{session_id}/flags", response_model=ReviewFlagsResponse)
def get_review_flags(
    session_id: str,
    db: Session = Depends(get_db),
    current_user: dict[str, Any] = Depends(get_current_user),
):
    """
    Retrieve active review flags and validation issues for a session.
    """
    storage_service.validate_session_id(session_id)
    verify_session_access(db, session_id, current_user)
    graph = get_graph()
    config = {"configurable": {"thread_id": session_id}}
    state_snapshot = graph.get_state(config)

    if not state_snapshot or not state_snapshot.values:
        return ReviewFlagsResponse(
            session_id=session_id,
            has_blocking_flags=False,
            flags=[],
            validation_results=[],
            schema_source="unknown",
        )

    state_vals = state_snapshot.values
    flags = state_vals.get("human_review_flags", [])
    has_blocking = any(
        (f.get("severity") == "blocking" if isinstance(f, dict) else f.severity == "blocking")
        for f in flags
    )

    return ReviewFlagsResponse(
        session_id=session_id,
        has_blocking_flags=has_blocking,
        flags=flags,
        validation_results=state_vals.get("validation_results", []),
        schema_source=state_vals.get("schema_source", "unknown"),
    )


@router.post("/resume")
def resume_after_review(
    req: ReviewResumeRequest,
    db: Session = Depends(get_db),
    current_user: dict[str, Any] = Depends(get_current_user),
):
    """
    Apply user corrections to the checkpointed state and resume graph execution.
    """
    storage_service.validate_session_id(req.session_id)
    verify_session_access(db, req.session_id, current_user)
    graph = get_graph()
    config = {"configurable": {"thread_id": req.session_id}}
    snapshot = graph.get_state(config)

    if not snapshot or not snapshot.values:
        raise HTTPException(status_code=404, detail="No active session found with this ID.")

    current_state = dict(snapshot.values)
    cumulative = dict(current_state.get("cumulative_fields", {}))

    # Apply user-submitted field corrections
    for field, val in req.corrections.items():
        cumulative[field] = val

    # Clear review flags that were resolved by user corrections
    remaining_flags = [
        f for f in current_state.get("human_review_flags", [])
        if (f.get("field_name") if isinstance(f, dict) else f.field_name) not in req.corrections
    ]

    # Re-evaluate validation results for corrected fields
    updated_vr = []
    for vr in current_state.get("validation_results", []):
        f_name = vr.get("field_name") if isinstance(vr, dict) else vr.field_name
        if f_name in req.corrections:
            vr_dict = dict(vr) if isinstance(vr, dict) else vr.model_dump()
            vr_dict["status"] = "passed"
            vr_dict["reason"] = f"Field '{f_name}' manually verified and updated by applicant."
            updated_vr.append(vr_dict)
        else:
            updated_vr.append(vr)

    # Update graph state
    graph.update_state(
        config,
        {
            "cumulative_fields": cumulative,
            "human_review_flags": remaining_flags,
            "validation_results": updated_vr,
            "retry_count": 0,  # Reset retry count after human resolution
        },
    )

    # Resume graph execution
    resumed_result = graph.invoke(None, config=config)

    # Generate output PDF if mapping produced fields
    mapped_fields = resumed_result.get("mapped_fields", {})
    cum_fields = resumed_result.get("cumulative_fields", {})
    fields_to_fill = {k: v for k, v in cum_fields.items() if not k.startswith("_") and v is not None}
    fields_to_fill.update({k: v for k, v in mapped_fields.items() if v is not None})
    output_pdf_url = None
    target_form_path = resumed_result.get("target_form_path")

    if fields_to_fill and target_form_path and os.path.exists(target_form_path):
        out_pdf = storage_service.get_output_path(req.session_id, "filled_application.pdf")
        pdf_service.generate_filled_pdf(target_form_path, fields_to_fill, out_pdf)
        output_pdf_url = f"/api/v1/process/download/{req.session_id}"

    return {
        "session_id": req.session_id,
        "status": "resumed",
        "route_history": resumed_result.get("route_history", []),
        "human_review_flags": resumed_result.get("human_review_flags", []),
        "output_pdf_url": output_pdf_url,
    }


class ReviewDecisionRequest(BaseModel):
    session_id: str
    action: str  # "confirm" | "reject" | "not_applicable" | "approve"
    field_name: Optional[str] = None
    value: Optional[Any] = None


@router.get("/{session_id}/details")
def get_review_details(
    session_id: str,
    lang: str = "en",
    db: Session = Depends(get_db),
    current_user: dict[str, Any] = Depends(get_current_user),
):
    """
    Return full review inspection payload: extracted fields, mapped fields, manifest,
    missing fields with localized questions (en/hi/mr), and conflicts.
    """
    from app.services.translation_service import localize_field_question

    storage_service.validate_session_id(session_id)
    app_record = verify_session_access(db, session_id, current_user)
    graph = get_graph()
    config = {"configurable": {"thread_id": session_id}}
    snap = graph.get_state(config)
    vals = dict(snap.values) if snap and snap.values else {}

    cum = vals.get("cumulative_fields", {})
    extracted = {k: v for k, v in cum.items() if not k.startswith("_") and v is not None}
    flags = vals.get("human_review_flags", [])
    questions = []
    for f in flags:
        fn = f.get("field_name") if isinstance(f, dict) else getattr(f, "field_name", None)
        msg = f.get("message") if isinstance(f, dict) else getattr(f, "message", "")
        if fn:
            questions.append({
                "field_name": fn,
                "question": localize_field_question(fn, msg, lang=lang),
                "lang": lang,
            })

    return {
        "session_id": session_id,
        "status": app_record.status if app_record else "unknown",
        "extracted_fields": extracted,
        "mapped_fields": vals.get("mapped_fields", {}),
        "manifest": vals.get("manifest", []),
        "flags": flags,
        "questions": questions,
        "validation_results": vals.get("validation_results", []),
        "conflicts": cum.get("_conflicts", {}),
        "approved": bool(cum.get("_approved", False)),
    }


@router.post("/decision")
def apply_review_decision(
    req: ReviewDecisionRequest,
    db: Session = Depends(get_db),
    current_user: dict[str, Any] = Depends(get_current_user),
):
    """Apply confirm, reject, not_applicable, or final approve decisions during human review."""
    storage_service.validate_session_id(req.session_id)
    app_record = verify_session_access(db, req.session_id, current_user)
    graph = get_graph()
    config = {"configurable": {"thread_id": req.session_id}}
    snap = graph.get_state(config)
    if not snap or not snap.values:
        raise HTTPException(status_code=404, detail="No active session found with this ID.")

    state = dict(snap.values)
    cum = dict(state.get("cumulative_fields", {}))
    flags = list(state.get("human_review_flags", []))

    if req.action == "confirm" and req.field_name:
        if req.value is not None:
            cum[req.field_name] = req.value
        flags = [f for f in flags if (f.get("field_name") if isinstance(f, dict) else f.field_name) != req.field_name]
    elif req.action == "not_applicable" and req.field_name:
        cum[req.field_name] = "N/A"
        flags = [f for f in flags if (f.get("field_name") if isinstance(f, dict) else f.field_name) != req.field_name]
    elif req.action == "reject" and req.field_name:
        cum.pop(req.field_name, None)
    elif req.action == "approve":
        cum["_approved"] = True
        if app_record:
            app_record.status = "approved"
            db.commit()
    else:
        raise HTTPException(status_code=400, detail="Unsupported decision action or missing field_name.")

    graph.update_state(config, {"cumulative_fields": cum, "human_review_flags": flags})
    try:
        from app.services.audit_service import record_audit_event
        record_audit_event(
            db,
            application_id=req.session_id,
            owner_username=current_user.get("username"),
            agent_name="human_review_agent",
            execution_status="success",
            human_decision=f"{req.action}: {req.field_name or 'application'} -> {req.value or ''}".strip(),
        )
    except Exception:
        pass
    return {
        "session_id": req.session_id,
        "action": req.action,
        "remaining_flags": len(flags),
        "approved": bool(cum.get("_approved", False)),
    }
