-- Step 6: an accident, and the rescue.
USE WAREHOUSE kopiku_wh;
CREATE OR REPLACE TABLE kopiku.public.orders_test CLONE kopiku.public.orders;   -- a full copy that takes no extra space
DELETE FROM kopiku.public.orders_test;                                          -- play with the copy...
SELECT COUNT(*) AS still_in_orders FROM kopiku.public.orders;                   -- ...the real table is untouched
DROP TABLE kopiku.public.orders;                                                -- the accident
UNDROP TABLE kopiku.public.orders;                                              -- the rescue
SELECT COUNT(*) AS back_again FROM kopiku.public.orders;
