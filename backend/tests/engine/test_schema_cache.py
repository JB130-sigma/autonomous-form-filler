"""
tests/engine/test_schema_cache.py
---------------------------------
Tests for multi-tier form schema caching in field_detector and schema_store:
- Tier 1: In-memory cache
- Tier 2: SQLite database cache
- Version invalidation on CACHE_VERSION mismatch
- Write-through behavior
"""

import os
import fitz
import pytest

from app.engine import field_detector
from app.engine.field_detector import (
    CACHE_VERSION,
    FieldDefinition,
    FormSchema,
    clear_schema_cache,
    discover_form_schema,
)
from app.registry.schema_store import load_detector_schema, save_detector_schema
from app.db.models import InferredSchema
from app.db.session import SessionLocal


@pytest.fixture
def sample_pdf(tmp_path):
    """Create a temporary single-page PDF with simple fields."""
    pdf_path = str(tmp_path / "test_sample.pdf")
    doc = fitz.open()
    page = doc.new_page(width=600, height=800)
    # Add some text and a drawn box
    page.insert_text(fitz.Point(50, 100), "Applicant Full Name:", fontsize=10)
    page.draw_rect(fitz.Rect(50, 110, 300, 130), color=(0, 0, 0), width=1)
    doc.save(pdf_path)
    doc.close()
    return pdf_path


def test_schema_store_direct_crud():
    """Test saving and loading FormSchema directly in SQLite via schema_store."""
    fp = "testfp1234567890"
    schema = FormSchema(
        form_fingerprint=fp,
        version=CACHE_VERSION,
        total_pages=1,
        fields=[
            FieldDefinition(
                id="field_1",
                page=0,
                label_text="Applicant Name",
                field_type="box",
                geometry=(50.0, 110.0, 300.0, 130.0),
                capacity_width=250.0,
            )
        ],
    )

    # Save to SQLite
    rec = save_detector_schema(fp, schema)
    assert rec is not None
    assert rec.form_fingerprint == f"engine:{fp}"

    # Load from SQLite
    loaded = load_detector_schema(fp, version=CACHE_VERSION)
    assert loaded is not None
    assert loaded.form_fingerprint == fp
    assert len(loaded.fields) == 1
    assert loaded.fields[0].id == "field_1"


def test_schema_store_version_invalidation():
    """Stale version in SQLite must result in cache miss."""
    fp = "testfp_old_version"
    schema = FormSchema(
        form_fingerprint=fp,
        version="0.5",  # Old version
        total_pages=1,
        fields=[],
    )

    save_detector_schema(fp, schema)

    # Looking up with current version CACHE_VERSION ("1.0") should yield None
    loaded = load_detector_schema(fp, version="1.0")
    assert loaded is None

    # Looking up with matching "0.5" should succeed
    loaded_old = load_detector_schema(fp, version="0.5")
    assert loaded_old is not None


def test_field_detector_tiered_cache(sample_pdf, tmp_path):
    """
    Test 3-tier cache:
    1. First call discovers schema and writes through to memory and SQLite.
    2. Second call hits in-memory cache.
    3. After clearing memory cache, third call hits SQLite cache without running detector.
    """
    clear_schema_cache()
    cache_dir = str(tmp_path / "cache")

    # 1. Fresh discovery
    schema1 = discover_form_schema(sample_pdf, cache_dir=cache_dir)
    assert schema1 is not None
    fp = schema1.form_fingerprint

    # Verify written to memory
    assert fp in field_detector._SCHEMA_CACHE

    # Verify written to SQLite
    db_schema = load_detector_schema(fp, version=CACHE_VERSION)
    assert db_schema is not None
    assert db_schema.form_fingerprint == fp

    # 2. Second call -> memory hit
    schema2 = discover_form_schema(sample_pdf, cache_dir=cache_dir)
    assert schema2 is schema1  # same in-memory object

    # 3. Simulate process restart by clearing memory cache
    clear_schema_cache()
    assert fp not in field_detector._SCHEMA_CACHE

    # Call again with nonexistent cache dir to prove it comes from SQLite
    schema3 = discover_form_schema(sample_pdf, cache_dir=str(tmp_path / "empty_cache"))
    assert schema3 is not None
    assert schema3.form_fingerprint == fp
    # After loading from SQLite, memory cache should be repopulated
    assert fp in field_detector._SCHEMA_CACHE
