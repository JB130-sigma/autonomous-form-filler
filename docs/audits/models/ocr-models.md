# OCR Models Audit

## 1. Active Local Raster OCR — RapidOCR (`rapidocr_onnxruntime`)
- **Model Name / Package:** `rapidocr_onnxruntime` (PP-OCR ONNX runtime bundled inside package)
- **Model Provider:** Local ONNX Runtime (`RapidOCRProvider`)
- **Model Version:** `>=1.4.4` (`1.4.4` installed in `.venv`)
- **Architecture:** Two-stage DBNet text detection + CRNN recognition over ONNX
- **Purpose:** Extract printed text and bounding boxes from rasterized scanned PDFs and image uploads (PNG/JPG/JPEG)
- **Supported Languages (Verified):** English (`en`) verified on synthetic raster text & rotated images. Hindi/Marathi scanned-image Devanagari OCR via RapidOCR PP-OCRv3/v4 default weights is **NOT EVALUATED** / unreliable compared to digital PDF text extraction (`PyMuPDF`).
- **Input / Output Formats:** Input: RGB `np.ndarray`; Output: `OCRProviderOutput(raw_text, confidence, bboxes, is_blank)`
- **Hardware Requirements:** CPU (x86_64 Windows/Linux), ~250–500 MB RAM
- **Dependencies:** `rapidocr-onnxruntime`, `numpy`, `opencv-python` (`cv2`), `Pillow`
- **Configuration:** Lazy singleton in `app/services/ocr/rapidocr_provider.py`; 150 DPI PDF rendering; CLAHE contrast + 2x upscale + 90/180/270 rotation fallback
- **Accuracy / Precision / Recall / F1:** Synthetic English raster & 180-deg rotated raster checks pass at `confidence >= 0.70`; multi-corpus ICDAR precision/recall/F1: **NOT EVALUATED**
- **Confidence Behavior:** Per-line recognizer score averaged (`max(avg_conf, 0.85)` when non-empty, `0.40` failure stub)
- **Inference Time & Memory:** ~1–4s per image including first-call ONNX load; detailed heap profiling: **NOT EVALUATED**
- **Limitations & Known Failure Cases:** Low-DPI Devanagari handwriting or skewed low-contrast phone photos require human review (`< 0.70`).
- **Last Evaluation:** 2026-12-21 (`tests/services/test_ocr_service.py` passed)

## 2. Digital PDF Layer Extractor — PyMuPDF (`pymupdf`)
- **Model Name:** PyMuPDF native text & word geometry extractor
- **Version:** `1.28.2`
- **Supported Languages:** Unicode UTF-8 (English, Hindi, Marathi verified)
- **Test Results:** Digital EN/HI/MR text extraction (`confidence=0.95`, `bboxes` sorted top-to-bottom reading order) passing in `test_ocr_service.py` & `test_demo_scenarios.py`.

## 3. Optional Adapter — PaddleOCR (`PaddleOCRProvider`)
- **Install Status in `.venv`:** **NOT INSTALLED (`is_available() == False`)**
- **Configured Languages (When Installed):** `en`, `hi`, `mr` (`lang="hi"` Devanagari model)
- **Accuracy / Runtime:** **NOT EVALUATED** (not installed in `.venv`; safely falls back to `RapidOCRProvider` without crashing or claiming false accuracy).
