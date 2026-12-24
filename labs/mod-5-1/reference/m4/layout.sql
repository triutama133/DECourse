-- 1. A small table with one row per day, store and payment method: enough for the dashboard, the store team and finance.
COPY (
    SELECT sold_at::DATE AS day, store_id, payment, SUM(total_idr)::BIGINT AS revenue_idr
    FROM read_parquet('{raw}')
    GROUP BY ALL
    ORDER BY day, store_id, payment
) TO '{out}/daily.parquet' (FORMAT parquet);

-- 2. The sales sorted by customer, in small row groups: one customer is then in one or two groups, and the rest is skipped.
COPY (
    SELECT customer_id, sale_id, sold_at, store_id, total_idr
    FROM read_parquet('{raw}')
    ORDER BY customer_id, sold_at, sale_id
) TO '{out}/by_customer.parquet' (FORMAT parquet, ROW_GROUP_SIZE 10000);
