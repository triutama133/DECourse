-- Step 5: one row per day. One possible solution (try first!).
USE WAREHOUSE kopiku_wh;
CREATE OR REPLACE TABLE kopiku.public.daily_revenue AS
SELECT order_date, COUNT(*) AS orders, SUM(total_idr) AS revenue_idr
FROM kopiku.public.orders
WHERE status NOT IN ('cancelled', 'refunded')
GROUP BY order_date;
