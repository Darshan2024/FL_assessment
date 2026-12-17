"""The Delivery Date Service.

This is the shape of the thing, with the easy path working and the hard cases
not. Read the TODOs, then read the acceptance cases in
data/acceptance_cases.json and make them pass.

You are free to restructure any of this. Deleting it and starting over is a
legitimate choice — say so in your write-up if you do.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date

from .calendars import add_business_days, pick_date
from .data import GLOBAL_SAFE_DELAY_BUSINESS_DAYS, METHOD_MAP, PRODUCTS, RULES

# DEC-006: closest mapped method to an unmapped parcel option, and what C4 expects.
FALLBACK_SHIPPING_METHOD = "Ground"

# Built once at import: one dict lookup per line instead of scanning every rule.
RULE_INDEX: dict[tuple[str, str, str, str], list[dict]] = {}
for _rule in RULES:
    _key = (_rule["sku"], _rule["dest_country"], _rule["dest_region"], _rule["shipping_method"])
    RULE_INDEX.setdefault(_key, []).append(_rule)


@dataclass
class LineQuote:
    line_no: int
    sku: str
    estimated_delivery_date: date | None
    ship_from_warehouse: str | None
    source: str                 # 'rule' | 'global_fallback'
    stock_state: str            # 'in_stock' | 'backordered' | 'unknown'
    notes: list[str] = field(default_factory=list)


@dataclass
class OrderQuote:
    cart_id: str | None
    order_edd: date | None
    lines: list[LineQuote]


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


def quote_line(line: dict, destination: dict, storefront_method: str,
               requested_at: str) -> LineQuote:
    """Quote one order line.

    TODO:
      - There is no global fallback. When find_rule returns None this blows up,
        but the service is documented as falling back to
        GLOBAL_SAFE_DELAY_BUSINESS_DAYS.
      - Stock is never consulted. inventory_snapshot.csv and
        replenishment_schedule.csv are loaded in edd/data.py and unused. Roughly
        one line in five at Helios is a backorder.
    """
    method, method_note = resolve_shipping_method(storefront_method)
    rules = find_rules(line["sku"], destination["country"], destination["region"], method)
    # shortcut: takes the first tied rule and crashes with no rule; step 3 replaces this.
    rule = rules[0] if rules else None

    warehouse = rule["ship_from_warehouse"]
    delay = rule["edd_delay_business_days"]

    start = pick_date(warehouse, requested_at)
    edd = add_business_days(warehouse, start, delay)

    return LineQuote(
        line_no=line["line_no"],
        sku=line["sku"],
        estimated_delivery_date=edd,
        ship_from_warehouse=warehouse,
        source="rule",
        stock_state="in_stock",
        notes=[method_note] if method_note else [],
    )


def quote(cart: dict) -> OrderQuote:
    """Quote a whole cart.

    TODO: `order_edd` takes the first line's date. A three-line order where line
    3 is backordered until November will currently promise the customer the
    date of line 1.
    """
    lines = [
        quote_line(line, cart["destination"], cart["shipping_method"],
                   cart["requested_at"])
        for line in cart["lines"]
    ]
    return OrderQuote(
        cart_id=cart.get("cart_id"),
        order_edd=lines[0].estimated_delivery_date if lines else None,
        lines=lines,
    )
