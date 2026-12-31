"""
tests/engine/test_comb_date.py
------------------------------
Tests for Item #14: Comb date delimiter stripping and 2-digit year handling:
- comb_mode=True returns strictly digits only, in order.
- Delimiters (/, -, ., space) are never returned in comb_mode.
- Form's declared order is respected (e.g. DDMMYYYY or YYYYMMDD).
- 2-digit years (e.g. '85' -> 1985) are parsed correctly.
- Invalid dates in comb_mode strip all delimiters and return digits only (or empty).
"""

from app.engine.normalizers import normalize_date


def test_normalize_date_comb_digits_only():
    # Standard DD/MM/YYYY
    assert normalize_date("15/08/1985", comb_mode=True) == "15081985"
    # Hyphenated YYYY-MM-DD
    assert normalize_date("1985-08-15", comb_mode=True) == "15081985"
    # Dotted DD.MM.YYYY
    assert normalize_date("15.08.1985", comb_mode=True) == "15081985"


def test_normalize_date_comb_custom_order():
    # Custom format YYYYMMDD
    assert normalize_date("15/08/1985", target_format="%Y%m%d", comb_mode=True) == "19850815"
    # Custom format MMDDYYYY
    assert normalize_date("15/08/1985", target_format="%m%d%Y", comb_mode=True) == "08151985"


def test_normalize_date_comb_two_digit_years():
    # 2-digit year '85' -> 1985
    assert normalize_date("15/08/85", comb_mode=True) == "15081985"
    assert normalize_date("15-08-85", comb_mode=True) == "15081985"
    # 2-digit year '05' -> 2005
    assert normalize_date("10/02/05", comb_mode=True) == "10022005"


def test_normalize_date_comb_invalid_date_handling():
    # Invalid date with no digits
    assert normalize_date("not-a-date", comb_mode=True) == ""
    # Invalid date with digits: ensures NO delimiters leak into comb cells
    assert normalize_date("date-12/34", comb_mode=True) == "1234"
    # Non-comb mode preserves raw string
    assert normalize_date("not-a-date", comb_mode=False) == "not-a-date"
