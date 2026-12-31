# conftest.py — pytest configuration for the backend test suite

import sys
import os

# Ensure `app` package is importable from any test directory
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

# Ensure SQLite database tables are created for all test runs
from app.db.session import engine
from app.db.models import Base

Base.metadata.create_all(bind=engine)
