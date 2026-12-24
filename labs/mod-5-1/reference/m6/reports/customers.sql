-- The empty customer_id is counted as one customer, as before. The month is the month in UTC, as before.
SELECT strftime(sold_at, '%Y-%m') AS month, COUNT(DISTINCT customer_id) AS customers
FROM sales
GROUP BY month
ORDER BY month;
