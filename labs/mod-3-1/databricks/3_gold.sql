-- Step 5, gold: one row per day, the table a dashboard would read.
CREATE OR REPLACE TABLE workspace.kopiku.daily_revenue AS
SELECT order_date, COUNT(*) AS orders, SUM(total_idr) AS revenue_idr
FROM workspace.kopiku.orders
-- TODO 5: cancelled and refunded orders are not revenue. Leave them out with a WHERE line here.
GROUP BY order_date;
