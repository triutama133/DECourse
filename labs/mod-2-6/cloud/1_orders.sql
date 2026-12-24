-- Step 3: build a clean, partitioned table from the raw one.
-- Run it:  bq query --use_legacy_sql=false < labs/mod-2-6/cloud/1_orders.sql
--
-- The same cleaning rules as Lab 0.2, now in the warehouse:
--   * one row per order_id
--   * "Rp 1.250.000" becomes 1250000, and totals that are not above 0 are dropped
--   * read both time formats: 2026-01-28T14:59:19 and 31/01/2026 14:03
--   * status in lower case, without spaces
--
-- BigQuery refuses to change how an existing table is partitioned, so start by dropping the old one.
DROP TABLE IF EXISTS kopiku.orders;

-- TODO 1: split the table by day: add the line  PARTITION BY order_date  between the next two lines.
CREATE OR REPLACE TABLE kopiku.orders
AS
WITH typed AS (
  SELECT
    CAST(order_id AS INT64) AS order_id,
    CAST(customer_id AS INT64) AS customer_id,
    IF(STRPOS(order_ts, '/') > 0,                      -- a slash means day/month/year
       SAFE.PARSE_DATETIME('%d/%m/%Y %H:%M', order_ts),
       SAFE.PARSE_DATETIME('%Y-%m-%dT%H:%M:%S', order_ts)) AS ordered_at,
    status,                          -- TODO 2: lower case and no spaces around it (LOWER, TRIM)
    payment_method,
    SAFE_CAST(total_idr AS INT64) AS total_idr   -- TODO 3: this turns "Rp 1.250.000" into NULL. Remove "Rp", spaces and
                                                 --         dots first, with REGEXP_REPLACE(total_idr, r'(Rp|\s|\.)', '')
  FROM kopiku.orders_raw
),
one_each AS (
  SELECT *
  FROM typed
  WHERE total_idr > 0 AND ordered_at IS NOT NULL
  -- TODO 4: keep one row per order_id, with QUALIFY ROW_NUMBER() OVER (PARTITION BY order_id ORDER BY ordered_at) = 1
)
SELECT
  order_id, customer_id, status, payment_method, total_idr,
  DATE(ordered_at) AS original_date,
  -- The free sandbox deletes every partition 60 days after ITS OWN date, so January 2026 would disappear at once.
  -- We move all orders forward by the same number of days: the last one (30 January 2026) becomes yesterday.
  DATE_ADD(DATE(ordered_at),
           INTERVAL DATE_DIFF(CURRENT_DATE(), DATE '2026-01-31', DAY) DAY) AS order_date
FROM one_each;
