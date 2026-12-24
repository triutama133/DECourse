-- SQLite divides whole numbers without a rest. In DuckDB that is //, and / gives a fraction.
SELECT store_id, SUM(total_idr) // COUNT(*) AS average_idr, SUM(total_idr) * 100 // (SELECT SUM(total_idr) FROM sales) AS percent
FROM sales
GROUP BY store_id
ORDER BY store_id;
