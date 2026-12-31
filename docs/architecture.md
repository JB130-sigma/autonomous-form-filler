# 🏗️ Architecture — System Design Deep Dive

> Complete architectural reference for the Agentic Form Filler system.

---

## Repository Structure

```
agentic-form-filler/
│
├── backend/                         # Python FastAPI backend
│   ├── app/
│   │   ├── main.py                  # FastAPI app, CORS, routers, DB init
│   │   ├── agents/                  # 10 LangGraph agent functions
│   │   │   ├── form_type_agent.py
│   │   │   ├── schema_inference_agent.py
│   │   │   ├── document_guidance_agent.py
│   │   │   ├── ocr_agent.py
│   │   │   ├── doc_classify_agent.py
│   │   │   ├── extract_agent.py
│   │   │   ├── translate_agent.py
│   │   │   ├── validate_agent.py
│   │   │   ├── map_agent.py
│   │   │   └── human_review_agent.py
│   │   ├── graph/                   # LangGraph state machine + SQLite persistence
│   │   │   ├── state.py             # AgentState TypedDict (20+ fields)
│   │   │   ├── orchestrator.py      # Pure routing function (14-priority)
│   │   │   ├── checkpointer.py      # PersistentSQLAlchemySaver (SQLite GraphThreadState)
│   │   │   └── build_graph.py       # StateGraph assembly + compiled singleton
│   │   ├── engine/                  # Universal 7-stage geometric pipeline
│   │   │   ├── triage.py
│   │   │   ├── field_detector.py
│   │   │   ├── semantic_typer.py
│   │   │   ├── canonical_profile.py
│   │   │   ├── validators.py
│   │   │   ├── normalizers.py
│   │   │   ├── mapper.py
│   │   │   ├── renderer.py
│   │   │   ├── verifier.py
│   │   │   ├── guidance.py
│   │   │   ├── cli.py
│   │   │   └── __init__.py
│   │   ├── registry/                # Form schema store
│   │   │   ├── form_registry.py     # 56 registered forms across 4 tiers
│   │   │   └── schema_store.py      # Inferred schema persistence
│   │   ├── routers/                 # FastAPI authenticated route handlers
│   │   │   ├── auth.py              # PBKDF2 login/register + JWT + session ACL
│   │   │   ├── upload.py            # /api/v1/upload/ (magic-byte + page-limit guards)
│   │   │   ├── process.py           # /api/v1/process/ (+ /history)
│   │   │   ├── jobs.py              # /api/v1/jobs/ (persistent JobRecord + stream updates)
│   │   │   └── review.py            # /api/v1/review/ (+ /details + /decision)
│   │   ├── services/                # Side-effect services (I/O)
│   │   │   ├── llm/                 # Consolidated LLMProvider (Ollama, Gemini, OpenRouter, OpenAI, Anthropic)
│   │   │   ├── llm_service.py       # Extraction + translation facade
│   │   │   ├── ocr_service.py       # PyMuPDF native text + RapidOCR fallback
│   │   │   ├── pdf_service.py       # Unified AcroForm + overlay + universal geometric engine + verifier
│   │   │   ├── translation_service.py # EN / HI / MR prompts & Bhashini/fallback translator
│   │   │   └── storage_service.py   # Safe UUID storage + path-traversal & upload validation
│   │   ├── schemas/
│   │   │   └── agent_io.py          # Pydantic models (shared I/O contracts)
│   │   └── db/
│   │       ├── models.py            # User, Application, InferredSchema, JobRecord, GraphThreadState
│   │       └── session.py           # SQLAlchemy engine + non-destructive schema column migration
│   ├── tests/
│   │   ├── agents/                  # 10 agent unit tests
│   │   ├── engine/                  # 21 engine unit tests
│   │   ├── integration/             # 6 integration test suites
│   │   └── fixtures/
│   └── requirements.txt
│
├── frontend/                        # React + TypeScript + Tailwind frontend
│   ├── src/
│   │   ├── App.tsx                  # Main app: upload → checklist → review → download
│   │   ├── components/
│   │   │   ├── UploadFlow.tsx        # Drag-and-drop file uploader
│   │   │   ├── ChecklistWithReasons.tsx  # Required docs checklist
│   │   │   ├── ReviewScreen.tsx      # Human review flags display
│   │   │   └── SchemaSourceBadge.tsx # Shows "registry" / "inferred" badge
│   │   └── main.tsx
│   └── package.json
│
├── docs/                            # This documentation suite
├── specimen_docs/                   # Sample supporting documents for testing
└── README.md
```

---

## Consolidated Architecture

