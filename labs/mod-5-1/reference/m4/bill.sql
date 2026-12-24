-- One row per query. The two tables are counted separately and then joined: a direct join would multiply the runs by the views.
WITH cost AS (
    SELECT query, COUNT(*) AS runs, ROUND(SUM(bytes_read) / 1e12 * 6, 2) AS usd FROM runs GROUP BY query
), seen AS (
    SELECT query, MAX(viewed_at) AS last_viewed FROM views GROUP BY query
)
SELECT cost.query, cost.runs, cost.usd, seen.last_viewed
FROM cost LEFT JOIN seen ON seen.query = cost.query
ORDER BY cost.usd DESC;
