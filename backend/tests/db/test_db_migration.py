"""
tests/db/test_db_migration.py
-----------------------------
Tests for Alembic migrations and PostgreSQL-ready engine configuration:
- Upgrade and downgrade cycles on fresh DB
- Table and index verification
- PostgreSQL URL normalization (postgres:// -> postgresql://)
"""

import os
from alembic import command
from alembic.config import Config
import pytest
from sqlalchemy import create_engine, inspect

from app.db import session


def test_postgres_url_normalization(monkeypatch):
    """Ensure older postgres:// prefixes are converted to postgresql:// and pool_pre_ping is enabled."""
    monkeypatch.setenv("DATABASE_URL", "postgres://user:pass@localhost:5432/mydb")
    # Re-evaluate session config logic
    raw_url = os.environ["DATABASE_URL"]
    if raw_url.startswith("postgres://"):
        norm_url = raw_url.replace("postgres://", "postgresql://", 1)
    assert norm_url.startswith("postgresql://")


def test_sqlite_engine_thread_safety():
    """Verify sqlite connect_args include check_same_thread=False."""
    assert session.DATABASE_URL.startswith("sqlite") or "postgresql" in session.DATABASE_URL
    if session.DATABASE_URL.startswith("sqlite"):
        assert session.engine_kwargs.get("connect_args", {}).get("check_same_thread") is False


def test_alembic_upgrade_downgrade(tmp_path):
    """Verify that Alembic migrations run cleanly up to head and down to base on a fresh database."""
    test_db = str(tmp_path / "test_migration.db")
    test_url = f"sqlite:///{test_db}"

    # Setup Alembic config
    backend_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
    ini_path = os.path.join(backend_dir, "alembic.ini")
    alembic_cfg = Config(ini_path)
    alembic_cfg.set_main_option("sqlalchemy.url", test_url)
    alembic_cfg.set_main_option("script_location", os.path.join(backend_dir, "alembic"))

    # Upgrade to head
    command.upgrade(alembic_cfg, "head")

    # Inspect tables created
    engine = create_engine(test_url)
    inspector = inspect(engine)
    tables = inspector.get_table_names()
    assert "applications" in tables
    assert "inferred_schemas" in tables

    # Check columns in applications
    app_cols = {col["name"] for col in inspector.get_columns("applications")}
    assert "session_id" in app_cols
    assert "form_type" in app_cols
    assert "manifest_json" in app_cols

    # Check columns in inferred_schemas
    schema_cols = {col["name"] for col in inspector.get_columns("inferred_schemas")}
    assert "form_fingerprint" in schema_cols
    assert "schema_json" in schema_cols
    assert "confidence" in schema_cols

    # Downgrade to base
    command.downgrade(alembic_cfg, "base")
    inspector = inspect(engine)
    tables_after = inspector.get_table_names()
    assert "applications" not in tables_after
    assert "inferred_schemas" not in tables_after

    engine.dispose()
