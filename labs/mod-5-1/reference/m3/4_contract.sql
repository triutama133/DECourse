-- Step 4, contract: remove the old column. The only step that cannot be undone, so it runs only after 3_ready.sql gives no rows.
ALTER TABLE orders DROP COLUMN IF EXISTS total;
