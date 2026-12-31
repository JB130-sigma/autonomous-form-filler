# Translation Models Audit

- **Model Names:**
  1. Bhashini UlCA / AI4Bharat NMT adapter (`BHASHINI_USER_ID`, `BHASHINI_API_KEY`, optional env-configured)
  2. Deterministic Devanagari transliteration/label dictionary (`translation_service.py`, `semantic_labels_i18n.json`)
  3. Local/Cloud LLM translation fallback via unified `LLMProvider` (`Ollama` `llama3:latest` default)
- **Purpose:** Localize UI prompts/questions in `en`, `hi`, and `mr` and normalize regional field labels while strictly preserving user identifiers (names, PAN, Aadhaar, addresses).
- **Supported Languages:** English (`en`), Hindi (`hi`), Marathi (`mr`)
- **Input / Output Formats:** UTF-8 text strings / field question dictionaries
- **Dependencies:** `httpx`, `app/services/translation_service.py`
- **Accuracy / BLEU Metrics:** Statutory prompt translations & Devanagari Aadhaar sample normalization verified in `test_persistence_and_multilingual.py` & `test_translation_service.py`; BLEU/COMET benchmark: **NOT EVALUATED**.
- **Limitations:** Without external Bhashini credentials or warm Ollama, free-form rare prose falls back cleanly to static glossary + preserved `_original_values`.
- **Last Evaluation:** 2026-12-21
