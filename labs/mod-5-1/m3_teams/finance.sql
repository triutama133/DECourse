-- Finance: revenue per month, paid orders only
SELECT date_trunc('month', ordered_at)::DATE AS month, SUM(TRY_CAST(REPLACE(REPLACE(SPLIT_PART(total, ',', 1), 'Rp', ''), '.', '') AS BIGINT)) AS revenue_idr
FROM orders
WHERE status = 'paid'
GROUP BY month
ORDER BY month;
