-- Report for the campaign of last autumn. Runs every hour.
SELECT *
FROM read_parquet('{raw}')
WHERE payment = 'qris' AND total_idr >= 200000
ORDER BY sale_id;
