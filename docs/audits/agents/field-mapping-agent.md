# Agent 8: Field Mapping Agent Audit

- **Implementation:** `backend/app/agents/map_agent.py`, `backend/app/engine/mapper.py`, `backend/app/engine/canonical_profile.py`
- **Responsibility:** Map canonical extracted fields to target form schema entries via alias tables, semantic types (`semantic_labels_i18n.json`), hard/soft validation gates, Indian currency/numeric cleanup (`1,180 sq. ft.` -> `1180`), and draft manifest creation (`build_draft_manifest`).
- **Safety Guarantees:** Never inserts guessed values or placeholder tokens; marks rejected/unfitting fields as `needs_review` while preserving raw values.
- **Test Results:** Verified in `tests/agents/test_map_agent.py`, `tests/engine/test_engine.py`, `tests/integration/test_real_world_benchmark.py`.
