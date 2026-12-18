# Decisions log — Helios Delivery Date Service

Every judgement call made while building this service, in the order it was made.
Each entry records the context, what was decided, why, and what was rejected, so
the reasoning can be argued with.

**Status values:** `Proposed` (not yet agreed) · `Accepted` (agreed and/or implemented) · `Superseded by DEC-xxx`

---

## DEC-001 — Repository setup

- **Status:** Accepted
- **Context:** The data pack arrived as a zip from macOS, with `__MACOSX/` and `.DS_Store` debris, plus the assessment deck.
- **Decision:** One git repo at the data-pack root. Ignore macOS debris, local tooling (`.github/modernize/`), Python/Node build output and the assessment deck (`*.pptx`). The baseline commit is the starter exactly as received.
- **Why:** A clean baseline means every change I make shows up as a reviewable diff. The deck is the interviewer's material, not part of the submission.
- **Alternatives rejected:** Separate repos per starter (no benefit, since only one will be used).

## DEC-002 — Language

- **Status:** Accepted
- **Decision:** Python starter (`starter/python`). The TypeScript starter stays untouched.
- **Why:** The faster language for me, and the starter is stdlib-only (no framework), so there is nothing to learn before fixing the logic.

## DEC-003 — Treat `acceptance_cases.json` semantics as the spec

- **Status:** Accepted
- **Context:** The `semantics` block in `acceptance_cases.json` defines pick date, EDD, backorder, order EDD and fallback warehouse. Hand-checking all nine closed cases against it reproduces every expected date exactly.
- **Decision:** Implement those semantics literally. In particular:
  - Pick date is the warehouse-local date; at or after the local cutoff, or on a non-working day, roll forward to the next working day.
  - The delay is counted in the ship-from warehouse's working days, skipping its holidays.
  - Order EDD is the latest line EDD ("wait and consolidate").
- **Why:** These are the grading semantics, and they match the business reality (warehouses work on local calendars).

## DEC-004 — Stock availability projection

- **Status:** Accepted
- **Context:** The inventory snapshot is dated 2026-08-24. Some scheduled receipts fall between the snapshot and the order date (e.g. MAT-003 at WH-UK on 2026-09-02, while D1 is ordered on 2026-09-14).
- **Decision:** Two terms, used consistently everywhere:
  - **On hand** = `qty_on_hand` from the snapshot only.
  - **Available** on a date = on hand + all scheduled receipts with `expected_receipt_date` on or before that date.

  A line is in stock if **available** covers the quantity at the pick date. Otherwise the clock starts at the first receipt date at which cumulative supply covers the quantity. If no receipt covers it, the warehouse has no supply date.
- **Why:** Ignoring receipts that have already landed would understate stock; counting them is consistent with the C2 semantics.
- **Open point:** `confidence` (`confirmed` vs `estimated`) is not used to change the date; it is surfaced in the line notes. A buffer for estimated receipts is a candidate follow-up.

## DEC-005 — Warehouse choice when no rule exists (C1, C3)

- **Status:** Accepted
- **Decision:** Use the global safe delay of 14 business days. Every warehouse is a candidate. Choose by:
  1. has a date,
  2. **available** stock covers the quantity at the pick date (DEC-004),
  3. same region as the destination,
  4. earliest EDD,
  5. stock **on hand** covers the quantity,
  6. `warehouse_id` (deterministic tiebreak).
