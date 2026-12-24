-- Support: orders of one million rupiah or more; support phones these customers
SELECT order_id, store_id, total_idr AS amount_idr
FROM orders
WHERE total_idr >= 1000000
ORDER BY order_id;
