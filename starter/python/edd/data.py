"""Loading the Helios reference data. This module works — you shouldn't need to
change much here, though you may want to add lookups.
"""
from __future__ import annotations

import csv
import json
from datetime import date
from pathlib import Path

DATA_DIR = Path(__file__).resolve().parent.parent / "data"

GLOBAL_SAFE_DELAY_BUSINESS_DAYS = 14


def _rows(name: str) -> list[dict]:
    with open(DATA_DIR / name, newline="", encoding="utf-8-sig") as fh:
        return list(csv.DictReader(fh))


def load_rules() -> list[dict]:
    return [
        {
            **r,
            "edd_delay_business_days": int(r["edd_delay_business_days"]),
            "priority": int(r["priority"]),
        }
        for r in _rows("edd_lead_time_rules.csv")
    ]


def load_products() -> dict[str, dict]:
    return {r["sku"]: r for r in _rows("products.csv")}


def load_warehouses() -> dict[str, dict]:
    return {r["warehouse_id"]: r for r in _rows("warehouses.csv")}


def load_inventory() -> dict[tuple[str, str], int]:
    return {
        (r["sku"], r["warehouse_id"]): int(r["qty_on_hand"])
        for r in _rows("inventory_snapshot.csv")
    }


def load_replenishment() -> list[dict]:
    return [
        {**r, "expected_receipt_date": date.fromisoformat(r["expected_receipt_date"])}
        for r in _rows("replenishment_schedule.csv")
    ]


def load_calendars() -> dict[str, dict]:
    return {r["warehouse_id"]: r for r in _rows("warehouse_calendar.csv")}


def load_holidays() -> dict[str, set[date]]:
    out: dict[str, set[date]] = {}
    for r in _rows("warehouse_holidays.csv"):
        out.setdefault(r["warehouse_id"], set()).add(date.fromisoformat(r["date"]))
    return out


def load_method_map() -> list[dict]:
    return _rows("shipping_method_map.csv")


def load_acceptance_cases() -> dict:
    with open(DATA_DIR / "acceptance_cases.json") as fh:
        return json.load(fh)


RULES = load_rules()
PRODUCTS = load_products()
WAREHOUSES = load_warehouses()
INVENTORY = load_inventory()
REPLENISHMENT = load_replenishment()
CALENDARS = load_calendars()
HOLIDAYS = load_holidays()
METHOD_MAP = load_method_map()
