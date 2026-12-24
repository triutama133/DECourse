-- The first five cities of the alphabet, for the printed list. New stores have no city yet
SELECT stores.city, COUNT(DISTINCT stores.store_id) AS stores, SUM(sales.total_idr) AS revenue_idr
FROM stores JOIN sales ON sales.store_id = stores.store_id
GROUP BY stores.city
ORDER BY stores.city
LIMIT 5;
