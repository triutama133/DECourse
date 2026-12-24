-- Step 5, gold: one row per day, the table a dashboard would read.
CREATE OR REPLACE TABLE workspace.kopiku.daily_revenue AS
SELECT order_date, COUNT(*) AS orders, SUM(total_idr) AS revenue_idr
FROM workspace.kopiku.orders
WHERE status NOT IN ('cancelled', 'refunded')
GROUP BY order_date;
