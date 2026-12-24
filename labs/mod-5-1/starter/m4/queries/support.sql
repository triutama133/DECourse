-- Support: a customer is on the phone. Runs about 200 times a day, each time for another customer.
-- The screen shows four columns: sale_id, sold_at, store_id, total_idr, in the order sold_at, sale_id.
SELECT *
FROM read_parquet('{raw}')
WHERE customer_id = {customer}
ORDER BY sold_at, sale_id;
