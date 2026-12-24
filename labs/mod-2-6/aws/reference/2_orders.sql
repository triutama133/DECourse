-- Step 5: clean orders, as an Iceberg table (Module 2.2). One possible solution (try first!).
DROP TABLE IF EXISTS orders;
CREATE TABLE orders
WITH (table_type = 'ICEBERG', is_external = false, location = 's3://BUCKET/clean/orders/', format = 'PARQUET',
      partitioning = ARRAY['order_date'])
AS
WITH typed AS (
  SELECT
    CAST(order_id AS BIGINT) AS order_id,
    CAST(customer_id AS BIGINT) AS customer_id,
    CASE WHEN order_ts LIKE '%/%'                       -- a slash means day/month/year
         THEN TRY(date_parse(order_ts, '%d/%m/%Y %H:%i'))
         ELSE TRY(date_parse(order_ts, '%Y-%m-%dT%H:%i:%s')) END AS ordered_at,
    LOWER(TRIM(status)) AS status,
    payment_method,
    TRY_CAST(REGEXP_REPLACE(total_idr, '(Rp|[ .])', '') AS BIGINT) AS total_idr
  FROM orders_raw
),
numbered AS (
  SELECT *, ROW_NUMBER() OVER (PARTITION BY order_id ORDER BY ordered_at) AS n
  FROM typed
  WHERE total_idr > 0 AND ordered_at IS NOT NULL
)
SELECT order_id, customer_id, CAST(ordered_at AS DATE) AS order_date, status, payment_method, total_idr
FROM numbered
WHERE n = 1;
