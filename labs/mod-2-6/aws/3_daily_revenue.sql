-- Step 6: one row per day, the table a dashboard would read.
DROP TABLE IF EXISTS daily_revenue;
CREATE TABLE daily_revenue
WITH (table_type = 'ICEBERG', is_external = false, location = 's3://BUCKET/clean/daily_revenue/', format = 'PARQUET')
AS
SELECT order_date, COUNT(*) AS orders, SUM(total_idr) AS revenue_idr
FROM orders
-- TODO 5: cancelled and refunded orders are not revenue. Leave them out with a WHERE line here.
GROUP BY order_date;
