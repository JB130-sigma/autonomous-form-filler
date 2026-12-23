# Agent 5: Information Extraction Agent Audit

- **Implementation:** `backend/app/agents/extract_agent.py`, `backend/app/services/llm_service.py`
- **Responsibility:** Extract structured JSON entities from OCR text (`full_name`, `dob`, `gender`, `pan_number`, `aadhaar_number`, `address`, `mobile`, `email`, `ifsc_code`, banking, property, medical, passport, education, and generic `Label: Value` fields) with anti-hallucination constraints and conflict tracking (`_conflicts`).
- **Prompts & Model Used:** `LLMProvider` (`llama3:latest` Ollama / Gemini / OpenRouter / OpenAI / Anthropic) + deterministic grounded regex extractors.
- **Test Results:** Verified in `tests/agents/test_extract_agent.py`, `tests/services/test_llm_service.py`, `tests/integration/test_all_form_types.py`.
