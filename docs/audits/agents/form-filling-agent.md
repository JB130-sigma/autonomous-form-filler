# Agent 10: Form Filling Agent (Offline PDF/Image + Online Playwright) Audit

## Mode A — Offline PDF & Image Filling
- **Implementation:** `backend/app/services/pdf_service.py`, `backend/app/engine/renderer.py`, `backend/app/engine/verifier.py`
- **Capabilities:** AcroForm widgets (normalized XFA/Hungarian names, text/select/checkbox/radio), dotted/underlined overlay, bordered vector box/table cell overlay, comb-character boxes, multi-page repeatable fields, vector checkmarks (`✓`), Stage 2C 7-stage geometric fallback for unseen forms, image-to-PDF conversion, and post-fill `verify_output_pdf_integrity()`.
- **Test Results:** `>= 95%` ground-truth placement accuracy verified in `tests/integration/test_real_world_benchmark.py` (synthetic SBI, real SBI, Form 20) + `tests/integration/test_all_form_types.py`.

## Mode B — Online Browser Form Filling (Playwright Chromium)
- **Implementation:** `backend/app/services/online_form_service.py`, `backend/app/services/playwright_runner.js`, `backend/app/routers/online_form.py`
- **Safety Controls:** Strict `http://`/`https://` & SSRF validation, automatic CAPTCHA/MFA detection & pause (`blocked_captcha_or_mfa`), password/payment field exclusion, legal declaration guard, PNG preview screenshot before submit, mandatory `explicit_user_approval=True` gate (`400` otherwise).
- **Test Results:** Live headless Chromium E2E test passed (`3 passed in 43.74s` in `tests/services/test_online_form_service.py`).
