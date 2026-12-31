# Testing Audit (`TESTING_AUDIT.md`)

**Last Executed:** 2026-12-21  

## 1. Backend Test Results (`512 passed`, `0` failed, `0` skipped)
Command: `.venv\Scripts\python.exe -m pytest tests/ -q --tb=short` (Duration: `496.01s`)

Targeted Highlight Suites:
- **OCR Service & OCR Agent (`tests/services/test_ocr_service.py`, `tests/agents/test_ocr_agent.py`):** `13 passed` — `BaseOCRProvider`, lazy singleton, image text+bbox extraction, 180-deg rotated recovery, blank-page vs inked noise distinction, EN/HI/MR text & reading-order sorting.
- **Decision Agent, Audit Redaction & Demo Scenarios (`test_decision_and_audit.py`, `test_demo_scenarios.py`, `test_api.py`, `test_edge_cases.py`):** `51 passed` — happy path, validation failure + review flags, Devanagari normalization, unknown form schema inference, PII/JWT audit redaction, cross-user ACL `403`.
- **Routers, Auth, Applications, Security & Rate Limiting (`tests/routers/`):** `29 passed` — PBKDF2 login/register, refresh tokens, server-side `/logout` revocation, `/me` profile, session CRUD + retention cleanup, magic-byte/MIME/page-limit/JS upload blocks, `UPLOAD_DIR`-restricted `engine_fill`, `429` rate limit enforcement.
- **Online Playwright Browser Automation (`tests/services/test_online_form_service.py`):** `3 passed in 43.74s` — SSRF/`file://` blocking, live headless Chromium inspect + fill preview screenshot + legal declaration guard + `400` unapproved submit block + explicit approval submit, CAPTCHA pause.
- **Real-World PDF & Multi-Form Coverage (`test_real_world_benchmark.py`, `test_all_form_types.py`):** `7 passed in 22.23s` — >= 95% ground-truth accuracy on Synthetic SBI Home Loan (9p), Real SBI Home Loan (9p), and Form 20, plus AcroForm widgets, university table/box & vector checkboxes, dotted medical claim forms.

## 2. Frontend Verification (`lint`, `tsc`, Vitest, `vite build`, Playwright E2E)
Commands in `frontend/`:
- `npm run lint` → exit `0`
- `npx tsc --noEmit` → exit `0`
- `npm test -- --run` → `6 passed (6)` files, `12 passed (12)` tests (`OnlineFormPanel`, `ReviewScreen`, `ConfidenceSummary`, `ChecklistWithReasons`, `FormLayoutPreviewModal`, `i18n`)
- `npm run build` → exit `0`
- `npx playwright test --reporter=list` → `7 passed (33.0s)` in Chromium
