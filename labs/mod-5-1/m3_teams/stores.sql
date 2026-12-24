-- Store team: number of orders and the largest order per store
SELECT store_id, COUNT(*) AS orders, MAX(TRY_CAST(REPLACE(REPLACE(SPLIT_PART(total, ',', 1), 'Rp', ''), '.', '') AS BIGINT)) AS largest_idr
FROM orders
GROUP BY store_id
ORDER BY store_id;
