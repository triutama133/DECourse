-- TODO rule 2: this is still the old SQLite report. Try it in DuckDB and compare every number
-- Average basket per store in whole rupiah, and the share of each store in the total revenue, in whole percent
SELECT store_id, SUM(total_idr) / COUNT(*) AS average_idr, SUM(total_idr) * 100 / (SELECT SUM(total_idr) FROM sales) AS percent
FROM sales
GROUP BY store_id
ORDER BY store_id;
