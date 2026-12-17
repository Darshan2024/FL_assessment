"""Unit tests for warehouse calendar arithmetic, separate from rule resolution."""
from datetime import date

import pytest

from edd.calendars import add_business_days, pick_date, working_weekdays


def test_working_days_column_is_read():
    assert working_weekdays("WH-US-EAST") == {0, 1, 2, 3, 4}
    assert working_weekdays("WH-CN") == {0, 1, 2, 3, 4, 5}


@pytest.mark.parametrize("requested_at, expected", [
    ("2026-09-08T20:59:00Z", date(2026, 9, 8)),   # 13:59 Reno, before the 14:00 cutoff
    ("2026-09-08T21:00:00Z", date(2026, 9, 9)),   # 14:00 Reno, exactly at cutoff -> next day
])
def test_cutoff_is_local_and_inclusive(requested_at, expected):
    assert pick_date("WH-US-WEST", requested_at) == expected


def test_local_date_not_utc_date():
    # 20:00 UTC on 3 Sep is 04:00 on 4 Sep in Shenzhen.
    assert pick_date("WH-CN", "2026-09-03T20:00:00Z") == date(2026, 9, 4)


def test_weekend_order_picks_next_working_day():
    assert pick_date("WH-US-EAST", "2026-09-12T15:00:00Z") == date(2026, 9, 14)  # Sat -> Mon


def test_saturday_counts_at_wh_cn():
    assert add_business_days("WH-CN", date(2026, 9, 4), 1) == date(2026, 9, 5)        # Fri -> Sat
    assert add_business_days("WH-US-EAST", date(2026, 9, 4), 1) == date(2026, 9, 8)   # Fri -> Tue (Labor Day)


def test_holiday_run_is_skipped():
    # WH-CN closed 1-3 Oct; 4 Oct is a Sunday.
    assert add_business_days("WH-CN", date(2026, 9, 30), 1) == date(2026, 10, 5)


def test_year_end_holidays():
    # WH-US-EAST: 25 Dec and 1 Jan closed.
    assert add_business_days("WH-US-EAST", date(2026, 12, 23), 2) == date(2026, 12, 28)
    assert add_business_days("WH-US-EAST", date(2026, 12, 30), 2) == date(2027, 1, 4)