- **Why:** The C1 notes ask for a site that can actually cover the line rather than picking on geography alone. Stock ranks above region: a 14-day promise from stock another region holds is firmer than waiting on a restock in the customer's region.
- **Shared logic:** D1 uses the same "choose among candidate warehouses" function, without the region criterion (all of D1's candidates come from rules for that destination).
- **Trade-off:** The 14-day fallback ignores distance, so a cross-region site gets the same delay as a local one. Acceptable for a "safe" fallback; a per-region fallback delay is a follow-up.

## DEC-006 — Unmapped storefront shipping method (C4)

- **Status:** Accepted
- **Decision:** A storefront code with a blank `rules_shipping_method`, or one missing from the map entirely, falls back to `Ground` and records a note. It never raises.
- **Why:** An exception here is a 500 at checkout. Economy is a standard-parcel product, Ground is the closest mapped method, and case C4's expected value assumes Ground. (Ground is *not* always the slowest method in the table — e.g. ACC-003 → GB is 2 days Ground vs 3 Express — so this is not a "most conservative" argument.) The blank mapping needs an owner to fill it in.
- **`will-call` (warehouse pickup):** treated the same way (falls back to Ground) for now. Promising the pick date would need a pickup location from the storefront, which the payload doesn't carry. Noted as a follow-up for Helios.

## DEC-007 — Keep the starter's module structure

- **Status:** Accepted
- **Decision:** Keep `calendars.py` (calendar arithmetic), `service.py` (rule resolution, stock, warehouse choice, order assembly) and `data.py` (loading). No new `rules.py` or `stock.py`.
- **Why:** The calendar logic is already separate from rule resolution, which is what the brief asks for. This is the smallest diff for a reviewer.

## D1 — Conflicting rules at the same priority

- **Status:** Accepted
- **Context:** The only conflict in the table: MAT-003 → GB/EMEA/Ground has three rows at priority 10 — WH-UK 6 days, WH-UK 4 days, WH-DE 6 days. There is no tiebreak column.
- **Decision ("choose the best warehouse"):**
  0. Keep only the matching rows with the lowest priority number. A single row means no conflict. (This is also how the PRN-001 Express override at priority 1 wins.)
  1. **Same warehouse, different delays → take that warehouse's longest delay.** Two rows for one warehouse are two answers to one question ("how long?"), and we can't tell which is right, so we promise the one we are likelier to keep.
  2. **For each remaining warehouse, compute a stock-aware EDD:** pick date (local cutoff and calendar) → supply start per DEC-004 → plus the delay in that warehouse's business days.
  3. **Choose the warehouse by:** (a) has a date, (b) earliest EDD, (c) quantity covered by stock **on hand** rather than by a pending receipt, (d) `warehouse_id`, an arbitrary but deterministic last resort.
  4. If no warehouse has a date, the line falls through to D2.
  5. **Flag the conflict:** the line notes name it (e.g. "3 rules tie at priority 10 for MAT-003/GB/EMEA/Ground; chose WH-DE"), and the service lists every tied rule once at startup so the table's owner can fix it.
- **Worked result for D1:** the order is at 2026-09-14 09:00 UTC (10:00 London, 11:00 Berlin; both before the 15:00 cutoff), so the pick date is Mon 2026-09-14 at both sites.

  | | WH-UK | WH-DE |
  |---|---|---|
  | Delay after step 1 | max(6, 4) = 6 | 6 |
  | On hand (8/24) | 0 | 60 |
  | Available on 9/14 | 120 (estimated receipt on 9/2) | 60 |
  | EDD | 2026-09-22 | 2026-09-22 |
  | Covered by stock on hand | No | Yes |

  **Answer: 2026-09-22 from WH-DE.** Step 1 matters: without it, the 4-day UK row would give 9/18 and WH-UK would win.
- **Why this over the "latest date across all tied rows" alternative:** the acceptance cases already assume the service chooses the ship-from warehouse (C1 sources ACC-012 from WH-DE because WH-UK is out of stock). This approach uses that same routing model, so the service is consistent. It also stays accurate across warehouses, and cautious only where the conflict is genuinely about duration. The same "choose among candidate warehouses" logic serves both D1 and C1 (DEC-005).
- **Trade-offs accepted:**
  1. **Routing must be honoured.** If the ERP ships from a different warehouse than the one we chose, the promise is not based on that warehouse. Mitigation: pass `ship_from_warehouse` to the ERP with the order, and confirm with Helios that it is followed. *(Open question for Helios.)*
  2. **An optimistic typo can win.** A wrongly short row at another warehouse (e.g. 0 days) would be chosen. The conflict flag makes this visible but does not block it.
  3. **Step 1 may over-pad.** History shows MAT-003 to EMEA from WH-UK arriving in about 3–4 calendar days, which suggests the 4-day row may be the correct one. We accept a later promise in exchange for fewer broken ones.
  4. **Estimated receipts count fully when computing dates**; they only lose at tiebreak (c). An estimated receipt that slips makes the promise late.
  5. **The snapshot is three weeks old.** On-hand stock is as of 8/24. This applies to every case; a live inventory feed is the fix.
- **Alternatives rejected:**
  - **First matching row in the CSV:** the promise depends on row order in a hand-edited file, so re-sorting it would change customer promises.
  - **Shortest delay:** optimistic, which is the failure mode the business is trying to fix.
  - **Latest date across all tied rows** ("safe whichever row is right"): safe if routing is unknown, but it contradicts the routing model C1 relies on, and it is hijacked by any wrongly long row or slow restock.

## D2 — Backordered with no scheduled receipt

- **Status:** Accepted
- **Context:** MAT-007 is out of stock at every warehouse, and no receipt is scheduled anywhere. Order history shows today's fixed lead times are broken for backorders: 100% of backordered printer and material lines, and 97% of accessory lines, arrived after the promised date.
- **Decision (option C: no promise, plus an indicative date):**
  - **No firm promise.** The line's `estimated_delivery_date` is `None` and `stock_state` is `backordered`. `source` stays `rule`, because a rule did resolve; it is the supply date that is missing. The order-level `order_edd` is also `None`, because an order containing that line can't be promised. The order can still be placed (Helios allows backorders).
  - **An indicative date, clearly labelled as an estimate:** the pick date + the 90th-percentile backorder lag for the product's category (order → ship, calendar days, from `shipments.csv`), then + the rule's delay in that warehouse's business days.

    | Category | Backorder lag, median | 90th percentile (used) | Max | Lines |
    |---|---|---|---|---|
    | Printer | 31 | 39 | 46 | 333 |
    | Material | 12 | 17 | 25 | 277 |
    | Accessory | 9 | 13 | 14 | 62 |

    Category level is used because MAT-007 → APAC has only 2 historical backorders.
  - **Customer message** (in the line notes): "Currently out of stock. Usually ships within about 3 weeks. We'll email you a confirmed delivery date as soon as restock is scheduled."
  - **When stock is scheduled,** the line is quoted normally, so the "confirmed date" email comes from the same service.
- **Indicative result for D2 (worked by hand; confirmed by the implementation and the D2 test):** pick date Fri 2026-09-04 at WH-CN (10:30 Shanghai, before the 11:00 cutoff), + 17 days = 2026-09-21, + 6 WH-CN business days = **about 2026-09-28**.
- **Why:** any firm date would be invented, and false promises are the problem this service exists to fix. A plain "no date" is honest but gives the customer nothing to plan with. The indicative date is backed by data and labelled as an estimate, so it informs without becoming a promise.
- **Trade-offs accepted:**
  - **History may understate the wait.** Past backorders presumably had restock coming; a SKU with nothing scheduled may be discontinued or have a supplier problem.
  - **The lag figures are a static snapshot** of Nov 2024 – Apr 2026 history, and need periodic recalculation.
  - **The lag (order → ship) partly overlaps the rule delay (pick → delivery)**, so the indicative date leans late. That is the right direction for an estimate.
- **Operational recommendation for Helios:** an out-of-stock SKU with no scheduled receipt should raise a supply-planning alert. D2 is a data gap more than a code problem.
- **Alternatives rejected:**
  - **(A) No date at all:** honest, but unhelpful, and risks conversion.
  - **(B) The historical estimate as a firm promise:** repeats today's mistake of a guess presented as a guarantee.
