-- Support: orders of one million rupiah or more; support phones these customers
SELECT order_id, store_id, TRY_CAST(REPLACE(REPLACE(SPLIT_PART(total, ',', 1), 'Rp', ''), '.', '') AS BIGINT) AS amount_idr
FROM orders
WHERE TRY_CAST(REPLACE(REPLACE(SPLIT_PART(total, ',', 1), 'Rp', ''), '.', '') AS BIGINT) >= 1000000
ORDER BY order_id;