The LangGraph API pipeline and the 7-stage geometric engine are integrated behind a unified PDF generation & LLM layer:

### Pipeline A — LangGraph Agent Pipeline (API-driven)

```
FastAPI HTTP (JWT + Session ACL) → LangGraph (SQLite Checkpoints) → Agents → Unified PDF Service → Response
```

- **Use case:** Real-time API usage, user-facing React web app with persistent background job polling
- **Input:** Blank form PDF/image + supporting docs uploaded via `/api/v1/upload/` (magic-byte, MIME, JS, size & page-count validated)
- **Output:** Verified filled PDF served via `/download` with post-fill integrity verification (`verify_output_pdf_integrity`)
- **Schema source:** 56 registered forms in `form_registry.py` or dynamic LLM/heuristic schema inference for unknown forms
- **Key files:** `app/graph/build_graph.py`, `app/graph/checkpointer.py`, `app/routers/jobs.py`

### Pipeline B — Universal 7-Stage Engine (Integrated Fallback + CLI/Batch)

```
CLI / Engine Endpoint / Fallback Pass → 7 Stages → MappingPlan → Filled PDF + fill_report.json
```

- **Use case:** Arbitrary unseen forms (table boxes, non-colon underlines, comb boxes, checkboxes), headless automation, `/api/v1/engine/fill` (`UPLOAD_DIR`-restricted)
- **Integration:** `pdf_service.generate_filled_pdf()` executes `fill_acroform()` -> `overlay_fields()` (labelled rules + dynamic box/dotted overlay) -> **Stage 2C universal geometric engine fallback** (`detect_form_schema` + `classify_schema` + `map_schema_to_profile`) for any uncovered non-overlapping fields, ensuring every form type fills reliably without hardcoded templates.
- **Key files:** `app/engine/cli.py`, `app/services/pdf_service.py`

---

## LangGraph State Machine

### AgentState (20+ fields)

```python
class AgentState(TypedDict, total=False):
    # Session
    session_id: str
    target_form_path: str

    # Form identification
    form_type: str | None
    schema_source: Literal["registry", "inferred", "unknown"]
    complexity_tier: int | None
    inference_confidence: float
    form_schema: dict[str, Any]

    # Document checklist
    required_docs: list[RequiredDoc]
    supplied_docs: list[SuppliedDoc]

    # OCR / extraction loop
    current_page: int
    total_pages: int
    current_doc_index: int
    cumulative_fields: dict[str, Any]

    # Validation & mapping
    validation_results: list[ValidationResult]
    mapped_fields: dict[str, Any]

    # Human review
    human_review_flags: list[ReviewFlag]

    # Control
    retry_count: int
    route_history: list[str]

    # Output
    output_pdf_path: str | None
    manifest: list[ManifestEntry]
    error: str | None
```

### Orchestrator Priority Table

| Priority | Condition | → Route to |
|----------|-----------|------------|
| 1 | `state.error` is set | `human_review_agent` |
| 2 | `retry_count >= MAX_PAGE_RETRIES * 2` | `END` |
| 3 | `form_type is None` | `form_type_agent` |
| 4 | `schema_source in ("unknown","inferred") and not form_schema` | `schema_inference_agent` |
| 5 | `not required_docs` | `document_guidance_agent` |
| 6 | `not supplied_docs` | `human_review_agent` |
| 7 | `retry_count >= MAX_PAGE_RETRIES` | `human_review_agent` |
| 8 | Pages remain in current doc | `ocr_agent` |
| 9 | Doc fully OCR'd, not typed | `doc_classify_agent` |
| 10 | Typed, not extracted | `extract_agent` |
| 11 | Needs translation | `translate_agent` |
| 12 | All docs done, not validated | `validate_agent` |
| 13 | Validation failures exist | `human_review_agent` |
| 14 | Validated OK, not mapped | `map_agent` |
| Fallback | Everything done | `END` |

### Graph Topology

```
START
  │
  ▼
[orchestrator] ←──────────────────────────────────────────────────┐
  │                                                                 │
  ├─→ form_type_agent ───────────────────────────────────────────→ ┤
  ├─→ schema_inference_agent ────────────────────────────────────→ ┤
  ├─→ document_guidance_agent ───────────────────────────────────→ ┤
  ├─→ ocr_agent ─────────────────────────────────────────────────→ ┤
  ├─→ doc_classify_agent ────────────────────────────────────────→ ┤
  ├─→ extract_agent ─────────────────────────────────────────────→ ┤
  ├─→ translate_agent ───────────────────────────────────────────→ ┤
  ├─→ validate_agent ────────────────────────────────────────────→ ┤
  ├─→ map_agent ─────────────────────────────────────────────────→ ┤
  ├─→ human_review_agent ────────────────────────────────────────→ ┘
  └─→ END
```

