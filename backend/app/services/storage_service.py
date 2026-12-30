"""
services/storage_service.py
-----------------------------
File storage and session directory manager.
Manages disk persistence for uploaded target forms, supporting documents,
split pages, and generated PDF/manifest outputs.
"""

from __future__ import annotations

import hashlib
import os
import re
import shutil
import uuid
from typing import Optional
from dotenv import load_dotenv
from fastapi import HTTPException
import pymupdf

load_dotenv()

UPLOAD_DIR = os.getenv("UPLOAD_DIR", "./uploads")
OUTPUT_DIR = os.getenv("OUTPUT_DIR", "./outputs")
MAX_UPLOAD_SIZE_BYTES = int(float(os.getenv("MAX_UPLOAD_SIZE_MB", "25")) * 1024 * 1024)
MAX_PDF_PAGES = int(os.getenv("MAX_PDF_PAGES", "100"))

_SESSION_ID_RE = re.compile(r"^[A-Za-z0-9_-]{1,64}$")
_ALLOWED_EXTENSIONS = {
    ".pdf", ".png", ".jpg", ".jpeg", ".jfif",
    ".webp", ".gif", ".bmp", ".tif", ".tiff",
}
_ALLOWED_MIME_TYPES = {
    "application/pdf",
    "application/x-pdf",
    "image/png",
    "image/x-png",
    "image/jpeg",
    "image/pjpeg",
    "image/jpg",
    "image/jfif",
    "image/webp",
    "image/gif",
    "image/bmp",
    "image/x-ms-bmp",
    "image/tiff",
    "image/x-tiff",
    "application/octet-stream",
}
_DANGEROUS_PDF_TOKENS = (b"/JavaScript", b"/JS ", b"/JS(", b"/Launch")


def _detect_magic_format(content: bytes) -> Optional[str]:
    """Sniff actual file format from magic bytes (independent of filename)."""
    head = content.lstrip()[:16]
    if head.startswith(b"%PDF-"):
        return ".pdf"
    if content.startswith(b"\x89PNG\r\n\x1a\n"):
        return ".png"
    if content.startswith(b"\xff\xd8\xff"):
        return ".jpg"
    if len(content) >= 12 and content[:4] == b"RIFF" and content[8:12] == b"WEBP":
        return ".webp"
    if content.startswith((b"GIF87a", b"GIF89a")):
        return ".gif"
    if content.startswith(b"BM"):
        return ".bmp"
    if content.startswith((b"II*\x00", b"MM\x00*")):
        return ".tiff"
    return None


def validate_session_id(session_id: str) -> str:
    """Prevent path traversal via session_id."""
    if not session_id or not _SESSION_ID_RE.match(session_id):
        raise HTTPException(status_code=400, detail="Invalid session_id format.")
    return session_id


def is_within_directory(path: str, base_dir: str) -> bool:
    """Return True if resolved path is strictly inside resolved base_dir."""
    real_base = os.path.realpath(base_dir)
    real_target = os.path.realpath(path)
    try:
        return os.path.commonpath([real_base, real_target]) == real_base
    except ValueError:
        return False


def validate_upload_bytes(filename: str, content_type: Optional[str], content: bytes) -> str:
    """
    Validate extension, MIME type, file size, magic bytes, and PDF safety.
    Supports any common PDF or image form format (PDF, PNG, JPG, JPEG, JFIF,
    WebP, GIF, BMP, TIF, TIFF) including misnamed valid images/PDFs.
    Returns normalized lowercase extension matching the actual file content.
    """
    ext = os.path.splitext(os.path.basename(filename or ""))[1].lower()
    if ext not in _ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=(
                f"Unsupported file extension '{ext or 'none'}'. "
                "Allowed: PDF, PNG, JPG, JPEG, JFIF, WebP, GIF, BMP, TIF, TIFF."
            ),
        )

    if len(content) == 0:
        raise HTTPException(status_code=400, detail="Uploaded file is empty.")

    if len(content) > MAX_UPLOAD_SIZE_BYTES:
        raise HTTPException(
            status_code=413,
            detail=f"File exceeds maximum allowed size ({MAX_UPLOAD_SIZE_BYTES // (1024 * 1024)} MB).",
        )

    if content_type:
        ct = content_type.split(";")[0].strip().lower()
        if ct and ct not in _ALLOWED_MIME_TYPES:
            raise HTTPException(status_code=400, detail=f"Unsupported MIME type '{ct}'.")

    # Sniff real file format from magic bytes so valid renamed images/PDFs still succeed
    sniffed = _detect_magic_format(content)
    if sniffed is None:
        raise HTTPException(
            status_code=400,
            detail="Invalid or unrecognized file header. Upload a valid PDF or image form.",
        )

    if sniffed == ".pdf":
        for token in _DANGEROUS_PDF_TOKENS:
            if token in content:
                raise HTTPException(
                    status_code=400,
                    detail="Rejected unsafe PDF containing active script or launch actions.",
                )
        try:
            doc = pymupdf.open(stream=content, filetype="pdf")
            page_count = len(doc)
            doc.close()
        except Exception:
            raise HTTPException(status_code=400, detail="Corrupted or unreadable PDF file.")

        if page_count < 1 or page_count > MAX_PDF_PAGES:
            raise HTTPException(
                status_code=400,
                detail=f"PDF page count ({page_count}) exceeds supported limit of {MAX_PDF_PAGES} pages.",
            )

    return sniffed


