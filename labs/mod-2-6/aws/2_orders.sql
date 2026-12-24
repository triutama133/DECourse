-- Step 5: clean orders, as an Iceberg table (Module 2.2). It runs as it is, but four TODOs are missing.
DROP TABLE IF EXISTS orders;
CREATE TABLE orders
WITH (table_type = 'ICEBERG', is_external = false, location = 's3://BUCKET/clean/orders/', format = 'PARQUET')
-- TODO 1: one folder per day. Inside the brackets above, add:  , partitioning = ARRAY['order_date']
AS
WITH typed AS (
  SELECT
    CAST(order_id AS BIGINT) AS order_id,
    CAST(customer_id AS BIGINT) AS customer_id,
    CASE WHEN order_ts LIKE '%/%'                       -- a slash means day/month/year
         THEN TRY(date_parse(order_ts, '%d/%m/%Y %H:%i'))
         ELSE TRY(date_parse(order_ts, '%Y-%m-%dT%H:%i:%s')) END AS ordered_at,
    status,            -- TODO 2: lower case, no spaces around it (LOWER, TRIM)
    payment_method,
    TRY_CAST(total_idr AS BIGINT) AS total_idr   -- TODO 3: "Rp 1.250.000" becomes NULL here. Remove "Rp", spaces and
                                                 --         dots first: REGEXP_REPLACE(total_idr, '(Rp|[ .])', '')
  FROM orders_raw
),
numbered AS (
  SELECT *, ROW_NUMBER() OVER (PARTITION BY order_id ORDER BY ordered_at) AS n
  FROM typed
  WHERE total_idr > 0 AND ordered_at IS NOT NULL
)
SELECT order_id, customer_id, CAST(ordered_at AS DATE) AS order_date, status, payment_method, total_idr
FROM numbered
-- TODO 4: keep one row per order. The rows of one order are numbered 1, 2, ... in the column n: keep the first (WHERE)
;
