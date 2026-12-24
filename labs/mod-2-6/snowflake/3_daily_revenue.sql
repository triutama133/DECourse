-- Step 5: one row per day, the table a dashboard would read.
USE WAREHOUSE kopiku_wh;
CREATE OR REPLACE TABLE kopiku.public.daily_revenue AS
SELECT order_date, COUNT(*) AS orders, SUM(total_idr) AS revenue_idr
FROM kopiku.public.orders
-- TODO 4: cancelled and refunded orders are not revenue. Leave them out with a WHERE line here.
GROUP BY order_date;
