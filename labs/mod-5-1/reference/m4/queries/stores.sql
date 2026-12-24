SELECT store_id, SUM(revenue_idr)::BIGINT AS revenue_idr
FROM read_parquet('{out}/daily.parquet')
WHERE day > DATE '{today}' - 30
GROUP BY store_id
ORDER BY revenue_idr DESC, store_id
LIMIT 10;
