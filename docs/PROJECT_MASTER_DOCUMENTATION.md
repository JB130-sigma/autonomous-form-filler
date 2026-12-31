# 📚 PROJECT MASTER DOCUMENTATION

> **Project:** Agentic Form Filler — Universal PDF Form-Filling System
> **Version:** 1.0 | **Last Updated:** October 2026
> **Status:** ✅ Production-ready core | Tests: 129/129 passing

---

## Table of Contents

1. [What Is This Project?](#1-what-is-this-project)
2. [Quick Start](#2-quick-start)
3. [System Architecture](#3-system-architecture)
4. [The Two Pipelines](#4-the-two-pipelines)
5. [Agent Reference](#5-agent-reference)
6. [Engine Package Reference](#6-engine-package-reference)
7. [Form Registry (24 Forms)](#7-form-registry-24-forms)
8. [Validation & Quality Control](#8-validation--quality-control)
9. [User Guidance System](#9-user-guidance-system)
10. [REST API](#10-rest-api)
11. [Frontend](#11-frontend)
12. [Database](#12-database)
13. [Configuration](#13-configuration)
14. [Testing](#14-testing)
15. [Core Principles & Agent Rules](#15-core-principles--agent-rules)
16. [Known Issues & Roadmap](#16-known-issues--roadmap)
17. [File Map](#17-file-map)

---

## 1. What Is This Project?

The **Agentic Form Filler** is a general-purpose PDF form-filling system that can fill **ANY** PDF form — bank, tax, visa, insurance, HR, medical, government, legal — in any language or country.

It takes as input:
- A blank PDF form
- The user's supporting documents (Aadhaar, PAN, salary slips, etc.)

It produces:
- A fully filled PDF
- A `manifest.json` listing every field with its value, source, confidence, and review status
- A `fill_report.json` from the engine pipeline with 8-point QA results
- Plain-English guidance for every field that couldn't be filled

### Core Principles

| # | Principle | Implementation |
|---|-----------|---------------|
| 1 | Never paste raw text | All values are typed, validated, normalized before writing |
| 2 | Never invent data | Unknown values go to `needs_review`; LLM confidence capped at 0.85 |
| 3 | Every write is checked | 8-point verifier; pre-write junk/leakage check |
| 4 | Structure in data, not code | New form = new registry entry, zero agent edits |
| 5 | Separate the stages | triage → schema → profile → mapping → render → verify |

---

## 2. Quick Start

### Backend

```bash
cd "agentic-form-filler/backend"

# Create virtual environment
python -m venv .venv
.venv\Scripts\activate        # Windows
# source .venv/bin/activate   # macOS/Linux

# Install dependencies
pip install -r requirements.txt
pip install rapidocr-onnxruntime==1.4.4

# Configure
cp .env.example .env
# Edit .env: set OLLAMA_MODEL, optionally CLOUD_LLM_API_KEY

# Start local LLM (optional but recommended)
ollama pull llama3.2
ollama serve

# Start backend server
uvicorn app.main:app --reload --port 8000
```

### Frontend

```bash
cd "agentic-form-filler/frontend"
npm install
npm run dev
# Opens at http://localhost:5173
```

### CLI (Engine Pipeline — no API needed)

```bash
cd "agentic-form-filler/backend"
.venv\Scripts\python.exe -m app.engine.cli fill \
  --pdf blank_form.pdf \
  --profile user_profile.json \
  --out filled_form.pdf
```

---

## 3. System Architecture

```
┌─────────────────────────────────────────────────────────────────────┐
│                         FRONTEND (React/TypeScript)                  │
│  UploadFlow → ChecklistWithReasons → ReviewScreen → Download        │
└────────────────────────────┬────────────────────────────────────────┘
                             │ HTTP
                             ▼
┌─────────────────────────────────────────────────────────────────────┐
│                    FASTAPI BACKEND (Python)                          │
│                                                                      │
│  /upload/form  →  saves PDF, creates session, returns required docs  │
│  /upload/doc   →  saves supporting documents                         │
│  /process/run  →  invokes LangGraph graph                            │
│  /download     →  serves filled PDF                                  │
│  /manifest     →  serves manifest.json                               │
└────────────────────────────┬────────────────────────────────────────┘
                             │
                             ▼
┌─────────────────────────────────────────────────────────────────────┐
│                    LANGGRAPH STATE MACHINE                           │
│                                                                      │
│  AgentState ←──── all agents read/write partial state               │
│       │                                                              │
│  orchestrator() ──► next node (14-priority pure routing)            │
│       │                                                              │
│  ┌────┴─────────────────────────────────────────────────────────┐   │
│  │  form_type_agent → schema_inference_agent                     │   │
│  │  document_guidance_agent                                       │   │
│  │  ocr_agent → doc_classify_agent → extract_agent              │   │
│  │  translate_agent → validate_agent → human_review_agent        │   │
│  │  map_agent → END                                              │   │
│  └────────────────────────────────────────────────────────────── ┘   │
└────────────────────────────┬────────────────────────────────────────┘
                             │
                             ▼
┌─────────────────────────────────────────────────────────────────────┐
│                    PDF SERVICE (PyMuPDF)                             │
│  generate_filled_pdf(blank, mapped_fields) → filled PDF             │
└─────────────────────────────────────────────────────────────────────┘

ALSO AVAILABLE: Standalone Engine CLI (bypasses LangGraph entirely)
┌─────────────────────────────────────────────────────────────────────┐
│  engine/cli.py: triage→detect→type→profile→map→render→verify       │
└─────────────────────────────────────────────────────────────────────┘
```

---

## 4. The Two Pipelines

### Pipeline A — LangGraph (API-driven)

For the web app and REST API. Uses 10 coordinated agents.

```
Upload form → identify type → get required docs → upload docs →
OCR docs → classify → extract fields → validate → map → fill PDF
```

- Form knowledge: from `form_registry.py` (24 forms) or LLM inference
- OCR: `rapidocr-onnxruntime`
- LLM: local Ollama (required) + cloud fallback (optional)

### Pipeline B — Engine (CLI/headless)

For batch processing. Discovers fields automatically from any PDF.

```
blank PDF + profile JSON →
  Stage 0: triage (acroform/vector/scanned)
  Stage 1: field_detector (comb/line/box/checkbox/radio/table)
  Stage 2: semantic_typer (universal ontology)
  Stage 3: canonical_profile (authority-ordered data store)
  Stage 4: mapper (normalize + validate + MappingPlan)
  Stage 5: renderer (AcroForm API + vector overlay)
  Stage 6: verifier (8-point QA → fill_report.json)
→ filled PDF + fill_report.json
```

---

## 5. Agent Reference

| Agent | File | Returns |
|-------|------|---------|
| `form_type_agent` | `agents/form_type_agent.py` | form_type, schema_source, form_schema, complexity_tier |
| `schema_inference_agent` | `agents/schema_inference_agent.py` | form_schema (inferred), inference_confidence, required_docs |
| `document_guidance_agent` | `agents/document_guidance_agent.py` | required_docs (with plain-English reasons) |
| `ocr_agent` | `agents/ocr_agent.py` | cumulative_fields._ocr_{i}_page_{n}, pages_processed |
| `doc_classify_agent` | `agents/doc_classify_agent.py` | supplied_docs[i].doc_type |
| `extract_agent` | `agents/extract_agent.py` | cumulative_fields (merged), _extracted_{i} |
| `translate_agent` | `agents/translate_agent.py` | cumulative_fields (translated), _needs_translation_{i}=False |
| `validate_agent` | `agents/validate_agent.py` | validation_results (list[ValidationResult]) |
| `map_agent` | `agents/map_agent.py` | mapped_fields, manifest |
| `human_review_agent` | `agents/human_review_agent.py` | human_review_flags, retry_count++ |

### Orchestrator Priority Rules

```
1.  error present                    → human_review_agent
2.  retry_count >= 6                 → END
3.  form_type is None                → form_type_agent
4.  schema unknown/inferred+empty    → schema_inference_agent
5.  required_docs empty              → document_guidance_agent
6.  no supplied_docs                 → human_review_agent
7.  retry_count >= 3                 → human_review_agent
8.  pages remain in current doc      → ocr_agent
9.  doc not typed                    → doc_classify_agent
10. doc not extracted                → extract_agent
11. needs translation                → translate_agent
12. all docs done, not validated     → validate_agent
13. validation failures              → human_review_agent
14. validated OK, not mapped         → map_agent
fallback                             → END
```

---

## 6. Engine Package Reference

### Files

| File | Stage | Purpose |
|------|-------|---------|
| `triage.py` | 0 | Classify pages: AcroForm / flat_vector / scanned_image |
| `field_detector.py` | 1 | Discover fields, associate labels, fingerprint cache |
| `semantic_typer.py` | 2 | Map fields to universal ontology |
| `canonical_profile.py` | 3 | Typed, sourced, authority-ordered user data |
| `validators.py` | 3 | Verhoeff/Aadhaar, PAN, IFSC, IBAN, phone, email, VIN |
| `normalizers.py` | 4 | Name, date, amount, address, enum, field-fit |
| `mapper.py` | 4 | MappingPlan: semantic → normalized → validated |
| `renderer.py` | 5 | AcroForm API + vector overlay, comb centering, checkmarks |
| `verifier.py` | 6 | 8-point QA → FillReport → fill_report.json |
| `guidance.py` | 7 | 80+ term glossary + plain-English field explanations |
| `cli.py` | — | `python -m app.engine.cli fill ...` |

### Verifier — 8 Quality Checks

| # | Check | Blocks Output? |
|---|-------|---------------|
| 1 | Geometry: drawn rect inside field rect | Yes |
| 2 | Capacity: text width ≤ field width | Warning only |
| 3 | Format: value re-validates against type | Yes |
| 4 | Label Leakage: value ≠ any label/boilerplate | Yes |
| 5 | Round-Trip: text extracted back = written value | Warning only |
| 6 | Coverage: every non-protected field accounted for | Yes |
| 7 | Consistency: cross-field rules pass | Yes |
| 8 | Visual QA (planned) | — |

---

## 7. Form Registry (24 Forms)

| Form Key | Display Name | Tier | Domain |
|----------|-------------|------|--------|
| AADHAAR_ENROLMENT_UPDATE | Aadhaar Enrolment / Update Form | 1 | Government |
| CKYC | Central KYC Registration Form | 1 | Banking |
| CKYC_CORPORATE | CKYC Corporate Registration | 4 | Banking |
| PAN_APPLICATION | Form 49A – PAN Application | 1 | Government |
| PASSPORT_APPLICATION | Passport Application Form | 2 | Government |
| VOTER_REGISTRATION | Form 6 – Voter Registration | 1 | Government |
| HOME_LOAN_APPLICATION | Home Loan Application | 2 | Loan |
| PERSONAL_LOAN_APPLICATION | Personal Loan Application | 2 | Loan |
| BUSINESS_LOAN_APPLICATION | Business / MSME Loan Application | 4 | Loan |
| MUDRA_LOAN_APPLICATION | PM MUDRA Yojana Loan Application | 2 | Loan |
| HEALTH_INSURANCE_CLAIM | Health Insurance Claim Form | 2 | Insurance |
| LIFE_INSURANCE_PROPOSAL | Life Insurance Proposal Form | 2 | Insurance |
| VEHICLE_INSURANCE | Vehicle Insurance Proposal | 2 | Insurance |
| DEATH_CLAIM_SETTLEMENT | Life Insurance Death Claim | 3 | Insurance |
| RTO_FORM_20 | Form 20 – Motor Vehicle Registration | 3 | Vehicle |
| EMPLOYEE_PF_WITHDRAWAL | Form 19 – PF Final Settlement | 1 | HR |
| EMPLOYEE_PF_ADVANCE | Form 31 – PF Advance | 1 | HR |
| EMPLOYEE_GRATUITY | Form I – Gratuity Application | 1 | HR |
| MEDICAL_REIMBURSEMENT | Employee Medical Reimbursement | 2 | Medical |
| INCOME_TAX_RETURN | ITR-1 (SAHAJ) | 2 | Tax |
| GST_REGISTRATION | GST New Registration (REG-01) | 4 | Tax |
| UDYAM_REGISTRATION | Udyam – MSME Registration | 1 | Trade |
| PROPERTY_REGISTRATION | Property / Sale Deed Registration | 3 | Property |
| WILL_REGISTRATION | Will Registration Form | 3 | Legal |

> **To add a new form:** Edit only `backend/app/registry/form_registry.py`. No agent code changes needed.

---

## 8. Validation & Quality Control

### Validation Tiers (validate_agent)

| Tier | Checks Applied |
|------|---------------|
| 1 | Presence + format: PAN regex, 12-digit Aadhaar, DOB plausibility |
| 2 | Chronological consistency: discharge ≥ admission; claim ≤ total bill |
| 3 | Vehicle structure: chassis, engine, make/model |
| 4 | Legal format: IFSC 11-char; bank routing rules |
| Inferred | All key_fields present; missing → human review |

### Pluggable Validators (engine/validators.py)

| Validator | Algorithm |
|-----------|-----------|
| Aadhaar | Verhoeff checksum (10-pass) + 12-digit |
| PAN | Regex `[A-Z]{5}[0-9]{4}[A-Z]` |
| IFSC | 4-letter + 0 + 6-alphanum (RBI format) |
| IBAN | ISO 13616 Mod-97 |
| Phone | E.164 `+[1-9][0-9]{7,14}` |
| US SSN | `XXX-XX-XXXX` with area code rules |
| UK NINO | `[A-CEGHJ-PR-TW-Z]{2}[0-9]{6}[A-D]` |
| VIN | 17-char WMI+VDS+VIS |
| Email | RFC 5322 simplified |
| Junk/Boilerplate | Label-leakage check, OCR fragment filter |

### Anti-Hallucination Measures

1. **Grounded extraction** — `_extract_grounded_labels_from_text()` only extracts values verbatim present in OCR text
2. **Confidence bounding** — LLM confidence capped at `[0.50, 0.85]`; `1.0` reserved for validator-confirmed values
3. **Negative-constraint prompts** — "Return null if not present. Do not guess. Do not infer."
4. **Junk rejection** — `is_junk_or_boilerplate()` rejects OCR fragments, table pipes, labels, legal boilerplate

---

## 9. User Guidance System

`engine/guidance.py` provides human-readable explanations for every field
that wasn't filled, so users know exactly what to do.

### How It Works

1. **For each unfilled field**, `build_field_guidance()` is called:
   - Scans the field label for hard terms (IFSC, UAN, CIBIL, HoF, DPR, etc.)
   - Looks up each term in the 80+ entry `TERM_GLOSSARY`
   - Generates a `summary` (why it wasn't filled) + `action_hint` (what to do)

2. **`fill_report.json`** includes `"guidance"` for every `needs_review` field

3. **`build_human_readable_checklist()`** generates a Markdown action list:
   ```markdown
   ## 📋 Action Required – Fields Needing Your Input

   ### 1. UAN Number
   **Why not filled:** This field could not be filled because your Universal
   Account Number was not found in the supplied documents.
   **What to do:** Please find your UAN on your payslip or EPFO member portal.

   Term reference:
   • UAN: Universal Account Number – 12-digit ID assigned by EPFO...
   ```

### Glossary Coverage (80+ Terms)

PAN, TAN, UAN, GSTIN, CIBIL, CIN, DIN, AADHAAR, UID, EID, HOF, NRE, NRO,
NON-ECR, ECR, IFSC, MICR, RTGS, NEFT, IMPS, UPI, RERA, OC, CC, KHATA, EC,
LTV, EMI, DSCR, DPR, NOC, UHID, ABHA, PMJAY, BMI, CTC, TDS, FORM 16, ITR,
NPS, PRAN, GRATUITY, MRZ, DOE, DOI, POI, POA, POR, LOI, MOU, AFFIDAVIT,
APOSTILLE, INDEMNITY, and more.

---

## 10. REST API

| Method | Endpoint | Purpose |
|--------|----------|---------|
| GET | `/health` | Health check |
| POST | `/api/v1/upload/form` | Upload blank form; create session |
| POST | `/api/v1/upload/doc/{session_id}` | Upload supporting document |
| POST | `/api/v1/process/run` | Run LangGraph pipeline |
| GET | `/api/v1/process/download/{session_id}` | Download filled PDF |
| GET | `/api/v1/process/manifest/{session_id}` | Download manifest.json |
| GET | `/api/v1/review/{session_id}` | Get human review flags |
| POST | `/api/v1/review/{session_id}/submit` | Submit corrections |

**Interactive docs:** `http://localhost:8000/docs` (Swagger UI)

---

## 11. Frontend

**Stack:** React 18 + TypeScript + Vite + Tailwind CSS
**Port:** `http://localhost:5173`

### Components

| Component | Purpose |
|-----------|---------|
| `App.tsx` | Main orchestrator: upload → checklist → process → download |
| `UploadFlow.tsx` | Drag-and-drop uploader for form + documents |
| `ChecklistWithReasons.tsx` | Shows required docs with plain-English reasons |
| `ReviewScreen.tsx` | Displays human review flags; submit corrections |
| `SchemaSourceBadge.tsx` | Shows "registry" / "inferred" / "unknown" badge |

### User Journey

```
1. User uploads blank form
2. App shows: form identified as "CKYC" + required doc checklist with reasons
3. User uploads Aadhaar, PAN, etc.
4. User clicks "Process"
5. App shows: validation results + any review flags
6. If flags: user reads explanation, corrects, resubmits
7. User downloads filled PDF + manifest
```

---

## 12. Database

**Engine:** SQLite (development) — swap to PostgreSQL for production via `DATABASE_URL` in `.env`

### Tables

**`applications`** — one row per form-filling session
| Column | Type | Notes |
|--------|------|-------|
| session_id | VARCHAR(36) | UUID, unique index |
| form_type | VARCHAR(128) | Registry key |
| schema_source | VARCHAR(32) | registry / inferred / unknown |
| status | VARCHAR(64) | created / processing / review_required / completed / error |
| target_form_path | VARCHAR(512) | Blank form path |
| output_pdf_path | VARCHAR(512) | Filled PDF path |
| route_history_json | TEXT | JSON array of visited node names |

**`inferred_schemas`** — persisted LLM-inferred schemas for repeat recognition
| Column | Type | Notes |
|--------|------|-------|
| form_fingerprint | VARCHAR(64) | SHA-256 of form text, unique |
| schema_json | TEXT | Serialized InferredFormSchema |
| confidence | FLOAT | 0.0–1.0 |
| cloud_assisted | BOOLEAN | Was cloud LLM used? |

---

## 13. Configuration

**File:** `backend/.env` (copy from `.env.example`)

```bash
# Local LLM (required for schema inference)
OLLAMA_BASE_URL=http://localhost:11434
OLLAMA_MODEL=llama3.2

# Confidence threshold — below this, tries cloud LLM
INFERENCE_CONFIDENCE_THRESHOLD=0.70

# Cloud LLM (optional — for unknown forms)
# CLOUD_LLM_PROVIDER=anthropic
# CLOUD_LLM_API_KEY=sk-ant-...
# CLOUD_LLM_MODEL=claude-3-5-sonnet-20241022

# Database
DATABASE_URL=sqlite:///./agentic_form_filler.db

# Storage
UPLOAD_DIR=./uploads
OUTPUT_DIR=./outputs

# Auth (change in production!)
SECRET_KEY=change-me-in-production
```

---

## 14. Testing

```bash
cd backend
.venv\Scripts\python.exe -m pytest -v
# 129 tests, ~166 seconds
```

### Test Structure

```
tests/
├── agents/           10 files — one per agent
│   ├── test_form_type_agent.py
│   ├── test_doc_classify_agent.py
│   ├── test_extract_agent.py
│   ├── test_validate_agent.py
│   ├── test_map_agent.py
│   ├── test_human_review_agent.py
│   ├── test_schema_inference_agent.py
│   ├── test_ocr_agent.py
│   ├── test_translate_agent.py
│   └── test_document_guidance_agent.py
├── engine/
│   └── test_engine.py   — 21 tests covering all validators, normalizers,
│                          and 6 regression failure-mode scenarios
├── integration/
│   ├── test_api.py           — FastAPI endpoint tests
│   ├── test_demo_scenarios.py — end-to-end demo scenarios
│   ├── test_edge_cases.py    — boundary and error conditions
│   ├── test_multipage.py     — multi-page form handling
│   ├── test_real_pipeline.py — real pipeline with specimen docs
│   └── test_smoke.py         — quick smoke tests
└── fixtures/
    └── sample_docs.py        — shared fixtures
```

### Key Engine Tests

- Verhoeff checksum validation (Aadhaar)
- PAN regex validation
- IFSC format validation
- `match_option_choice()` — exact-first (no "male" matching inside "female")
- `normalize_date()` comb mode (digits only, no delimiters)
- `normalize_amount()` Indian vs Western style
- Label leakage rejection
- OCR junk rejection
- Protected fields stay blank (never filled)
- Round-trip re-extraction fidelity
- Font scaling for overflow text

---

## 15. Core Principles & Agent Rules

### The 12 AGENT_RULES

| Rule | Summary |
|------|---------|
| 1 | Each agent has exactly ONE responsibility |
| 2 | Agents return partial dicts — never full state |
| 3 | ALL routing logic lives ONLY in `orchestrator.py` |
| 4 | No business logic in state.py or schemas |
| 5 | Form knowledge lives in the registry, not agent code |
| 6 | Every flag/result has a plain-language, actionable reason |
| 7 | Never invent data — unknown values → needs_review |
| 8 | Every write is pre-checked and post-verified |
| 9 | Retry guard: MAX_PAGE_RETRIES=3 (global cap=6) |
| 10 | All LLM output via Pydantic structured models |
| 11 | No DB access inside agent functions |
| 12 | Engine package has no imports from agents/graph |

See `docs/agent_rules.md` for full details.

---

## 16. Known Issues & Roadmap

### Must Fix (P0)
- PaddleOCR still in `requirements.txt` — replace with `rapidocr-onnxruntime`
- Translation agent is a stub — wire Bhashini API or Google Translate
- JWT auth is a placeholder — implement before exposing to the internet

### High Priority (P1)
- Frontend doesn't display guidance from `guidance.py` in review screen
- Engine pipeline not callable via REST API (CLI only)
- RTL text rendering (Arabic) not yet applying `python-bidi` shaping

### Planned (P2–P3)
- Visual QA (Stage 8 of verifier) via vision model
- Async job queue for long forms (Celery + Redis)
- More forms: Form 26QB, Form 15G/H, NREGA, PM-Kisan, EPS Form 10C
- PostgreSQL support for production

See `docs/improvements.md` for complete backlog.

---

## 17. File Map

```
agentic-form-filler/
│
├── README.md                          ← Project overview
├── docs/
│   ├── PROJECT_MASTER_DOCUMENTATION.md  ← YOU ARE HERE
│   ├── progress.md                    ← Session-by-session milestone log
│   ├── agent_rules.md                 ← 12 AGENT_RULES with code examples
│   ├── workflow.md                    ← Step-by-step pipeline walkthrough
│   ├── architecture.md                ← System design deep-dive
│   ├── api_reference.md               ← REST API endpoints
│   ├── engine_reference.md            ← Engine package (stages 0–7)
│   ├── form_registry_reference.md     ← All 24 registered forms
│   ├── glossary.md                    ← 100+ domain term definitions
│   └── improvements.md                ← Backlog & roadmap
│
├── backend/
│   ├── .env.example                   ← Copy → .env and configure
│   ├── requirements.txt               ← Python dependencies
│   ├── app/
│   │   ├── main.py                    ← FastAPI app entry point
│   │   ├── agents/                    ← 10 LangGraph agents
│   │   ├── graph/
│   │   │   ├── state.py               ← AgentState TypedDict
│   │   │   ├── orchestrator.py        ← Routing logic (14-priority)
│   │   │   └── build_graph.py         ← StateGraph assembly
│   │   ├── engine/                    ← Standalone 7-stage pipeline
│   │   │   ├── guidance.py            ← User guidance + 80+ term glossary
│   │   │   └── ... (10 other files)
│   │   ├── registry/
│   │   │   └── form_registry.py       ← 24 registered forms
│   │   ├── routers/                   ← FastAPI route handlers
│   │   ├── services/                  ← LLM, OCR, PDF, storage services
│   │   ├── schemas/agent_io.py        ← Shared Pydantic models
│   │   └── db/                        ← SQLAlchemy models + session
│   └── tests/                         ← 129 tests (all passing)
│
├── frontend/
│   └── src/
│       ├── App.tsx                    ← Main application
│       └── components/                ← 4 UI components
│
└── specimen_docs/                     ← Sample docs for testing
    ├── doc_aadhaar.pdf
    ├── doc_pan.pdf
    ├── doc_bank_statement.pdf
    ├── doc_salary_slip.pdf
    └── doc_property_agreement.pdf
```
