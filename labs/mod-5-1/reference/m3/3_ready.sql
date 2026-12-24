-- Step 3, ready? One row for every reason to wait. No rows means: the old column can go.
WITH parsed AS (
    SELECT order_id, total_idr, TRY_CAST(REPLACE(REPLACE(SPLIT_PART(total, ',', 1), 'Rp', ''), '.', '') AS BIGINT) AS from_text
    FROM orders
)
SELECT DISTINCT 'old query' AS reason, team AS detail
FROM query_log
WHERE ran_at > (SELECT MAX(ran_at) FROM query_log) - INTERVAL 7 DAY
  AND (regexp_matches(lower(query_text), '\btotal\b') OR regexp_matches(lower(query_text), 'select\s+\*'))
UNION ALL
SELECT 'not converted', order_id::VARCHAR FROM parsed WHERE total_idr IS NULL AND from_text IS NOT NULL
UNION ALL
SELECT 'different', order_id::VARCHAR FROM parsed WHERE total_idr <> from_text
ORDER BY 1, 2;
