-- Step 2: a warehouse (the computer), a database (the folder for tables) and a stage (the folder for files).
-- The smallest size, asleep after 60 seconds without work, and no query may run longer than 10 minutes.
-- Keep the WAREHOUSE_TYPE line: without it a new account can make an ADAPTIVE warehouse, which ignores size and sleep.
CREATE WAREHOUSE IF NOT EXISTS kopiku_wh
  WAREHOUSE_TYPE = 'STANDARD'
  WAREHOUSE_SIZE = 'XSMALL' AUTO_SUSPEND = 60 AUTO_RESUME = TRUE
  INITIALLY_SUSPENDED = TRUE STATEMENT_TIMEOUT_IN_SECONDS = 600;
CREATE DATABASE IF NOT EXISTS kopiku;
CREATE STAGE IF NOT EXISTS kopiku.public.landing;
