-- Finance: revenue per month, paid orders only
SELECT date_trunc('month', ordered_at)::DATE AS month, SUM(total_idr) AS revenue_idr
FROM orders
WHERE status = 'paid'
GROUP BY month
ORDER BY month;
