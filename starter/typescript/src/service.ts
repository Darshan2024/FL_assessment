/**
 * The Delivery Date Service.
 *
 * This is the shape of the thing, with the easy path working and the hard cases
 * not. Read the TODOs, then read the acceptance cases in
 * data/acceptance_cases.json and make them pass.
 *
 * You are free to restructure any of this. Deleting it and starting over is a
 * legitimate choice — say so in your write-up if you do.
 */
import { addBusinessDays, pickDate } from "./calendars.ts";
import {
  GLOBAL_SAFE_DELAY_BUSINESS_DAYS,
  METHOD_MAP,
  RULES,
  type Cart,
  type CartLine,
  type Destination,
  type LeadTimeRule,
} from "./data.ts";

export interface LineQuote {
  line_no: number;
  sku: string;
  /** ISO date, or null when we genuinely cannot say. */
  estimated_delivery_date: string | null;
  ship_from_warehouse: string | null;
  source: "rule" | "global_fallback";
  stock_state: "in_stock" | "backordered" | "unknown";
  notes: string[];
}

export interface OrderQuote {
  cart_id?: string;
  order_edd: string | null;
  lines: LineQuote[];
}

/**
 * Translate a storefront shipping code into the vocabulary of the rules table.
 *
 * TODO: shipping_method_map.csv is incomplete. Some rows have a blank
 * rules_shipping_method (a storefront option that never got mapped), and a code
 * that isn't in the file at all throws out of here — which the storefront sees
 * as a 500 at checkout.
 */
export function resolveShippingMethod(storefrontCode: string): string {
  const row = METHOD_MAP.find((r) => r.storefront_code === storefrontCode);
  if (!row) throw new Error(`unknown storefront shipping code: ${storefrontCode}`);
  return row.rules_shipping_method!;
}

/**
 * Find the lead-time rule for this line.
 *
 * TODO two things:
 *   1. `priority` is ignored. Lower numbers are meant to win.
 *   2. More than one row can match at the same priority, and this silently
 *      returns whichever appears first in the CSV.
 */
export function findRule(
  sku: string,
  country: string,
  region: string,
  method: string,
): LeadTimeRule | undefined {
  return RULES.find(
    (r) =>
      r.sku === sku &&
      r.dest_country === country &&
      r.dest_region === region &&
      r.shipping_method === method,
  );
}

/**
 * Quote one order line.
 *
 * TODO:
 *   - There is no global fallback. When findRule returns undefined this blows
 *     up, but the service is documented as falling back to
 *     GLOBAL_SAFE_DELAY_BUSINESS_DAYS.
 *   - Stock is never consulted. INVENTORY and REPLENISHMENT are exported from
 *     src/data.ts and unused. Roughly one line in five at Helios is a backorder.
 */
export function quoteLine(
  line: CartLine,
  destination: Destination,
  storefrontMethod: string,
  requestedAt: string,
): LineQuote {
  const method = resolveShippingMethod(storefrontMethod);
  const rule = findRule(line.sku, destination.country, destination.region, method)!;

  const warehouse = rule.ship_from_warehouse;
  const start = pickDate(warehouse, requestedAt);

  return {
    line_no: line.line_no,
    sku: line.sku,
    estimated_delivery_date: addBusinessDays(
      warehouse,
      start,
      rule.edd_delay_business_days,
    ),
    ship_from_warehouse: warehouse,
    source: "rule",
    stock_state: "in_stock",
    notes: [],
  };
}

/**
 * Quote a whole cart.
 *
 * TODO: `order_edd` takes the first line's date. A three-line order where line 3
 * is backordered until November will currently promise the customer the date of
 * line 1.
 */
export function quote(cart: Cart): OrderQuote {
  const lines = cart.lines.map((line) =>
    quoteLine(line, cart.destination, cart.shipping_method, cart.requested_at),
  );
  return {
    cart_id: cart.cart_id,
    order_edd: lines[0]?.estimated_delivery_date ?? null,
    lines,
  };
}
