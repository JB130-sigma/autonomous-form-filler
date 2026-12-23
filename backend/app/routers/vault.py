"""
routers/vault.py
----------------
Persistent User Vault API so users never have to re-upload documents repeatedly.
Stores and serves per-user:
  - Previously uploaded supporting documents (deduplicated by SHA-256)
  - Accumulated extracted profile fields
  - Previously completed / filled forms with download URLs
"""

from __future__ import annotations

import json
import os
import shutil
from typing import Any, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.db.models import Application, UserDocument, UserProfile
from app.db.session import get_db
from app.routers.auth import get_current_user, verify_session_access
from app.services import storage_service

router = APIRouter(dependencies=[Depends(get_current_user)])


class UpdateProfileRequest(BaseModel):
    fields: dict[str, Any]
    replace: bool = False


class AttachVaultDocResponse(BaseModel):
    session_id: str
    doc_id: str
    doc_type: Optional[str] = None
    filename: str
    attached_path: str
    message: str


@router.get("")
def get_user_vault(
    db: Session = Depends(get_db),
    current_user: dict[str, Any] = Depends(get_current_user),
):
    """Return the authenticated user's saved documents, saved profile fields, and filled forms."""
    uname = current_user.get("username") or "dev-user"

    docs = (
        db.query(UserDocument)
        .filter_by(owner_username=uname)
        .order_by(UserDocument.updated_at.desc())
        .all()
    )
    saved_docs = []
    for d in docs:
        saved_docs.append({
            "doc_id": d.doc_id,
            "doc_type": d.doc_type or "other",
            "filename": d.original_filename,
            "total_pages": d.total_pages or 1,
            "exists": bool(d.stored_path and os.path.exists(d.stored_path)),
            "created_at": d.created_at.isoformat() if d.created_at else None,
            "updated_at": d.updated_at.isoformat() if d.updated_at else None,
        })

    profile = db.query(UserProfile).filter_by(owner_username=uname).first()
    profile_fields: dict[str, Any] = {}
    if profile and profile.fields_json:
        try:
            loaded = json.loads(profile.fields_json)
            if isinstance(loaded, dict):
                profile_fields = loaded
        except Exception:
            profile_fields = {}

    apps = (
        db.query(Application)
        .filter_by(owner_username=uname)
        .order_by(Application.updated_at.desc())
        .limit(50)
        .all()
    )
    filled_forms = []
    for a in apps:
        has_pdf = bool(a.output_pdf_path and os.path.exists(a.output_pdf_path))
        manifest_path = storage_service.get_output_path(a.session_id, "manifest.json")
        has_manifest = os.path.exists(manifest_path)
        filled_forms.append({
            "session_id": a.session_id,
            "form_type": a.form_type or "custom_form",
            "status": a.status,
            "total_pages": a.total_pages or 1,
            "has_output_pdf": has_pdf,
            "output_pdf_url": f"/api/v1/process/download/{a.session_id}" if has_pdf else None,
            "manifest_url": f"/api/v1/process/manifest/{a.session_id}" if has_manifest else None,
            "updated_at": a.updated_at.isoformat() if a.updated_at else None,
        })

    return {
        "username": uname,
        "documents": saved_docs,
        "profile_fields": profile_fields,
        "filled_forms": filled_forms,
    }


