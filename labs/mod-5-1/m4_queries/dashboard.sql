-- The dashboard on the wall: revenue per day, the last 7 days. Runs every 15 minutes.
SELECT sold_at::DATE AS day, SUM(total_idr)::BIGINT AS revenue_idr
FROM read_parquet('{raw}')
WHERE sold_at::DATE > DATE '{today}' - 7
GROUP BY day
ORDER BY day;
