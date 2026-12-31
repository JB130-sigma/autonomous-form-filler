# Roadmap Progress Tracker

This document tracks the incremental execution and verification of all 23 items from the roadmap backlog.

## Baseline Status
- **Date:** 2026-10-23
- **Branch:** `roadmap/all-improvements`
- **Baseline Test Suite:** 129 passed / 0 failed in `backend/tests/` (Agents: 52, Engine: 21, Integration: 56).

---

## Item Execution Log

| # | Item ID / Title | Status | Files Changed | Tests Added / Modified | Commit |
|---|---|---|---|---|---|
| — | Phase 0: Safety net & baseline | Completed | `.gitignore`, `backend/pytest.ini`, `PROGRESS.md`, `DECISIONS.md` | Baseline verification (129/129 passed) | Initial baseline |
| #3 | PaddleOCR removal → RapidOCR | Completed | `backend/requirements.txt`, `backend/app/services/ocr_service.py` | `backend/tests/services/test_ocr_service.py` (4 tests) | `fix(#3): remove paddleocr and rewrite ocr_service with RapidOCR singleton` |
| #7 | `DocType` enum mismatch & single source of truth | Completed | `backend/app/schemas/agent_io.py`, `backend/app/agents/doc_classify_agent.py` | `backend/tests/schemas/test_doc_type_schema.py` (4 tests) | `fix(#7): unify KNOWN_DOC_TYPES and validate doc_type_known on SuppliedDoc` |
| #1 | Real LLM configuration, health check & offline fallback | Completed | `backend/.env.example`, `backend/app/services/llm_service.py`, `backend/app/agents/schema_inference_agent.py`, `backend/app/schemas/agent_io.py`, `docs/LLM_SETUP.md`, `backend/scripts/check_llm.py` | `backend/tests/services/test_llm_service.py` (4 tests) | `fix(#1): add ollama health check, timeouts and visible warning for unreachable LLM` |
| #4 | JWT auth with python-jose, route protection & startup validation | Completed | `backend/app/routers/auth.py`, `backend/app/main.py`, `backend/app/routers/process.py`, `frontend/src/App.tsx`, `backend/.env.example` | `backend/tests/routers/test_auth.py` (9 tests), updated `test_api.py` | `fix(#4): implement real JWT auth validation, route protection and dev bypass` |
| #2 | Real translation architecture (Bhashini, Google, Local, Noop) & entity protection | Completed | `backend/app/services/translation_service.py`, `backend/app/agents/translate_agent.py`, `backend/.env.example` | `backend/tests/services/test_translation_service.py` (5 tests), `test_translate_agent.py` | `fix(#2): build pluggable translation architecture with entity protection and failure flags` |
| #14 | Comb date delimiters & 2-digit year normalization | Completed | `backend/app/engine/normalizers.py` | `backend/tests/engine/test_comb_date.py` (4 tests) | `fix(#14): strip all delimiters in comb date mode and handle 2-digit years` |
| #10 | Form schema fingerprint cache SQLite persistence & multi-tier lookup | Completed | `backend/app/engine/field_detector.py`, `backend/app/registry/schema_store.py` | `backend/tests/engine/test_schema_cache.py` (3 tests) | `fix(#10): wire schema_store sqlite persistence into field_detector with cache versioning` |
| #16 | Database PostgreSQL support, engine connection handling & Alembic migrations | Completed | `backend/requirements.txt`, `backend/app/db/session.py`, `backend/.env.example`, `backend/alembic.ini`, `backend/alembic/*` | `backend/tests/db/test_db_migration.py` (3 tests) | `fix(#16): add alembic migrations and env-driven postgresql support` |
| #15 | Multi-language labels in semantic typer (Indic languages & NFC normalization) | Completed | `backend/app/engine/semantic_labels_i18n.json`, `backend/app/engine/semantic_typer.py` | `backend/tests/engine/test_semantic_typer_i18n.py` (6 tests) | `fix(#15): add i18n label ontology for Indic languages in semantic typer` |
| #8 | RTL text bidirectional shaping in PDF renderer (Arabic, Urdu, Hebrew) | Completed | `backend/requirements.txt`, `backend/app/engine/renderer.py` | `backend/tests/engine/test_rtl_rendering.py` (3 tests) | `fix(#8): support bidirectional RTL text shaping in renderer` |
| #13 | Overflow annexure continuation page generation | Completed | `backend/app/engine/mapper.py`, `backend/app/engine/renderer.py`, `backend/app/engine/canonical_profile.py` | `backend/tests/engine/test_overflow_annexure.py` (2 tests) | `fix(#13): implement overflow annexure continuation page generation` |
| #11 | Guidance system integration into human_review_agent | Completed | `backend/app/schemas/agent_io.py`, `backend/app/agents/human_review_agent.py` | `backend/tests/agents/test_human_review_agent.py` (5 new tests, 10 total) | `fix(#11): integrate guidance system into human_review_agent with GuidanceBlock and term help` |
| #9 | Visual QA (Verifier stage 8) via VisionClient interface | Completed | `backend/app/services/vision_service.py`, `backend/app/services/llm_service.py`, `backend/app/engine/verifier.py`, `backend/.env.example` | `backend/tests/engine/test_visual_qa.py` (3 tests) | `fix(#9): implement visual qa stage 8 behind vision client interface` |
| #6 | Engine → LangGraph bridge (`POST /api/v1/process/engine-fill`) | Completed | `backend/app/engine/cli.py`, `backend/app/routers/process.py` | `backend/tests/routers/test_engine_fill.py` (3 tests) | `fix(#6): add engine-fill api endpoint bridging engine pipeline to rest api` |
| #5 | Frontend guidance integration | Completed | `frontend/src/components/ReviewScreen.tsx`, `frontend/package.json`, `frontend/vite.config.ts`, `frontend/src/setupTests.ts` | `frontend/src/components/ReviewScreen.test.tsx` (2 tests) | `fix(#5): display plain-english guidance, action hints and term glossary in review screen` |
| #12 | Checklist: mark uploaded docs & progress bar | Completed | `frontend/src/components/ChecklistWithReasons.tsx`, `frontend/src/App.tsx` | `frontend/src/components/ChecklistWithReasons.test.tsx` (1 test) | `fix(#12): visually mark uploaded documents with status badge and progress bar in checklist` |
| #18 | Confidence visualization & manifest audit viewer | Completed | `frontend/src/components/ConfidenceSummary.tsx`, `frontend/src/App.tsx` | `frontend/src/components/ConfidenceSummary.test.tsx` (2 tests) | `fix(#18): add color-coded confidence visualization and filterable manifest summary` |
| #17 | Annotated PNG page previews & layout inspector | Completed | `backend/app/routers/process.py`, `backend/app/engine/field_detector.py`, `frontend/src/components/FormLayoutPreviewModal.tsx`, `frontend/src/App.tsx` | `backend/tests/routers/test_page_preview.py` (3 tests), `frontend/src/components/FormLayoutPreviewModal.test.tsx` (1 test) | `fix(#17): add annotated page preview endpoint and frontend layout inspector` |
| #20 | Frontend internationalization (i18n) & language switcher | Completed | `frontend/src/i18n.ts`, `frontend/src/main.tsx`, `frontend/src/App.tsx`, `frontend/src/components/ChecklistWithReasons.tsx`, `frontend/src/components/ReviewScreen.tsx`, `frontend/src/setupTests.ts` | `frontend/src/i18n.test.ts` (3 tests) | `fix(#20): integrate react-i18next with english and hindi translations and language switcher` |
| #19 | Webhook / async job queue & polling | Completed | `backend/app/routers/jobs.py`, `backend/app/main.py` | `backend/tests/routers/test_jobs.py` (4 tests) | `fix(#19): add async background job queue and status polling endpoints` |
| #21 | Form registry expansion (32 forms) | Completed | `backend/app/registry/form_registry.py` | `backend/tests/registry/test_form_registry_expansion.py` (33 tests) | `fix(#21): expand form registry with 8 new standard forms to 32 total` |
| #22 | Term glossary expansion (123 terms) | Completed | `backend/app/engine/guidance.py` | `backend/tests/engine/test_term_glossary_expansion.py` (66 tests) | `fix(#22): expand term glossary with 49 new terms to 123 total terms` |
| #23 | Playwright E2E browser test suite | Completed | `frontend/package.json`, `frontend/vite.config.ts`, `frontend/playwright.config.ts`, `frontend/e2e/form-filler.spec.ts`, `docs/E2E_TESTING.md` | `frontend/e2e/form-filler.spec.ts` (7 browser tests) | `fix(#23): add playwright e2e browser test suite covering full user journey` |

