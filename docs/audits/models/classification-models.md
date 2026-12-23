# Classification Models Audit

- **Model Names:**
  1. Form Type Classifier: Longest-alias registry matcher across **56 schemas** (`app/registry/form_registry.py`)
  2. Document Type Classifier: Rule/keyword + statutory ID pattern classifier (`doc_classify_agent.py`) supporting `26` `KNOWN_DOC_TYPES`
  3. Semantic Field Typer (`app/engine/semantic_typer.py`): Longest-first multilingual (`en`/`hi`/`mr`) pattern classifier (`semantic_labels_i18n.json`)
- **Model Provider:** Deterministic local rule & lexicon engines
- **Model Version:** `1.0` / `engine CACHE_VERSION 2.2`
- **Purpose:** Identify blank form types and supporting document categories without hallucination.
- **Accuracy / Test Results:** Verified across `test_25_major_forms.py`, `test_form_registry_expansion.py`, `test_itr_forms.py`, `test_doc_classify_agent.py`, and `test_semantic_typer_i18n.py`. Precision/recall/F1 on external unseen document benchmarks: **NOT EVALUATED**.
- **Confidence Behavior:** `1.0` on registry hit; delegates unknown forms to `schema_inference_agent` (`inference_confidence` tracked).
- **Last Evaluation:** 2026-12-21