def ensure_session_dirs(session_id: str) -> tuple[str, str]:
    """Create and return (upload_session_dir, output_session_dir)."""
    validate_session_id(session_id)
    upload_path = os.path.abspath(os.path.join(UPLOAD_DIR, session_id))
    output_path = os.path.abspath(os.path.join(OUTPUT_DIR, session_id))
    if not is_within_directory(upload_path, UPLOAD_DIR) or not is_within_directory(output_path, OUTPUT_DIR):
        raise HTTPException(status_code=400, detail="Invalid session directory.")
    os.makedirs(os.path.join(upload_path, "docs"), exist_ok=True)
    os.makedirs(os.path.join(upload_path, "pages"), exist_ok=True)
    os.makedirs(output_path, exist_ok=True)
    return upload_path, output_path


async def save_form(session_id: str, file) -> str:
    """
    Validate and save the target form file using a safe server-generated filename.
    Returns the saved absolute file path.
    """
    upload_dir, _ = ensure_session_dirs(session_id)
    content = await file.read()
    ext = validate_upload_bytes(file.filename or "", getattr(file, "content_type", None), content)
    dest_path = os.path.join(upload_dir, f"form_{uuid.uuid4().hex}{ext}")

    with open(dest_path, "wb") as f:
        f.write(content)

    return dest_path


async def save_document(session_id: str, file) -> str:
    """
    Validate and save an uploaded supporting document using a safe server-generated filename.
    Returns the saved absolute file path.
    """
    upload_dir, _ = ensure_session_dirs(session_id)
    content = await file.read()
    ext = validate_upload_bytes(file.filename or "", getattr(file, "content_type", None), content)
    dest_path = os.path.join(upload_dir, "docs", f"{uuid.uuid4().hex}{ext}")

    with open(dest_path, "wb") as f:
        f.write(content)

    return dest_path


def get_output_path(session_id: str, filename: str) -> str:
    """Return a safe absolute path inside the session output directory."""
    _, output_dir = ensure_session_dirs(session_id)
    safe_name = os.path.basename(filename)
    target = os.path.abspath(os.path.join(output_dir, safe_name))
    if not is_within_directory(target, output_dir):
        raise HTTPException(status_code=400, detail="Invalid output filename.")
    return target


def get_session_upload_dir(session_id: str) -> str:
    """Return the upload directory for a session."""
    upload_dir, _ = ensure_session_dirs(session_id)
    return upload_dir


def compute_file_sha256(file_path: str) -> str:
    """Compute SHA-256 hex digest of a file on disk."""
    digest = hashlib.sha256()
    with open(file_path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def get_user_vault_dir(username: str) -> str:
    """Return a safe per-user vault directory inside UPLOAD_DIR/vault."""
    safe_user = re.sub(r"[^A-Za-z0-9_-]", "_", (username or "dev-user").strip())[:64] or "dev-user"
    vault_root = os.path.abspath(os.path.join(UPLOAD_DIR, "vault"))
    user_dir = os.path.abspath(os.path.join(vault_root, safe_user))
    if not is_within_directory(user_dir, vault_root):
        raise HTTPException(status_code=400, detail="Invalid vault directory.")
    os.makedirs(user_dir, exist_ok=True)
    return user_dir


def save_vault_copy(username: str, source_path: str, doc_id: str) -> str:
    """Copy a validated supporting document into the user's persistent vault."""
    user_dir = get_user_vault_dir(username)
    ext = os.path.splitext(source_path)[1].lower() or ".pdf"
    safe_id = re.sub(r"[^A-Za-z0-9_-]", "", doc_id)[:64]
    dest_path = os.path.abspath(os.path.join(user_dir, f"{safe_id}{ext}"))
    if not is_within_directory(dest_path, user_dir):
        raise HTTPException(status_code=400, detail="Invalid vault file path.")
    shutil.copy2(source_path, dest_path)
    return dest_path