---

### Detailed Activity Log
- **Item #23:**
  - Configured `@playwright/test` with `playwright.config.ts` running against a local Vite dev server.
  - Implemented 7 end-to-end browser test scenarios in `e2e/form-filler.spec.ts`:
    1. Initial load & regulatory reason checklist.
    2. Bilingual language switcher (EN / हिन्दी) and `localStorage` persistence.
    3. Target form upload, session unlock, and layout preview button activation.
    4. Supporting document upload, green check badges, and readiness percentage bar.
    5. Orchestrator run, filled PDF / manifest downloads, dynamic route history, and confidence visualization.
    6. Human review guidance block, jargon help expansion, field correction, and pipeline resume.
    7. Layout preview modal, page navigation, zooming, and field metadata inspection.
  - Added `docs/E2E_TESTING.md` guide and `"test:e2e": "playwright test"` script.
  - Isolated Vitest configuration with `include: ['src/**/*.{test,spec}.{ts,tsx}']`.
  - All 7 browser tests passing (36.3s), all 9 Vitest tests passing, and all 293 backend tests passing.
- **Item #22:**
  - Expanded `TERM_GLOSSARY` in `app/engine/guidance.py` with 49 new domain terms (reaching 123 total):
    - Property / Land (7/12 extract, Satbara, Khata A/B, Khatian, Jamabandi, Mutation, Encumbrance, Patta, FSI, FAR, RERA, NA Order, Khasra, Khatauni).
    - Banking & Risk (PCR, GNPA, NNPA, CRAR, CAR, LTV, DTI, NIM, MCLR, EBLR, SMA, CIBIL, SARFAESI).
    - Corporate & MCA (CIN, DIN, MOA, AOA, MCA-21, DSC, LEI, Udyam, Board Resolution).
    - Healthcare & Insurance (TPA, Pre-auth, Co-pay, Deductible, Room rent capping, Portability, Moratorium, ICD-10, CPT, Discharge summary).
  - Added `tests/engine/test_term_glossary_expansion.py` (66 tests) verifying dictionary completeness and label matching. Total backend tests: 293.
