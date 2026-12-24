-- Step 7: the same question three ways. Look at the bytes scanned: that is what Athena bills.
SELECT COUNT(DISTINCT customer_id) AS customers FROM orders_raw;
SELECT COUNT(DISTINCT customer_id) AS customers FROM orders;
SELECT COUNT(DISTINCT customer_id) AS customers FROM orders WHERE order_date = DATE '2026-01-01';
