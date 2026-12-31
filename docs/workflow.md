# 🔄 Workflow — End-to-End Pipeline Walkthrough

> This document traces the complete journey of a PDF form through the system,
> from the moment a user uploads a blank form to the moment they download a
> filled PDF. Follow it top-to-bottom to understand what happens at every step.

---

## High-Level Flow

```
User uploads blank form
        │
        ▼
[POST /api/v1/upload/form]
        │
        ▼
LangGraph Graph invoked (POST /api/v1/process/run)
        │
        ▼
┌─────────────────────────────────────────────────────────────────┐
│                    ORCHESTRATOR (pure router)                    │
│  orchestrate(state) → next_node_name   (14-priority decision)   │
└─────────────────────────────────────────────────────────────────┘
        │
     [loop until END]
        │
    ┌───┴─────────────────────────────────────────────────────────┐
    │   form_type_agent → schema_inference_agent (if unknown)    │
    │   document_guidance_agent                                   │
    │   [await user doc uploads]                                  │
    │   ocr_agent → doc_classify_agent → extract_agent           │
    │       └── translate_agent (if Devanagari/non-Latin)        │
    │   validate_agent                                            │
    │   human_review_agent (on failure)                           │
    │   map_agent                                                 │
    └─────────────────────────────────────────────────────────────┘
        │
        ▼
pdf_service.generate_filled_pdf()
        │
        ▼
[GET /api/v1/process/download/{session_id}]
User downloads filled PDF + manifest.json
```

---

## Step-by-Step Walkthrough

### Step 1 — Upload Blank Form

**Endpoint:** `POST /api/v1/upload/form`

The user uploads the blank PDF form (e.g. CKYC form, Home Loan form, Form 20).

What happens:
1. File saved to `backend/uploads/{session_id}/form_{filename}.pdf`
2. PDF split into single-page files in `uploads/{session_id}/pages/`
3. A new `Application` DB record is created with `status = "created"`
4. The response returns `session_id`, `total_pages`, `schema_source`, and
   the initial `required_docs` checklist from the registry (if form is recognized)

**Key code:** [`routers/upload.py`](../backend/app/routers/upload.py)

---

### Step 2 — Upload Supporting Documents

**Endpoint:** `POST /api/v1/upload/doc/{session_id}`

User uploads supporting documents one by one:
- Aadhaar card, PAN card, salary slips, bank statements, property documents, etc.

Each document saved to `uploads/{session_id}/docs/{filename}`.

The `required_docs` checklist on the frontend shows which are still needed,
and **why** each is required (plain-English reason from the registry).

---

### Step 3 — Trigger Processing

**Endpoint:** `POST /api/v1/process/run`

```json
{ "session_id": "abc-123", "stub_mode": false }
```

This triggers `graph.invoke(initial_state)`. The LangGraph orchestrator runs the agents:

---

### Step 4 — Form Type Identification (`form_type_agent`)

**Input:** `target_form_path`
**Output:** `form_type`, `schema_source`, `form_schema`, `complexity_tier`

1. OCRs the first page of the blank form using `ocr_service.ocr_page()`
2. Calls `match_form_type(text)` against all registry aliases
3. **If matched:** `schema_source = "registry"`, loads full config from `form_registry.py`
4. **If not matched:** `schema_source = "inferred"`, hands off to `schema_inference_agent`

**Registry match example:**
```
"Central KYC Registration" → matched alias → CKYC
"सेन्ट्रल केवाईसी"           → matched alias → CKYC
"Form 20 – Motor Vehicle"   → matched alias → RTO_FORM_20
```

---

### Step 5 — Schema Inference (`schema_inference_agent`) *(if form is unknown)*

**Input:** OCR text of the blank form
**Output:** `form_schema` (inferred), `inference_confidence`, `required_docs`

Uses local Ollama LLM (or falls back to Claude/GPT if `CLOUD_LLM_API_KEY` is set)
to produce a structured `InferredFormSchema` object.

Confidence threshold: if `inference_confidence < 0.70`, escalates to cloud LLM.
Inferred schemas are persisted to `InferredSchema` DB table for future reuse.

---

### Step 6 — Document Guidance (`document_guidance_agent`)