@router.post("/documents/{doc_id}/attach/{session_id}", response_model=AttachVaultDocResponse)
def attach_vault_document(
    doc_id: str,
    session_id: str,
    doc_type: Optional[str] = Query(default=None),
    db: Session = Depends(get_db),
    current_user: dict[str, Any] = Depends(get_current_user),
):
    """Copy a previously uploaded vault document into an active session without re-uploading."""
    storage_service.validate_session_id(session_id)
    uname = current_user.get("username") or "dev-user"

    vault_doc = db.query(UserDocument).filter_by(doc_id=doc_id, owner_username=uname).first()
    if not vault_doc:
        raise HTTPException(status_code=404, detail="Saved vault document not found.")
    if not vault_doc.stored_path or not os.path.exists(vault_doc.stored_path):
        raise HTTPException(status_code=404, detail="Saved document file is missing on disk.")

    app_record = verify_session_access(db, session_id, current_user)
    if app_record is None and not os.path.exists(os.path.join(storage_service.UPLOAD_DIR, session_id)):
        raise HTTPException(status_code=404, detail="Target session not found.")

    upload_dir, _ = storage_service.ensure_session_dirs(session_id)
    docs_dir = os.path.join(upload_dir, "docs")
    os.makedirs(docs_dir, exist_ok=True)

    ext = os.path.splitext(vault_doc.stored_path)[1].lower() or ".pdf"
    safe_base = os.path.basename(vault_doc.original_filename or "vault_doc")
    safe_name = f"vault_{doc_id[:8]}_{safe_base}"
    if not safe_name.lower().endswith(ext):
        safe_name = f"{safe_name}{ext}"
    # Keep filename filesystem-safe
    safe_name = "".join(c if c.isalnum() or c in "._-" else "_" for c in safe_name)
    dest_path = os.path.abspath(os.path.join(docs_dir, safe_name))
    if not storage_service.is_within_directory(dest_path, storage_service.UPLOAD_DIR):
        raise HTTPException(status_code=400, detail="Invalid destination path.")

    shutil.copy2(vault_doc.stored_path, dest_path)

    effective_doc_type = doc_type or vault_doc.doc_type
    if doc_type and vault_doc.doc_type != doc_type:
        vault_doc.doc_type = doc_type
        db.commit()

    return AttachVaultDocResponse(
        session_id=session_id,
        doc_id=vault_doc.doc_id,
        doc_type=effective_doc_type,
        filename=vault_doc.original_filename,
        attached_path=os.path.basename(dest_path),
        message=f"Reused saved document '{vault_doc.original_filename}' in this session.",
    )


@router.delete("/documents/{doc_id}")
def delete_vault_document(
    doc_id: str,
    db: Session = Depends(get_db),
    current_user: dict[str, Any] = Depends(get_current_user),
):
    """Delete a saved document from the authenticated user's vault."""
    uname = current_user.get("username") or "dev-user"
    vault_doc = db.query(UserDocument).filter_by(doc_id=doc_id, owner_username=uname).first()
    if not vault_doc:
        raise HTTPException(status_code=404, detail="Saved vault document not found.")

    if vault_doc.stored_path and os.path.exists(vault_doc.stored_path):
        vault_root = os.path.join(storage_service.UPLOAD_DIR, "vault")
        if storage_service.is_within_directory(vault_doc.stored_path, vault_root):
            try:
                os.remove(vault_doc.stored_path)
            except OSError:
                pass

    db.delete(vault_doc)
    db.commit()
    return {"deleted": True, "doc_id": doc_id}


@router.put("/profile")
def update_user_profile(
    req: UpdateProfileRequest,
    db: Session = Depends(get_db),
    current_user: dict[str, Any] = Depends(get_current_user),
):
    """Save or merge verified user profile fields for reuse across future forms."""
    uname = current_user.get("username") or "dev-user"
    profile = db.query(UserProfile).filter_by(owner_username=uname).first()
    current_fields: dict[str, Any] = {}
    if profile and profile.fields_json and not req.replace:
        try:
            loaded = json.loads(profile.fields_json)
            if isinstance(loaded, dict):
                current_fields = loaded
        except Exception:
            current_fields = {}

    for k, v in (req.fields or {}).items():
        if v is None or str(v).strip() == "":
            continue
        current_fields[str(k)] = v

    if profile is None:
        profile = UserProfile(owner_username=uname, fields_json=json.dumps(current_fields))
        db.add(profile)
    else:
        profile.fields_json = json.dumps(current_fields)
    db.commit()
    return {"username": uname, "profile_fields": current_fields}


@router.delete("/profile/{field_key}")
def delete_profile_field(
    field_key: str,
    db: Session = Depends(get_db),
    current_user: dict[str, Any] = Depends(get_current_user),
):
    """Remove a single saved profile field."""
    uname = current_user.get("username") or "dev-user"
    profile = db.query(UserProfile).filter_by(owner_username=uname).first()
    if not profile:
        return {"deleted": False, "profile_fields": {}}
    try:
        current_fields = json.loads(profile.fields_json or "{}")
    except Exception:
        current_fields = {}
    existed = field_key in current_fields
    current_fields.pop(field_key, None)
    profile.fields_json = json.dumps(current_fields)
    db.commit()
    return {"deleted": existed, "profile_fields": current_fields}
