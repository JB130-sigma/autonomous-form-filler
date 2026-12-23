# Multilingual Agentic Form Filler

An autonomous, security-hardened, multilingual (**English**, **Hindi**, **Marathi**) intelligent document-processing and universal PDF form-filling application built with **FastAPI**, **LangGraph**, **PyMuPDF**, **RapidOCR**, and **React + TypeScript + Vite**.

---

## Core Capabilities

- **Universal Form Filling (Any Form Type)**:
  - **56 registered form schemas** across 4 complexity tiers (`backend/app/registry/form_registry.py`), plus dynamic schema inference (`schema_inference_agent` / `unknown_schema.py`) and 7-stage geometric field detection (`app/engine/`) for arbitrary unseen forms.
  - **Unified Dual-Engine PDF Generator** (`app/services/pdf_service.py`):
    1. **AcroForm filler** with normalized XFA/widget matching, synonym aliases, signature protection, and checkbox/radio widget support.
    2. **Smart coordinate & dynamic overlay** supporting dotted rows (`....`), inline underlines (`____`), comb-style character boxes, bordered table cells/boxes, multi-page repeatable fields, vector checkmarks (`✓`), and non-colon labels.
    3. **Stage 2C Universal 7-Stage Geometric Fallback** (`detect_form_schema` → `classify_schema` → `profile_from_dict` → `map_schema_to_profile`) integrated into `generate_filled_pdf()` for unseen fields/tables/checkboxes without overlapping already-placed fills.
    4. **Post-fill PDF Integrity Verification** (`verify_output_pdf_integrity()`).
- **Document Ingestion & OCR**:
  - Supports **PDF, JPG, JPEG, PNG** (up to **25 MB**, **30 pages** per PDF).
  - Extracts native PyMuPDF text where present and automatically routes scanned/image pages through RapidOCR (`ocr_service.py`).
- **Consolidated LLM Integration** (`backend/app/services/llm/`):
  - Single provider abstraction (`LLMProvider`) supporting **Ollama**, **Gemini** (multi-key env rotation + PII redaction), **OpenRouter**, **OpenAI**, and **Anthropic** with deterministic regex/heuristic fallbacks when offline.
  - Automatically resolves installed local Ollama models (default `OLLAMA_MODEL=llama3:latest` with host tag resolution via `resolve_ollama_model()`).
- **Persistent State & Background Jobs (SQLite)**:
  - `PersistentSQLAlchemySaver` (`app/graph/checkpointer.py`) backs LangGraph thread state in SQLite (`GraphThreadState`).
  - Persistent background jobs (`JobRecord` via `/api/v1/jobs/submit` and `/api/v1/jobs/status/{job_id}`) survive server restarts and stream real stage updates to the frontend.
- **Human-in-the-Loop Review & Multilingual Voice/Text**:
  - English (`en`), Hindi (`hi`), and Marathi (`mr`) UI localization, localized missing-field prompts, Web Speech API voice dictation/read-aloud, plus per-field edit, **Confirm**, **Reject**, **Mark N/A**, and **Approve** actions (`/api/v1/review/details` and `/api/v1/review/decision`).
- **Security Controls**:
  - PBKDF2-HMAC-SHA256 user registration/login (`/api/v1/auth/register`, `/api/v1/auth/token`) and JWT authentication on upload, processing, job, review, and download endpoints.
  - Per-user session ownership enforcement (`verify_session_access`).
  - Environment-only credential loading (no hardcoded API keys), strict MIME/extension/magic-byte validation, dangerous PDF action blocking (`/JavaScript`, `/JS`, `/Launch`), UUID server-side filenames, `UPLOAD_DIR`-restricted `/api/v1/engine/fill`, and configurable `TRUSTED_ORIGINS` CORS.

---

## Architecture Overview

