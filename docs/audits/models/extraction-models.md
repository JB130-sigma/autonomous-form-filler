# Extraction Models Audit

- **Model Names:**
  1. Deterministic Grounded Extractor (`app/services/llm_service.py`: PAN, Aadhaar, IFSC, VIN/Chassis, Email, Mobile, Multiline Address, Generic `Label: Value` matcher)
  2. Structured JSON LLM Extractor (`app/services/llm/` — Ollama / Gemini / OpenRouter / OpenAI / Anthropic)
- **Purpose:** Extract structured personal, contact, identity, banking, property, medical, educational, and custom form entities without inventing values.
- **Anti-Hallucination & Confidence Behavior:** Bounds LLM field confidence to `[0.50, 0.85]`; negative-constraint prompts; multiline address extraction explicitly stops before `Agreed Property Value:` / `Property Value:`; strict PAN/Aadhaar/IFSC/VIN validators flag invalid or placeholder data (`ABCDE1234F` / `123456789012` quarantined before PDF export).
- **Evaluation Results:** Synthetic & real SBI Home Loan, Form 20, Passport/University/HealthClaim domain extraction verified in `test_llm_service.py`, `test_all_form_types.py`, `test_real_world_benchmark.py`. Entity-level F1 on external DocVQA corpus: **NOT EVALUATED**.
- **Last Evaluation:** 2026-12-21
