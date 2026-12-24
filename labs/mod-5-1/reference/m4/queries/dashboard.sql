SELECT day, SUM(revenue_idr)::BIGINT AS revenue_idr
FROM read_parquet('{out}/daily.parquet')
WHERE day > DATE '{today}' - 7
GROUP BY day
ORDER BY day;
