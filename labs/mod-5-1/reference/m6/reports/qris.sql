-- LIKE in SQLite does not see the difference between QRIS and qris. In DuckDB that is ILIKE.
SELECT COUNT(*) AS payments, SUM(total_idr) AS revenue_idr
FROM sales
WHERE payment ILIKE 'qris%';
