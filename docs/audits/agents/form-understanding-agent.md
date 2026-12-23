# Agent 7: Form Understanding Agent Audit

- **Implementation:** `backend/app/agents/schema_inference_agent.py`, `backend/app/registry/unknown_schema.py`, `backend/app/engine/field_detector.py`, `backend/app/engine/semantic_typer.py`, `backend/app/registry/schema_store.py`
- **Responsibility:** Analyze blank PDF/image application forms to extract field labels, input geometries (text lines, bordered boxes, comb cells, checkboxes, radio groups), protected signature zones, semantic concepts (`semantic_typer.py`), and required supporting documents. Persists learned unknown schemas via SHA-256 fingerprint in SQLite `InferredSchema`.
- **Improvements Made:** Removed hardcoded keys from `unknown_schema.py`; `CACHE_VERSION=2.2` in `field_detector.py` clusters `>=3` comb boxes before checkbox detection (real SBI field noise reduced from `2,281` to `277` fields).
- **Test Results:** Verified in `tests/agents/test_schema_inference_agent.py`, `tests/engine/test_engine.py`, `tests/engine/test_schema_cache.py`.
