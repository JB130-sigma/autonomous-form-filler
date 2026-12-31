# 🔌 API Reference

> Complete REST API documentation for the Agentic Form Filler backend.
> Base URL: `http://localhost:8000/api/v1`

---

## Health Check

### `GET /health`

Returns system status.

**Response:**
```json
{
  "status": "ok",
  "version": "0.1.0"
}
```

---

## Upload Endpoints

### `POST /api/v1/upload/form`

Upload the blank target form (PDF or image). Creates a new session.

**Content-Type:** `multipart/form-data`

**Form field:** `file` — the blank PDF form

**Response:**
```json
{
  "session_id": "abc-123-def-456",
  "filename": "ckyc_form.pdf",
  "display_name": "Central KYC (CKYC) Registration Form",
  "form_type": "CKYC",
  "schema_source": "registry",
  "total_pages": 2,
  "complexity_tier": 1,
  "required_docs": [
    {
      "doc_type": "aadhaar",
      "display_name": "Aadhaar Card",
      "reason": "Aadhaar is accepted as both identity proof and address proof under CERSAI/CKYC norms...",
      "schema_source": "registry"
    },
    {
      "doc_type": "pan",
      "display_name": "PAN Card",
      "reason": "PAN is mandatory for tax identification under PMLA regulations...",
      "schema_source": "registry"
    }
  ]
}
```

**What it does:**
1. Saves form to `uploads/{session_id}/form_{filename}.pdf`
2. Splits into page files: `uploads/{session_id}/pages/page_0.pdf`, etc.
3. Creates `Application` DB record
4. OCRs first page to identify form type
5. Returns required docs checklist with reasons

---

### `POST /api/v1/upload/doc/{session_id}`

Upload a supporting document for an existing session.

**Path param:** `session_id` — from the form upload response

**Content-Type:** `multipart/form-data`

**Form fields:**
- `file` — the document file (PDF, image)
- `doc_type` — (optional) override type: `aadhaar`, `pan`, `salary_slip`, etc.

**Response:**
```json
{
  "session_id": "abc-123-def-456",
  "doc_filename": "aadhaar_card.pdf",
  "doc_type": "aadhaar",
  "total_docs_uploaded": 1
}
```

**Saved to:** `uploads/{session_id}/docs/{filename}`

---

## Process Endpoints

### `POST /api/v1/process/run`

Trigger the LangGraph pipeline for a session. Runs synchronously.

**Request body:**
```json
{
  "session_id": "abc-123-def-456",
  "stub_mode": false
}
```

`stub_mode: true` — uses a dummy Aadhaar stub doc if no real docs uploaded.
Useful for testing without real documents.

**Response:**
```json
{
  "session_id": "abc-123-def-456",
  "schema_source": "registry",
  "route_history": [
    "form_type_agent",
    "document_guidance_agent",
    "ocr_agent",
    "doc_classify_agent",
    "extract_agent",
    "validate_agent",
    "map_agent"
  ],
  "human_review_flags": [],
  "validation_results": [
    {
      "field_name": "pan_number",
      "status": "passed",
      "reason": "PAN number 'ABCDE1234F' validated against 10-character alphanumeric format.",
      "schema_source": "registry"
    }
  ],
  "manifest": [
    {
      "field_name": "applicant_name",
      "value": "RAJESH SHARMA",
      "source_doc": "uploads/.../docs/aadhaar_card.pdf",
      "confidence": 0.92,
      "schema_source": "registry",
      "page_number": 0,
      "needs_review": false
    }
  ],
  "output_pdf_path": "outputs/abc-123-def-456/filled_application.pdf",
  "output_pdf_url": "/api/v1/process/download/abc-123-def-456",
  "manifest_url": "/api/v1/process/manifest/abc-123-def-456"
}
```

**Status values in response:**
- `human_review_flags = []` → all good, PDF is ready
- `human_review_flags = [...]` → action required (see flag messages)
- `output_pdf_url = null` → PDF was not generated (missing data or errors)

---

