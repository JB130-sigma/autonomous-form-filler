# 📈 Project Progress Log

> **Project:** Agentic Form Filler — Universal PDF Form-Filling System
> **Last Updated:** October 2026
> **Test Status:** ✅ 129/129 tests passing

---

## Milestone Overview

| # | Milestone | Status | Tests |
|---|-----------|--------|-------|
| 1 | Project scaffold & FastAPI skeleton | ✅ Done | — |
| 2 | LangGraph orchestrator + AgentState | ✅ Done | — |
| 3 | Core agents: OCR → classify → extract → validate → map | ✅ Done | 108/108 |
| 4 | Form Registry — 24 forms across 12 domains | ✅ Done | — |
| 5 | Anti-hallucination framework in LLM service | ✅ Done | — |
| 6 | Aadhaar schema + expanded doc classifier | ✅ Done | — |
| 7 | Universal Engine (7-stage pipeline) | ✅ Done | +21 new = 129/129 |
| 8 | User Guidance System (`guidance.py`) | ✅ Done | — |
| 9 | Full documentation suite | ✅ Done | — |

---

## Detailed Stage Log

### Stage 1 — Project Scaffold
- FastAPI app with 3 routers: `/upload`, `/process`, `/review`
- SQLAlchemy `Application` model (SQLite via `agentic_form_filler.db`)
- CORS middleware, dotenv config, health endpoint
- LangGraph compiled graph singleton in `build_graph.py`

### Stage 2 — LangGraph Orchestrator
- `AgentState` TypedDict — 20+ typed fields, all optional (total=False)
- `orchestrator.py` — pure routing function, 14-priority decision tree
- No agent may call another agent; all routing flows through the orchestrator
- Global retry guard: `MAX_PAGE_RETRIES = 3`, `INFERENCE_CONFIDENCE_THRESHOLD = 0.70`

### Stage 3 — Core Agents (10 agents)

| Agent | Responsibility |
|-------|---------------|
| `form_type_agent` | Identifies form type from OCR text + form_registry |
| `schema_inference_agent` | LLM-infers schema for unknown forms |
| `document_guidance_agent` | Builds required-docs checklist with plain-language reasons |
| `ocr_agent` | Per-page OCR using RapidOCR (not PaddleOCR) |
| `doc_classify_agent` | Labels each supporting doc (aadhaar, pan, passport, etc.) |
| `extract_agent` | Extracts key-value fields from OCR text via LLM |
| `translate_agent` | Translates non-English OCR output |
| `validate_agent` | Tier 1–4 validation: presence, format, consistency, legal |
| `map_agent` | Maps validated fields → form field positions |
| `human_review_agent` | Surfaces blocking/non-blocking flags for user action |

### Stage 4 — Form Registry (24 Forms)
- **12 domains:** Government, Banking, Insurance, HR, Medical, Legal, Loan, Pension, Vehicle, Property, Tax, Trade
- **4 complexity tiers** per form (1 = simple KYC, 4 = complex multi-section)
- Each entry has: `required_docs` (with plain-language reasons), `key_fields`, `reasoning_checks`, `aliases`
- `match_form_type()` uses longest-alias-first matching to avoid false positives

**Registered Forms:**
1. AADHAAR_ENROLMENT_UPDATE
2. CKYC
3. PAN_APPLICATION (Form 49A)
4. PASSPORT_APPLICATION
5. VOTER_REGISTRATION
6. HOME_LOAN_APPLICATION
7. PERSONAL_LOAN_APPLICATION
8. BUSINESS_LOAN_APPLICATION
9. HEALTH_INSURANCE_CLAIM
10. LIFE_INSURANCE_PROPOSAL
11. VEHICLE_INSURANCE
12. RTO_FORM_20 (Motor Vehicle Registration)
13. INCOME_TAX_RETURN (ITR-1)
14. GST_REGISTRATION
15. EMPLOYEE_PF_WITHDRAWAL (Form 19)
16. EMPLOYEE_PF_ADVANCE (Form 31)
17. EMPLOYEE_GRATUITY (Form I)
18. MEDICAL_REIMBURSEMENT
19. DEATH_CLAIM_SETTLEMENT
20. UDYAM_REGISTRATION (MSME)
21. PROPERTY_REGISTRATION
22. WILL_REGISTRATION
23. CKYC_CORPORATE
24. MUDRA_LOAN_APPLICATION

### Stage 5 — Anti-Hallucination Framework
- `_extract_grounded_labels_from_text()` in `llm_service.py` — only extracts values that appear verbatim in OCR text
- LLM confidence bounded to `[0.50, 0.85]` — prevents false certainty
- Negative-constraint prompts: "Do not invent, do not guess, return null if not present"
- `is_junk_or_boilerplate()` validator rejects: OCR fragments, label text, table pipes, legal boilerplate

