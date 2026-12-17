"""Warehouse calendar arithmetic.

Timezone conversion is done for you (`to_local`). The rest of this module is the
version that shipped in a hurry — see the TODOs.
"""
from __future__ import annotations

from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

from .data import CALENDARS, HOLIDAYS

WEEKDAY_NAMES = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]


def to_local(requested_at: str, timezone: str) -> datetime:
    """Convert an ISO-8601 UTC timestamp to local time at a warehouse.

    This one works. `requested_at` looks like '2026-09-08T21:30:00Z'.
    """
    stamp = datetime.fromisoformat(requested_at.replace("Z", "+00:00"))
    return stamp.astimezone(ZoneInfo(timezone))


def working_weekdays(warehouse_id: str) -> set[int]:
    """Which weekday numbers (0=Mon) this warehouse works.

    TODO: warehouse_calendar.csv has a `working_days` column, e.g. 'Mon-Fri' or
    'Mon-Sat'. This function ignores it and assumes everyone is Mon-Fri.
    """
    return {0, 1, 2, 3, 4}


def is_working_day(warehouse_id: str, day: date) -> bool:
    """TODO: warehouse_holidays.csv exists and is not consulted here."""
    return day.weekday() in working_weekdays(warehouse_id)


def next_working_day(warehouse_id: str, day: date) -> date:
    """Roll `day` forward to the next day this warehouse is open (inclusive)."""
    while not is_working_day(warehouse_id, day):
        day += timedelta(days=1)
    return day


def add_business_days(warehouse_id: str, start: date, n: int) -> date:
    """Add `n` business days to `start`.

    TODO: this adds calendar days. The rules table column is named
    `edd_delay_business_days`.
    """
    return start + timedelta(days=n)


def pick_date(warehouse_id: str, requested_at: str) -> date:
    """The date the warehouse can first pick this order.

    TODO: warehouse_calendar.csv has a `cutoff_local_time`. Orders placed at or
    after the cutoff cannot be picked that day. This function ignores the cutoff
    and the local timezone entirely — it just takes the UTC date.
    """
    return datetime.fromisoformat(requested_at.replace("Z", "+00:00")).date()
