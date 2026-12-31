"""
db/models.py
------------
SQLAlchemy ORM models.

Tables:
  - Application     : tracks a form-filling session end-to-end
  - InferredSchema  : persists learned schemas so unknown forms are
                      recognized on repeat upload (schema_store behaviour)

AGENT_RULES compliance:
  - Side effects (DB writes) happen HERE via services/, not inside agent fns.
"""

from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone

from sqlalchemy import (
    Column,
    DateTime,
    Float,
    Integer,
    LargeBinary,
    String,
    Text,
    Boolean,
)
from sqlalchemy.orm import DeclarativeBase


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Base(DeclarativeBase):
    pass


class Application(Base):
    """
    Represents one end-to-end form-filling session.
    Tracks current status and references to uploaded files and outputs.
    """
    __tablename__ = "applications"

    id            = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    session_id    = Column(String(36), unique=True, nullable=False, index=True)
    owner_username = Column(String(128), nullable=True, index=True)
    form_type     = Column(String(128), nullable=True)
    schema_source = Column(String(32), default="unknown")  # registry | inferred | unknown
    complexity_tier = Column(Integer, nullable=True)
    status        = Column(String(64), default="created")  # created|processing|review|done|error
    target_form_path = Column(String(512), nullable=True)
    total_pages      = Column(Integer, default=1)
    output_pdf_path  = Column(String(512), nullable=True)
    manifest_json    = Column(Text, nullable=True)          # serialised list[ManifestEntry]
    route_history_json = Column(Text, default="[]")         # serialised list[str]
    error         = Column(Text, nullable=True)
    created_at    = Column(DateTime(timezone=True), default=_utcnow)
    updated_at    = Column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow)

    @property
    def route_history(self) -> list[str]:
        return json.loads(self.route_history_json or "[]")

    @route_history.setter
    def route_history(self, value: list[str]) -> None:
        self.route_history_json = json.dumps(value)


class User(Base):
    """Registered application user with salted PBKDF2 password hash."""
    __tablename__ = "users"

    id            = Column(Integer, primary_key=True, autoincrement=True)
    username      = Column(String(128), unique=True, nullable=False, index=True)
    password_hash = Column(String(256), nullable=False)
    salt          = Column(String(64), nullable=False)
    is_active     = Column(Boolean, default=True)
    created_at    = Column(DateTime(timezone=True), default=_utcnow)


class JobRecord(Base):
    """Persistent async background job state."""
    __tablename__ = "job_records"

    job_id        = Column(String(64), primary_key=True)
    session_id    = Column(String(64), nullable=False, index=True)
    owner_username = Column(String(128), nullable=True, index=True)
    status        = Column(String(32), default="pending", nullable=False)
    submitted_at  = Column(String(64), nullable=False)
    started_at    = Column(String(64), nullable=True)
    finished_at   = Column(String(64), nullable=True)
    progress_note = Column(Text, nullable=True)
    error_detail  = Column(Text, nullable=True)
    result_json   = Column(Text, nullable=True)
    updated_at    = Column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow)


class GraphThreadState(Base):
    """Persistent serialized LangGraph checkpoint state per thread_id."""
    __tablename__ = "graph_thread_states"

    thread_id  = Column(String(128), primary_key=True)
    state_blob = Column(LargeBinary, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow)


class InferredSchema(Base):
    """
    Persisted inferred schema so that an unknown form is effectively 'known'
    on the second upload.  Keyed by a fingerprint derived from the form's text.

    AGENT_RULES rule 5: registry/config/DB — not agent code — is where new
    form knowledge lives.
    """
    __tablename__ = "inferred_schemas"

    id              = Column(Integer, primary_key=True, autoincrement=True)
    form_fingerprint = Column(String(64), unique=True, nullable=False, index=True)
    form_name       = Column(String(256), nullable=True)
    schema_json     = Column(Text, nullable=False)   # serialised InferredFormSchema
    confidence      = Column(Float, nullable=False)
    use_count       = Column(Integer, default=1)
    cloud_assisted  = Column(Boolean, default=False)  # True if cloud LLM was used
    created_at      = Column(DateTime(timezone=True), default=_utcnow)
    updated_at      = Column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow)


