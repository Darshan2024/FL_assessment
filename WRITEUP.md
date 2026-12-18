# Helios Delivery Date Service — write-up

**Result:** all nine closed acceptance cases pass. D1 and D2 have deterministic answers, each with a real assertion. 42 tests pass in total: acceptance, calendar unit tests and service unit tests. Every judgement call is logged with its reasoning in [`decisions.md`](decisions.md).

## Run it

Full steps, with Windows variants and the expected result for each sample cart, are at the top of [`README.md`](README.md#how-to-run-the-submission). In short:

```bash
cd starter/python
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\Activate.ps1
pip install -r requirements.txt
pytest -v                                           # expect: 42 passed
python -m edd.api                                   # PORT=8081 python -m edd.api if 8080 is taken
# in a second terminal, from starter/python:
curl -s localhost:8080/quote --data-binary @demo/D2.json   # also demo/A1, C2, C3, D1
```

## What I changed

I kept the starter's three modules rather than rewriting it, because the boundary the brief asks for was already there:

- **`edd/calendars.py` (calendar only, no rule or stock logic):**
  - working days read from the calendar (WH-CN works Saturdays)
  - warehouse holidays
  - business-day counting
  - pick date: warehouse-local time against the local cutoff (inclusive), rolled to the next working day
- **`edd/service.py`, per line:**
  1. Map the shipping method. A blank or unknown code falls back to Ground with a note instead of raising.
  2. Resolve rules by lowest priority. The rules are indexed once at import, not scanned per request.
  3. Choose a warehouse with stock awareness.
  4. Count the delay on that warehouse's calendar.

  **Per order:** the slowest line's date ("wait and consolidate").
- **Stock:**
  - *On hand* means the snapshot quantity.
  - *Available* means on hand plus receipts due on or before the pick date.
  - If available stock doesn't cover the line, the clock starts at the first receipt that covers it.
- **No rule:** global 14-business-day delay, from a warehouse that can actually supply the line. Ranked by: available stock, then same region, then earliest date (C1 → WH-DE, because WH-UK has no stock).
- **Data checks at startup:** the API prints rule ties, SKUs without rules and unmapped shipping methods. They are listed once at startup for whoever maintains the hand-loaded table, rather than discovered at checkout.
- **Hardening:** an unknown SKU no longer returns a 500 (it is quoted with no date and a note). Malformed requests get a 400. The port is configurable.

## D1 — rules that conflict at the same priority

MAT-003 → GB/EMEA/Ground has three rows at priority 10: WH-UK 6 days, WH-UK 4 days, WH-DE 6 days. It is the only conflict in the table.

**Rule:**
1. Within a warehouse, take the **longest** tied delay. Two rows for one warehouse are two answers to "how long?", so we promise the one we're likelier to keep.
2. Across warehouses, take the **earliest stock-aware date**.
3. Break date ties by **stock on hand** over a pending receipt, then by `warehouse_id`.
4. Name the conflict in the line notes.

**Answer: 2026-09-22 from WH-DE.**
- WH-UK also gives 9/22, but only via an *estimated* receipt.
- Step 1 changes the outcome: without it, the 4-day row would win with 9/18.

**Why not "promise the latest date across all tied rows"?** I considered it seriously, because it's safe no matter where the order ships from. I rejected it for two reasons. First, the acceptance cases already assume the service chooses the ship-from warehouse: C1 sources ACC-012 from WH-DE because WH-UK is empty, so one routing model is used throughout. Second, any wrongly long row or slow restock would control the promise.

**The trade-off:** this rule depends on the ERP honouring the warehouse we choose. I'd send `ship_from_warehouse` with the order and confirm with Helios that it's followed. That is my main open question.

## D2 — backordered, no scheduled receipt

MAT-007 is out of stock everywhere, with nothing inbound.

**I return no firm date**, at the line or the order level, because any date would be invented. The history shows why this matters: under today's fixed lead times, **100% of backordered printer and material lines and 97% of accessory lines arrived after their promised date.**

"No date" on its own gives the customer nothing to plan with, though. So the line also carries a clearly labelled **`indicative_delivery_date`**:
- the pick date, plus the 90th-percentile backorder lag for the category from `shipments.csv` (Printer 39 days, Material 17, Accessory 13, calendar days from order to ship)
- plus the rule delay

For D2 that gives **about 2026-09-28**. The customer sees: *"Currently out of stock. Usually ships within about 3 weeks. We'll email you a confirmed delivery date as soon as restock is scheduled."* The order can still be placed (Helios allows backorders).

**Caveat:** past backorders presumably had restock coming, so for a SKU with nothing scheduled the estimate may be optimistic. That's why it is never a promise. The real fix is operational: an out-of-stock SKU with no inbound receipt should alert supply planning.

## Where this lives on Shopify

**A hosted service, not the theme or a Shopify Function:**
- **Not the theme:** it can't hold rules or stock.
- **Not a Function:** Functions are built for fast, small decisions on data Shopify passes them. Network access exists only for a few Function APIs, mostly on enterprise plans and enabled by Shopify, and not for delivery customization. A rules engine with calendars and stock belongs in its own service.

The storefront calls the service:
- on the product page, through an app proxy
- at checkout, through a checkout UI extension with `network_access` enabled. Shipping-step extensions need Shopify Plus; on other plans, show the date on the product page and in the confirmation instead.

A delivery-customization Function could still rename or reorder shipping options, using a date stored ahead of time in a cart attribute, since it can't call the service itself.

**Caching follows how fast each input changes:**
- **Rules, calendars, holidays and the method map** change when someone publishes them. Hold them in memory and reload them as a versioned snapshot.
- **Stock and receipts** are volatile. Use a short cache, or better, have ERP events invalidate it.
- **Product-page quotes** can be cached per SKU, destination and method for a few minutes.
- **Checkout** recomputes.

**If the service is down or slow** (I'd set a budget of about 300 ms), checkout must not block. Fall back to a conservative, category-level message ("usually delivered in X–Y business days", from history), and send the firm date in the confirmation email once the service is back.

## What Helios should know about the data

- **Backorder promises are systematically wrong:** about 100% are late. The fix is starting the clock at the inbound receipt, which this service now does.
- **One rule conflict** (MAT-003 → GB Ground). Separately, **ACC-012 has no rules at all**.
- **`economy` (new for launch) and `will-call` have no mapping.**
  - `economy` falls back to Ground, which matches what C4 expects.
  - `will-call` needs a pickup-location field before it can promise a pickup date.
- **The stock snapshot (8/24) is three weeks older than some order dates.** Receipts that landed in between are counted, but a live inventory feed is needed.
- **Historical ship dates predate the published calendars** (they are carrier scan dates), so they agree only roughly with calendar-based dates.
- **The rules look padded compared with history:** MAT-003 to EMEA from WH-UK arrives in about 3–4 calendar days against a 6-business-day rule. There is room to calibrate.

## With another few hours

1. **Confirm the routing question.** Then send `ship_from_warehouse` downstream, or switch D1 to "latest date across tied rows" if the ERP routes on its own.
2. **Add a buffer for `estimated` receipts**, which today count the same as `confirmed` ones.
3. **Calibrate delays against `shipments.csv`** per route, and recompute the D2 lag figures automatically instead of keeping them as constants.
4. **Use a per-region fallback delay** instead of a global 14 days, which ignores distance.
5. **Split shipments**, as an option to "wait and consolidate" when one line is far behind the others.
6. **Small gaps:**
   - a cart with no `destination` and no lines returns an empty quote rather than a 400
   - `choose_warehouse` is tested through the acceptance cases, not directly
