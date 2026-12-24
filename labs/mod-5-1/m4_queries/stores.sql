-- Store team: the ten best stores of the last 30 days. Runs every hour.
SELECT store_id, SUM(total_idr)::BIGINT AS revenue_idr
FROM read_parquet('{raw}')
WHERE sold_at::DATE > DATE '{today}' - 30
GROUP BY store_id
ORDER BY revenue_idr DESC, store_id
LIMIT 10;
