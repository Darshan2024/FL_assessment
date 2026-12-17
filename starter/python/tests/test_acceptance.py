"""Acceptance tests for the Helios Delivery Date Service.

Every case lives in data/acceptance_cases.json — the same file the TypeScript
starter uses, and the same file we grade against. Two of the eleven cases are
marked `open`: they have no expected value because they are judgement calls.
Write your own assertion for those and record the reasoning in your write-up.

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


@pytest.mark.parametrize("case", OPEN, ids=[c["case_id"] for c in OPEN])
def test_open_case_does_not_crash(case):
    """The floor for the two open cases: the service must return an answer.

    Then replace this with a real assertion that encodes the behaviour you chose.
    """
    result = quote(case["request"])
    assert result is not None, case["notes"]


def test_repeated_calls_are_stable():
    """Same request, same answer. Rule ties must not resolve differently per call."""
    case = next(c for c in CASES if c["case_id"] == "D1")
    first = quote(case["request"])
    second = quote(case["request"])
    assert first.order_edd == second.order_edd
    assert [l.ship_from_warehouse for l in first.lines] == \
           [l.ship_from_warehouse for l in second.lines]
