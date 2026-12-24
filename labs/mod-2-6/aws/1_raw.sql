-- Step 4: tell the catalog how to read the raw file. No data is copied: the table points to a folder in S3.
DROP TABLE IF EXISTS orders_raw;
CREATE EXTERNAL TABLE orders_raw (
  order_id STRING, customer_id STRING, order_ts STRING, status STRING, payment_method STRING, total_idr STRING
)
ROW FORMAT DELIMITED FIELDS TERMINATED BY ','
LOCATION 's3://BUCKET/raw/orders/'
TBLPROPERTIES ('skip.header.line.count' = '1');
SELECT COUNT(*) AS raw_rows FROM orders_raw;
