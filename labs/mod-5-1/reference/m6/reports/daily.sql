SELECT CAST(sold_at + INTERVAL 7 HOUR AS DATE) AS day, COUNT(*) AS orders, SUM(total_idr) AS revenue_idr
FROM sales
GROUP BY day
ORDER BY day;
