# Security Audit (`SECURITY_AUDIT.md`)

## Implemented Security Controls (Verified via Automated Tests)
1. **Credential Hygiene**: All 5 hardcoded Gemini API keys removed from active source (`unknown_schema.py`). Secrets loaded solely via environment variables (`JWT_SECRET`, `GEMINI_API_KEY*`, `OPENAI_API_KEY`, `ANTHROPIC_API_KEY`, `OPENROUTER_API_KEY`, `AUTH_USERS_JSON`). Startup fails in non-dev environments if `JWT_SECRET` is weak/default (`check_jwt_secret()`).
2. **Authentication & Session Access Control**:
   - PBKDF2-HMAC-SHA256 (`200,000` iterations, salted) registration/login (`/api/v1/auth/register`, `/token`).
   - JWT access + refresh token rotation (`/refresh`), server-side token revocation blocklist (`RevokedToken` via `/logout`), and `/me` profile.
   - `X-Token` bypass forbidden when `ENV` not in `("dev", "test")`.
   - `verify_session_access()` prevents cross-user access (`403 Forbidden`) across upload, process, review, jobs, audit, online-form, and application deletion endpoints.
3. **Upload & File System Guards**:
   - Extension whitelist (`.pdf`, `.png`, `.jpg`, `.jpeg`), MIME + magic-byte checks, `MAX_UPLOAD_SIZE_MB=25` (`413`), `MAX_PDF_PAGES=30` (`400`), dangerous PDF `/JavaScript` / `/JS` / `/Launch` rejection, UUID filenames, and `UPLOAD_DIR`/`OUTPUT_DIR` canonical path containment (`is_within_directory`).
4. **Online Form Automation Safety**:
   - `http://`/`https://`-only URL check + SSRF IP blocking (`169.254.0.0/16`, `file://`).
   - CAPTCHA/MFA detection & automatic pause (`blocked_captcha_or_mfa`).
   - Legal declarations & credential/payment inputs excluded from auto-fill; `POST /submit` rejects (`400`) without `explicit_user_approval=True`.
5. **Audit Log Redaction & Rate Limiting**:
   - `audit_service.py` masks PAN, Aadhaar, passwords, keys, and JWT tokens before persisting `AuditEvent`.
   - Sliding-window `RateLimitMiddleware` (`RATE_LIMIT_RPM`, `429 Too Many Requests`).
   - `CORS` uses configurable `TRUSTED_ORIGINS` (never wildcard `*` with credentials).

## Remaining Manual Actions
- **Credential Revocation**: Keys historically committed (`ce0be4d`, `191326a`) remain in Git history until an authorized owner revokes/rotates them externally and approves a coordinated Git history rewrite.