- **Item #21:**
  - Added 8 complete form schemas to `REGISTRY` in `app/registry/form_registry.py`: `FORM_26QB`, `FORM_15G_15H`, `NREGA_JOB_CARD_APPLICATION`, `PM_KISAN`, `EMPLOYEE_PENSION_EPS_10C`, `VEHICLE_TRANSFER`, `SCHOLARSHIP_APPLICATION`, `DOMICILE_CERTIFICATE`.
  - Added `tests/registry/test_form_registry_expansion.py` (33 tests) verifying schema structure, required documents, reasons, and OCR alias matching. Total backend tests: 227.
- **Item #19:**
  - Implemented `app/routers/jobs.py` with `POST /api/v1/jobs/submit`, `GET /api/v1/jobs/status/{job_id}`, and `GET /api/v1/jobs/result/{job_id}`.
  - Built thread-safe worker executing LangGraph in FastAPI `BackgroundTasks` with real-time stage updates.
  - Added `tests/routers/test_jobs.py` (4 tests). Total backend tests: 194.
- **Item #20:**
  - Configured `i18n.ts` with `react-i18next` covering English and Hindi UI resources.
  - Added header language switcher toggle (`EN` / `हिन्दी`) with `localStorage` persistence.
  - Updated `App.tsx`, `ChecklistWithReasons.tsx`, and `ReviewScreen.tsx` to use `t(...)` translations.
  - Added `import './i18n'` in `setupTests.ts` and created `i18n.test.ts` (3 tests). Total backend tests: 190, frontend tests: 9.
