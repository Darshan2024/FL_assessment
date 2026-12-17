-- Helios case study — load the CSVs into DuckDB.
-- Run once: duckdb helios.duckdb < load.sql   (or paste into the DuckDB CLI)
CREATE OR REPLACE TABLE shipments               AS SELECT * FROM read_csv_auto('shipments.csv');
CREATE OR REPLACE TABLE products                AS SELECT * FROM read_csv_auto('products.csv');
CREATE OR REPLACE TABLE warehouses              AS SELECT * FROM read_csv_auto('warehouses.csv');
CREATE OR REPLACE TABLE current_edd_assumptions  AS SELECT * FROM read_csv_auto('current_edd_assumptions.csv');
CREATE OR REPLACE TABLE edd_lead_time_rules      AS SELECT * FROM read_csv_auto('edd_lead_time_rules.csv');
CREATE OR REPLACE TABLE inventory_snapshot       AS SELECT * FROM read_csv_auto('inventory_snapshot.csv');
CREATE OR REPLACE TABLE replenishment_schedule   AS SELECT * FROM read_csv_auto('replenishment_schedule.csv');
CREATE OR REPLACE TABLE warehouse_calendar       AS SELECT * FROM read_csv_auto('warehouse_calendar.csv');
CREATE OR REPLACE TABLE warehouse_holidays       AS SELECT * FROM read_csv_auto('warehouse_holidays.csv');
CREATE OR REPLACE TABLE shipping_method_map      AS SELECT * FROM read_csv_auto('shipping_method_map.csv');
CREATE OR REPLACE TABLE shipping_rate_table      AS SELECT * FROM read_csv_auto('shipping_rate_table.csv');
CREATE OR REPLACE TABLE shipping_discount_rules  AS SELECT * FROM read_csv_auto('shipping_discount_rules.csv');
