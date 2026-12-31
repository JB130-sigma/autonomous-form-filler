# Agent 9: Confidence & Decision Agent Audit

- **Implementation:** `backend/app/agents/decision_agent.py`, `backend/app/agents/human_review_agent.py`, `backend/app/graph/orchestrator.py`
- **Responsibility:** Evaluate post-validation state (`validation_results`, `low_confidence_pages`, `inference_confidence < 0.70`, `_conflicts`, `retry_count`, `execution_mode`), emit actionable `ReviewFlag`s with guidance hints, and route execution cleanly (`continue` -> `map_agent`, `human_review` -> `human_review_agent`, `online_preview` -> online preview flow) while bounding retries via `MAX_PAGE_RETRIES`.
- **Audit Logging:** Decisions and `human_decision` resolutions are logged to `audit_events`.
- **Test Results:** Verified in `tests/agents/test_decision_and_audit.py` & `tests/agents/test_human_review_agent.py`.
