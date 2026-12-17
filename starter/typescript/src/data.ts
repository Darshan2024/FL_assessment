/**
 * Loading the Helios reference data. This module works — you shouldn't need to
 * change much here, though you may want to add lookups.
 */
import { readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const DATA_DIR = join(dirname(fileURLToPath(import.meta.url)), "..", "data");

export const GLOBAL_SAFE_DELAY_BUSINESS_DAYS = 14;

/** Small CSV reader. The pack has no quoted commas in the files you need at
 *  runtime, so this is deliberately simple. */
function readCsv(name: string): Record<string, string>[] {
  const text = readFileSync(join(DATA_DIR, name), "utf8").replace(/^\uFEFF/, "");
  const lines = text.trim().split(/\r?\n/);
  const header = lines[0]!.split(",");
  return lines.slice(1).map((line) => {
    const cells = line.split(",");
    return Object.fromEntries(header.map((h, i) => [h, (cells[i] ?? "").trim()]));
  });
}

export interface LeadTimeRule {
  sku: string;
  dest_country: string;
  dest_region: string;
  shipping_method: string;
  ship_from_warehouse: string;
  edd_delay_business_days: number;
  priority: number;
}

export interface WarehouseCalendar {
  warehouse_id: string;
  timezone: string;
  cutoff_local_time: string;
  working_days: string;
  notes: string;
}

export interface CartLine {
  line_no: number;
  sku: string;
  quantity: number;
}

export interface Destination {
  country: string;
  province: string;
  region: string;
  postal_code: string;
}

export interface Cart {
  cart_id?: string;
  requested_at: string;
  destination: Destination;
  shipping_method: string;
  lines: CartLine[];
}

export const RULES: LeadTimeRule[] = readCsv("edd_lead_time_rules.csv").map((r) => ({
  sku: r.sku!,
  dest_country: r.dest_country!,
  dest_region: r.dest_region!,
  shipping_method: r.shipping_method!,
  ship_from_warehouse: r.ship_from_warehouse!,
  edd_delay_business_days: Number(r.edd_delay_business_days),
  priority: Number(r.priority),
}));

export const PRODUCTS = new Map(
  readCsv("products.csv").map((r) => [r.sku!, r]),
);

export const WAREHOUSES = new Map(
  readCsv("warehouses.csv").map((r) => [r.warehouse_id!, r]),
);

/** Keyed `${sku}|${warehouse_id}`. */
export const INVENTORY = new Map<string, number>(
  readCsv("inventory_snapshot.csv").map((r) => [
    `${r.sku}|${r.warehouse_id}`,
    Number(r.qty_on_hand),
  ]),
);

export const REPLENISHMENT = readCsv("replenishment_schedule.csv").map((r) => ({
  sku: r.sku!,
  warehouse_id: r.warehouse_id!,
  expected_receipt_date: r.expected_receipt_date!,
  qty: Number(r.qty),
  confidence: r.confidence!,
}));

export const CALENDARS = new Map<string, WarehouseCalendar>(
  readCsv("warehouse_calendar.csv").map((r) => [
    r.warehouse_id!,
    r as unknown as WarehouseCalendar,
  ]),
);

/** Keyed by warehouse_id; values are ISO date strings, e.g. '2026-12-25'. */
export const HOLIDAYS = new Map<string, Set<string>>();
for (const row of readCsv("warehouse_holidays.csv")) {
  const set = HOLIDAYS.get(row.warehouse_id!) ?? new Set<string>();
  set.add(row.date!);
  HOLIDAYS.set(row.warehouse_id!, set);
}

export const METHOD_MAP = readCsv("shipping_method_map.csv");

export interface AcceptanceCase {
  case_id: string;
  name: string;
  request: Cart;
  expected_order_edd: string | null;
  open: boolean;
  notes: string;
}

export function loadAcceptanceCases(): AcceptanceCase[] {
  const raw = readFileSync(join(DATA_DIR, "acceptance_cases.json"), "utf8");
  return JSON.parse(raw).cases as AcceptanceCase[];
}
