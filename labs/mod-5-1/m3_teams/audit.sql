-- Audit: orders without a usable total, per status
SELECT status, COUNT(*) AS orders_without_total
FROM orders
WHERE TRY_CAST(REPLACE(REPLACE(SPLIT_PART(total, ',', 1), 'Rp', ''), '.', '') AS BIGINT) IS NULL
GROUP BY status
ORDER BY status;
