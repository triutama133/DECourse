-- Step 4: clean orders. One possible solution (try first!).
USE WAREHOUSE kopiku_wh;
CREATE OR REPLACE TABLE kopiku.public.orders AS
WITH typed AS (
  SELECT
    order_id::NUMBER AS order_id,
    customer_id::NUMBER AS customer_id,
    CASE WHEN order_ts LIKE '%/%'                       -- a slash means day/month/year
         THEN TRY_TO_TIMESTAMP(order_ts, 'DD/MM/YYYY HH24:MI')
         ELSE TRY_TO_TIMESTAMP(order_ts, 'YYYY-MM-DD"T"HH24:MI:SS') END AS ordered_at,
    LOWER(TRIM(status)) AS status,
    payment_method,
    TRY_TO_NUMBER(REGEXP_REPLACE(total_idr, '(Rp|[ .])', '')) AS total_idr
  FROM kopiku.public.orders_raw
)
SELECT order_id, customer_id, ordered_at::DATE AS order_date, status, payment_method, total_idr
FROM typed
WHERE total_idr > 0 AND ordered_at IS NOT NULL
QUALIFY ROW_NUMBER() OVER (PARTITION BY order_id ORDER BY ordered_at) = 1;