- **Item #17:**
  - Added `GET /api/v1/process/preview-metadata/{session_id}` and `GET /api/v1/process/preview-page/{session_id}/{page_num}` in `app/routers/process.py`.
  - Fixed `generate_review_overlay_png` in `app/engine/field_detector.py` to draw vector bounding boxes and labels directly onto page canvas before saving pixmap.
  - Built `FormLayoutPreviewModal.tsx` in frontend with page switching, zoom controls (+/-/Reset), and field metadata inspection.
  - Added `backend/tests/routers/test_page_preview.py` (3 tests) and `FormLayoutPreviewModal.test.tsx` (1 test). Backend tests: 190, frontend tests: 6.
- **Item #18:**
  - Created `ConfidenceSummary.tsx` with confidence tier normalization ($\ge 90\%$ high, $70\%-89\%$ medium, $<70\%$ low).
  - Added summary counter cards and color-coded badges for all manifest fields.
  - Added interactive filtering by confidence tier.
  - Wired manifest response from `/process/run` into `App.tsx`.
  - Added `ConfidenceSummary.test.tsx` (2 tests). Frontend tests passing: 5.
- **Item #12:**
  - Added completion progress bar and counter badge (`N of M Uploaded`) to `ChecklistWithReasons.tsx`.
  - Added green `✓ Uploaded` badge alongside the uploaded filename for completed uploads.
  - Added session state hydration and persistence via `sessionStorage` in `App.tsx`.
  - Added `ChecklistWithReasons.test.tsx` (1 test). Frontend tests passing: 3.
- **Item #5:**
  - Extended `ReviewFlagItem` with `guidance?: { summary?: string; action_hint?: string; term_help?: string }`.
  - Added dedicated guidance callouts in `ReviewScreen.tsx` for "Why review is needed" and "What to enter".
  - Implemented expandable "Need help with this term?" component showing backend glossary definition or falling back to built-in dictionary for Indian administrative acronyms.
  - Installed `vitest`, `@testing-library/react`, and configured `vite.config.ts` and `setupTests.ts`.
  - Added `ReviewScreen.test.tsx` (2 tests passing). Total backend tests: 187, frontend tests: 2.
- **Item #6:**
  - Extended `run_form_fill_pipeline()` in `app/engine/cli.py` to accept in-memory dictionary profiles or JSON file paths.
  - Added `EngineFillRequest` and `EngineFillResponse` schemas in `app/routers/process.py`.
  - Implemented `POST /api/v1/process/engine-fill` endpoint: programmatically executes Triage → Field Discovery → Semantic Typing → Canonical Profile → Mapping & Normalization → Rendering → Verification.
  - Added dedicated download routes: `GET /api/v1/process/download-engine/{session_id}` and `GET /api/v1/process/report/{session_id}`.
  - Protected endpoints with JWT Bearer authentication.
  - Added `tests/routers/test_engine_fill.py` testing 401 unauthenticated rejection, 400 missing PDF handling, 200 successful execution, and binary PDF/JSON downloads. Total tests passing: 187.
- **Item #9:**
  - Implemented abstract `VisionClient` and `VisualDefect` schema in `app/services/vision_service.py`.
  - Built pluggable implementations: `LocalVisionStub` (offline-first default and mock) and `CloudVisionClient` (OpenAI GPT-4o / Anthropic Claude) with graceful offline fallback.
  - Re-exported Vision QA components in `app/services/llm_service.py` and added `VISION_PROVIDER` configuration to `.env.example`.
  - Integrated Stage 8 Visual QA into `verify_filled_pdf()` in `app/engine/verifier.py`, performing crop visual inspection on rendered pages and recording structured defects (`misplaced`, `unreadable`, `overlapping`, `clipped`).
  - Added `tests/engine/test_visual_qa.py` verifying clean page passes, defect flagging & report status impact, and offline API key absence fallback. Total tests passing: 184.
