-- Step 4: clean orders. The same rules as Lab 0.2, now in Snowflake.
USE WAREHOUSE kopiku_wh;
CREATE OR REPLACE TABLE kopiku.public.orders AS
WITH typed AS (
  SELECT
    order_id::NUMBER AS order_id,
    customer_id::NUMBER AS customer_id,
    CASE WHEN order_ts LIKE '%/%'                       -- a slash means day/month/year
         THEN TRY_TO_TIMESTAMP(order_ts, 'DD/MM/YYYY HH24:MI')
         ELSE TRY_TO_TIMESTAMP(order_ts, 'YYYY-MM-DD"T"HH24:MI:SS') END AS ordered_at,
    status,            -- TODO 1: lower case, no spaces around it (LOWER, TRIM)
    payment_method,
    TRY_TO_NUMBER(total_idr) AS total_idr   -- TODO 2: "Rp 1.250.000" becomes NULL here. Remove "Rp", spaces and
                                            --         dots first: REGEXP_REPLACE(total_idr, '(Rp|[ .])', '')
  FROM kopiku.public.orders_raw
)
SELECT order_id, customer_id, ordered_at::DATE AS order_date, status, payment_method, total_idr
FROM typed
WHERE total_idr > 0 AND ordered_at IS NOT NULL
-- TODO 3: keep one row per order: QUALIFY ROW_NUMBER() OVER (PARTITION BY order_id ORDER BY ordered_at) = 1
;
