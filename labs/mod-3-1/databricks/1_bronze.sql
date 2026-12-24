-- Step 3, bronze: the raw file as a table. Every column stays text: keep it raw first, clean it later.
CREATE OR REPLACE TABLE workspace.kopiku.orders_raw AS
SELECT order_id, customer_id, order_ts, status, payment_method, total_idr
FROM read_files(
  '/Volumes/workspace/kopiku/landing/orders.csv',
  format => 'csv',
  header => true,
  schema => 'order_id STRING, customer_id STRING, order_ts STRING, status STRING, payment_method STRING, total_idr STRING'
);
