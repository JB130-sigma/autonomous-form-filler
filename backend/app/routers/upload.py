"""
routers/upload.py
------------------
Endpoints for uploading the blank target form and supporting documents.
Saves files to session storage, computes page counts, and registers application sessions.
"""

from __future__ import annotations

import os
import uuid
import pymupdf
from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.db.models import Application, UserDocument
from app.db.session import get_db
from app.routers.auth import get_current_user, verify_session_access
from app.services import storage_service
from app.services.pdf_service import ensure_pdf_path, is_image_path, split_pdf

router = APIRouter(dependencies=[Depends(get_current_user)])


from typing import Any, Optional
from app.registry.form_registry import match_form_type, get_form_config
from app.registry.unknown_schema import infer_unknown_schema, has_gemini_keys


class UploadFormResponse(BaseModel):
    session_id: str
    filename: str
    total_pages: int
    form_type: Optional[str] = None
    display_name: Optional[str] = None
    schema_source: Optional[str] = "unknown"
    complexity_tier: Optional[int] = None
    required_docs: list[dict[str, Any]] = []
    message: str


class UploadDocResponse(BaseModel):
    session_id: str
    doc_name: str
    total_pages: int
    doc_path: str
    vault_doc_id: Optional[str] = None
    message: str


@router.post("/form", response_model=UploadFormResponse, status_code=201)
async def upload_target_form(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    current_user: dict[str, Any] = Depends(get_current_user),
):
    """
    Upload the blank target form (PDF or image).
    Saves the form to disk, splits into single-page assets, classifies form against registry,
    and returns session_id along with the required documents checklist with reasons.
    """
    if not file.filename:
        raise HTTPException(status_code=400, detail="No filename provided.")

    safe_display_name = os.path.basename(file.filename)
    session_id = str(uuid.uuid4())
    saved_path = await storage_service.save_form(session_id, file)
    if is_image_path(saved_path):
        saved_path = ensure_pdf_path(saved_path)

    total_pages = 1
    form_type = None
    display_name = None
    schema_source = "unknown"
    complexity_tier = None
    required_docs_list: list[dict[str, Any]] = []
    ocr_first_page_text = ""

    if saved_path.lower().endswith(".pdf"):
        try:
            doc = pymupdf.open(saved_path)
            total_pages = len(doc)
            first_page_text = doc[0].get_text() if len(doc) > 0 else ""
            doc.close()

            # Split into per-page assets in session directory
            upload_dir = storage_service.get_session_upload_dir(session_id)
            pages_dir = os.path.join(upload_dir, "pages")
            split_pdf(saved_path, pages_dir)

            # Classify form type against registry
            matched_key = match_form_type(first_page_text)

            # If scanned or image-only PDF, fallback to OCR on first page
            if not matched_key and (not first_page_text.strip() or len(first_page_text.strip()) < 20):
                p0_img = os.path.join(pages_dir, "page_0_ocr_tmp.png")
                try:
                    from app.agents.ocr_agent import ocr_page
                    doc = pymupdf.open(saved_path)
                    if len(doc) > 0:
                        pix = doc[0].get_pixmap(dpi=150)
                        pix.save(p0_img)
                    doc.close()
                    if os.path.exists(p0_img):
                        ocr_res = ocr_page(p0_img, 0)
                        if ocr_res and ocr_res.raw_text:
                            ocr_first_page_text = ocr_res.raw_text.strip()
                            matched_key = match_form_type(ocr_first_page_text)
                except Exception:
                    pass
                finally:
                    if os.path.exists(p0_img):
                        try:
                            os.remove(p0_img)
                        except OSError:
                            pass

            # Fallback to filename heuristic if content matching hasn't resolved
            if not matched_key and safe_display_name:
                matched_key = match_form_type(safe_display_name)

            if matched_key:
                cfg = get_form_config(matched_key)
                if cfg:
                    form_type = matched_key
                    display_name = cfg.get("display_name", matched_key)
                    schema_source = "registry"
                    complexity_tier = cfg.get("tier", 1)
                    required_docs_list = cfg.get("required_docs", [])
        except Exception:
            pass

    # Fallback to Groq/Gemini/local schema inference if classification did not match
    if not required_docs_list:
        _form_text = ""
        if saved_path.lower().endswith(".pdf"):
            try:
                _doc = pymupdf.open(saved_path)
                _form_text = "\n".join(_doc[i].get_text() for i in range(min(3, len(_doc)))).strip()
                _doc.close()
            except Exception:
                pass
        if not _form_text and ocr_first_page_text:
            _form_text = ocr_first_page_text

        inferred = infer_unknown_schema(_form_text, filename=safe_display_name)
        schema_source    = inferred.get("schema_source", "universal_kyc_fallback")
        display_name     = display_name or inferred.get("display_name", "")
        complexity_tier  = complexity_tier or inferred.get("tier", 2)
        required_docs_list = inferred.get("required_docs", [])

    # Record in database with owner binding
    app_record = Application(
        session_id=session_id,
        owner_username=current_user.get("username"),
        target_form_path=saved_path,
        form_type=form_type,
        schema_source=schema_source,
        complexity_tier=complexity_tier,
        total_pages=total_pages,
        route_history=[],
    )
    db.add(app_record)
    db.commit()

    return UploadFormResponse(
        session_id=session_id,
        filename=safe_display_name,
        total_pages=total_pages,
        form_type=form_type,
        display_name=display_name,
        schema_source=schema_source,
        complexity_tier=complexity_tier,
        required_docs=required_docs_list,
        message=f"Form '{safe_display_name}' uploaded successfully ({total_pages} page(s)).",
    )


