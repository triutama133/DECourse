-- Step 4: one row per day, the table a dashboard would read.
-- Run it:  bq query --use_legacy_sql=false < labs/mod-2-6/cloud/2_daily_revenue.sql
CREATE OR REPLACE TABLE kopiku.daily_revenue AS
SELECT
  original_date,
  COUNT(*) AS orders,
  SUM(total_idr) AS revenue_idr
FROM kopiku.orders
-- TODO 5: cancelled and refunded orders are not revenue. Leave them out with a WHERE line here.
GROUP BY original_date;
