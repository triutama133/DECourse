-- A good night has 5 different reports and no difference. The last 5 calendar days must all be good nights.
WITH nights AS (
    SELECT night, COUNT(DISTINCT report) AS reports, SUM(differences) AS differences
    FROM compare_log
    WHERE night > (SELECT MAX(night) FROM compare_log) - 5
    GROUP BY night
)
SELECT CASE WHEN COUNT(*) FILTER (WHERE reports = 5 AND differences = 0) = 5 THEN 'go' ELSE 'wait' END AS decision
FROM nights;
