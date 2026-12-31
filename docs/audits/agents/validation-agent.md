# Agent 6: Validation Agent Audit

- **Implementation:** `backend/app/agents/validate_agent.py`, `backend/app/engine/validators.py`
- **Responsibility:** Validate extracted fields for presence, PAN/Aadhaar/IFSC/VIN/mobile/date formats, cross-field consistency (e.g., admission <= discharge date, claim <= total hospital bill), junk/boilerplate rejection, and placeholder detection.
- **Input / Output Schema:** `AgentState` (`form_schema`, `cumulative_fields`) -> `list[ValidationResult]` with plain-language `reason`.
- **Test Results:** Verified in `tests/agents/test_validate_agent.py` & `tests/integration/test_edge_cases.py` (`EC-01`..`EC-09`).
