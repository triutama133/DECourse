SELECT date_trunc('month', day)::DATE AS month, payment, SUM(revenue_idr)::BIGINT AS revenue_idr
FROM read_parquet('{out}/daily.parquet')
GROUP BY month, payment
ORDER BY month, payment;