@router.post("/{session_id}/document", response_model=UploadDocResponse, status_code=201)
async def upload_supporting_document(
    session_id: str,
    file: UploadFile = File(...),
    doc_type: Optional[str] = Form(default=None),
    db: Session = Depends(get_db),
    current_user: dict[str, Any] = Depends(get_current_user),
):
    """
    Upload a supporting document for an existing session.
    Automatically saves a deduplicated copy to the user's persistent Document Vault.
    """
    storage_service.validate_session_id(session_id)
    app_record = verify_session_access(db, session_id, current_user)
    if app_record is None and not os.path.exists(os.path.join(storage_service.UPLOAD_DIR, session_id)):
        raise HTTPException(status_code=404, detail="Session not found.")

    if not file.filename:
        raise HTTPException(status_code=400, detail="No filename provided.")

    safe_display_name = os.path.basename(file.filename)
    saved_path = await storage_service.save_document(session_id, file)
    if is_image_path(saved_path):
        saved_path = ensure_pdf_path(saved_path)

    doc_pages = 1
    if saved_path.lower().endswith(".pdf"):
        try:
            doc = pymupdf.open(saved_path)
            doc_pages = len(doc)
            doc.close()
        except Exception:
            pass

    # Persist deduplicated copy in UserDocument vault for reuse across future forms
    vault_doc_id: Optional[str] = None
    owner_username = current_user.get("username") or "dev-user"
    try:
        sha256 = storage_service.compute_file_sha256(saved_path)
        existing = (
            db.query(UserDocument)
            .filter_by(owner_username=owner_username, sha256=sha256)
            .first()
        )
        if existing:
            vault_doc_id = existing.doc_id
            if doc_type and not existing.doc_type:
                existing.doc_type = doc_type
            db.commit()
        else:
            new_doc_id = str(uuid.uuid4())
            vault_path = storage_service.save_vault_copy(owner_username, saved_path, new_doc_id)
            vault_row = UserDocument(
                doc_id=new_doc_id,
                owner_username=owner_username,
                doc_type=doc_type,
                original_filename=safe_display_name,
                stored_path=vault_path,
                sha256=sha256,
                total_pages=doc_pages,
            )
            db.add(vault_row)
            db.commit()
            vault_doc_id = new_doc_id
    except Exception:
        db.rollback()

    return UploadDocResponse(
        session_id=session_id,
        doc_name=safe_display_name,
        total_pages=doc_pages,
        doc_path=os.path.basename(saved_path),
        vault_doc_id=vault_doc_id,
        message=f"Supporting document '{safe_display_name}' received ({doc_pages} page(s)) and saved to your vault.",
    )
