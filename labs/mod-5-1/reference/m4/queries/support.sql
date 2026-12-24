SELECT sale_id, sold_at, store_id, total_idr
FROM read_parquet('{out}/by_customer.parquet')
WHERE customer_id = {customer}
ORDER BY sold_at, sale_id;
