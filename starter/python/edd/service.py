"""The Delivery Date Service.

Per line: map the shipping method, resolve lead-time rules, choose a warehouse
using stock and inbound receipts, then count the delay on that warehouse's
calendar (edd/calendars.py). Per order: the slowest line's date.
The judgement calls (D1, D2, fallbacks) are recorded in decisions.md.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from datetime import date, timedelta

from .calendars import add_business_days, pick_date
from .data import (GLOBAL_SAFE_DELAY_BUSINESS_DAYS, INVENTORY, METHOD_MAP, PRODUCTS,
                   REPLENISHMENT, RULES, WAREHOUSES)

# DEC-006: closest mapped method to an unmapped parcel option, and what C4 expects.
FALLBACK_SHIPPING_METHOD = "Ground"

# D2: 90th percentile of order -> ship calendar days for backordered lines, by
# category, from shipments.csv (Nov 2024 - Apr 2026; 333 / 277 / 62 lines).
# shortcut: static snapshot of history, recompute when shipments.csv is refreshed.
BACKORDER_LAG_P90_DAYS = {"Printer": 39, "Material": 17, "Accessory": 13}

# Built once at import: one dict lookup per line instead of scanning every rule.
RULE_INDEX: dict[tuple[str, str, str, str], list[dict]] = {}
for _rule in RULES:
    _key = (_rule["sku"], _rule["dest_country"], _rule["dest_region"], _rule["shipping_method"])
    RULE_INDEX.setdefault(_key, []).append(_rule)

# Inbound receipts per (sku, warehouse), earliest first.
RECEIPTS: dict[tuple[str, str], list[dict]] = {}
for _receipt in sorted(REPLENISHMENT, key=lambda r: r["expected_receipt_date"]):
    RECEIPTS.setdefault((_receipt["sku"], _receipt["warehouse_id"]), []).append(
        {**_receipt, "qty": int(_receipt["qty"])})


@dataclass
class LineQuote:
    line_no: int
    sku: str
    estimated_delivery_date: date | None
    ship_from_warehouse: str | None
    source: str                 # 'rule' | 'global_fallback'
    stock_state: str            # 'in_stock' | 'backordered'
    notes: list[str] = field(default_factory=list)
    # D2: an estimate from history, set only when there is no firm date. Never a promise.
    indicative_delivery_date: date | None = None


@dataclass
class OrderQuote:
    cart_id: str | None
    order_edd: date | None      # None when any line can't be promised
    lines: list[LineQuote]
    indicative_order_date: date | None = None   # set only when order_edd is None


def resolve_shipping_method(storefront_code: str) -> tuple[str, str | None]:
    """Translate a storefront shipping code into the rules table's vocabulary.

    Returns (method, note). A blank mapping or an unknown code falls back to
    Ground with a note instead of raising, because a raise here is a 500 at checkout.
    """
    mapped = next((row["rules_shipping_method"] for row in METHOD_MAP
                   if row["storefront_code"] == storefront_code), None)
    if mapped:
        return mapped, None
    reason = "has no rules mapping" if mapped == "" else "is not in the shipping method map"
    return FALLBACK_SHIPPING_METHOD, (
        f"storefront shipping method '{storefront_code}' {reason}; "
        f"quoted as {FALLBACK_SHIPPING_METHOD}")


def find_rules(sku: str, country: str, region: str, method: str) -> list[dict]:
    """Matching rules at the lowest priority number (lower wins).

    Empty means no rule exists. More than one means rules tie at that priority (D1).
    """
    rows = RULE_INDEX.get((sku, country, region, method), [])
    if not rows:
        return []
    best = min(r["priority"] for r in rows)
    return [r for r in rows if r["priority"] == best]


def data_issues() -> list[str]:
    """Gaps in the hand-maintained data, listed once at startup for the table's owner."""
    issues = []
    for key in RULE_INDEX:
        tied = find_rules(*key)
        if len(tied) > 1:
            options = ", ".join(f"{r['ship_from_warehouse']} {r['edd_delay_business_days']}d"
                                for r in tied)
            issues.append(f"rules tie at priority {tied[0]['priority']} for "
                          f"{'/'.join(key)}: {options}")
    for sku in sorted(set(PRODUCTS) - {r["sku"] for r in RULES}):
        issues.append(f"sku {sku} has no lead-time rules")
    for row in METHOD_MAP:
        if not row["rules_shipping_method"]:
            issues.append(f"storefront shipping method '{row['storefront_code']}' has no rules mapping")
    return issues


def supply_start(sku: str, warehouse: str, quantity: int,
                 pick: date) -> tuple[date | None, dict | None]:
    """When the delivery clock can start at this warehouse (DEC-004).

    Stock on hand covers it: the pick date. Otherwise the first receipt at which
    on-hand plus cumulative receipts cover it (or the pick date, if that receipt has
    already landed). Returns (None, None) when nothing covers it: the D2 case.
    """
    have = INVENTORY.get((sku, warehouse), 0)
    if have >= quantity:
        return pick, None
    for receipt in RECEIPTS.get((sku, warehouse), []):
        have += receipt["qty"]
        if have >= quantity:
            return max(pick, receipt["expected_receipt_date"]), receipt
    return None, None


