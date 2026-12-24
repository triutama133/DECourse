-- Marketing: average order value per store, in whole rupiah
SELECT store_id, ROUND(AVG(TRY_CAST(REPLACE(REPLACE(SPLIT_PART(total, ',', 1), 'Rp', ''), '.', '') AS BIGINT)))::BIGINT AS average_idr
FROM orders
WHERE status = 'paid'
GROUP BY store_id
ORDER BY store_id;
