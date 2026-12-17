"""Unit tests for rule resolution and the shipping-method fallback."""
from datetime import date

from edd.service import data_issues, find_rules, resolve_shipping_method, supply_start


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


# --- stock (DEC-004) ---------------------------------------------------------


def test_on_hand_covers_starts_at_pick_date():
    assert supply_start("MAT-003", "WH-DE", 1, date(2026, 9, 14)) == (date(2026, 9, 14), None)


def test_receipt_already_landed_counts_as_available():
    start, receipt = supply_start("MAT-003", "WH-UK", 1, date(2026, 9, 14))  # 0 on hand, 120 in on 9/2
    assert start == date(2026, 9, 14) and receipt["expected_receipt_date"] == date(2026, 9, 2)


def test_future_receipt_moves_the_start():
    start, _ = supply_start("PRN-003", "WH-DE", 1, date(2026, 9, 4))
    assert start == date(2026, 10, 12)


def test_no_receipt_or_not_enough_means_no_start():
    assert supply_start("MAT-007", "WH-CN", 1, date(2026, 9, 4)) == (None, None)
    assert supply_start("MAT-003", "WH-UK", 121, date(2026, 9, 14)) == (None, None)
