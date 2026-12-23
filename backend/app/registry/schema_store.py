"""
registry/schema_store.py
-------------------------
DB-backed store for inferred (learned) schemas.

Purpose:
  - When schema_inference_agent infers a schema for an unknown form, the
    result is persisted here so the SAME form is recognised on re-upload
    (treated as effectively "known", but still marked schema_source="inferred").
  - Keyed by a form fingerprint (SHA-256 of normalised form text).

AGENT_RULES compliance (rule 5):
  - This is config/DB, not logic. Agents call save_inferred_schema() and
    load_inferred_schema() — they never touch the ORM models directly.
"""

from __future__ import annotations

import hashlib
import json
from typing import Optional
from sqlalchemy.orm import Session

from app.db.models import Base, InferredSchema
from app.db.session import SessionLocal, engine
from app.schemas.agent_io import InferredFormSchema

# Ensure database tables exist
Base.metadata.create_all(bind=engine)


def _fingerprint(form_text: str) -> str:
    """SHA-256 of the first 2000 chars of normalised form text (whitespace-collapsed)."""
    normalised = " ".join(form_text.split())[:2000]
    return hashlib.sha256(normalised.encode()).hexdigest()


def load_inferred_schema(form_text: str, db: Optional[Session] = None) -> InferredFormSchema | None:
    """
    Look up a previously-inferred schema by form fingerprint.
    Returns the schema if found, None otherwise.
    Also increments use_count when found.
    """
    close_session = False
    if db is None:
        db = SessionLocal()
        close_session = True

    try:
        fp = _fingerprint(form_text)
        record = db.query(InferredSchema).filter_by(form_fingerprint=fp).first()
        if record is None:
            return None
        record.use_count = (record.use_count or 0) + 1
        db.commit()
        return InferredFormSchema.model_validate_json(record.schema_json)
    finally:
        if close_session:
            db.close()


def save_inferred_schema(
    form_text: str,
    schema: InferredFormSchema | dict,
    db: Optional[Session] = None,
    cloud_assisted: bool = False,
) -> InferredSchema:
    """
    Persist an inferred schema. If a record for this fingerprint already
    exists it is updated (upsert semantics).
    """
    close_session = False
    if db is None:
        db = SessionLocal()
        close_session = True

    try:
        fp = _fingerprint(form_text)
        record = db.query(InferredSchema).filter_by(form_fingerprint=fp).first()

        if isinstance(schema, dict):
            schema_obj = InferredFormSchema.model_validate(schema)
        else:
            schema_obj = schema

        schema_json = schema_obj.model_dump_json()

        if record is None:
            record = InferredSchema(
                form_fingerprint=fp,
                form_name=schema_obj.form_name,
                schema_json=schema_json,
                confidence=schema_obj.confidence,
                cloud_assisted=cloud_assisted,
                use_count=1,
            )
            db.add(record)
        else:
            if schema_obj.confidence >= record.confidence:
                record.schema_json    = schema_json
                record.confidence     = schema_obj.confidence
                record.cloud_assisted = cloud_assisted
                record.form_name      = schema_obj.form_name
            record.use_count = (record.use_count or 0) + 1

        db.commit()
        db.refresh(record)
        return record
    finally:
        if close_session:
            db.close()


def load_detector_schema(
    fingerprint: str,
    version: str = "1.0",
    db: Optional[Session] = None,
) -> Optional[Any]:
    """
    Look up a FormSchema cached by field_detector in SQLite.
    Returns FormSchema if found and version matches, None otherwise.
    Increments use_count on hit.
    """
    close_session = False
    if db is None:
        db = SessionLocal()
        close_session = True

    try:
        db_key = f"engine:{fingerprint}"
        record = db.query(InferredSchema).filter_by(form_fingerprint=db_key).first()
        if record is None:
            return None
        data = json.loads(record.schema_json)
        if data.get("version") != version:
            return None
        record.use_count = (record.use_count or 0) + 1
        db.commit()
        from app.engine.field_detector import FormSchema
        return FormSchema.model_validate(data)
    except Exception:
        return None
    finally:
        if close_session:
            db.close()


def save_detector_schema(
    fingerprint: str,
    schema: Any,
    db: Optional[Session] = None,
) -> Optional[InferredSchema]:
    """
    Persist a FormSchema from field_detector into SQLite (InferredSchema table).
    Upserts if fingerprint already exists.
    """
    close_session = False
    if db is None:
        db = SessionLocal()
        close_session = True

    try:
        db_key = f"engine:{fingerprint}"
        record = db.query(InferredSchema).filter_by(form_fingerprint=db_key).first()

        if hasattr(schema, "model_dump_json"):
            schema_json = schema.model_dump_json()
        elif isinstance(schema, dict):
            schema_json = json.dumps(schema)
        else:
            schema_json = str(schema)

        if record is None:
            record = InferredSchema(
                form_fingerprint=db_key,
                form_name=getattr(schema, "form_fingerprint", fingerprint),
                schema_json=schema_json,
                confidence=1.0,
                cloud_assisted=False,
                use_count=1,
            )
            db.add(record)
        else:
            record.schema_json = schema_json
            record.use_count = (record.use_count or 0) + 1

        db.commit()
        db.refresh(record)
        return record
    except Exception:
        if db:
            db.rollback()
        return None
    finally:
        if close_session:
            db.close()
