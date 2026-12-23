# Agent 2: Document Classification & Form Type Agent Audit

- **Implementation:** `backend/app/agents/form_type_agent.py`, `backend/app/agents/doc_classify_agent.py`
- **Responsibility:** Identify target form type against 56 registry schemas (`match_form_type` longest-alias win) and classify each supporting document into `KNOWN_DOC_TYPES` (`aadhaar`, `pan`, `passport`, `bank_statement`, `salary_slip`, `property_doc`, etc.).
- **Input / Output Schema:** `AgentState` (`target_form_path`, `supplied_docs`, OCR text) -> partial state `{form_type, schema_source, complexity_tier, supplied_docs[i].doc_type, route_history}`.
- **Decision & Retry Logic:** Sets `schema_source="registry"` on match or `"inferred"` -> delegates unknown forms to `schema_inference_agent`.
- **Test Results:** Verified in `tests/agents/test_form_type_agent.py` & `tests/agents/test_doc_classify_agent.py`.