class AuditEvent(Base):
    """Machine-readable structured execution & model audit log (redacted)."""
    __tablename__ = "audit_events"

    id                    = Column(Integer, primary_key=True, autoincrement=True)
    execution_id          = Column(String(64), nullable=False, index=True)
    application_id        = Column(String(64), nullable=False, index=True)
    owner_username        = Column(String(128), nullable=True, index=True)
    agent_name            = Column(String(64), nullable=False, index=True)
    model_identifier      = Column(String(128), nullable=True)
    model_version         = Column(String(64), nullable=True)
    input_schema_version  = Column(String(32), default="1.0")
    output_schema_version = Column(String(32), default="1.0")
    execution_status      = Column(String(32), nullable=False)  # success|warning|failed|review_required|blocked
    confidence_score      = Column(Float, nullable=True)
    duration_ms           = Column(Float, nullable=True)
    retry_count           = Column(Integer, default=0)
    error_details         = Column(Text, nullable=True)
    human_decision        = Column(Text, nullable=True)
    metadata_json         = Column(Text, nullable=True)
    timestamp             = Column(DateTime(timezone=True), default=_utcnow, index=True)


class RevokedToken(Base):
    """JWT jti / token hash blocklist for real server-side logout."""
    __tablename__ = "revoked_tokens"

    id         = Column(Integer, primary_key=True, autoincrement=True)
    token_hash = Column(String(64), unique=True, nullable=False, index=True)
    username   = Column(String(128), nullable=True)
    expires_at = Column(DateTime(timezone=True), nullable=True)
    revoked_at = Column(DateTime(timezone=True), default=_utcnow)


class OnlineFormRun(Base):
    """Persists online Playwright browser automation previews & user-approved runs."""
    __tablename__ = "online_form_runs"

    id                  = Column(Integer, primary_key=True, autoincrement=True)
    run_id              = Column(String(64), unique=True, nullable=False, index=True)
    session_id          = Column(String(64), nullable=False, index=True)
    owner_username      = Column(String(128), nullable=True, index=True)
    target_url          = Column(String(1024), nullable=False)
    status              = Column(String(48), nullable=False)  # inspected|preview_ready|submitted|blocked_captcha|error
    discovered_fields_json = Column(Text, nullable=True)
    planned_fills_json     = Column(Text, nullable=True)
    screenshot_path        = Column(String(512), nullable=True)
    explicit_approved      = Column(Boolean, default=False)
    error_message          = Column(Text, nullable=True)
    created_at             = Column(DateTime(timezone=True), default=_utcnow)
    updated_at             = Column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow)


class UserDocument(Base):
    """Persistent user vault for supporting documents so users don't have to re-upload."""
    __tablename__ = "user_documents"

    id                    = Column(Integer, primary_key=True, autoincrement=True)
    doc_id                = Column(String(36), unique=True, nullable=False, index=True)
    owner_username        = Column(String(128), nullable=False, index=True)
    doc_type              = Column(String(64), nullable=True)
    original_filename     = Column(String(256), nullable=False)
    stored_path           = Column(String(512), nullable=False)
    sha256                = Column(String(64), nullable=False, index=True)
    total_pages           = Column(Integer, default=1)
    extracted_fields_json = Column(Text, default="{}")
    created_at            = Column(DateTime(timezone=True), default=_utcnow)
    updated_at            = Column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow)


class UserProfile(Base):
    """Persistent accumulated extracted user fields reused across future forms."""
    __tablename__ = "user_profiles"

    id             = Column(Integer, primary_key=True, autoincrement=True)
    owner_username = Column(String(128), unique=True, nullable=False, index=True)
    fields_json    = Column(Text, default="{}")
    updated_at     = Column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow)
