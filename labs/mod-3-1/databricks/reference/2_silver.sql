-- Step 4, silver: clean orders. The same rules as Lab 0.2, now on Spark in the cloud.
CREATE OR REPLACE TABLE workspace.kopiku.orders
CLUSTER BY (order_date)
AS
WITH typed AS (
  SELECT
    CAST(order_id AS BIGINT) AS order_id,
    CAST(customer_id AS BIGINT) AS customer_id,
    CASE WHEN order_ts LIKE '%/%'                       -- a slash means day/month/year
         THEN try_to_timestamp(order_ts, 'dd/MM/yyyy HH:mm')
         ELSE try_to_timestamp(order_ts, "yyyy-MM-dd'T'HH:mm:ss") END AS ordered_at,
    LOWER(TRIM(status)) AS status,
    payment_method,
    TRY_CAST(REGEXP_REPLACE(total_idr, '(Rp|[ .])', '') AS BIGINT) AS total_idr
  FROM workspace.kopiku.orders_raw
)
SELECT order_id, customer_id, DATE(ordered_at) AS order_date, status, payment_method, total_idr
FROM typed
WHERE total_idr > 0 AND ordered_at IS NOT NULL
QUALIFY ROW_NUMBER() OVER (PARTITION BY order_id ORDER BY ordered_at) = 1;
