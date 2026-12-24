-- SQLite sorts NULL first, DuckDB sorts it last. With LIMIT 5 that changes which rows are in the list.
SELECT stores.city, COUNT(DISTINCT stores.store_id) AS stores, SUM(sales.total_idr) AS revenue_idr
FROM stores JOIN sales ON sales.store_id = stores.store_id
GROUP BY stores.city
ORDER BY stores.city NULLS FIRST
LIMIT 5;
