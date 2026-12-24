-- TODO rule 2: this is still the old SQLite report. Try it in DuckDB and compare every number
-- Revenue per day in Jakarta. sold_at is stored in UTC; Jakarta is 7 hours ahead
SELECT date(sold_at, '+7 hours') AS day, COUNT(*) AS orders, SUM(total_idr) AS revenue_idr
FROM sales
GROUP BY day
ORDER BY day;