### Stage 6 — Aadhaar & Doc Classifier Expansion
- Full Aadhaar Enrolment/Update schema with POI/POA/DOB/POR statutory reasons
- `doc_classify_agent.py` expanded: voter_id, dob_doc, academic_transcripts, udyam_registration, project_report
- `map_agent.py` field alias table: father_name, care_of, mobile_number, current_address, bank_account_number, ifsc, gross_monthly_income, etc.
- `match_form_type()` bug fix: longest-alias wins (prevents "home loan" matching inside "sbi home loan")

### Stage 7 — Universal Engine (7-Stage Pipeline)
New standalone `backend/app/engine/` package — independent of LangGraph agents.

| File | Purpose |
|------|---------|
| `triage.py` | Page classifier: AcroForm / flat vector / scanned image; detects rotation, CropBox, RTL |
| `field_detector.py` | Discovers all field shapes (comb, line, box, checkbox, radio_group, table_cell, protected); label association; caches by SHA-256 fingerprint |
| `semantic_typer.py` | Maps fields to universal ontology (80+ semantic types); confidence calibration |
| `canonical_profile.py` | Sourced, typed profile with authority-based conflict resolution (Govt ID > Doc > User > Inferred) |
| `validators.py` | Pluggable validators: Verhoeff/Aadhaar, Mod-97/IBAN, PAN, US SSN, UK NINO, IFSC, E.164 phone, RFC email, VIN; junk/label-leakage filter |
| `normalizers.py` | Pure normalizers: name, date (comb mode), Indian/Western amounts, word-wrap addresses, enum option matching (exact-first then word-boundary) |
| `mapper.py` | Form-agnostic mapper: semantic resolution → normalization → validation → N/A fallback → MappingPlan |
| `renderer.py` | Dual-engine: AcroForm widget API + coordinate vector overlay; comb centering; vector checkmarks; sample watermark |
| `verifier.py` | 8-point verifier: geometry, capacity, format, label leakage, round-trip, coverage, consistency → fill_report.json |
| `cli.py` | CLI: `fill --pdf blank.pdf --profile profile.json --out filled.pdf [--sample]` |
| `guidance.py` | User guidance: TERM_GLOSSARY (80+ terms), build_field_guidance(), explain_terms_in_label(), human-readable checklist |

**Bug fixes in this stage:**
- `match_option_choice()`: exact match checked before substring (prevented "male" matching inside "female")
- `get_semantic_value()`: made case-insensitive
- UK NINO test: invalid prefix `QQ` → valid `JH`

### Stage 8 — User Guidance System
Created `backend/app/engine/guidance.py`:
- **80+ term glossary** covering: PAN, UAN, IFSC, RERA, CIBIL, Aadhaar, ECR/Non-ECR, HoF, DPR, MICR, NEFT, RTGS, UPI, PRAN, NPS, ABHA, BMI, TDS, DSCR, LTV, NOC, POI, POA, POR, DIN, CIN, and more
- `explain_terms_in_label(label)` — scans field labels, returns term+definition pairs
- `build_field_guidance(label, action, reason, ...)` — per-field human-readable explanation block
- `build_human_readable_checklist(needs_review_items)` — Markdown checklist for UI display
- Integrated into `verifier.py` needs_review items and `human_review_agent.py` flags

### Stage 9 — Documentation
Created comprehensive docs suite in `docs/`:
- `progress.md` — this file
- `agent_rules.md` — AGENT_RULES compliance guide
- `workflow.md` — end-to-end pipeline walkthrough
- `improvements.md` — backlog and future roadmap
- `architecture.md` — system architecture deep-dive
- `api_reference.md` — REST API endpoints
- `engine_reference.md` — Engine package reference
- `form_registry_reference.md` — all 24 registered forms
- `glossary.md` — domain term definitions
- `PROJECT_MASTER_DOCUMENTATION.md` — single-file complete reference

---

## Known Issues / Technical Debt

| Issue | Severity | Status |
|-------|----------|--------|
| PaddleOCR hangs downloading UVDoc model | High | Mitigated: use `rapidocr-onnxruntime` instead |
| `doc_classify_agent` DocType enum needs expansion (many new doc types added as strings) | Low | Open |
| `renderer.py` RTL text shaping requires `python-bidi` + arabic-reshaper (not yet installed) | Medium | Open |
| `translate_agent` uses stub logic — no real translation API wired | Medium | Open |
| `schema_inference_agent` needs real Ollama/cloud LLM configured | High | Open (env-configured) |
| Frontend `ReviewScreen.tsx` doesn't yet show guidance from `guidance.py` | Medium | Open |

---

## Test Coverage

```
tests/
├── agents/           10 agent test files
├── engine/           test_engine.py (21 tests)
├── fixtures/         sample_docs.py
└── integration/      test_api, test_demo_scenarios, test_edge_cases,
                      test_multipage, test_real_pipeline, test_smoke

Total: 129 tests — ALL PASSING
Run: .venv\Scripts\python.exe -m pytest -v  (takes ~166s)
```
