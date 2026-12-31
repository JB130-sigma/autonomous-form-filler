# Agent 4: Translation Agent Audit

- **Implementation:** `backend/app/agents/translate_agent.py`, `backend/app/services/translation_service.py`
- **Responsibility:** Normalize Hindi (`hi`) and Marathi (`mr`) Devanagari content while strictly preserving original extracted user values inside `_original_values`, keeping identity numbers (PAN, Aadhaar, mobile, IFSC) untouched. Localizes review questions across `en`/`hi`/`mr`.
- **Input / Output Schema:** `AgentState` (`cumulative_fields`, `_ocr_*`) -> translated/normalized text + `_original_values` preservation + cleared `_needs_translation_*`.
- **Test Results:** Verified in `tests/agents/test_translate_agent.py`, `tests/services/test_translation_service.py`, `tests/integration/test_demo_scenarios.py` (Scenario C), and `test_persistence_and_multilingual.py`.
