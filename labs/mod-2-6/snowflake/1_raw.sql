-- Step 3: the raw file as a table. Every column stays text: keep it raw first, clean it later.
USE WAREHOUSE kopiku_wh;
CREATE OR REPLACE TABLE kopiku.public.orders_raw (
  order_id STRING, customer_id STRING, order_ts STRING, status STRING, payment_method STRING, total_idr STRING
);
COPY INTO kopiku.public.orders_raw FROM @kopiku.public.landing/orders.csv
  FILE_FORMAT = (TYPE = CSV SKIP_HEADER = 1);
-- The same command again: Snowflake remembers which files it has loaded, so nothing is loaded twice.
COPY INTO kopiku.public.orders_raw FROM @kopiku.public.landing/orders.csv
  FILE_FORMAT = (TYPE = CSV SKIP_HEADER = 1);
