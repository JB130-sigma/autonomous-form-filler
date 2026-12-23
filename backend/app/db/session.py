"""
db/session.py
-------------
SQLAlchemy async session factory and engine setup.
"""

import os

from sqlalchemy import create_engine, inspect, text
from sqlalchemy.orm import sessionmaker, Session
from dotenv import load_dotenv

load_dotenv()

DATABASE_URL: str = os.getenv("DATABASE_URL", "sqlite:///./agentic_form_filler.db")

# For PostgreSQL URL compatibility (e.g. Heroku/older providers using postgres://)
if DATABASE_URL.startswith("postgres://"):
    DATABASE_URL = DATABASE_URL.replace("postgres://", "postgresql://", 1)

# SQLite needs check_same_thread=False for multi-threaded FastAPI
engine_kwargs: dict = {}
if DATABASE_URL.startswith("sqlite"):
    engine_kwargs["connect_args"] = {"check_same_thread": False}
else:
    engine_kwargs["pool_pre_ping"] = True

engine = create_engine(DATABASE_URL, **engine_kwargs)

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def ensure_schema_columns() -> None:
    """Safely add newly introduced columns to existing tables without destructive migrations."""
    inspector = inspect(engine)
    if "applications" in inspector.get_table_names():
        cols = {c["name"] for c in inspector.get_columns("applications")}
        if "owner_username" not in cols:
            with engine.begin() as conn:
                conn.execute(text("ALTER TABLE applications ADD COLUMN owner_username VARCHAR(128)"))


def get_db():
    """FastAPI dependency: yields a DB session and guarantees close."""
    db: Session = SessionLocal()
    try:
        yield db
    finally:
        db.close()
