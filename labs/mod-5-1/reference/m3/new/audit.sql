-- Audit: orders without a usable total, per status
SELECT status, COUNT(*) AS orders_without_total
FROM orders
WHERE total_idr IS NULL
GROUP BY status
ORDER BY status;