- **Item #11:**
  - Added `GuidanceBlock` schema to `app/schemas/agent_io.py` and embedded `guidance: GuidanceBlock | None = None` on `ReviewFlag`.
  - Wired `build_field_guidance()` and `explain_terms_in_label()` from `app/engine/guidance.py` into `human_review_agent.py` for all failed validation fields.
  - Attached plain-language explanations of why the field wasn't filled, next-step action hints, and zero-hallucination term glossary lookups to each flag.
  - Added 5 new unit tests in `tests/agents/test_human_review_agent.py` testing GuidanceBlock population, summary and action_hint content, glossary term matching, and non-field flag handling. Total tests passing: 181.
- **Item #13:**
  - Added `Annexure` schema and `annexures` collection to `MappingPlan` in `app/engine/mapper.py`.
  - Added repeat-group capacity tracking and list partitioning in `map_schema_to_profile()`: allocates first $N$ rows to form fields and routes remaining items to structured `Annexure` continuation sheets.
  - Added underscore/space normalization in `canonical_profile.py` `get_semantic_value()`.
  - Implemented `render_annexure_page()` in `app/engine/renderer.py` generating standard A4 continuation pages with header boxes, formatted table grids/rows, and document fingerprint references.
  - Added `tests/engine/test_overflow_annexure.py` verifying 10-job to 3-row table allocation, Annexure page addition, and PDF text assertions. Total tests passing: 176.
- **Item #8:**
  - Added `python-bidi>=0.4.2` and `arabic-reshaper>=3.0.0` to `backend/requirements.txt`.
  - Added `is_rtl_text()` using Unicode bidirectional classification (`R`, `AL`) to identify RTL text segments.
  - Implemented `shape_rtl_text()` in `app/engine/renderer.py` applying glyph ligature reshaping (`arabic_reshaper.reshape`) and visual display reordering (`bidi.algorithm.get_display`) before text embedding.
  - Added `tests/engine/test_rtl_rendering.py` validating RTL detection, reshaping transformations, and end-to-end PDF rendering with Arabic/Urdu fields. Total tests passing: 174.
- **Item #15:**
  - Created `backend/app/engine/semantic_labels_i18n.json` mapping 18 semantic concepts across Hindi, Bengali, Tamil, Telugu, Gujarati, and Marathi.
  - Updated `app/engine/semantic_typer.py` with Unicode NFC normalization and longest-match-first disambiguation before generic keywords.
  - Added multi-lingual protected label detection for regional signatures/thumb impressions.
  - Added `tests/engine/test_semantic_typer_i18n.py` covering Hindi, Bengali, Tamil, Telugu, Gujarati, NFD resilience, and longest-match priority. Total tests passing: 171.
- **Item #16:**
  - Added `alembic>=1.13.0` to `backend/requirements.txt`.
  - Initialized and configured Alembic with `alembic.ini` and `backend/alembic/env.py` connecting to `Base.metadata`.
  - Created initial migration `33d899f011a7_initial_schema.py` covering `applications` and `inferred_schemas` tables and indices.
  - Enhanced `app/db/session.py` to auto-normalize legacy `postgres://` URLs to `postgresql://` and enable `pool_pre_ping=True` for PostgreSQL/non-sqlite connections.
  - Added `tests/db/test_db_migration.py` validating upgrade to `head`, downgrade to `base`, and URL normalization. Total tests passing: 165.
- **Item #10:**
  - Added `load_detector_schema()` and `save_detector_schema()` in `app/registry/schema_store.py` for `FormSchema` ORM operations with prefixed key (`engine:<fp>`) and use_count increment.
  - Added `CACHE_VERSION = "1.0"`, `_SCHEMA_CACHE` in-memory dictionary, and `clear_schema_cache()` in `app/engine/field_detector.py`.
  - Implemented 3-tier cache strategy in `discover_form_schema()`: in-memory -> SQLite via `schema_store` -> disk JSON cache -> detector layout discovery, with write-through on cache miss and version invalidation check.
  - Added `tests/engine/test_schema_cache.py` verifying direct CRUD, version mismatch invalidation, in-memory hit, and SQLite hit across simulated process restarts. Total tests passing: 162.