@dataclass
class _Option:
    """One warehouse that could ship a line, with the date it could deliver."""
    warehouse: str
    delay: int
    pick: date
    start: date | None
    receipt: dict | None
    edd: date | None
    on_hand_covers: bool


def _option(sku: str, quantity: int, warehouse: str, delay: int, requested_at: str) -> _Option:
    pick = pick_date(warehouse, requested_at)
    start, receipt = supply_start(sku, warehouse, quantity, pick)
    edd = add_business_days(warehouse, start, delay) if start else None
    return _Option(warehouse, delay, pick, start, receipt, edd,
                   INVENTORY.get((sku, warehouse), 0) >= quantity)


def choose_warehouse(options: list[_Option], prefer_region: str | None = None) -> _Option:
    """Pick the warehouse to promise from, deterministically.

    Order: has a date, then (fallback only, DEC-005) available stock at the pick
    date and same region, then earliest EDD, then stock on hand rather than a
    pending receipt, then warehouse_id as an arbitrary last resort.
    """
    def rank(o: _Option):
        fallback = ((o.start != o.pick,
                     WAREHOUSES[o.warehouse]["region"] != prefer_region)
                    if prefer_region else ())
        return (o.edd is None, *fallback, o.edd or date.max,
                not o.on_hand_covers, o.warehouse)
    return min(options, key=rank)


def quote_line(line: dict, destination: dict, storefront_method: str,
               requested_at: str) -> LineQuote:
    """Quote one order line: resolve rules, choose a warehouse, check stock."""
    sku, quantity = line["sku"], line["quantity"]
    method, method_note = resolve_shipping_method(storefront_method)
    notes = [method_note] if method_note else []
    rules = find_rules(sku, destination["country"], destination["region"], method)

    if rules:
        # D1: per warehouse take the longest tied delay, then choose across warehouses.
        delays: dict[str, int] = {}
        for r in rules:
            wh = r["ship_from_warehouse"]
            delays[wh] = max(delays.get(wh, 0), r["edd_delay_business_days"])
        chosen = choose_warehouse(
            [_option(sku, quantity, wh, d, requested_at) for wh, d in sorted(delays.items())])
        source = "rule"
        if len(rules) > 1:
            notes.append(f"{len(rules)} rules tie at priority {rules[0]['priority']} for "
                         f"{sku}/{destination['country']}/{destination['region']}/{method}; "
                         f"chose {chosen.warehouse} with the longest tied delay there")
    else:
        # DEC-005: no rule, so every warehouse is a candidate at the global safe delay.
        chosen = choose_warehouse(
            [_option(sku, quantity, wh, GLOBAL_SAFE_DELAY_BUSINESS_DAYS, requested_at)
             for wh in sorted(WAREHOUSES)],
            prefer_region=destination["region"])
        source = "global_fallback"
        notes.append(f"no lead-time rule; global safe delay of "
                     f"{GLOBAL_SAFE_DELAY_BUSINESS_DAYS} business days from {chosen.warehouse}")

    indicative = None
    if chosen.start == chosen.pick:
        stock_state = "in_stock"
    else:
        stock_state = "backordered"
        if chosen.receipt:
            notes.append(f"backordered at {chosen.warehouse}: clock starts at the "
                         f"{chosen.receipt['confidence']} receipt on "
                         f"{chosen.receipt['expected_receipt_date'].isoformat()}")
        else:
            # D2: no supply date, so no promise; give a labelled estimate from history.
            if sku not in PRODUCTS:
                notes.append(f"sku {sku} is not in the product catalogue")
            lag = BACKORDER_LAG_P90_DAYS.get(PRODUCTS.get(sku, {}).get("category"))
            usually = ""
            if lag:
                indicative = add_business_days(chosen.warehouse,
                                               chosen.pick + timedelta(days=lag), chosen.delay)
                usually = f" Usually ships within about {math.ceil(lag / 7)} weeks."
            notes.append(f"Currently out of stock.{usually} We'll email you a confirmed "
                         f"delivery date as soon as restock is scheduled.")

    return LineQuote(
        line_no=line["line_no"],
        sku=sku,
        estimated_delivery_date=chosen.edd,
        ship_from_warehouse=chosen.warehouse,
        source=source,
        stock_state=stock_state,
        notes=notes,
        indicative_delivery_date=indicative,
    )


def quote(cart: dict) -> OrderQuote:
    """Quote a whole cart: "wait and consolidate", so the order arrives with its
    slowest line. If any line has no firm date, the order has none either, and
    the indicative date covers every line (firm or estimated)."""
    lines = [
        quote_line(line, cart["destination"], cart["shipping_method"],
                   cart["requested_at"])
        for line in cart["lines"]
    ]
    firm = [l.estimated_delivery_date for l in lines]
    if lines and None not in firm:
        return OrderQuote(cart_id=cart.get("cart_id"), order_edd=max(firm), lines=lines)
    either = [l.estimated_delivery_date or l.indicative_delivery_date for l in lines]
    return OrderQuote(
        cart_id=cart.get("cart_id"),
        order_edd=None,
        lines=lines,
        indicative_order_date=max(either) if lines and None not in either else None,
    )
