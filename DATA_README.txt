Helios Instruments — Digital Systems Engineer Case Study Data Pack
=================================================================
All data is fictional and synthetic. Nothing here reflects a real business.

"Today" for this exercise is 2026-08-25. The inventory snapshot is as of
2026-08-24. Treat any date on or after 2026-08-25 as the future.

--------------------------------------------------------------------------------
WHAT THE SERVICE NEEDS AT RUNTIME (the inputs your code will read)
--------------------------------------------------------------------------------
edd_lead_time_rules.csv     The lead-time table that is CSV-imported by hand into
                            today's Delivery Date Service. 467 rows.
                              sku, dest_country, dest_region, shipping_method,
                              ship_from_warehouse, edd_delay_business_days, priority
                            Lower priority number wins. Notes, all real:
                              - Not every sku/destination/method combination has a
                                rule. Today's service falls back to a global safe
                                delay of 14 business days.
                              - A small number of rows carry manual priority
                                overrides.
                              - At least one set of rows conflicts at the same
                                priority. There is no tiebreak column.

inventory_snapshot.csv      sku, warehouse_id, qty_on_hand, as_of_date
                            Stock position per warehouse. qty_on_hand of 0 means
                            an order for that sku from that warehouse is a
                            backorder.

replenishment_schedule.csv  sku, warehouse_id, expected_receipt_date, qty,
                            confidence ('confirmed' or 'estimated')
                            Inbound stock. Coverage is not complete — some
                            out-of-stock items have no scheduled receipt.

warehouse_calendar.csv      warehouse_id, timezone, cutoff_local_time,
                            working_days, notes
                            Orders placed after the local cutoff are picked the
                            following working day. Working days are not the same
                            at every site. These calendars were published as part of the
                            replatform programme in mid-2026. Historical ship
                            dates predate them and reflect carrier scan dates,
                            so shipments.csv will not always agree with them.

warehouse_holidays.csv      warehouse_id, date, holiday_name
                            Site closures through Feb 2027. They do not line up
                            across regions.

shipping_method_map.csv     storefront_code, storefront_label,
                            rules_shipping_method, historical_shipping_method
                            The storefront, the rules table, and the historical
                            data each use a different vocabulary for shipping
                            methods. This map is what Helios has today; it is
                            incomplete.

warehouses.csv              warehouse_id, location, region
products.csv                sku, product_name, category, ships_as, weight_kg
current_edd_assumptions.csv The single global lead time per category used today

sample_carts.json           Four representative request payloads from the
                            storefront, including the field shapes for
                            destination and line items.

--------------------------------------------------------------------------------
HISTORICAL DATA (optional — for calibrating or defending your numbers)
--------------------------------------------------------------------------------
shipments.csv               One row per order line, ~3,600 rows, Nov 2024 –
                            Apr 2026. Includes what was promised to the customer
                            and what actually happened, so you can measure how
                            accurate today's promise is.
                              order_id, line_no        Order and line identifiers
                              order_date               Date the order was placed
                              sku, quantity            Product and how many
                              customer_region          AMER-East, AMER-West, EMEA, APAC
                              ship_from_warehouse      Warehouse that actually shipped it
                              shipping_method, carrier How it shipped
                              was_backordered          1 if out of stock at order time
                              promised_delivery_date   Date shown to the customer
                              actual_ship_date         When it left the warehouse
                              actual_delivery_date     When it arrived

--------------------------------------------------------------------------------
CONTEXT ONLY (not needed to compute a delivery date)
--------------------------------------------------------------------------------
shipping_rate_table.csv     Manually maintained table rates in the third-party
                            rates app. Included so you can see the neighbouring
                            problem; you do not need to price anything.
shipping_discount_rules.csv Free-shipping, markup and surcharge rules. Same.

--------------------------------------------------------------------------------
IF YOU WANT SQL
--------------------------------------------------------------------------------
DuckDB (https://duckdb.org) is the easy path — no server, `pip install duckdb`
or download the CLI.
  1. Build it from the CSVs:  duckdb helios.duckdb < load.sql
  2. Or query the CSVs directly:  SELECT * FROM 'shipments.csv';

Dates load as native DATE types, so date math is simple:
  SELECT AVG(actual_delivery_date - promised_delivery_date) FROM shipments;
  SELECT DATE_DIFF('day', order_date, actual_ship_date) FROM shipments;

SQL is optional for this exercise. The deliverable is a working service.
