"""Unit tests for rule resolution and the shipping-method fallback."""
from edd.service import data_issues, find_rules, resolve_shipping_method


def test_mapped_method_has_no_note():
    assert resolve_shipping_method("express") == ("Express", None)


def test_blank_and_unknown_methods_fall_back_to_ground():
    for code in ("economy", "will-call", "drone"):
        method, note = resolve_shipping_method(code)
        assert method == "Ground" and code in note


def test_lower_priority_number_wins():
    rules = find_rules("PRN-001", "US", "AMER-West", "Express")
    assert [r["priority"] for r in rules] == [1]


def test_tie_returns_every_tied_rule():
    rules = find_rules("MAT-003", "GB", "EMEA", "Ground")
    assert sorted((r["ship_from_warehouse"], r["edd_delay_business_days"]) for r in rules) == [
        ("WH-DE", 6), ("WH-UK", 4), ("WH-UK", 6)]


def test_no_rule_is_empty():
    assert find_rules("ACC-012", "GB", "EMEA", "Ground") == []


def test_data_issues_name_the_known_gaps():
    text = "\n".join(data_issues())
    for expected in ("MAT-003/GB/EMEA/Ground", "ACC-012", "'economy'", "'will-call'"):
        assert expected in text
