# End-to-End Pipeline Audit (`PIPELINE_AUDIT.md`)

## LangGraph Architecture & Execution Topology
- **StateGraph Coordinator:** `backend/app/graph/build_graph.py` (`PersistentSQLAlchemySaver` checkpointed in SQLite `graph_thread_states`).
- **Central Pure Router:** `backend/app/graph/orchestrator.py` (`orchestrate(state) -> next_node | END`), enforcing global (`MAX_PAGE_RETRIES * 2`) and per-page (`MAX_PAGE_RETRIES = 3`) retry bounds.
- **Node Sequence:**
  `START` → `orchestrator` → `form_type_agent` → (`schema_inference_agent` if unknown) → `document_guidance_agent` → per-page `[ocr_agent → doc_classify_agent → extract_agent → (translate_agent conditional)]` → `validate_agent` → `decision_agent` → (`human_review_agent` on fail/conflict/low-conf OR `map_agent`) → Output (`pdf_service` Offline OR `online_form_service` Online) → `AuditEvent` persistence → `END`.
- **Execution Modes:** `execution_mode: "offline" | "online"`.
- **Known Architectural Constraints:** Online browser automation runs via an explicit preview/confirm workflow (`/api/v1/online-form/inspect` → `/preview-fill` → `/submit`) after graph extraction/decision so no website is ever submitted automatically without human review.