Every agent loops back to the orchestrator. The orchestrator is the only node
with conditional edges. No agent-to-agent edges exist.

---

## Engine Package — Data Models

### MappedField (mapper.py → renderer.py → verifier.py)

```python
class MappedField(BaseModel):
    field_id: str
    page: int
    label_text: str
    field_type: str           # comb | line | box | checkbox | radio_group | ...
    geometry: tuple[float, float, float, float]  # x0, y0, x1, y1 (PDF user space)
    semantic_type: Optional[str]   # e.g. "person.full_name", "date.birth"
    normalized_value: Optional[str]
    font_size: float          # chosen by calculate_field_fit()
    action: Literal["fill", "tick", "n_a", "protected", "needs_review", "blank"]
    reason: Optional[str]     # plain-English explanation
    confidence: float
    source: str
    cells: list[tuple]        # for comb fields: per-cell rects
    options_to_tick: list[str]  # for checkboxes: option IDs to tick
```

### MappingPlan (mapper.py output)

```python
class MappingPlan(BaseModel):
    form_fingerprint: str     # SHA-256 hash of page text + geometry
    total_fields: int
    fields: list[MappedField]
    needs_review_count: int
    filled_count: int
    n_a_count: int
    protected_count: int
```

### FillReport (verifier.py output)

```python
class FillReport(BaseModel):
    form_fingerprint: str
    status: str               # SUCCESS | NEEDS_REVIEW | FAILED
    total_fields: int
    filled: list[dict]        # {field_id, label, page, value, confidence, source}
    n_a: list[dict]           # {field_id, label, page, value}
    needs_review: list[dict]  # {field_id, label, page, reason, guidance}
    blank_by_design: list[dict]  # protected fields
    warnings: list[str]
    checks: list[VerificationItem]  # per-field per-check results
```

---

## Services Layer

| Service | Purpose | Key Tech |
|---------|---------|---------|
| `llm_service.py` | LLM calls + deterministic regex extraction | Ollama (local), Anthropic/OpenAI (cloud) |
| `ocr_service.py` | PDF → text with bounding boxes | `rapidocr-onnxruntime` |
| `pdf_service.py` | Split, fill, merge PDFs | `pymupdf` (fitz) |
| `storage_service.py` | Manage `uploads/` and `outputs/` dirs | stdlib `os`, `pathlib` |

---

## Database

### Tables

**`applications`**
| Column | Type | Description |
|--------|------|-------------|
| id | VARCHAR(36) PK | UUID |
| session_id | VARCHAR(36) UNIQUE | User session |
| form_type | VARCHAR(128) | Registry key |
| schema_source | VARCHAR(32) | registry/inferred/unknown |
| complexity_tier | INTEGER | 1–4 |
| status | VARCHAR(64) | created/processing/review/done/error |
| target_form_path | VARCHAR(512) | Path to blank form |
| output_pdf_path | VARCHAR(512) | Path to filled PDF |
| route_history_json | TEXT | JSON array of node names |

**`inferred_schemas`**
| Column | Type | Description |
|--------|------|-------------|
| form_fingerprint | VARCHAR(64) UNIQUE | SHA-256 of form text |
| schema_json | TEXT | Serialized InferredFormSchema |
| confidence | FLOAT | 0.0–1.0 |
| use_count | INTEGER | How many times this schema was reused |
| cloud_assisted | BOOLEAN | Was cloud LLM used? |

---

## Security Boundaries

| Layer | What's Protected |
|-------|-----------------|
| API | JWT auth (placeholder in dev, must be hardened for prod) |
| File System | Session-scoped directories under `uploads/{session_id}/` |
| LLM | Cloud API only called for unknown schemas; key in `.env`, never in code |
| DB | SQLite (dev), PostgreSQL (prod) — never exposed to the internet |
| Outputs | PDFs served via `FileResponse` with session check |

---

## Deployment Checklist

```bash
# 1. Clone and install
cd backend
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
pip install rapidocr-onnxruntime==1.4.4  # not in requirements.txt yet

# 2. Configure environment
cp .env.example .env
# Edit: OLLAMA_MODEL, CLOUD_LLM_API_KEY (optional), SECRET_KEY

# 3. Start Ollama (local LLM)
ollama pull llama3.2
ollama serve

# 4. Start backend
uvicorn app.main:app --reload --port 8000

# 5. Start frontend
cd ../frontend
npm install
npm run dev  # starts on http://localhost:5173
```