- **Phase 0:**
  - Initialized git repository at project root.
  - Configured root `.gitignore` to protect cache, venv, and generated artifacts.
  - Added `backend/pytest.ini` with explicit `testpaths = tests` to isolate test runs from live scripts.
  - Verified baseline test suite: 129/129 passed.
  - Created branch `roadmap/all-improvements`.


---

## MASTER PROMPT v2 — Form-Filling Quality Fixes & LLM Provider Migration

| Workstream | Title | Status | Files Changed / Added | Tests Added | Commit |
|---|---|---|---|---|---|
| **FF-L** | Golden Test Harness & Regression Gate | Completed | `tests/golden/__init__.py`, `tests/golden/form20_input.json`, `tests/golden/home_loan_input.json`, `tests/golden/test_regression_gate.py` | 53 golden regression gate tests | `fix(ff-L): add golden test harness with regression gate for all 22 form-filling defects (53 tests)` |
| **FF-A / FF-E** | Value Hygiene Layer & Strict Validators | Completed | `app/engine/value_sanitizer.py`, `app/engine/validators.py` | 15 strict validator tests, junk/stoplist rejection tests | `fix(ff-A-E): strengthen validators with hard/soft tiers - Aadhaar, PAN, IFSC, VIN, placeholder detection, Indian currency formatter` |
| **FF-B / FF-F** | Truncation Elimination & Indian Locale Formatting | Completed | `app/engine/normalizers.py`, `app/services/pdf_service.py` | 10 truncation and Indian currency / unit dedup tests | `fix(ff-B-F): forbid truncation in calculate_field_fit, add check_no_truncation(), add format_field_value()` |
| **FF-D** | Provenance Tracking & No-Orphan-Values | Completed | `app/engine/mapper.py`, `tests/engine/test_engine.py` | MappedField provenance, derived flags, roundtrip verification | `fix(ff-D): wire value sanitizer and strict validators into mapper, track provenance and enforce fit without truncation` |
| **FF-C** | Structured Name & Address Decomposition | Completed | `app/engine/name_parser.py`, `app/engine/address_parser.py`, `tests/engine/test_name_address_parser.py` | 12 name & address decomposition tests | `fix(ff-C): add Indian name parser and address parser with PIN lookup and non-truncating multi-line wrap` |
| **FF-G / FF-I** | Checkbox Pixel Verification & Geometry Overlap QA | Completed | `app/engine/verifier.py`, `app/services/pdf_service.py` | Physical pixel darkness verification, overlap detection, font size floor | `fix(ff-G-I): add pixel-level checkbox verification, geometry overlap check, and minimum font size floor` |
| **FF-M** | Swappable Frontier LLM Provider Layer | Completed | `app/services/llm/__init__.py`, `app/services/llm/base.py`, `app/services/llm/anthropic_provider.py`, `app/services/llm/ollama_provider.py`, `app/services/llm/gemini_provider.py`, `app/services/llm/openai_provider.py`, `tests/services/test_llm_provider.py` | 13 LLM provider, DPDP PII masking & grounding tests | `fix(ff-M): add swappable LLM provider layer with DPDP PII masking and grounded extraction validation` |
| **FF-H / FF-J** | Conditional Branching & Cross-Field Consistency | Completed | `app/engine/conditions.py`, `app/engine/cross_field_rules.py`, `tests/engine/test_conditions_cross_field.py` | 12 condition, coverage report and consistency tests | `fix(ff-H-J): add conditional logic engine and cross-field consistency rules` |
| **FF-Qual** | Golden Quality Evaluation & Visual Inspection | Completed | `scripts/test_golden_quality_run.py`, `DECISIONS.md`, `backend/.env.example` | Dual-form PDF generation and PNG visual rendering | `fix(ff-qual): add golden quality evaluation script and update documentation` |
