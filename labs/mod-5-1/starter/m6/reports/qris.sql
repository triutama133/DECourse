-- TODO rule 2: this is still the old SQLite report. Try it in DuckDB and compare every number
-- All payments by QRIS. The cash registers write it in different ways: QRIS, qris, Qris-static
SELECT COUNT(*) AS payments, SUM(total_idr) AS revenue_idr
FROM sales
WHERE payment LIKE 'qris%';
