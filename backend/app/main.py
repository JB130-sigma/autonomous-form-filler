"""
main.py
--------
FastAPI application entrypoint.

Initialises:
  - SQLAlchemy DB (create_all on startup)
  - LangGraph compiled graph (singleton)
  - Three routers: upload, process, review

Auth: JWT placeholder (X-Token header, always passes in dev mode).
"""

from __future__ import annotations

import os

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from dotenv import load_dotenv

from app.db.models import Base
from app.db.session import engine, ensure_schema_columns
from app.middleware.rate_limit import RateLimitMiddleware
from app.routers import upload, process, review, auth, jobs, audit, online_form, applications, assist, vault, forms
from app.routers.auth import check_jwt_secret

load_dotenv()

# ── Validate JWT secret on startup ───────────────────────────────────────────
check_jwt_secret()

# ── Create tables & apply non-destructive column upgrades on startup ───────────
Base.metadata.create_all(bind=engine)
ensure_schema_columns()

# ── App ───────────────────────────────────────────────────────────────────────
_is_prod = os.getenv("ENV", "dev").lower() not in ("dev", "test") or os.getenv("DEV_MODE", "").lower() in ("false", "0", "no")
_enable_docs = (not _is_prod) or os.getenv("ENABLE_DOCS", "").lower() in ("1", "true")

app = FastAPI(
    title="Multilingual Agentic Form Filler",
    description=(
        "Accepts blank forms (known or unknown), guides the user through "
        "supporting document upload, and outputs a filled PDF with a JSON manifest."
    ),
    version="0.1.0",
    docs_url="/docs" if _enable_docs else None,
    redoc_url="/redoc" if _enable_docs else None,
    openapi_url="/openapi.json" if _enable_docs else None,
)


@app.middleware("http")
async def add_security_headers(request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["Permissions-Policy"] = "camera=(), geolocation=(), microphone=(self)"
    if request.url.path.startswith("/api/v1/"):
        response.headers.setdefault("Cache-Control", "no-store")
    if _is_prod:
        response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
    return response

# ── CORS (configured trusted origins — never wildcard with credentials) ──────
_default_origins = "http://localhost:3000,http://localhost:5173,http://127.0.0.1:3000,http://127.0.0.1:5173"
_trusted_origins = [
    o.strip().rstrip("/")
    for o in os.getenv("TRUSTED_ORIGINS", _default_origins).split(",")
    if o.strip() and o.strip() != "*"
]
if not _trusted_origins:
    _trusted_origins = ["http://localhost:5173", "http://localhost:3000"]

_allow_origin_regex = os.getenv("TRUSTED_ORIGIN_REGEX", "").strip() or None

app.add_middleware(
    CORSMiddleware,
    allow_origins=_trusted_origins,
    allow_origin_regex=_allow_origin_regex,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type", "X-Token"],
)
app.add_middleware(RateLimitMiddleware)

# ── Routers ───────────────────────────────────────────────────────────────────
app.include_router(auth.router,         prefix="/api/v1/auth",         tags=["Auth"])
app.include_router(auth.router,         prefix="/auth",                tags=["Auth"])
app.include_router(applications.router, prefix="/api/v1/applications", tags=["Applications"])
app.include_router(upload.router,  prefix="/api/v1/upload",  tags=["Upload"])
app.include_router(process.router, prefix="/api/v1/process", tags=["Process"])
app.include_router(review.router,  prefix="/api/v1/review",  tags=["Review"])
app.include_router(jobs.router,    prefix="/api/v1/jobs",    tags=["Jobs"])
app.include_router(audit.router,   prefix="/api/v1/audit",   tags=["Audit"])
app.include_router(online_form.router, prefix="/api/v1/online-form", tags=["OnlineForm"])
app.include_router(assist.router,  prefix="/api/v1/assist",  tags=["Assist"])
app.include_router(vault.router,   prefix="/api/v1/vault",   tags=["Vault"])
app.include_router(forms.router,   prefix="/api/v1/forms",   tags=["Forms"])


@app.get("/health", tags=["Health"])
def health_check():
    return {"status": "ok", "version": app.version}
