-- Marketing: average order value per store, in whole rupiah
SELECT store_id, ROUND(AVG(total_idr))::BIGINT AS average_idr
FROM orders
WHERE status = 'paid'
GROUP BY store_id
ORDER BY store_id;
