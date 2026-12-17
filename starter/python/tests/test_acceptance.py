"""Acceptance tests for the Helios Delivery Date Service.

Every case lives in data/acceptance_cases.json — the same file the TypeScript
starter uses, and the same file we grade against. Two of the eleven cases are
marked `open` (D1, D2): their assertions below encode the behaviour chosen in
decisions.md.

    pip install -r requirements.txt
    pytest -v

Most of them fail on a clean checkout. Closing them is the job.
"""
from __future__ import annotations

import pytest

from edd.data import load_acceptance_cases
from edd.service import quote

CASES = load_acceptance_cases()["cases"]
CLOSED = [c for c in CASES if not c["open"]]
OPEN = [c for c in CASES if c["open"]]


@pytest.mark.parametrize("case", CLOSED, ids=[c["case_id"] for c in CLOSED])
def test_order_edd(case):
    result = quote(case["request"])
    assert result.order_edd is not None, "the service returned no date"
    assert result.order_edd.isoformat() == case["expected_order_edd"], (
        f"{case['case_id']} — {case['name']}\n{case['notes']}"
    )


@pytest.mark.parametrize("case", CLOSED, ids=[c["case_id"] for c in CLOSED])
def test_every_line_is_quoted(case):
    """Whatever the order-level answer is, no line should silently vanish."""
    result = quote(case["request"])
    assert len(result.lines) == len(case["request"]["lines"])


def _open_case(case_id):
    return quote(next(c for c in OPEN if c["case_id"] == case_id)["request"])


def test_d1_rule_conflict_chooses_best_warehouse():
    """D1 (decisions.md): longest tied delay per warehouse, then the earliest
    stock-aware date; on a date tie, stock on hand beats a pending receipt.
    WH-UK (max(6, 4) = 6 days, stock via an estimated receipt) and WH-DE (6 days,
    60 on hand) both give 2026-09-22, so WH-DE wins. The conflict is named."""
    result = _open_case("D1")
    line = result.lines[0]
    assert result.order_edd.isoformat() == "2026-09-22"
    assert line.ship_from_warehouse == "WH-DE"
    assert line.stock_state == "in_stock"
    assert any("3 rules tie at priority 10" in n for n in line.notes)


def test_d2_no_receipt_gives_no_promise_but_an_indicative_date():
    """D2 (decisions.md): no stock and no receipt anywhere, so no firm date.
    Indicative = pick date (Fri 2026-09-04 at WH-CN) + 17 days (Material P90
    backorder lag) + 6 WH-CN business days = 2026-09-28. The customer is told."""
    result = _open_case("D2")
    line = result.lines[0]
    assert result.order_edd is None
    assert line.estimated_delivery_date is None
    assert line.stock_state == "backordered"
    assert line.indicative_delivery_date.isoformat() == "2026-09-28"
    assert result.indicative_order_date == line.indicative_delivery_date
    assert any("We'll email you a confirmed delivery date" in n for n in line.notes)


def test_repeated_calls_are_stable():
    """Same request, same answer. Rule ties must not resolve differently per call."""
    case = next(c for c in CASES if c["case_id"] == "D1")
    first = quote(case["request"])
    second = quote(case["request"])
    assert first.order_edd == second.order_edd
    assert [l.ship_from_warehouse for l in first.lines] == \
           [l.ship_from_warehouse for l in second.lines]
