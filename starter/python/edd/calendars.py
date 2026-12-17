"""Warehouse calendar arithmetic.

Everything here is per warehouse: its timezone, local cutoff, working weekdays
and holidays. No rule or stock logic lives in this module.
"""
from __future__ import annotations

from datetime import date, datetime, time, timedelta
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
    """Which weekday numbers (0=Mon) this warehouse works, from `working_days`
    such as 'Mon-Fri', 'Mon-Sat' or 'Mon,Wed,Fri'."""
    days: set[int] = set()
    for part in CALENDARS[warehouse_id]["working_days"].split(","):
        first, _, last = part.strip().partition("-")
        start = WEEKDAY_NAMES.index(first)
        end = WEEKDAY_NAMES.index(last or first)
        days.update(range(start, end + 1))
    return days


def is_working_day(warehouse_id: str, day: date) -> bool:
    return (day.weekday() in working_weekdays(warehouse_id)
            and day not in HOLIDAYS.get(warehouse_id, set()))


def next_working_day(warehouse_id: str, day: date) -> date:
    """Roll `day` forward to the next day this warehouse is open (inclusive)."""
    while not is_working_day(warehouse_id, day):
        day += timedelta(days=1)
    return day


def add_business_days(warehouse_id: str, start: date, n: int) -> date:
    """Add `n` of this warehouse's working days to `start` (start itself not counted)."""
    day = start
    while n > 0:
        day += timedelta(days=1)
        if is_working_day(warehouse_id, day):
            n -= 1
    return day


def pick_date(warehouse_id: str, requested_at: str) -> date:
    """The date the warehouse can first pick this order: its local date, moved to
    the next day at or after the local cutoff, then to the next working day."""
    cal = CALENDARS[warehouse_id]
    local = to_local(requested_at, cal["timezone"])
    day = local.date()
    if local.time() >= time.fromisoformat(cal["cutoff_local_time"]):
        day += timedelta(days=1)
    return next_working_day(warehouse_id, day)
