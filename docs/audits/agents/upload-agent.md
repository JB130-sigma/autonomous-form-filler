# Agent 1: Document Upload & Storage Agent Audit

- **Implementation:** `backend/app/routers/upload.py`, `backend/app/services/storage_service.py`
- **Responsibility:** Securely accept PDF/PNG/JPG/JPEG uploads, enforce JWT auth + per-user session ownership (`verify_session_access`), validate extension/MIME/magic bytes (`%PDF-`, PNG, JPEG), enforce 25 MB size & 30-page PDF limits, block dangerous PDF actions (`/JavaScript`, `/JS`, `/Launch`), generate UUID filenames, prevent path traversal.
- **Input / Output Schema:** Multipart file -> JSON `{session_id, filename, total_pages, form_type, schema_source, required_docs}` / `UploadDocResponse`.
- **Failure Handling:** Rejects invalid magic bytes (400), oversized files (413), >30 pages (400), dangerous PDF streams (400), cross-user uploads (403), unauthenticated requests (401).
- **Test Results:** Verified in `tests/routers/test_security.py` & `tests/integration/test_api.py`.