```
agentic-form-filler/
├── backend/
│   ├── app/
│   │   ├── main.py                     # FastAPI app, startup column check, TRUSTED_ORIGINS CORS
│   │   ├── db/                         # SQLAlchemy User, Application, InferredSchema, JobRecord, GraphThreadState
│   │   ├── routers/                    # auth, upload, process (+history), jobs, review (+details/+decision)
│   │   ├── agents/                     # 10 pure LangGraph agent nodes
│   │   ├── graph/                      # AgentState, pure 14-priority orchestrator, SQLite checkpointer
│   │   ├── engine/                     # 7-stage geometric detector, semantic_typer (EN/HI/MR), mapper, renderer, CLI
│   │   ├── registry/                   # 56 known form configs + dynamic unknown schema inference
│   │   └── services/                   # Unified pdf_service, llm/, ocr_service, storage_service, translation_service
│   ├── scripts/                        # check_llm.py, test_sbi_full_run.py, test_golden_quality_run.py
│   ├── tests/                          # Backend unit, security, engine, integration, and real-world PDF benchmarks
│   ├── .env.example                    # Safe environment configuration template
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── App.tsx                     # Auth, EN/HI/MR UI, multi-doc upload, real job polling, history, download
│   │   ├── i18n.ts                     # English, Hindi, Marathi translations
│   │   └── components/                 # ChecklistWithReasons, ReviewScreen (text + voice + N/A), FormLayoutPreviewModal
│   ├── e2e/form-filler.spec.ts         # Playwright E2E suite
│   ├── .eslintrc.cjs                   # ESLint TypeScript + React Hooks configuration
│   └── package.json
└── docs/                               # Architecture, API reference, engine reference, LLM setup, E2E guide
```

---

## Setup & Running on Windows (PowerShell)

### 1. Environment Variables

Copy `backend/.env.example` to `backend/.env` and configure your secrets:

```env
JWT_SECRET_KEY=replace-with-strong-random-secret
TRUSTED_ORIGINS=http://localhost:3000,http://127.0.0.1:3000
LLM_PROVIDER=ollama
OLLAMA_BASE_URL=http://localhost:11434
OLLAMA_MODEL=llama3:latest
OLLAMA_FALLBACK=true
MAX_UPLOAD_SIZE_MB=25
MAX_PDF_PAGES=30
```

Never commit real `.env` credentials or API keys into source control.

### 2. Optional Local Ollama Setup

```powershell
ollama serve
ollama pull llama3
```

Verify Ollama configuration from `backend/`:

```powershell
cd "c:\Users\HP\Desktop\Autonomous form filler backup\agentic-form-filler\backend"
.\.venv\Scripts\python.exe scripts\check_llm.py
```

### 3. Run the Backend API (`http://localhost:8000`)

```powershell
cd "c:\Users\HP\Desktop\Autonomous form filler backup\agentic-form-filler\backend"
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

### 4. Run the Frontend (`http://localhost:3000`)

Vite proxies `/api/*` to `http://localhost:8000`:

```powershell
cd "c:\Users\HP\Desktop\Autonomous form filler backup\agentic-form-filler\frontend"
npm install
npm run dev
```

### 5. Standalone Universal Engine CLI

```powershell
cd "c:\Users\HP\Desktop\Autonomous form filler backup\agentic-form-filler\backend"
.\.venv\Scripts\python.exe -m app.engine.cli fill --pdf "blank_form.pdf" --profile "tests\fixtures\home_loan_input.json" --out "outputs\filled.pdf"
```

---

## Testing & Verification

### Backend (`498 passed` via pytest)

```powershell
cd "c:\Users\HP\Desktop\Autonomous form filler backup\agentic-form-filler\backend"
.\.venv\Scripts\python.exe -m pytest tests/ -q --tb=short
```

Key targeted suites:
- Security & auth tests: `.venv\Scripts\python.exe -m pytest tests/routers/ -v`
- Real-world PDF benchmarks & all-form-type coverage: `.venv\Scripts\python.exe -m pytest tests/integration/test_real_world_benchmark.py tests/integration/test_all_form_types.py -v`
- Persistence & EN/HI/MR tests: `.venv\Scripts\python.exe -m pytest tests/integration/test_persistence_and_multilingual.py -v`

### Frontend (`lint`, `tsc`, `11` Vitest tests, `vite build`, `7` Playwright E2E)

```powershell
cd "c:\Users\HP\Desktop\Autonomous form filler backup\agentic-form-filler\frontend"
npm run lint
npx tsc --noEmit
npm test -- --run
npm run build
npx playwright test --reporter=list
```

---

## Known Limitations & Manual Operational Notes

- **OCR Engine**: RapidOCR works offline out of the box, though complex handwritten or heavily skewed scans can still require human review (`needs_review` flags).
- **Previously Exposed Git History Secrets**: Earlier commits in this repository's Git history contained Google Gemini API keys; changing active code removes them from the working tree, **not** from past Git commits. Authorized key owners should revoke/rotate those exposed credentials in Google Cloud / AI Studio and rewrite history only with explicit team coordination.
- **Sibling Legacy Scaffold**: The parent workspace also contains an older `multilingual-agentic-form-filler/` scaffold directory preserved untouched for backward compatibility; active development and tests live under `agentic-form-filler/`.
