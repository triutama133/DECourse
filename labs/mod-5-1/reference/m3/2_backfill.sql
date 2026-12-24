-- Step 2, backfill: fill the new column for the rows that do not have it yet. Rows of the new program already have a number: leave them alone.
UPDATE orders
SET total_idr = TRY_CAST(REPLACE(REPLACE(SPLIT_PART(total, ',', 1), 'Rp', ''), '.', '') AS BIGINT)
WHERE total_idr IS NULL;
