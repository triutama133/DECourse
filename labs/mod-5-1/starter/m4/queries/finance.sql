-- Finance: revenue per month and payment method. Runs every hour; finance opens it on the second or third day of a month.
SELECT date_trunc('month', sold_at)::DATE AS month, payment, SUM(total_idr)::BIGINT AS revenue_idr
FROM read_parquet('{raw}')
GROUP BY month, payment
ORDER BY month, payment;
