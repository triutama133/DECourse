-- TODO rule 2: this is still the old SQLite report. Try it in DuckDB and compare every number
-- Different customers per month. A sale without a member card has an empty text as customer_id, and this report has always counted it as one customer
SELECT strftime('%Y-%m', sold_at) AS month, COUNT(DISTINCT customer_id) AS customers
FROM sales
GROUP BY month
ORDER BY month;
