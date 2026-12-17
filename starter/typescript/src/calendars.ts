/**
 * Warehouse calendar arithmetic.
 *
 * Dates are ISO strings ('2026-09-08') throughout — no Date objects in the
 * public surface, because we only ever care about calendar days.
 *
 * Timezone conversion is done for you (`toLocalParts`). The rest of this module
 * is the version that shipped in a hurry — see the TODOs.
 */
import { CALENDARS, HOLIDAYS } from "./data.ts";

export const WEEKDAY_NAMES = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];

/** This one works. Returns the local date and clock time at a warehouse for a
 *  UTC instant like '2026-09-08T21:30:00Z'. */
export function toLocalParts(
  requestedAt: string,
  timezone: string,
): { date: string; hour: number; minute: number } {
  const fmt = new Intl.DateTimeFormat("en-CA", {
    timeZone: timezone,
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
    hour12: false,
  });
  const parts = Object.fromEntries(
    fmt.formatToParts(new Date(requestedAt)).map((p) => [p.type, p.value]),
  );
  return {
    date: `${parts.year}-${parts.month}-${parts.day}`,
    hour: Number(parts.hour) % 24,
    minute: Number(parts.minute),
  };
}

/** 0 = Monday, matching WEEKDAY_NAMES. */
export function weekdayIndex(isoDate: string): number {
  return (new Date(`${isoDate}T00:00:00Z`).getUTCDay() + 6) % 7;
}

export function addCalendarDays(isoDate: string, n: number): string {
  const d = new Date(`${isoDate}T00:00:00Z`);
  d.setUTCDate(d.getUTCDate() + n);
  return d.toISOString().slice(0, 10);
}

/**
 * Which weekday indices this warehouse works.
 *
 * TODO: warehouse_calendar.csv has a `working_days` column, e.g. 'Mon-Fri' or
 * 'Mon-Sat'. This function ignores it and assumes everyone is Mon-Fri.
 */
export function workingWeekdays(warehouseId: string): Set<number> {
  return new Set([0, 1, 2, 3, 4]);
}

/** TODO: warehouse_holidays.csv exists and is not consulted here. */
export function isWorkingDay(warehouseId: string, isoDate: string): boolean {
  return workingWeekdays(warehouseId).has(weekdayIndex(isoDate));
}

/** Roll forward to the next day this warehouse is open (inclusive). */
export function nextWorkingDay(warehouseId: string, isoDate: string): string {
  let day = isoDate;
  while (!isWorkingDay(warehouseId, day)) day = addCalendarDays(day, 1);
  return day;
}

/**
 * Add `n` business days.
 *
 * TODO: this adds calendar days. The rules table column is named
 * `edd_delay_business_days`.
 */
export function addBusinessDays(
  warehouseId: string,
  start: string,
  n: number,
): string {
  return addCalendarDays(start, n);
}

/**
 * The date the warehouse can first pick this order.
 *
 * TODO: warehouse_calendar.csv has a `cutoff_local_time`. Orders placed at or
 * after the cutoff cannot be picked that day. This ignores the cutoff and the
 * local timezone entirely — it just takes the UTC date.
 */
export function pickDate(warehouseId: string, requestedAt: string): string {
  return requestedAt.slice(0, 10);
}
