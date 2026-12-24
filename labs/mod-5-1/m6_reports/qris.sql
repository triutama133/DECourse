-- All payments by QRIS. The cash registers write it in different ways: QRIS, qris, Qris-static
SELECT COUNT(*) AS payments, SUM(total_idr) AS revenue_idr
FROM sales
WHERE payment LIKE 'qris%';
