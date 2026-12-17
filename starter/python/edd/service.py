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
from .data import GLOBAL_SAFE_DELAY_BUSINESS_DAYS, METHOD_MAP, RULES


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


def resolve_shipping_method(storefront_code: str) -> str:
    """Translate a storefront shipping code into the vocabulary of the rules table.

    TODO: shipping_method_map.csv is incomplete. Some rows have a blank
    rules_shipping_method (a storefront option that never got mapped), and a code
    that isn't in the file at all raises out of here — which the storefront sees
    as a 500 at checkout.
    """
    for row in METHOD_MAP:
        if row["storefront_code"] == storefront_code:
            return row["rules_shipping_method"]
    raise KeyError(f"unknown storefront shipping code: {storefront_code}")


def find_rule(sku: str, country: str, region: str, method: str) -> dict | None:
    """Find the lead-time rule for this line.

    TODO two things:
      1. `priority` is ignored. Lower numbers are meant to win.
      2. More than one row can match at the same priority, and this silently
         returns whichever appears first in the CSV.
    """
    for rule in RULES:
        if (
            rule["sku"] == sku
            and rule["dest_country"] == country
            and rule["dest_region"] == region
            and rule["shipping_method"] == method
        ):
            return rule
    return None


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
    method = resolve_shipping_method(storefront_method)
    rule = find_rule(line["sku"], destination["country"], destination["region"], method)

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
