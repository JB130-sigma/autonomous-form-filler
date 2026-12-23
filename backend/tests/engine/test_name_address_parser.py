"""
tests/engine/test_name_address_parser.py
-----------------------------------------
FF-C: Tests for Indian name and address parsers.
Covers:
- HL-5: Splitting 'Rohan Kumar Verma' into First, Middle, Last boxes
- F20-1: Address decomposition (house, building, street, city, district, state, PIN)
- HL-3: Multi-line address wrapping without truncation
- PIN-to-state and district resolution
- Relations: Son of, Daughter of, Wife of, Care of
- Single names & honorifics
"""

import pytest
from app.engine.name_parser import parse_indian_name
from app.engine.address_parser import (
    parse_indian_address,
    lookup_pin_code,
    split_address_lines,
)


class TestNameParser:

    def test_three_part_name_split(self):
        """HL-5: Form has separate First/Middle/Last boxes; name must be split."""
        res = parse_indian_name("Rohan Kumar Verma")
        assert res.first_name == "Rohan"
        assert res.middle_name == "Kumar"
        assert res.last_name == "Verma"
        assert res.full_name == "Rohan Kumar Verma"

    def test_two_part_name(self):
        res = parse_indian_name("Rajesh Sharma")
        assert res.first_name == "Rajesh"
        assert res.middle_name == ""
        assert res.last_name == "Sharma"

    def test_single_name(self):
        res = parse_indian_name("Rajesh")
        assert res.first_name == "Rajesh"
        assert res.middle_name == ""
        assert res.last_name == ""

    def test_name_with_honorific(self):
        res = parse_indian_name("Mr. Rohan Kumar Verma")
        assert res.honorific == "Mr"
        assert res.first_name == "Rohan"
        assert res.middle_name == "Kumar"
        assert res.last_name == "Verma"

    def test_name_with_relation_son_of(self):
        res = parse_indian_name("Rajesh Kumar S/o Suresh Chandra Verma")
        assert res.first_name == "Rajesh"
        assert res.last_name == "Kumar"
        assert res.relation_type == "Son of"
        assert res.relation_name == "Suresh Chandra Verma"

    def test_name_with_wife_of(self):
        res = parse_indian_name("Pooja Sharma W/o Rajesh Sharma")
        assert res.first_name == "Pooja"
        assert res.last_name == "Sharma"
        assert res.relation_type == "Wife of"
        assert res.relation_name == "Rajesh Sharma"

    def test_empty_name(self):
        res = parse_indian_name("")
        assert res.first_name == ""
        assert res.full_name == ""


class TestAddressParser:

    def test_parse_complete_indian_address(self):
        """F20-1, HL-3: parse structured Indian address."""
        raw = "Flat No. 302, Shreeji Residency, Near Alkapuri, Vadodara, Gujarat 390007"
        addr = parse_indian_address(raw)
        assert addr.is_complete is True
        assert addr.pin == "390007"
        assert addr.city == "Vadodara"
        assert addr.state == "Gujarat"
        assert "302" in addr.house_flat
        assert "Shreeji" in addr.building_society

    def test_pin_lookup_vadodara(self):
        district, state = lookup_pin_code("390007")
        assert district == "Vadodara"
        assert state == "Gujarat"

    def test_pin_lookup_delhi(self):
        district, state = lookup_pin_code("110001")
        assert state == "Delhi"

    def test_split_address_lines_no_truncation(self):
        """HL-3: Address must wrap across lines without '..' ellipsis."""
        raw = "Flat No. 302, Shreeji Residency, Near Alkapuri, Vadodara, Gujarat 390007"
        addr = parse_indian_address(raw)
        lines = split_address_lines(addr, max_lines=3, max_line_len=30)
        assert len(lines) == 3
        # No line should end in '..'
        for line in lines:
            assert not line.endswith("..")
            assert not line.endswith("…")
        # Line 1 should have house/building
        assert "302" in lines[0]

    def test_incomplete_address_detected(self):
        """Address missing PIN or state is marked incomplete."""
        raw = "Vadodara, Gujarat"
        addr = parse_indian_address(raw)
        assert addr.is_complete is False
        assert "pin" in addr.missing_fields
