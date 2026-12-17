"""Unit tests for rule resolution and the shipping-method fallback."""
from datetime import date

from edd.service import data_issues, find_rules, quote, resolve_shipping_method, supply_start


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


# --- order assembly ----------------------------------------------------------


def _cart(*skus):
    return {"cart_id": "T", "requested_at": "2026-09-04T02:30:00Z",
            "destination": {"country": "AU", "region": "APAC"}, "shipping_method": "standard",
            "lines": [{"line_no": i, "sku": s, "quantity": 1} for i, s in enumerate(skus, 1)]}


def test_order_with_an_unpromisable_line_has_no_firm_date():
    q = quote(_cart("MAT-007", "MAT-001"))       # MAT-007: no stock, no receipt (D2)
    firm = q.lines[1].estimated_delivery_date
    assert q.order_edd is None
    assert q.indicative_order_date == max(firm, q.lines[0].indicative_delivery_date)


def test_empty_cart_has_no_dates():
    q = quote(_cart())
    assert q.order_edd is None and q.indicative_order_date is None


def test_unknown_sku_is_quoted_without_a_date_not_a_crash():
    q = quote({**_cart(), "lines": [{"line_no": 1, "sku": "NOPE-999", "quantity": 1}]})
    line = q.lines[0]
    assert line.estimated_delivery_date is None and line.indicative_delivery_date is None
    assert any("not in the product catalogue" in n for n in line.notes)
