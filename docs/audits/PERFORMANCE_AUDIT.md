# Performance Audit (`PERFORMANCE_AUDIT.md`)

## Measured Execution Characteristics
- **OCR Service Import Time:** `< 1.0s` (lazy ONNX runtime loading verified in `test_import_time_is_fast`).
- **Digital vs Scanned PDF Routing:** Native digital PDFs extract directly via PyMuPDF without rasterizing (`ocr_service.py`); scanned pages render once at `150 DPI` with blank-page early exit (`is_blank_image`).
- **Field Detection Caching:** `field_detector.py` caches geometry/schema results keyed by PDF content fingerprint (`CACHE_VERSION = "2.2"`).
- **LLM Avoidance & Rate-Limit Protection:** Deterministic regex + validator pipeline runs first; cloud/local LLMs run only when missing expected fields or unknown schemas require inference.
- **Background Job Execution:** `/api/v1/jobs/submit` runs LangGraph off the HTTP request thread and streams node updates into SQLite `JobRecord`.
- **Unmeasured Metrics (NOT EVALUATED):** High-concurrency stress testing (>50 parallel uploads), peak memory profiling on 30-page 300-DPI scans, and end-to-end warm vs cold Ollama p95 latency histograms.