### `GET /api/v1/process/download/{session_id}`

Download the filled PDF.

**Response:** `application/pdf` binary stream

**Filename:** `filled_{session_id}.pdf`

**404 if:** PDF was not generated (usually due to unresolved human review flags)

---

### `GET /api/v1/process/manifest/{session_id}`

Download the fill manifest JSON.

**Response:** `application/json`

**Filename:** `manifest_{session_id}.json`

```json
[
  {
    "field_name": "applicant_name",
    "value": "RAJESH KUMAR SHARMA",
    "source_doc": "aadhaar_card.pdf",
    "confidence": 0.92,
    "schema_source": "registry",
    "page_number": 0,
    "needs_review": false
  },
  {
    "field_name": "uan_number",
    "value": null,
    "source_doc": null,
    "confidence": 0.0,
    "schema_source": "registry",
    "page_number": 0,
    "needs_review": true
  }
]
```

---

## Review Endpoints

### `GET /api/v1/review/{session_id}`

Get current human review flags for a session.

**Response:**
```json
{
  "session_id": "abc-123-def-456",
  "human_review_flags": [
    {
      "severity": "blocking",
      "field_name": "pan_number",
      "message": "PAN number 'ABC123' is invalid. Valid format: 5 uppercase letters, 4 digits, 1 letter (e.g. ABCDE1234F). Please check your PAN card and resubmit.",
      "schema_source": "registry"
    }
  ],
  "status": "review_required"
}
```

### `POST /api/v1/review/{session_id}/submit`

Submit corrected values after human review.

**Request body:**
```json
{
  "corrections": {
    "pan_number": "ABCDE1234F",
    "date_of_birth": "15/08/1990"
  }
}
```

**Response:** Same as `/process/run` — re-runs the pipeline with corrections merged.

---

## Error Responses

All error responses follow this format:

```json
{
  "detail": "Human-readable error message explaining what went wrong."
}
```

| HTTP Code | Meaning |
|-----------|---------|
| 400 | Bad request (invalid session_id format, missing required field) |
| 404 | Session or output file not found |
| 422 | Validation error (Pydantic rejected request body) |
| 500 | Internal server error (check backend logs) |

---

## Human Review Flags — Severity Levels

| Severity | Meaning | Action |
|----------|---------|--------|
| `blocking` | Cannot proceed — required data is missing or invalid | Must resolve before PDF can be generated |
| `non_blocking` | Warning — data is present but confidence is low | Review recommended; PDF can still be generated |

---

## Schema Source Values

| Value | Meaning |
|-------|---------|
| `registry` | Form matched the built-in registry. Schema is curated and reliable. |
| `inferred` | Form was not in registry. Schema was inferred by LLM. Review carefully. |
| `unknown` | Form has not been processed yet. |

---

## Example: Full Session Flow

```bash
# 1. Upload blank form
curl -X POST http://localhost:8000/api/v1/upload/form \
  -F "file=@ckyc_form.pdf"
# → returns session_id: "abc-123"

# 2. Upload supporting document
curl -X POST http://localhost:8000/api/v1/upload/doc/abc-123 \
  -F "file=@aadhaar_card.pdf"

# 3. Upload PAN card
curl -X POST http://localhost:8000/api/v1/upload/doc/abc-123 \
  -F "file=@pan_card.pdf"

# 4. Run processing
curl -X POST http://localhost:8000/api/v1/process/run \
  -H "Content-Type: application/json" \
  -d '{"session_id": "abc-123"}'
# → check human_review_flags; if empty, download PDF

# 5. Download filled PDF
curl -O http://localhost:8000/api/v1/process/download/abc-123

# 6. Download manifest
curl -O http://localhost:8000/api/v1/process/manifest/abc-123
```

---

## Interactive Docs

FastAPI auto-generates interactive API documentation:
- **Swagger UI:** `http://localhost:8000/docs`
- **ReDoc:** `http://localhost:8000/redoc`
- **OpenAPI JSON:** `http://localhost:8000/openapi.json`