**Input:** `form_schema.required_docs`
**Output:** `required_docs` list (each entry has `doc_type`, `display_name`, `reason`)

Copies the curated reasons from the registry into `AgentState.required_docs`.
These reasons are shown in the frontend checklist so the user knows exactly
why each document is needed.

**Example reason:**
> "Aadhaar is accepted as both identity proof and address proof under CERSAI/CKYC
> norms and uniquely links the KYC record to a single individual."

---

### Step 7 — OCR Loop (`ocr_agent` × N pages)

**Input:** `supplied_docs[current_doc_index]`, `current_page`
**Output:** `cumulative_fields._ocr_{doc_index}_page_{page}`, `pages_processed`

For each supporting document, for each page:
1. Runs `ocr_service.ocr_page(doc_path, page_number)` using **RapidOCR**
2. Stores raw OCR text + bounding boxes in `cumulative_fields`

> ⚠️ **Note:** PaddleOCR is NOT used even though it's in `requirements.txt`.
> It hangs on UVDoc model download. Use `rapidocr-onnxruntime` instead.

The orchestrator loops this until all pages of all documents are processed.

---

### Step 8 — Document Classification (`doc_classify_agent`)

**Input:** OCR text from all pages of current doc
**Output:** `supplied_docs[current_doc_index].doc_type`

Labels the document using keyword matching + filename hints:
- Devanagari script + "UIDAI" → `aadhaar`
- PAN regex `[A-Z]{5}[0-9]{4}[A-Z]` → `pan`
- "Salary slip", "Gross Monthly Income" → `salary_slip`
- "Agreement to sell", "RERA approved" → `property_doc`
- "Chassis", "Engine No", "Form 21" → `vehicle_doc`
- etc.

**Supported doc types:** aadhaar, pan, passport, salary_slip, property_doc,
bank_statement, vehicle_doc, policy_doc, driving_license, voter_id, dob_doc,
academic_transcripts, udyam_registration, project_report, discharge_summary,
hospital_bill, electricity_bill

---

### Step 9 — Field Extraction (`extract_agent`)

**Input:** Aggregated OCR text for current document
**Output:** Extracted fields merged into `cumulative_fields`

1. Runs deterministic regex matchers (PAN, Aadhaar, DOB, Name, IFSC, amounts)
2. Falls back to local Ollama LLM for complex/structured extraction
3. All values are grounded — only values found verbatim in OCR text are used
4. Sets `_extracted_{doc_index} = True` sentinel
5. Sets `_needs_translation_{doc_index} = True` if Devanagari detected

**Key extractions:** applicant_name, pan_number, aadhaar_number, date_of_birth,
father_name, address, mobile_number, bank_account_number, ifsc_code,
chassis_number, engine_number, purchase_price, etc.

---

### Step 10 — Translation (`translate_agent`) *(if needed)*

**Input:** Devanagari/non-Latin OCR text
**Output:** Transliterated/translated field values in `cumulative_fields`

Only runs if `_needs_translation_{doc_index} = True`.
Currently uses a stub; production should wire Bhashini API or Google Translate.

---

### Step 11 — Validation (`validate_agent`)

**Input:** `cumulative_fields`, `form_schema`, `schema_source`
**Output:** `validation_results` (list of pass/fail with reasons)

Runs **tiered validation**:

| Tier | Checks |
|------|--------|
| 1 (baseline) | Presence + format: PAN regex, 12-digit Aadhaar, DOB plausibility, name presence |
| 2 (consistency) | Chronological: discharge_date ≥ admission_date; claim ≤ hospital bill |
| 3 (structure) | Vehicle: chassis, engine, make/model |
| 4 (legal) | IFSC 11-char format; bank routing codes |
| Inferred | All `key_fields` present; missing ones flagged |

Every `ValidationResult.reason` is plain-language and actionable.

---

### Step 12 — Human Review (`human_review_agent`) *(on failures)*

**Input:** `validation_results` (failed), or `error`
**Output:** `human_review_flags` (blocking/non-blocking)

If validation fails, the graph pauses and surfaces `ReviewFlag` objects to the user.
Each flag has a `message` explaining what failed and what to do.

The orchestrator sends here if:
- Any validation result has `status = "failed"`
- A hard error is in `state.error`
- No supporting docs have been uploaded yet
- Retry count exceeded

