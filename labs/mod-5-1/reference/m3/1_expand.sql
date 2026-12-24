-- Step 1, expand: only ADD. Nothing that works today may notice it.
ALTER TABLE orders ADD COLUMN IF NOT EXISTS total_idr BIGINT;
