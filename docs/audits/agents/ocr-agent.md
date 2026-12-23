# Agent 3: OCR Agent Audit

- **Implementation:** `backend/app/agents/ocr_agent.py`, `backend/app/services/ocr_service.py`, `backend/app/services/ocr/`
- **Responsibility:** Run single-page OCR per graph step (Rule 7), distinguishing native digital PDF text (`pymupdf`), blank pages (`is_blank_image`), and scanned/rotated images via `BaseOCRProvider` (`RapidOCRProvider` / optional `PaddleOCRProvider`) + OpenCV preprocessing (CLAHE contrast boost, 2x upscale, 90/180/270 deg orientation recovery).
- **Input / Output Schema:** `AgentState` (`supplied_docs`, `current_doc_index`, `current_page`) -> `OCRPageResult` (`raw_text`, `confidence`, `bboxes`, `language_detected`, `is_blank_page`, `provider_used`).
- **Decision / Flag Logic:** Flags pages with `confidence < 0.70` into `low_confidence_pages`.
- **Test Results:** `13 passed` in `tests/services/test_ocr_service.py` + `tests/agents/test_ocr_agent.py`.