**Guidance integration:** The `human_review_agent` now queries `guidance.py`'s
`build_field_guidance()` for any field label containing a known hard term
(IFSC, UAN, CIBIL, etc.) and attaches a glossary explanation to the flag.

---

### Step 13 — Field Mapping (`map_agent`)

**Input:** `cumulative_fields`, `form_schema.key_fields`
**Output:** `mapped_fields`, `manifest`

Maps extracted field names to form schema field names using the alias table.
Produces a `ManifestEntry` for every field (filled or needs_review).

**Alias examples:**
- `dob` → `date_of_birth` (and vice versa)
- `pan_number` → `pan`, `pan_card`, `pan_no`
- `applicant_name` → `name`, `full_name`, `owner_name`, `patient_name`, ...
- `bank_account_number` → `account_number`, `account_no`
- `ifsc` → `ifsc_code`

---

### Step 14 — PDF Generation (`pdf_service.generate_filled_pdf`)

**Input:** blank form path, `mapped_fields`
**Output:** `filled_application.pdf` in `outputs/{session_id}/`

Uses **PyMuPDF (fitz)** for coordinate-based text overlay:
- Detects AcroForm fields (fills via widget API)
- For flat/scanned forms: overlays text at detected field positions
- Draws vector tick marks (✓) for checkboxes
- Handles multi-page forms by splitting + reassembling

---

### Step 15 — Download

**Endpoints:**
- `GET /api/v1/process/download/{session_id}` → filled PDF
- `GET /api/v1/process/manifest/{session_id}` → manifest.json

The manifest JSON lists every field with: value, source_doc, confidence,
schema_source, needs_review flag.

---

## Engine Pipeline (Alternative / CLI Path)

The `engine/` package provides a standalone 7-stage CLI pipeline that bypasses
the LangGraph agents entirely. Use it for batch processing or headless automation.

```bash
# Install
cd backend
.venv\Scripts\python.exe -m app.engine.cli fill \
  --pdf blank_form.pdf \
  --profile user_profile.json \
  --out filled_form.pdf \
  --sample  # adds watermark for preview
```

**7 Stages:**
```
Stage 0: triage.py          → classify page types (AcroForm / vector / scanned)
Stage 1: field_detector.py  → discover fields, associate labels, cache schema
Stage 2: semantic_typer.py  → map fields to universal ontology
Stage 3: canonical_profile.py → build typed sourced profile from user data
Stage 4: mapper.py          → normalize + validate + produce MappingPlan
Stage 5: renderer.py        → render text/ticks onto PDF
Stage 6: verifier.py        → 8-point QA → emit fill_report.json
```

---

## Error & Retry Flow

```
Any agent → sets state["error"] = "message"
    ↓
orchestrator → routes to human_review_agent
    ↓
human_review_agent → surfaces ReviewFlag, increments retry_count
    ↓
orchestrator checks: retry_count >= MAX_PAGE_RETRIES (3)?
    → Yes: return END
    → No: allow re-routing
```

Global guard: `retry_count >= MAX_PAGE_RETRIES * 2 = 6` → always END.

---

## Data Flow Summary

```
AgentState (TypedDict, partial updates only)
│
├── session_id                  set by upload router
├── target_form_path            set by upload router
├── form_type                   set by form_type_agent
├── schema_source               set by form_type_agent / schema_inference_agent
├── form_schema                 set by form_type_agent / schema_inference_agent
├── required_docs               set by document_guidance_agent
├── supplied_docs               set by process router (from uploads/docs/)
├── cumulative_fields           merged across all agents in extraction loop
│   ├── _ocr_{i}_page_{n}       set by ocr_agent
│   ├── _extracted_{i}          sentinel set by extract_agent
│   ├── _needs_translation_{i}  flag set by extract_agent
│   ├── applicant_name, pan_number, aadhaar_number, ...  (extracted values)
│   └── (all field values from all docs merged here)
├── validation_results          set by validate_agent
├── mapped_fields               set by map_agent
├── manifest                    set by map_agent
├── human_review_flags          set by human_review_agent
├── route_history               appended by every agent
└── error                       set on exception, cleared by human_review_agent
```
