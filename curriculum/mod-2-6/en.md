---
title: Cloud Data Warehouses: How Snowflake, BigQuery and Redshift Work
duration: 2 weeks
summary: Understand what happens inside a cloud data warehouse: columnar storage cut into micro-partitions with statistics, parallel compute, distribution and joins, scan-based and time-based pricing, bulk loading, caching and concurrency. You model each mechanism in plain Python and measure how layout changes the work a query does.
why: Every job post says Snowflake, BigQuery or Redshift, and every bootcamp shows one in a click-through demo. Without the mechanism you cannot explain why one query costs ten times another, how to lay out a table, or how to load data correctly.
---

## @outcomes
- Explain what a cloud data warehouse is, and how it differs from an operational database and from a lakehouse
- Explain micro-partitions, zone maps, partition pruning and clustering, and measure how layout changes the amount of data a query reads
- Explain MPP parallelism, distribution styles and why a co-located join moves no data
- Estimate and reduce the cost of a query under scan-based and time-based pricing
- Load data in bulk with well-sized files, and explain result caching, concurrency and queueing
- Compare Snowflake, BigQuery and Redshift accurately, and choose between a warehouse and a lakehouse
- Choose between a view, a materialized view and your own small table, and say how old the answer may be

## @prereq
Modules 1.4 (dimensional modeling) and 2.1 (columnar storage and Parquet) help (Module 3.4 covers cloud billing and FinOps later). The lab is plain Python and needs no cloud account.

## @part How a warehouse works

## @lesson What a cloud data warehouse is
An operational database (Module 0.2) is built to read and write a few rows very quickly for many users. A **data warehouse** is built for the opposite job: **scan huge amounts of data and aggregate it** for a few analysts and dashboards. The same SQL, a different engine.

Two ideas make that fast, and you already know both. **Columnar storage** (Module 2.1) keeps each column together, so a query that needs three of fifty columns reads only those, and similar values compress well. **Massively parallel processing (MPP)** splits one query across many machines, each working on its own slice of the data, and merges the partial results.

Cloud warehouses add a third idea: **separate storage from compute**. Data lives on cheap, durable cloud object storage; compute is a set of machines you start, size and stop independently. You can have ten teams querying the same data with ten separate compute clusters that never slow one another down, and you pay for compute only while it runs. The three names you will meet most:

| | Snowflake | BigQuery | Redshift |
|---|---|---|---|
| Compute | **Virtual warehouses** you size and suspend | **Serverless**: Google allocates "slots" per query | A **cluster** (RA3 nodes) or Redshift Serverless |
| Storage | Cloud object storage, managed as micro-partitions | Google's columnar storage (Capacitor), managed | Managed storage (RA3) or local disks |
| Main cost lever | Seconds of warehouse time (credits) | Bytes scanned (on-demand) or reserved slots | Node hours, or serverless compute time |
| Layout tools | Clustering keys | Partitioning and clustering | Sort keys and distribution keys |

(Product details change; check the current documentation before relying on a detail.)

A **lakehouse** (Module 2.2) keeps data in open files such as Parquet on object storage, with a table format (Iceberg, Delta) providing transactions, and lets several engines query it, including DuckDB, Spark and, increasingly, the warehouses themselves (external or Iceberg tables). A warehouse keeps data in its own managed format. The difference is who controls the data format and the engine; the mechanisms in this module apply to both.

Where it fits: raw data lands in object storage (Modules 2.2, 3.4), a tool such as dbt (Module 2.3) builds modelled tables inside the warehouse, and analysts and BI tools query those. Everything you learned about grain, dimensions and facts (Module 1.4) is how those tables should be shaped.

> 🛠 **Try it (10 min, Python).** Reuse the `orders.parquet` from Module 2.1 (or create it again with `df.to_parquet`). From its metadata, take each column's `total_compressed_size` and work out the share of the bytes that `SELECT status, SUM(total_idr) ... GROUP BY status` needs. Pretend the real table is 2 TB at $5 per TB, and print the cost of one run of that query against `SELECT *`, and the cost per day if a dashboard tile runs it 96 times.
>
> **You should see:** a share of `9.1%`, so `0.181 TB` scanned: about `$0.91` per run and `$87` per day, against `$10` per run and `$960` per day for `SELECT *`. A warehouse's "dry run" works out this estimate from metadata before running anything. (BigQuery bills the uncompressed size of the columns rather than the compressed bytes you used here, but the idea is the same.)

:::ask What does 'separate storage from compute' let you do in a cloud warehouse?
@options
store the data without paying anything for it
* stop or resize compute without moving the data
run queries without any compute at all
@why
The data stays on cheap object storage while the compute is a set of machines you start, size and stop independently. You can add a big warehouse for a heavy job and switch it off afterwards.
:::

## @lesson How data is stored: micro-partitions, zone maps and pruning
A warehouse does not store a table as one big file. It cuts it into many **micro-partitions** (Snowflake's name; BigQuery and Redshift have equivalents), each holding a slice of the rows in columnar form, typically tens to hundreds of megabytes. For every partition and every column it records cheap **statistics**: the smallest and the largest value, a **zone map**. These live in metadata, so reading them costs almost nothing.

Now run `WHERE order_date BETWEEN '2026-03-01' AND '2026-03-07'`. For each partition the engine checks its statistics: if the partition's largest date is before March 1, or its smallest is after March 7, **no row in it can match**, so it is skipped without being opened. This is **partition pruning**, and it is the single biggest reason a warehouse query can touch 3% of a table instead of all of it. The lab implements it: `build_micro_partitions`, `prune`, and `scan`.

**It only works if similar values are stored together.** The lab's generator (`make_rows` in the test file, called here with 100,000 rows) makes orders across 365 days in random order. Cut into 100 partitions of 1,000 rows, every partition holds orders from almost every day, so its min is early in the year and its max late: **all 100 partitions match** the one-week filter. Sort the same rows by `order_date` first and cut them again: **3 partitions** match. Same data, same query, same 1,874 result rows, **a thirtieth of the work**. The lab's `average_overlap` measures it: 100.0 partitions overlapping each other in the random layout, 3.0 in the clustered one.

That sorting is what **clustering** means. In Snowflake you define a **clustering key** and the service keeps the table roughly sorted as data arrives. In BigQuery you **partition** a table by a date or integer column (a partition is a unit that can be skipped completely) and **cluster** it by up to four more columns that are sorted within each partition. In Redshift a **sort key** orders rows on disk so that zone maps work. The principle is shared: **pick the columns you filter by most often, and keep data ordered by them**.

Rules of thumb that follow: cluster on columns that appear in `WHERE` and `JOIN` (dates first for event data); a column with extremely high cardinality (a unique id) clusters poorly for range filters; and too many tiny partitions (a classic small-files problem, quantified in Module 3.0) add overhead. Clustering costs maintenance, so it pays off on **large** tables that are filtered repeatedly.

:::advanced Production DDL for BigQuery, Snowflake and Redshift
**Production DDL side-by-side: declaring partitions and clustering keys in real warehouses.** In your job, you declare these physical layouts in DDL (or inside your `dbt_project.yml` / model `config(...)` block). Compare how the exact same `fct_orders` table is laid out across the three major cloud warehouses:

```sql
-- 1. Google BigQuery: Partition by date (1 column) + Cluster by up to 4 columns
--    require_partition_filter = TRUE rejects any query that forgets WHERE order_date ...
CREATE TABLE analytics.fct_orders (
  order_id      STRING,
  customer_id   STRING,
  order_date    DATE,
  status        STRING,
  net_total_idr INT64
)
PARTITION BY order_date
CLUSTER BY status, customer_id
OPTIONS (
  require_partition_filter = TRUE,
  partition_expiration_days = 1095
);

-- 2. Snowflake: All tables are automatically micro-partitioned (50 to 500 MB of uncompressed data each, stored compressed);
--    add a CLUSTER BY key on multi-TB tables so background re-clustering keeps zone maps tight
CREATE TABLE analytics.fct_orders (
  order_id      VARCHAR,
  customer_id   VARCHAR,
  order_date    DATE,
  status        VARCHAR,
  net_total_idr NUMBER(18, 0)
)
CLUSTER BY (order_date, status);

-- 3. Amazon Redshift: SORTKEY orders rows on disk so zone maps prune ranges
--    (Lesson 3 adds distribution styles so joins stay co-located across nodes)
CREATE TABLE analytics.fct_orders (
  order_id      VARCHAR(64)   ENCODE zstd,
  customer_id   VARCHAR(64)   ENCODE zstd,
  order_date    DATE          ENCODE az64,
  status        VARCHAR(32)   ENCODE bytedict,
  net_total_idr BIGINT        ENCODE az64
)
COMPOUND SORTKEY (order_date, status);
```
:::

The second saving comes from **columns**. In the lab, selecting only `total` from the clustered table bills **24,000 bytes**, against **158,041** for all five columns, because a columnar store reads only the columns you name. Against the random layout the same one-column query bills 800,000 bytes: 33 times more. `SELECT *` throws the columnar advantage away.

:::ask A table has 3 micro-partitions. The zone maps for `order_date` say: P1 is Jan 1 to Jan 10, P2 is Jan 11 to Jan 20, P3 is Jan 21 to Jan 31. You query `WHERE order_date = '2026-01-15'`. How many partitions are scanned?
@options
all three partitions, to be safe
none of them: the filter matches nothing
* one: only P2 can hold Jan 15
@why
A zone map is the min/max of each column in each partition. The engine compares the filter with it and skips partitions that cannot match. The less your data's ranges overlap (good clustering), the more it can prune, and scan-priced warehouses charge less.
:::

> 💡 **Practice Pause 1 (Micro-Partitions, Zone Maps & Partition Pruning):**
> 1. In your text editor (VS Code / Cursor), open `labs/mod-2-6/warehouse_lab.py` (do not run `.py` files directly in bash).
> 2. Implement `build_micro_partitions(rows, target_rows, cluster_key=None)` to split rows and compute min/max statistics for every column.
> 3. Implement `prune(partitions, column, low, high)` to skip non-matching partitions using zone maps, and `scan(...)` to project only requested columns.
> 4. Test in terminal:
>    `pytest labs/mod-2-6/test_lab.py -k "(TestMicroPartitions or TestPrune or TestScan) and not test_query_cost" -v`
> 5. **Success Indicator:** 16 tests report `PASSED`, confirming that queries touch only relevant partitions and read only requested columnar bytes.

## @lesson Compute: parallel work, distribution and joins
**MPP.** A warehouse spreads a table over many compute nodes (Redshift calls the per-node worker units **slices**), and every node scans its own part in parallel; the results are combined on a coordinator (Redshift's leader node). More nodes mean more parallelism, until something must be moved between them.

:::talk Neighbours at the table
@teacher Two huge tables, `orders` and `customers`, are spread over 10 machines. You join them on `customer_id`. If an order sits on machine 3 but its customer sits on machine 7, the database must move rows over the network before it can match them.
@ask Which setup moves the fewest rows?
@choice Spread both tables randomly, so the load is balanced | Random placement means most matches are on different machines, and almost everything must travel. Try again.
@choice * Distribute both tables by `customer_id`, so matching rows already sit on the same machine | Yes. This is a co-located join: the order and its customer are neighbours, so nothing crosses the network. Network movement is usually what makes a big join slow.
@choice Put every table on one single machine | That avoids the network but gives up the parallel power of the other nine. Try again.
@teacher Choose the distribution key from the column you join on most. For small dimension tables, a copy on every machine solves it.
:::

**Joins are where data moves.** To join orders and customers on `customer_id`, matching rows must meet on the same node. If they sit on different nodes, one or both tables must be sent over the network (a **shuffle**: exchanging rows by key across the cluster, which Modules 3.0 and 3.1 inspect inside MapReduce and Spark). Redshift lets you choose a **distribution style** (`DISTSTYLE KEY DISTKEY (customer_id)` in DDL) per table:

- **KEY**: rows with the same value of a chosen column go to the same node (like the lab's `distribute(..., style="key")`).
- **EVEN**: rows are dealt out round-robin; balanced, but joins need data movement.
- **ALL**: every node holds a full copy; ideal for small dimension tables.
- **AUTO**: the service decides and may change it as the table grows.

The lab's `join_rows_moved` captures the rules: if both tables are distributed by the join key the join is **co-located and moves no rows**; if one side is a small replicated table (ALL), also no rows; if only one side is on the join key, the other is redistributed; if neither is, both are reshuffled. This is why a big fact table is distributed on its most common join key and small dimensions are replicated. Snowflake and BigQuery make these choices automatically, so you tune less, but the same cost exists inside the engine, and you see it as time spent in a "repartition" or "shuffle" step of the query profile.

**Skew** also appears here: if one key value (a customer with half of all orders) lands on one node, that node does half the work while others wait. Look for unbalanced steps in the query profile.

**Sizing compute.** In Snowflake a **virtual warehouse** comes in sizes (X-Small, Small, Medium, ...); each size up doubles the machines and the credits per hour. A bigger warehouse often finishes a heavy query faster for roughly the same total cost, but gives no benefit to a query that is already small; auto-suspend (Module 3.4) keeps idle time cheap. BigQuery allocates **slots** (units of compute) per query automatically, or you reserve a fixed number. Redshift provisioned clusters are sized in nodes; Redshift Serverless scales on demand.

:::advanced Reading a warehouse query profile
**How to read a Cloud Warehouse Query Profile (The 4 Production Bottlenecks).** When a warehouse query takes 8 minutes or costs $50, do not guess: open the **Query Profile** (Snowflake *Query Profile*, BigQuery *Execution Details*, Redshift `SVL_QUERY_SUMMARY` / `EXPLAIN`). Every senior data engineer checks four numbers immediately:

| Query Profile Symptom | What You See in the Execution Graph | Root Cause | Production Fix |
|---|---|---|---|
| **1. Broken Partition Pruning** | `Partitions scanned: 4,820 / 4,850` (99.4%) | Filtering on a non-clustered column, or wrapping the partition key in a function (`WHERE DATE(event_ts) = ...` or unpruned `MERGE`) | Rewrite predicate to bare partition column (`event_ts >= ... AND event_ts < ...`) or cluster table on the filter key |
| **2. Disk Spilling (Local / Remote S3 Spill)** | `Bytes spilled to local storage: 48 GB` / `Bytes spilled to remote storage: 190 GB` | A huge `GROUP BY`, `COUNT(DISTINCT)`, or `ROW_NUMBER() OVER (...)` exceeded worker RAM and spilled intermediate state to SSD and S3! | Pre-filter columns/rows before the window/join, split into two stages, or temporarily scale up warehouse size (e.g. `Small -> Large`) for that heavy transform |
| **3. Network Broadcast / Shuffle Explosion** | `Repartition / Broadcast: 78% of execution time`, billions of rows sent over network | Joining two huge tables on non-colocated keys, or an accidental many-to-many join fan-out (Module 1.4) | Verify join key uniqueness (`1:N`), co-locate `DISTKEY` / cluster keys, or pre-aggregate before joining |
| **4. Skewed Worker Straggler** | `Max worker time: 420s · Median worker time: 6s` | 90% of rows have `customer_id IS NULL` or `'GUEST'`, hashing to a single MPP worker node | Filter out `NULL` keys before joining (union them back later) or salt skewed keys (Module 3.1) |
:::

> 💡 **Practice Pause 2 (Clustering Overlap & MPP Distribution):**
> 1. Open `labs/mod-2-6/warehouse_lab.py` in your text editor.
> 2. Implement `average_overlap(partitions, column)` to quantify clustering layout quality.
> 3. Implement `distribute(rows, key, nodes, style)` (styles `key`, `even`, `all`) and `join_rows_moved(...)` to model network data movement during MPP joins.
> 4. Test in terminal:
>    `pytest labs/mod-2-6/test_lab.py -k "TestClusteringQuality or TestDistribution or TestJoinMovement" -v`
> 5. **Success Indicator:** 13 tests report `PASSED`, verifying zero network movement for co-located joins and replicated dimension tables.

:::drill python Everyone waits for the slowest node
A query is finished when the **slowest** node is finished. Write `slowdown(rows_per_node)`: how many times longer it takes than with a perfectly even spread. That is the largest number divided by the average, rounded to 1 decimal.
@starter
# write your function below this line

@check
defines("slowdown") ## Define slowdown(rows_per_node).
slowdown([100, 100, 100, 100]) == 1.0 ## Perfectly even.
slowdown([700, 100, 100, 100]) == 2.8 ## One busy node: the whole query takes 2.8 times as long.
slowdown([1000, 0, 0, 0]) == 4.0 ## All rows on one node: you pay for four and use one.
@hint
`max(rows_per_node) / (sum(rows_per_node) / len(rows_per_node))`, inside `round(..., 1)`.
@solution
def slowdown(rows_per_node):
    average = sum(rows_per_node) / len(rows_per_node)
    return round(max(rows_per_node) / average, 1)
:::

:::ask You join `orders` and `customers` on `customer_id` in an MPP warehouse. Which distribution avoids moving data across the network?
@options
distribute both tables EVEN, round-robin
keep orders on one node and customers on another
* distribute both tables by KEY on customer_id
@why
KEY distribution sends rows with the same customer_id to the same node, so the matching rows already meet there. EVEN balances the load but forces data to be shuffled for the join.
:::

## @part Cost, loading and governance

## @lesson Cost: scan-based and time-based pricing
:::talk What does SELECT * cost?
@teacher A warehouse bills by the data a query scans: $5 per TB. Your table is 2 TB, and two of its columns, `status` and `total_idr`, make up about 9% of the bytes. A dashboard tile runs one query 96 times a day.
@ask Compare `SELECT status, SUM(total_idr) ... GROUP BY status` with `SELECT *` over the whole table. How different is the daily cost?
@choice About the same, because both read the same table | The table is the same, but a columnar warehouse reads only the columns you name. Try again.
@choice * About $87 a day for the two columns, against $960 a day for `SELECT *`: more than ten times more | Yes. Two columns scan about 0.18 TB (about $0.91 per run), and `SELECT *` scans all 2 TB ($10 per run). 96 runs a day turns that into $87 against $960.
@choice The two-column query costs more, because it has to compute a sum | Computing is cheap here. The bill follows the bytes scanned. Try again.
@teacher Name only the columns you need. A warehouse "dry run" can tell you the bytes before you pay.
:::

Warehouses charge in two basic ways, and you must know which one you are on (Module 3.4 models full cloud budgets and FinOps guardrails later).

**Scan-based** (BigQuery on-demand): you pay per **byte processed** by each query, a few dollars per terabyte (check current prices). The lab's `query_cost(bytes_billed, price_per_tb)` is that formula. Everything in lesson 2 is therefore money: partition pruning and column selection cut the bytes directly. A query can be **estimated before it runs** (BigQuery's dry run reports the bytes), and a hard limit can be set on a query's maximum bytes billed so a mistake fails instead of billing.

**Time-based** (Snowflake, Redshift, BigQuery with reserved capacity): you pay for compute **while it is on**, regardless of how much it scans. Here the saving from pruning is *time*: a faster query holds the warehouse less and lets it suspend sooner.

An illustration with the lab's example price of $5 per TB. A dashboard tile refreshes every 15 minutes (96 times a day) and, on an unclustered table, scans 2 TB each time: 96 × 2 × $5 = **$960 a day**. If clustering and column selection reduce the scan to 3% (as in the lab's measurement), the same tile costs **$28.80 a day**. The query text did not change; the layout did.

**Caches** reduce cost. A **result cache** returns the stored answer when the same query is run again and the underlying tables have not changed (BigQuery and Snowflake both do this for a limited time, and cached results are not billed for scanning). The lab's `ResultCache` shows the logic: the key is the normalised SQL plus the version of every table, so a change to any table invalidates the result. Warehouses also cache data on compute nodes, so a repeated query is faster the second time. **Materialised views** and pre-aggregated tables (built with dbt, Module 2.3) store the results of heavy aggregations so dashboards read small tables instead of scanning facts.

Storage has costs too. **Time travel** (query or restore data as of an earlier moment) keeps old data for a retention window, which you pay to store: Snowflake's default is one day (up to 90 on some editions); BigQuery's is seven days. Long retention on large, frequently rewritten tables adds up.

> 💡 **Practice Pause 3 (Scan-Based Cost Modeling):**
> 1. Open `labs/mod-2-6/warehouse_lab.py` in your text editor.
> 2. Implement `query_cost(bytes_billed, price_per_tb=5.0)` using the formula `(bytes_billed / 1e12) * price_per_tb`.
> 3. Run the test in terminal:
>    `pytest labs/mod-2-6/test_lab.py -k test_query_cost -v`
> 4. **Success Indicator:** The test reports `PASSED`, confirming exact scan cost calculations in dollars per terabyte.

:::drill python What does one query cost?
BigQuery on-demand bills by the bytes a query processes. Write `query_cost(bytes_billed, price_per_tb)`: return the cost in dollars. One terabyte is `1_000_000_000_000` bytes here.
@starter
# write your function below this line

@check
defines("query_cost") ## Define query_cost(bytes_billed, price_per_tb).
query_cost(1_000_000_000_000, 5) == 5 ## One terabyte at $5 per TB costs $5.
query_cost(500_000_000_000, 6) == 3 ## Half a terabyte at $6 per TB costs $3.
query_cost(0, 5) == 0 ## A query that reads nothing costs nothing.
query_cost(2_000_000_000, 5) == 0.01 ## 2 GB is 0.002 TB, so 0.002 × $5 = $0.01.
@hint
Convert `bytes_billed` to terabytes by dividing by `10^12` (`1_000_000_000_000`), then multiply by `price_per_tb`.
@solution
def query_cost(bytes_billed, price_per_tb):
    return bytes_billed / 1_000_000_000_000 * price_per_tb
:::

## @lesson Loading data: bulk, not row by row
A warehouse is built for **bulk loads**, not for inserting one row at a time as an application does. The standard path is: land files in object storage, then tell the warehouse to load them: Snowflake `COPY INTO` from a **stage** (and Snowpipe for continuous loading), BigQuery **load jobs** from Cloud Storage, Redshift `COPY` from S3. They read files in parallel, validate, convert and write micro-partitions.

:::talk A million tiny files
@teacher You must load 1 GB of data into the warehouse. Option A is one million files of 1 KB each. Option B is fifty files of about 20 MB each. The data is identical.
@ask Which option loads faster, and why?
@choice Option A, because small files are easier to read | Each file has a fixed cost to list, open and track. A million files pay it a million times. Try again.
@choice * Option B: each file costs a fixed overhead, and fifty big files can also be loaded in parallel across the warehouse's workers | Yes. Warehouses guide you to files of roughly 100 to 250 MB, and a file count that matches the parallel workers, so that overhead is small and every worker has the same amount of work.
@choice They load equally fast, because the data is the same | The bytes are the same, but a load is also paid per file. Try again.
@teacher Bulk loading is about big files. If your source writes tiny ones, compact them before the load.
:::

**File sizing matters.** Snowflake's guidance is files of roughly **100 to 250 MB compressed**, because very small files add per-file overhead (the small-files problem again) and one huge file cannot be read in parallel. Redshift's guidance is a number of files that is a **multiple of the number of slices**, so that every slice loads the same amount of work. The lab's `plan_load_files` combines both: for a 10 GiB load on a cluster with 16 slices it plans **48 files** of about 213 MiB each (a multiple of 16, and under 250 MiB).

Other practices:

- Prefer a columnar, compressed format such as **Parquet** for loads; use CSV only when you must, and then watch quoting, encoding and the dirty values of Module 0.2.
- **Load into a staging table first**, validate, then **MERGE** into the final table, so that a retried load never creates duplicates (idempotence, Module 1.2; dbt incremental models, Module 2.3).
- For small, frequent updates prefer micro-batches (every minute) to row-level streaming inserts, which are more expensive and, in some systems, limited.
- **External tables** let a warehouse query files in object storage without loading them (Redshift Spectrum, BigQuery external tables, Snowflake external and Iceberg tables): flexible, but usually slower than loaded data because there are no warehouse statistics and no clustering.
- **Unloading** (`COPY INTO` a bucket, `UNLOAD`, `EXPORT DATA`) writes query results back to object storage for other systems.

Record **where every load came from and when**: file names, load ids, row counts and rejected rows. Reconciling counts between source and warehouse (Module 2.5) is the cheapest data quality check there is.

**Private networks and on-premises sources.** When a cloud data factory or warehouse ingestion service needs to copy tables from a database inside a company's or bank's private network, never expose that database to the public internet. Instead, install a **self-hosted integration runtime** (a private-network connector agent) inside that network next to the database so it connects outbound securely to the cloud service.

:::advanced Production bulk loads and an idempotent MERGE
**Production Bulk-Load & Idempotent `MERGE` SQL (Snowflake, BigQuery, Redshift).** Notice how all three warehouses load Parquet files from object storage in parallel, and how the `MERGE` statement **must** include a partition-pruning filter on the target table (`t.order_date >= ...`) so it does not scan the entire historical fact table:

```sql
-- STEP 1: Bulk-load Parquet from cloud object storage into a staging table
-- Snowflake (via External Stage pointing to s3://kopiku-raw/orders/)
COPY INTO analytics.stg_orders
FROM @analytics.s3_orders_stage/dt=2026-10-19/
FILE_FORMAT = (TYPE = PARQUET)
MATCH_BY_COLUMN_NAME = CASE_INSENSITIVE
ON_ERROR = 'ABORT_STATEMENT';

-- BigQuery (native LOAD DATA from GCS Parquet)
LOAD DATA OVERWRITE analytics.stg_orders
FROM FILES (
  format = 'PARQUET',
  uris = ['gs://kopiku-raw/orders/dt=2026-10-19/*.parquet']
);

-- Redshift (parallel COPY from S3 using an attached AWS Identity and Access Management / IAM Role: zero hardcoded keys!)
TRUNCATE TABLE analytics.stg_orders;
COPY analytics.stg_orders
FROM 's3://kopiku-raw/orders/dt=2026-10-19/'
IAM_ROLE 'arn:aws:iam::123456789012:role/RedshiftS3ReadRole'
FORMAT AS PARQUET;

-- STEP 2: Idempotent MERGE from staging into the partitioned target fact table.
-- The extra date condition lets the warehouse skip old partitions of fct_orders, but the cutoff must
-- come from THIS batch: the oldest order_date it contains (late updates of old orders included).
-- BigQuery:  DECLARE cutoff DATE DEFAULT (SELECT MIN(order_date) FROM analytics.stg_orders);
-- Snowflake: SET cutoff = (SELECT MIN(order_date) FROM analytics.stg_orders);   -- then write $cutoff
MERGE INTO analytics.fct_orders AS t
USING (
  SELECT * FROM analytics.stg_orders
  QUALIFY ROW_NUMBER() OVER (PARTITION BY order_id ORDER BY updated_at DESC) = 1
) AS s
ON t.order_id = s.order_id
   AND t.order_date >= cutoff               -- never a fixed "last 2 days": see below
WHEN MATCHED AND s.updated_at > t.updated_at THEN
  UPDATE SET status = s.status, net_total_idr = s.net_total_idr, updated_at = s.updated_at
WHEN NOT MATCHED THEN
  INSERT (order_id, customer_id, order_date, status, net_total_idr, updated_at)
  VALUES (s.order_id, s.customer_id, s.order_date, s.status, s.net_total_idr, s.updated_at);
```

**Why the cutoff must come from the batch.** A fixed window such as "the last two days" looks safe and makes the `MERGE` cheap, but it breaks the moment an old order changes: a refund for an order from three weeks ago matches no row inside the window, so `WHEN NOT MATCHED` inserts it as a *second* row and the order is counted twice. Reproduced in DuckDB 2.0.1: with a fixed cutoff, the late refund of an old order became a duplicate (`paid 100` and `refunded 0` for the same `order_id`); with the cutoff taken from the oldest `order_date` in the batch, the order was updated in place, a retry of the same batch changed nothing, and every order kept exactly one row.
:::

> 💡 **Practice Pause 4 (Planning Parallel Bulk Load Files):**
> 1. Open `labs/mod-2-6/warehouse_lab.py` in your text editor.
> 2. Implement `plan_load_files(total_bytes, slices, min_bytes=100 * MiB, max_bytes=250 * MiB)` to split files so each is `<= max_bytes` and the count is a multiple of `slices` (`min_bytes` is informational only, do not enforce it as a hard floor).
> 3. Run the tests in terminal:
>    `pytest labs/mod-2-6/test_lab.py -k TestLoadPlanning -v`
> 4. **Success Indicator:** All 4 tests in `TestLoadPlanning` report `PASSED`, confirming balanced file sizing without small-file overhead.

:::drill python A MERGE you may run twice
Write `merge(target, batch)`. `target` is a dictionary: order id to `(updated_at, status)`. `batch` is a list of `(order_id, updated_at, status)`, in any order, perhaps with repeats. Return a **new** dictionary: new orders are added, and an existing order changes only when the batch row is **newer**.
@starter
# write your function below this line

@check
defines("merge") ## Define merge(target, batch).
merge({1: (5, "paid")}, [(2, 6, "paid")]) == {1: (5, "paid"), 2: (6, "paid")} ## A new order is added.
merge({1: (5, "paid")}, [(1, 9, "refunded")]) == {1: (9, "refunded")} ## A newer row replaces.
merge({1: (5, "paid")}, [(1, 3, "placed")]) == {1: (5, "paid")} ## A late, old message changes nothing.
merge({}, [(1, 9, "refunded"), (1, 5, "paid")]) == {1: (9, "refunded")} ## Twice in one batch: the newest wins, whatever the order.
(lambda b: merge(merge({}, b), b) == merge({}, b))([(1, 5, "paid"), (2, 6, "paid")]) == True ## Running it twice gives the same table.
(lambda t: (merge(t, [(1, 9, "x")]), t)[1])({1: (5, "paid")}) == {1: (5, "paid")} ## The old dictionary is not changed.
@hint
Start with `out = dict(target)`. For each row: `if order_id not in out or updated_at > out[order_id][0]`, write it.
@solution
def merge(target, batch):
    out = dict(target)
    for order_id, updated_at, status in batch:
        if order_id not in out or updated_at > out[order_id][0]:
            out[order_id] = (updated_at, status)
    return out
:::

:::ask You must load 10 million rows into a warehouse each night. Which path is the right one?
@options
* write files to storage and bulk load them
run 10 million single-row INSERT statements
open one connection per row from the application
@why
Warehouses are built for bulk loads of reasonably sized files (about 100 to 250 MB compressed for Snowflake). Row-by-row inserts pay a large per-statement overhead and are slow and costly.
:::

## @lesson Concurrency, governance, and choosing
:::talk Five queries, two slots
@teacher A warehouse can run two queries at the same time (two slots). At 09:00 five dashboards each send a query that takes 10 seconds on its own. All five arrive together.
@ask When does the last of the five finish?
@choice After 10 seconds, because the warehouse is parallel | Parallel inside one query does not create more slots. Only two queries run at a time. Try again.
@choice After 50 seconds, because the queries run one after another | Two run side by side, so it is faster than one after another. Try again.
@choice * After 30 seconds: two finish at 10, two more at 20, and the fifth at 30 | Yes. Three waves: 2 + 2 + 1. The people whose queries wait feel a slow dashboard, although every query is fast.
@teacher The standard cures: separate workloads onto their own compute so a heavy job cannot block a dashboard, scale out for bursts, and shorten the heavy queries.
:::

**Concurrency.** A warehouse has finite compute. When more queries arrive than it can run at once, the extra ones **queue**. The lab's `simulate_queue` shows it: five 10-second jobs on two slots finish at 10, 10, 20, 20 and 30 seconds, so the last user waits 20 seconds before the job even starts. The cures are the same everywhere: isolate workloads on separate compute (a warehouse for ETL, one for dashboards, one for analysts), use multi-cluster or auto-scaling features for bursts, and make heavy queries shorter with the layout tools above. Isolation also makes the bill attributable to a team (Module 3.4).

**Governance.** Data engineers set up access, not just tables. The common pieces: **roles** with privileges granted to roles rather than to people (Snowflake's role hierarchy, BigQuery IAM, Redshift groups and roles); **column masking** and **row access policies** so that analysts see masked emails or only their region's rows; **encryption** at rest and in transit (the warehouse handles it; you manage the keys policy); and **audit logs** of who queried what. Personal data needs extra care (Modules 2.5 and 3.5, deletion requests).

Two features you will hear about: **zero-copy cloning** (Snowflake) creates a copy of a table or database as metadata, which costs storage only for changes, ideal for test environments; and **secure data sharing** lets another account query your data without copying it.

:::advanced Production governance SQL
**Production Governance SQL: Dynamic Data Masking, Row-Level Security & Zero-Copy Clones.** Instead of maintaining separate "masked" and "unmasked" copies of a table, modern cloud warehouses enforce column masking and multi-tenant row filtering directly in the catalog policy:

```sql
-- 1. Dynamic Column Masking (Snowflake syntax; BigQuery does the same with policy tags on columns):
--    Analysts see '***@domain.com'; only the PII_COMPLIANCE_ROLE sees raw emails
CREATE OR REPLACE MASKING POLICY governance.email_mask AS (val STRING) RETURNS STRING ->
  CASE
    WHEN CURRENT_ROLE() IN ('PII_COMPLIANCE_ROLE', 'ACCOUNTADMIN') THEN val
    ELSE REGEXP_REPLACE(val, '^[^@]+', '***')
  END;

ALTER TABLE analytics.dim_customer
  MODIFY COLUMN email SET MASKING POLICY governance.email_mask;

-- 2. Multi-Tenant Row Access Policy (Enforces Embedded Analytics Isolation):
CREATE OR REPLACE ROW ACCESS POLICY governance.tenant_isolation
  AS (row_tenant_id VARCHAR) RETURNS BOOLEAN ->
  CURRENT_ROLE() = 'PLATFORM_ADMIN'
  OR EXISTS (
    SELECT 1 FROM governance.role_tenant_map m
    WHERE m.role_name = CURRENT_ROLE() AND m.tenant_id = row_tenant_id
  );

ALTER TABLE analytics.fct_orders
  ADD ROW ACCESS POLICY governance.tenant_isolation ON (tenant_id);

-- 3. Zero-Copy Cloning for Safe CI/CD Testing (a metadata-only copy: you pay storage only for data that changes afterwards):
CREATE DATABASE analytics_pr_482 CLONE analytics_prod;
-- Run dbt build --target pr_482 against real production scale, then:
DROP DATABASE analytics_pr_482;
```
:::

**Choosing.** There is no universal winner. A fair summary:

| | Strong points | Watch out for |
|---|---|---|
| **Snowflake** | Easy to run, strong isolation with virtual warehouses, cross-cloud, sharing | Cost control needs discipline (idle warehouses, size) |
| **BigQuery** | No servers, strong on very large scans, tight Google Cloud integration | Scan-based cost surprises; partition and cluster properly |
| **Redshift** | Deep AWS integration, predictable cost on steady load | More tuning (distribution and sort keys), cluster sizing |
| **Lakehouse** (Spark, Trino, DuckDB on Iceberg/Delta) | Open formats, no lock-in, one copy of data for many engines | More to operate yourself, fewer built-in governance tools |

In practice the choice is often made by the company's cloud provider and existing contracts. What transfers between all of them is what you learned here: **layout** (pruning), **bytes and time** (cost), **movement** (distribution and shuffles), **bulk loading**, and **isolation**.

**How warehouses and lakehouses converged (Native vs. External Parquet vs. Managed Iceberg Tables).** In Chapters 3 and 6 of *Fundamentals of Data Engineering*, Reis & Housley predicted the convergence of data warehouses and data lakes. Today, you do not have to choose an all-or-nothing vendor lock-in. Every major cloud warehouse supports three table storage modes:

| Table Mode | Where Files Live | Who Owns Metadata & Compaction | Performance & Interoperability Trade-off |
|---|---|---|---|
| **1. Native Warehouse Table** (Snowflake Internal, BigQuery Native, Redshift Managed) | Inside the warehouse vendor's proprietary bucket | The warehouse engine automatically | Fastest out-of-the-box pruning & clustering, but other engines (Spark/DuckDB) cannot read the files directly without export/connector cost |
| **2. Unmanaged External Table** (Raw Parquet/CSV on S3/GCS/ADLS) | Your own cloud object storage bucket | Nobody (directory listing on S3) | No ACID transactions, slow metadata listing on millions of files, no automatic compaction |
| **3. Open Lakehouse Table** (Snowflake Iceberg / Polaris, BigQuery BigLake Iceberg, Redshift Iceberg) | Your own S3/GCS/ADLS bucket in open **Apache Iceberg** format | Open Iceberg catalog (REST / Glue / Polaris / Unity) | **Reversible two-way door:** Spark, DuckDB, Trino and Flink can read the same Parquet files in place, with no copies; how close it comes to native speed depends on the engine and on table maintenance (compaction), so measure it on your own queries |

Questions you can now answer: "Why is this query expensive?" (it scans many partitions or columns; look at partitions scanned and bytes billed). "How do I make it cheaper?" (filter on the clustering or partition column, select only needed columns, pre-aggregate). "What is the difference between Snowflake and BigQuery pricing?" (compute time versus bytes scanned). "Why file sizes of 100 to 250 MB?" (parallelism without per-file overhead).

> 💡 **Practice Pause 5 (Result Caching & Concurrency Queueing):**
> 1. Open `labs/mod-2-6/warehouse_lab.py` in your text editor.
> 2. Implement class `ResultCache`: normalize whitespace and SQL casing, track table versions, and invalidate cache entries when underlying tables change.
> 3. Implement `simulate_queue(jobs, slots)` where `jobs` is a list of `(name, duration_seconds)` tuples, returning `{name: (start, finish)}` to model queries competing for execution slots.
> 4. Run the tests in terminal:
>    `pytest labs/mod-2-6/test_lab.py -k "TestResultCache or TestQueueing" -v`
> 5. **Success Indicator:** 8 tests report `PASSED`, validating cache invalidation and concurrency queue behavior.

:::drill python The queue at the warehouse
A warehouse can run `slots` queries at once; the rest wait. Write `finish_time(durations, slots)`: all jobs arrive at time 0 in the given order. Each job starts as soon as a slot is free. Return the time when the **last** job finishes.
@starter
# write your function below this line

@check
defines("finish_time") ## Define finish_time(durations, slots).
finish_time([10, 10, 10, 10, 10], 2) == 30 ## Five 10-second jobs on two slots: 10 + 10 + 10 seconds.
finish_time([10, 10], 2) == 10 ## Two jobs, two slots: both run at once.
finish_time([5, 5, 5], 1) == 15 ## One slot: they run one after another.
finish_time([], 3) == 0 ## No jobs finish at time 0.
@hint
Keep a list `free_at` of `slots` zeros. For each duration, take the slot that frees earliest (`min`), add the duration to it. The answer is the largest value.
@solution
def finish_time(durations, slots):
    free_at = [0] * slots
    for d in durations:
        i = free_at.index(min(free_at))
        free_at[i] += d
    return max(free_at)
:::

## @part Serving, and a real warehouse

## @lesson Serving and replacing: semantic layers, reverse ETL, federation, data mesh and the strangler fig
> **In short:** Serving data is more than dashboards. A **semantic layer** defines each business metric once, so every tool gets the same number. **Reverse ETL** sends results from the warehouse back into operational tools, so it must be safe to retry. **Federation** queries several systems without copying them first. **Data mesh** hands data ownership to domain teams. And when you inherit an old pipeline, the **strangler fig** pattern replaces it piece by piece, comparing old and new until they agree.

These ideas come from chapters 3, 8 and 9 of *Fundamentals of Data Engineering*. Be realistic about how often you will meet each one: in the TalentHub job database, 37% of the 1,130 data engineering postings mention BI tools or dashboards, 18% mention migrations or legacy systems, 5% name a semantic or metrics layer, and under 1% name reverse ETL. Learn the ideas because they explain problems you will meet anyway, not because every job asks for them by name.

1. **Semantic (metrics) layer.** Why do finance and marketing bring two different "net revenue" numbers to the same meeting? Because each dashboard or spreadsheet writes its own formula: one subtracts discounts and tax, another forgets to leave out refunded orders. A semantic layer (dbt MetricFlow, Cube, LookML) defines the metric once, in version-controlled code, and every tool asks it for the number.
2. **Reverse ETL.** Normal pipelines copy data *out of* operational tools into the warehouse. Reverse ETL copies modeled results, such as a customer's lifetime value or a "VIP" flag, *back into* tools like a CRM. Those tools act on what you send: they email customers and change their offers. So every record you send carries a deterministic **idempotency key** built from what it says, so that a retry updates instead of acting twice. And you decide carefully what not to send: a customer whose value is zero or negative should not trigger an automated campaign.
3. **The strangler fig.** You will often inherit an old pipeline (a 3,000-line stored procedure, a cron script nobody understands) instead of starting fresh. A big rewrite all at once is risky. The strangler fig pattern (named by Martin Fowler) replaces it piece by piece. Build the new version of one metric. Run old and new side by side. Report every date where they differ and by how much. Switch consumers over only when the differences are explained. Each difference is either a bug in the new code or an old bug you have just found.
4. **Federation, data mesh and fast serving.**
   - *Federation:* engines such as Trino and DuckDB can join a PostgreSQL table, Parquet files on S3 and a warehouse table in one query without copying them first. That is ideal for exploring; joins you run every day still belong in materialised tables.
   - *Data mesh:* for large companies where one central data team has become the bottleneck. Its four principles: domain teams own their data, data is treated as a product, a platform team provides self-service tools, and governance rules are shared and automated.
   - *Fast serving:* customer-facing analytics that must answer in milliseconds uses engines such as ClickHouse, Druid or Pinot. Machine-learning *feature stores* keep the same features in an offline store for training and an online store for live predictions, so a model sees the same values in both.

```python
import hashlib

def make_reverse_etl_key(customer_id, sync_date, net_ltv_idr):
    raw = f"{customer_id}:{sync_date}:{net_ltv_idr}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()
```

> 🛠 **Try it (20 min, in your own terminal).** Save `~/practice/strangler_reverse_etl.py` and write `run_strangler_and_reverse_etl(orders, legacy_daily_totals, sync_date)`. Each order has `order_id, customer_id, order_date, status, gross_idr, discount_idr, tax_idr`; `legacy_daily_totals` maps a date to the old pipeline's net revenue. Net revenue is gross minus discount minus tax, counted only for `paid`, `shipped` and `delivered` orders. Return a dict with:
> `semantic_daily`: date → net revenue, for every date that has orders · `drift_report`: one `{date, legacy_idr, semantic_idr, delta_idr}` per date where old and new differ, sorted by date, with `delta_idr = semantic - legacy` · `reverse_etl_payloads`: one `{customer_id, net_ltv_idr, tier_action, idempotency_key}` per customer worth sending, sorted by `customer_id`; `tier_action` is `VIP_UPGRADE` from 200000 upward, otherwise `STANDARD_SYNC`; the key is made as in the code above.
> Real data is untidy: think about how a status can be written, which dates either side might have that the other lacks, and which customers must not be sent.
> Check it: `python3 labs/tryit/check.py 2.6-1 ~/practice` (stuck? add `--hint 1`, then 2 and 3)

**Three kinds of analytics, three sets of requirements.** The book (chapter 9) separates who the analytics are for, because the audience decides almost every technical choice:

| | Business analytics | Operational analytics | Embedded (customer-facing) analytics |
|---|---|---|---|
| For whom | analysts, managers | operations teams and automated alerts | your customers, inside your product |
| Question | what happened and why | what is happening right now, act on it | how is *my* account doing |
| KopiKu example | weekly revenue by city and roast | "a store will run out of Gayo beans today" | KopiKu sells its till software to cafés; each owner sees their own sales dashboard |
| Freshness | daily is usually fine | seconds to minutes | minutes to hours, depending on the product |
| Time per query | a few seconds is acceptable | seconds | well under a second |
| Users at once | tens | a few people, many automated checks | hundreds to thousands, often in the same minute |
| Cost of a mistake | a wrong decision later | a missed stock-out or fraud | another customer sees your data: a breach |

Embedded analytics is the hardest. It is **multi-tenant**: one set of tables serves many customers (tenants), so the isolation must be enforced by the system, not by every developer remembering a `WHERE`. Take the tenant from the logged-in session, never from a value the user can change in the URL, and let the database enforce it with **row-level security** (PostgreSQL), **row access policies** (Snowflake) or **row-level security** in BigQuery (lesson 6). Speed comes from doing the heavy work before the customer arrives: a pre-aggregated table per tenant and day or month, built by the pipeline, or a serving engine such as ClickHouse, Druid or Pinot (point 4 above).

> 🛠 **Try it (15 min, Python).** With DuckDB and `SET threads = 1`, create 5,000,000 orders for 2,000 tenants: `SELECT range AS order_id, range % 2000 AS customer_id, DATE '2025-01-01' + CAST((range // 2000) % 700 AS INTEGER) AS order_date, 10000 + (range * 37) % 500000 AS total_idr FROM range(5000000)`. Build a table `monthly` with revenue per customer and month. Then time a tenant's dashboard query, "revenue per month for customer ?", 100 times for random customers, once on the raw orders and once on `monthly`, and compare the median. Check that both give the same rows. Finally, drop the `WHERE customer_id = ?` and count the distinct `customer_id` values the query would then read.
>
> **You should see:** `monthly` has `48000` rows (24 months for each of 2,000 customers) and takes about a tenth of a second to build. On a laptop CPU (AMD Ryzen 5 PRO 4650U, DuckDB 2.0.1) the median was about `13` ms on the raw orders and about `0.9` ms on `monthly`, around 14 times faster, with identical results: roughly 75 versus 1,100 queries per second per core. If 1,000 cafés open a five-chart dashboard in the same minute, that is 5,000 queries, about 83 per second: more than one core can serve from raw orders, a small fraction of one core from `monthly`. Without the `WHERE`, the dashboard silently adds up the orders of all `2000` tenants and shows them to one café. Your times will differ; the ratio should not by much.

:::ask You inherit a 3,000-line stored procedure that feeds the dashboards. What is the safest way to replace it?
@options
* the strangler fig: replace it piece by piece, comparing
rewrite everything in one go and switch on a Friday
never touch it, since it works
@why
A big-bang rewrite has no way back and no proof. The strangler fig replaces the old system **piece by piece**, with both running side by side so the numbers can be compared, until the old code has nothing left to do.
:::

## @lesson Deep dive: Google BigQuery architecture, ARRAY<STRUCT> modeling, FinOps & Free Sandbox {optional}
**Google BigQuery** appears in **12.7%** of the 1,130 data engineering postings measured in TalentHub (2026-07-23 to 2026-11-20), behind Databricks (34.8%) and Snowflake (25.8%) and just ahead of Redshift (11.7%). It is still the easiest *real* warehouse to practise on, because its sandbox needs no payment card, and its design explains a lot about the others. You need to understand how its internal architecture shapes how you model tables, ingest streams, and control costs on GCP.

### 1. How BigQuery works under the hood (Colossus, Capacitor, Dremel & Dynamic Shuffle)
Unlike Snowflake or Redshift, where you pick a cluster size (`X-Small`, `4 nodes`) and data is cached on local worker SSDs, BigQuery disaggregates **four** layers across a Google data center:

| BigQuery Layer | Internal Google Tech | What It Does & Why It Matters to You |
|---|---|---|
| **1. Distributed Storage** | **Colossus** + **Capacitor** | Stores data in **Capacitor** columnar files on Google's **Colossus** distributed file system, replicated across zones. Each column and sub-column has rich min/max, null, and dictionary headers for instant pruning. |
| **2. Multi-Tenant Compute Tree** | **Dremel** (on **Borg**) | When you run a query, BigQuery allocates thousands of stateless **slots** (virtual CPUs) arranged in a **Dremel execution tree**: *Leaf slots* read Capacitor blocks from Colossus in parallel; *Mixer slots* aggregate partial results up to the *Root*. |
| **3. In-Memory Distributed Shuffle** | **BigQuery RAM Shuffle** | Instead of writing shuffle spill files to local worker disks, Leaf slots push intermediate hash buckets into a separate **shared in-memory shuffle tier**. That is why BigQuery can dynamically add or remove slots mid-query! |
| **4. Petabit Network Fabric** | **Jupiter** | Connects Colossus, Dremel slots, and the RAM Shuffle tier at petabit/sec bisection bandwidth so remote storage reads nearly as fast as local SSDs. |

**Architectural consequence:** Because BigQuery has no persistent local disk cache on dedicated worker VMs, you cannot rely on "warm cluster SSD cache" to forgive a bad table layout. Every non-cached query reads directly from Colossus, so **partitioning, clustering, column selection, and nested `ARRAY<STRUCT>` modeling** are mandatory.

### 2. The #1 BigQuery Data Modeling Superpower: Nested & Repeated Fields (`ARRAY<STRUCT>` and `UNNEST`)
In a traditional relational database (or Kimball Star Schema, Module 1.4), an order with 4 line items is split across two tables (`fct_orders` and `fct_order_items`), requiring a distributed `JOIN` on `order_id` at query time. If you flatten them into One Big Table (OBT), the order header columns (`customer_id`, `order_date`, `shipping_city`) are duplicated 4 times.

In Chapter 8 of *Fundamentals of Data Engineering* and Google's BigQuery architecture guide, the canonical pattern is **denormalizing parent-child hierarchies into a single row using `ARRAY<STRUCT<...>>` (`REPEATED RECORD`)**:

```sql
-- 1. Create a partitioned, clustered table with a nested ARRAY<STRUCT> for line items:
CREATE TABLE analytics.fct_orders_nested (
  order_id      STRING,
  customer_id   STRING,
  order_date    DATE,
  city          STRING,
  items         ARRAY<STRUCT<
    sku         STRING,
    roast       STRING,
    qty         INT64,
    unit_idr    INT64
  >>
)
PARTITION BY order_date
CLUSTER BY city, customer_id;

-- 2. Querying header-level metrics touches ZERO item bytes (no fan-out, no join!):
SELECT city, COUNT(order_id) AS order_count
FROM analytics.fct_orders_nested
WHERE order_date = DATE '2026-10-19'
GROUP BY city;

-- 3. Querying line-item metrics uses CROSS JOIN UNNEST(items): co-located inside the same row!
SELECT
  o.city,
  item.roast,
  SUM(item.qty * item.unit_idr) AS roast_revenue_idr
FROM analytics.fct_orders_nested AS o
CROSS JOIN UNNEST(o.items) AS item
WHERE o.order_date = DATE '2026-10-19'
GROUP BY o.city, item.roast;
```

**Why `ARRAY<STRUCT>` wins in BigQuery (and DuckDB / Parquet):**
1. **Zero network shuffle:** The parent order and its child items live in the exact same Capacitor/Parquet row group on the same Leaf slot. `UNNEST` is a local pointer loop in CPU cache, not a distributed network hash join.
2. **Zero grain fan-out on header queries:** Counting `COUNT(order_id)` on the table counts orders (1 row per order) without multiplying by line items.
3. **Sub-column pruning:** Capacitor stores `items.roast`, `items.qty`, and `items.unit_idr` as separate physical sub-columns on disk. The query above never even reads `items.sku`!

> 🛠 **Try it (10 min, Python with DuckDB: runs locally without a cloud account!).** DuckDB and Parquet use the exact same nested columnar representation as BigQuery Capacitor. In Python, run `import duckdb; con = duckdb.connect()` and execute:
> `con.execute("CREATE TABLE orders_nested AS SELECT 'O-1' AS order_id, 'Jakarta' AS city, [{'sku':'GAYO','qty':2,'price':45000}, {'sku':'TORAJA','qty':1,'price':55000}] AS items UNION ALL SELECT 'O-2', 'Jakarta', [{'sku':'GAYO','qty':3,'price':45000}]")`.
> First run `SELECT city, COUNT(order_id) AS orders FROM orders_nested GROUP BY city` (header grain). Next, unnest the array just like BigQuery: `SELECT o.city, it.sku, SUM(it.qty * it.price) AS rev FROM orders_nested o, UNNEST(o.items) AS t(it) GROUP BY o.city, it.sku ORDER BY rev DESC`.
>
> **You should see:** the header query returns `('Jakarta', 2)` with zero line-item duplication, and the `UNNEST` query returns `[('Jakarta', 'GAYO', 225000), ('Jakarta', 'TORAJA', 55000)]` with zero distributed join!

### 3. BigQuery Ingestion, CDC Upserts & Partition Limits
- **Partition limits:** A BigQuery table can have at most **10,000 partitions** (about 27 years of daily partitions), and a single job can modify at most 4,000 of them, which matters for large backfills (Google's quotas page, updated 2026-11-20). If you run into the limits, partition by `DATE_TRUNC(order_date, MONTH)` and `CLUSTER BY order_date, customer_id`: clustering inside each monthly partition still prunes days.
- **Real-time CDC without repeated `MERGE` jobs (not in the sandbox: it needs streaming):** Running a `MERGE` every few minutes on a multi-TB table is expensive. BigQuery can ingest change data capture through the **Storage Write API**: declare `PRIMARY KEY (order_id) NOT ENFORCED` on the table and stream rows with the pseudocolumn `_CHANGE_TYPE` set to `UPSERT` or `DELETE`. With `OPTIONS (max_staleness = INTERVAL 15 MINUTE)`, BigQuery applies the changes in the background at least once per interval, trading a little freshness for lower query cost and latency.

### 4. BigQuery FinOps: On-Demand ($/TiB) vs. BigQuery Editions (Autoscaling Slots)
BigQuery offers two billing models, and mixing them up is a classic production mistake:

| Billing Model | How You Pay | Best For | Crucial FinOps Guardrail |
|---|---|---|---|
| **On-Demand** | **~$6.25 per TiB scanned** (first 1 TiB/month free) | Spiky, unpredictable workloads, startups, and well-partitioned tables | Set `maximum_bytes_billed` on every query/dbt profile and `require_partition_filter = TRUE` on every large table |
| **BigQuery Editions** (*Standard, Enterprise, Enterprise Plus*) | **Slot-hours** (~$0.04–$0.06/slot-hour, autoscaled in multiples of 50 slots) | High-frequency dashboards and steady enterprise ETL scanning hundreds of TiB/day | Set a low **`max_slots` reservation cap** (e.g. `baseline = 0, max_slots = 100`); otherwise one unoptimized query will autoscale to 1,600 slots instantly! |

Prices are Google's US list prices on its pricing page in November 2026 (Standard edition $0.04, Enterprise $0.06 per slot-hour, pay as you go); other regions and commitments differ, so check the page before you estimate.

### 5. Hands-On Walkthrough: Google BigQuery Free Sandbox & Snowflake Guardrails
When you are ready to try these patterns on a live cloud warehouse without spending money, use the **Google BigQuery sandbox**: no payment card needed.

> **Status:** measured on a real free BigQuery project on 24 December 2026. The Snowflake part (4) was not run; the lesson after next is a Snowflake lab that was.

The sandbox limits, from Google's sandbox page:

| Limit | Value |
|---|---|
| Storage | 10 GiB **for the lifetime of the sandbox**; deleting data does not give it back |
| Queries | 1 TiB of processed data per month |
| Expiry | every table, view and partition is deleted automatically after 60 days |
| Not available | streaming inserts, DML (`INSERT`, `UPDATE`, `DELETE`, `MERGE`), Data Transfer Service |

So in the sandbox you load files with **load jobs** rather than `INSERT` or `MERGE`, and you keep test data small, because the storage allowance never comes back. The `MERGE` and CDC patterns above need a billing-enabled project.

**1. Activate the BigQuery Sandbox & install `gcloud` / `bq` CLI.**
Open `https://console.cloud.google.com/bigquery`, sign in with any Google account, create a project (e.g. `kopiku-de-sandbox`), and install the CLI on Linux / WSL2:

```bash
sudo apt-get update && sudo apt-get install -y ca-certificates gnupg curl
curl https://packages.cloud.google.com/apt/doc/apt-key.gpg | sudo gpg --dearmor -o /usr/share/keyrings/cloud.google.gpg
echo "deb [signed-by=/usr/share/keyrings/cloud.google.gpg] https://packages.cloud.google.com/apt cloud-sdk main" | sudo tee -a /etc/apt/sources.list.d/google-cloud-sdk.list
sudo apt-get update && sudo apt-get install -y google-cloud-cli
gcloud init
```

**2. Prove Columnar Pruning with `--dry_run` ($0 cost, 0 bytes billed).**
A `--dry_run` asks BigQuery's planner to read the Capacitor column headers and report the exact bytes that *would* be billed, without running the query:

```bash
# Dry-run selecting ONLY 1 column (name) vs. ALL 5 columns (SELECT *):
bq query --use_legacy_sql=false --dry_run \
  'SELECT name FROM `bigquery-public-data.usa_names.usa_1910_current`'

bq query --use_legacy_sql=false --dry_run \
  'SELECT * FROM `bigquery-public-data.usa_names.usa_1910_current`'
```

- **Why they differ:** `usa_1910_current` has 5 columns (`state`, `gender`, `year`, `name`, `number`). BigQuery stores each column separately and bills only the columns a query reads (lesson 2), so the one-column query reports far fewer bytes than `SELECT *`. Predict the ratio first. Measured: `49709218` bytes for `name` and `194873810` for `SELECT *`, almost 4 times more.

**3. Enforce Hard Scan Guardrails & Audit `INFORMATION_SCHEMA.JOBS_BY_USER`.**

```bash
# Refuse to run if the query would scan more than 200 MB (200,000,000 bytes):
bq query --use_legacy_sql=false --maximum_bytes_billed=200000000 \
  'SELECT name, SUM(number) AS total_births
   FROM `bigquery-public-data.usa_names.usa_1910_current`
   WHERE state = "CA"
   GROUP BY name ORDER BY total_births DESC LIMIT 5'

# Audit your actual billed bytes, slot milliseconds, and cache hits:
bq query --use_legacy_sql=false \
  'SELECT creation_time, total_bytes_processed, total_bytes_billed, total_slot_ms, cache_hit
   FROM `region-us`.INFORMATION_SCHEMA.JOBS_BY_USER
   ORDER BY creation_time DESC LIMIT 5'
```

**4. Snowflake Equivalent: Hard Credit Circuit-Breaker (`RESOURCE MONITOR`).**
On time-billed Snowflake, lock down `AUTO_SUSPEND = 60`, `STATEMENT_TIMEOUT_IN_SECONDS = 1800`, and a hard monthly credit cut-off:

```sql
CREATE OR REPLACE RESOURCE MONITOR kopiku_monthly_guardrail
  WITH CREDIT_QUOTA = 50 FREQUENCY = MONTHLY START_TIMESTAMP = IMMEDIATELY
  TRIGGERS ON 80 PERCENT DO NOTIFY ON 100 PERCENT DO SUSPEND_IMMEDIATE;

CREATE OR REPLACE WAREHOUSE kopiku_etl_wh
  WAREHOUSE_TYPE = 'STANDARD'
  WAREHOUSE_SIZE = 'XSMALL' AUTO_SUSPEND = 60 AUTO_RESUME = TRUE
  INITIALLY_SUSPENDED = TRUE STATEMENT_TIMEOUT_IN_SECONDS = 1800
  RESOURCE_MONITOR = kopiku_monthly_guardrail;
```

> 🛠 **Try it (15 min, terminal, optional if you installed `bq`).** Run the two `--dry_run` commands above on `usa_1910_current`, then run the `WHERE state = "CA"` query twice in a row and inspect `INFORMATION_SCHEMA.JOBS_BY_USER`.
>
> **You should see:** each dry run prints the bytes it would process, and `SELECT *` is several times the one-column query. The first real run of the `CA` query shows `cache_hit = false`; the identical second run is answered from the result cache, with `cache_hit = true` and `total_bytes_billed = 0` (lesson 4's `ResultCache`, on a real warehouse). Measured: the first run processed 125,447,266 bytes and billed 125,829,120 (Google rounds up to whole megabytes); the second billed `0`. Lower the limit to `20000000` and BigQuery refuses to run it: `Query exceeded limit for bytes billed`.

## @lesson Your first real cloud: load KopiKu into BigQuery, free {optional}
> **In short:** You create a free BigQuery project, load the KopiKu orders you already know, clean them with SQL, and check that the cloud gives the same numbers as your laptop did in Lab 0.2. About 60 to 90 minutes, no payment card.

> **Status:** measured on a real free BigQuery project on 24 December 2026. Every command and number below comes from that run.

**What it costs:** nothing. In the **sandbox** there is no card on the account, so Google cannot charge you. If a page offers a free trial or asks for a card, skip it.

### Step 1: create the project and connect your terminal

1. Open `https://console.cloud.google.com/bigquery` and sign in with a Google account.
2. Click the project name at the top, then **New project**. Name it `kopiku-sandbox`. Google adds numbers to make the **project ID**, for example `kopiku-sandbox-471203`. Copy the ID.
3. Install the Google Cloud CLI (part 5 of the previous lesson has the four Ubuntu and WSL2 lines; on macOS use Google's installer). It includes `bq`, the BigQuery command.
4. Sign in and choose your project. A browser window opens; if not, copy the address it prints into your browser:

```bash
gcloud auth login
gcloud config set project YOUR-PROJECT-ID
```

### Step 2: load the raw file

A **dataset** is a folder for tables. Make one, then upload the file. Every column is loaded as text on purpose: raw first, clean later (Module 1.6).

```bash
cd ~/projects/DECourse
bq mk --dataset --location=US kopiku
bq load --replace --source_format=CSV --skip_leading_rows=1 kopiku.orders_raw data/orders.csv \
  order_id:STRING,customer_id:STRING,order_ts:STRING,status:STRING,payment_method:STRING,total_idr:STRING
bq head -n 3 kopiku.orders_raw
```

You should see three orders. `Dataset ... already exists` only means you ran that line before.

### The trap: data that deletes itself

The sandbox deletes every partition **60 days after the partition's own date**, not after the day you loaded it. (We tried it: a row dated 10 January 2026 was gone in the same second it was saved, and the command reported success.) KopiKu's orders are from January 2026. Split them by that date and BigQuery removes them, with no error: the table exists and is empty. That is why the lab's SQL moves all dates forward, so that the last day becomes yesterday, and keeps the real date in `original_date`. Data that disappears by a rule is called a **retention policy**, and real companies use it on purpose.

:::ask You load data from last year into a table split by day, in the BigQuery sandbox. The load succeeds. What do you find a little later?
@options
all rows, because the 60 days start on the day you load
* an empty table: those partitions were already older than 60 days
an error message that says the dates are too old
@why
The clock of a partition starts at the partition's own date. Last year's partitions are past their 60 days the moment they arrive, so BigQuery deletes them, and no error tells you.
:::

### Step 3: clean the orders in the warehouse

Open `labs/mod-2-6/cloud/1_orders.sql` in your editor. It runs as it is, but four TODOs are missing. Write them yourself, then run:

```bash
bq query --use_legacy_sql=false < labs/mod-2-6/cloud/1_orders.sql
python3 labs/mod-2-6/cloud/check.py
```

Run the checker after each TODO. Its first `FAIL` tells you which one to do next.

### Step 4: build the table a dashboard would read

Open `labs/mod-2-6/cloud/2_daily_revenue.sql`, fill in TODO 5, and run it the same way:

```bash
bq query --use_legacy_sql=false < labs/mod-2-6/cloud/2_daily_revenue.sql
```

### Step 5: see partitioning save money

`--dry_run` tells you what a query would read, without running it. Compare the whole table with one day:

```bash
bq query --use_legacy_sql=false --dry_run 'SELECT SUM(total_idr) FROM kopiku.orders'
bq query --use_legacy_sql=false --dry_run \
  'SELECT SUM(total_idr) FROM kopiku.orders WHERE order_date = DATE_SUB(CURRENT_DATE(), INTERVAL 1 DAY)'
```

You should see `28656 bytes` and `1904 bytes`: 15 times less. BigQuery opens one day instead of thirty, but it now reads two columns (the total and the date) instead of one, so the saving is 15 times and not 30. On a table this small the bill would be the same (Google charges at least 10 MB per query), but on a 3 TB table it is the difference between 3 TB and 0.2 TB, every time.

> 🛠 **Try it (60 to 90 min, terminal, needs a free Google account).** Do steps 1 to 5 above. Before you run the checker for the last time, write down the revenue of 1 January 2026 that you got in Lab 0.2.
>
> **You should see:** `9 passed, 0 failed`, with 3,582 clean orders, 30 days, Rp 36,725,000 on 1 January and Rp 1,032,455,000 in total: the same numbers as on your laptop. The last line is a **receipt** to paste into your notes or your portfolio README. There is no app proof code for it, because not everybody can use a Google account.

### Step 6: clean up

Delete the tables when you are done, and sign out if the computer is shared:

```bash
bq rm -r -f --dataset kopiku
gcloud auth revoke
```

**What you can now say in an interview:** "I loaded raw CSV files into BigQuery, cleaned them with SQL into a partitioned table, reconciled the totals with an independent calculation, and used dry runs to show that partitioning cut the bytes read by about 15 times." Every word of it is true, because you did it.

## @lesson KopiKu on real Snowflake: the free trial {optional}
> **In short:** You load the KopiKu orders into a real Snowflake account, clean them, check the numbers against Lab 0.2, then drop a whole table by accident and bring it back with one word. About 60 to 90 minutes, no payment card.

> **Status:** measured on a real trial account (AWS, Jakarta region) on 24 December 2026.

**What it costs:** nothing, inside the trial. You get $400 of credit for 30 days, whichever ends first. After that the account is suspended, not charged, as long as you never add a card. The 30 days start when you sign up, so **sign up on the day you want to do this lesson**.

### Step 1: account and sign-in

1. Open `https://signup.snowflake.com`. Choose **Standard** edition, **AWS**, and a region near you (Singapore or Jakarta). Activate the account from the email and set up the second sign-in step (MFA).
2. In the account menu at the bottom left, open the account details and copy the **account identifier**. It looks like `ABCDEFG-XY12345`.
3. Install the `snow` command, then close and reopen the terminal so that it is found:

```bash
cd ~/projects/DECourse && source venv/bin/activate
python -m pip install uv
uv tool install --python 3.12 snowflake-cli
uv tool update-shell
```

4. Save the connection with your own account identifier and username. There is no password in it: a browser page opens, you sign in there and press **Allow**.

```bash
snow connection add --connection-name kopiku --account YOUR-ACCOUNT --user YOUR-USERNAME \
  --role SYSADMIN --authenticator OAUTH_AUTHORIZATION_CODE --client-store-temporary-credential --no-interactive
snow connection test -c kopiku
```

The page may open again when you come back after a break. That is normal: the saved sign-in is short-lived on purpose. `SYSADMIN` is a role that can create tables but cannot manage users or payments. Do not use `ACCOUNTADMIN` for daily work.

### Step 2: a computer, a folder for tables, a folder for files

Open `labs/mod-2-6/snowflake/0_setup.sql` and read it first. It makes a **warehouse** (the computer), a **database** and a **stage** (a folder for files). Then run it from the course folder and upload the orders:

```bash
snow sql -c kopiku -f labs/mod-2-6/snowflake/0_setup.sql
snow stage copy data/orders.csv @kopiku.public.landing --overwrite -c kopiku
```

**Read the line `WAREHOUSE_TYPE = 'STANDARD'`.** When we tested this without it, the new account made an **adaptive** warehouse: Snowflake answered "successfully created" and silently ignored `WAREHOUSE_SIZE` and `AUTO_SUSPEND`. Adaptive warehouses are billed per query instead of per second awake. That is not bad, but it is not what we asked for. The lesson for your job: after you create something in the cloud, **look at what you really got** (`SHOW WAREHOUSES;`). The checker does this for you in step 2.

### Step 3: load the raw file

```bash
snow sql -c kopiku -f labs/mod-2-6/snowflake/1_raw.sql
```

The file runs `COPY INTO` twice. The first one loads `3634` rows. The second one says `Copy executed with 0 files processed`: Snowflake remembers which files a table has already loaded, so running a load twice does not double your data (idempotency, Module 1.2).

### Step 4: clean orders

Open `labs/mod-2-6/snowflake/2_orders.sql`. It runs as it is, but three TODOs are missing. Write them yourself and run the checker after each one:

```bash
snow sql -c kopiku -f labs/mod-2-6/snowflake/2_orders.sql
python3 labs/mod-2-6/snowflake/check.py
```

### Step 5: one row per day

Fill in TODO 4 in `labs/mod-2-6/snowflake/3_daily_revenue.sql`, then:

```bash
snow sql -c kopiku -f labs/mod-2-6/snowflake/3_daily_revenue.sql
python3 labs/mod-2-6/snowflake/check.py
```

### Step 6: an accident, and the rescue

Read `labs/mod-2-6/snowflake/4_rescue.sql`, guess what each line will print, then run it:

```bash
snow sql -c kopiku -f labs/mod-2-6/snowflake/4_rescue.sql
python3 labs/mod-2-6/snowflake/check.py
```

Two things happen that a normal database cannot do:

- **`CLONE`** makes a full test copy at once and without extra storage, because both tables point to the same files. You delete all `3582` rows in the copy, and the real table still has `3582`.
- **`UNDROP`** brings back a table that was dropped. By default Snowflake keeps dropped data for one day.

:::ask You must test a risky UPDATE on a table of 2 TB. What is the safest cheap way?
@options
run it on the real table late at night
* clone the table and run it on the clone
export the table to CSV as a backup first
@why
A clone is ready in seconds and costs storage only for the rows you change. If the UPDATE is wrong you drop the clone, and nobody notices. An export of 2 TB takes hours, and the real table is still at risk.
:::

> 🛠 **Try it (60 to 90 min, terminal and browser, needs a free Snowflake trial).** Do steps 1 to 6.
>
> **You should see:** `8 passed, 0 failed`, also after the rescue, with 3,582 orders, 30 days and Rp 1,032,455,000: the same as in Lab 0.2. The last line is a **receipt** for your notes or portfolio README. There is no app proof code for it, because not everybody can open an account.

### Step 7: clean up

```bash
snow sql -c kopiku -f labs/mod-2-6/snowflake/9_cleanup.sql
snow connection remove kopiku
```

**What you can now say in an interview:** "I loaded files into Snowflake from a stage with COPY INTO, cleaned and reconciled the data, used clones for safe tests and restored a dropped table. I also check what a CREATE statement really made, because I once got a different kind of warehouse than I asked for."

## @lesson Loading from Python, who may read what, and small tables for dashboards {optional}
Three things you do in your first weeks with any cloud warehouse: load a table from Python, give somebody access, and make a slow dashboard fast. This is an extra lesson: you can skip it on your first pass.

### 1. Load a table from Python

The rule from Module 1.2 stays: one big load, never a loop of `INSERT`s. Each warehouse has a function for it. It turns your DataFrame into Parquet, puts it into storage and starts one load job:

```python
# --- A. SNOWFLAKE: Bulk Arrow/Parquet Load via write_pandas + Parameterized Query ---
import snowflake.connector
from snowflake.connector.pandas_tools import write_pandas

conn = snowflake.connector.connect(
    user="SVC_ELT_LOADER",
    account="kopiku-ap-southeast-1",
    private_key_file="/secrets/rsa_key.p8",   # Key-pair auth (never hardcode passwords!)
    warehouse="WH_LOADING_XS",
    database="PROD_DW",
    schema="RAW"
)
# Stages compressed Parquet chunks in parallel & runs COPY INTO under the hood:
success, nchunks, nrows, _ = write_pandas(conn, cleaned_df, "STG_ORDERS", auto_create_table=False)

# Always use parameterized placeholders (%s), NEVER f-strings, to prevent SQL injection:
with conn.cursor() as cur:
    cur.execute("SELECT COUNT(*) FROM STG_ORDERS WHERE order_date = %s", ("2026-02-02",))

# --- B. GOOGLE BIGQUERY: Zero-Copy Arrow/Parquet Load Job ---
from google.cloud import bigquery

bq = bigquery.Client(project="kopiku-prod")
job_config = bigquery.LoadJobConfig(
    write_disposition=bigquery.WriteDisposition.WRITE_TRUNCATE,
    time_partitioning=bigquery.TimePartitioning(field="order_date"),
    clustering_fields=["store_id", "status"],
)
# Uploads DataFrame as compressed Parquet to Colossus in a single batch job:
load_job = bq.load_table_from_dataframe(
    cleaned_df, "kopiku-prod.raw_kopiku.stg_orders$20260202", job_config=job_config
)
load_job.result()  # Waits for atomic partition replacement
```

Look at three details. The program has **its own user** (`SVC_ELT_LOADER`) and a key file, never your password. The value in the query goes through `%s`, never through an f-string, so nobody can smuggle SQL into it. And `$20260202` with `WRITE_TRUNCATE` replaces **one day**: you may run it twice.

### 2. Give access to a role, not to a person

Ten analysts need the same 40 tables. If you give the rights to each person, you write 400 rules, and when somebody leaves, one is forgotten. So give the rights to a **role**, and give the role to people. This is **RBAC**, role-based access control:

```sql
-- Snowflake / Warehouse RBAC Least-Privilege Pattern:
CREATE ROLE IF NOT EXISTS ROLE_ELT_WRITER;
CREATE ROLE IF NOT EXISTS ROLE_BI_READER;

GRANT USAGE ON WAREHOUSE WH_BI_XS TO ROLE ROLE_BI_READER;
GRANT USAGE ON DATABASE PROD_DW TO ROLE ROLE_BI_READER;
GRANT USAGE ON SCHEMA PROD_DW.MARTS TO ROLE ROLE_BI_READER;

-- Grant read access to all current AND future mart tables automatically:
GRANT SELECT ON ALL TABLES IN SCHEMA PROD_DW.MARTS TO ROLE ROLE_BI_READER;
GRANT SELECT ON FUTURE TABLES IN SCHEMA PROD_DW.MARTS TO ROLE ROLE_BI_READER;

-- Assign functional role to the Looker/Tableau service account:
GRANT ROLE ROLE_BI_READER TO USER SVC_LOOKER_BI;
```

The two habits that matter: `FUTURE TABLES` also covers the tables you build tomorrow. And no pipeline runs as the administrator, because a mistake there can delete everything.

### 3. A small table for the dashboard

A dashboard shows revenue per day and shop. The fact table has 2 billion rows. If the chart reads it at every click, it is slow and you pay each time. Sum it **once per night** into a small table with one row per day, shop and category, a **rollup**. With 50,000 rows it is 40,000 times smaller.

The price: a rollup can only answer questions about its own columns. Try it:

:::drill python Can the small table answer it?
Write `pick_table(question_columns, rollups)`. `rollups` is a dictionary: table name to `(columns, rows)`. Return the name of the **smallest** rollup that has all the columns of the question. When no rollup has them all, return `"fact_orders"`.
@starter
# write your function below this line

@check
defines("pick_table") ## Define pick_table(question_columns, rollups).
pick_table(["day"], {"by_day": (["day"], 365), "by_day_shop": (["day", "shop"], 50000)}) == "by_day" ## Both could answer: take the smaller one.
pick_table(["shop"], {"by_day": (["day"], 365), "by_day_shop": (["day", "shop"], 50000)}) == "by_day_shop" ## Only one of them knows the shop.
pick_table(["customer"], {"by_day": (["day"], 365)}) == "fact_orders" ## Nobody knows the customer: use the big table.
pick_table(["day"], {}) == "fact_orders" ## No rollups at all.
@hint
Collect `(rows, name)` for every rollup where `set(question_columns) <= set(columns)`, then take `min(...)`.
@solution
def pick_table(question_columns, rollups):
    fits = [(rows, name) for name, (columns, rows) in rollups.items()
            if set(question_columns) <= set(columns)]
    return min(fits)[1] if fits else "fact_orders"
:::

**Or let the warehouse keep the small table for you?** That is a materialized view: Lesson 15.

**And files that stay outside?** An **external table** lets the warehouse read Parquet files in your bucket without loading them. That is good for old logs that you open twice a year. For a dashboard that is opened every day, load the data into a **native table**: the warehouse then knows more about it and reads less.

> 🛠 **Try it (15 min, Python with DuckDB).** Generate `data/orders.csv` first if it is not present yet (`python3 labs/shared/shopgen.py --out data`). Load the rows of `data/orders.csv` whose `total_idr` is all digits and whose `order_ts` survives `TRY_CAST`, and make a bigger fact table by repeating them 300 times (`CROSS JOIN range(300)`), with `order_date`, `payment_method`, `status` (lowercased and trimmed: the file spells it several ways) and `total_idr`. Build a rollup at the grain `(order_date, payment_method, status)` with `count(*)` and `sum(total_idr)`. Answer the dashboard question "revenue per payment method, not cancelled, 10 to 16 January" from both tables, check that the answers are identical, and time each query five times.
>
> **You should see:** `1061700` fact rows and `557` rollup rows, the same four totals from both (`bank_transfer` first with `20436000000`), and a median of about `13` ms on the fact table against `3` ms on the rollup. On a warehouse that bills by bytes scanned the gap is in money as well as time. The rollup only works because every filter the dashboard offers is a column of its grain: ask it for revenue per customer and it cannot answer. Measured with DuckDB 2.0.1 on the course's default data.

## @part The Microsoft data stack

## @lesson Azure and Microsoft Fabric: ADLS, Data Factory, Synapse and OneLake {optional}
Azure appears in **41.7%** of 1,134 data engineering postings in TalentHub (2026-07-23 to 2026-11-21), more than AWS (41.4%) or Google Cloud (28.0%) in the same count. **Azure Data Factory** appears in 17.1%, **Microsoft Fabric** in 10.7% and **Azure Synapse** in 10.1%. None of it is new to you: every Microsoft service below does a job you have already done with open tools in this course. Learn the mapping and the names, and a job post full of Microsoft words becomes readable.

| What you built in this course | On Azure | In Microsoft Fabric |
|---|---|---|
| Object storage (S3 in Module 2.1) | **ADLS Gen2**: Blob Storage with a hierarchical namespace, so folders are real and renames are cheap | **OneLake**, built on ADLS: one lake for the whole organisation |
| Ingestion and orchestration (Modules 1.6, 2.4) | **Azure Data Factory** pipelines | **Data Factory** in Fabric (pipelines and Dataflow Gen2) |
| Warehouse SQL (Module 2.6, T-SQL in 1.3) | **Synapse** dedicated SQL pool, **Azure SQL Database** | **Fabric Warehouse** (T-SQL) |
| Spark (Module 3.1) | **Azure Databricks**, Synapse Spark pools | Fabric **Data Engineering** (notebooks, Spark) |
| Lakehouse tables (Module 2.2) | Delta tables on ADLS | **Lakehouse** items: Delta Parquet or Iceberg tables in OneLake |
| Streaming (Modules 3.2, 3.3) | **Event Hubs** (it also accepts Kafka clients) | **Real-Time Intelligence** |
| BI (Module 1.4) | **Power BI** | Power BI, reading OneLake directly |

**Azure Data Factory (ADF) in six words.** Microsoft's documentation defines the pieces, and each maps to something you know:
- A **pipeline** is "a logical grouping of activities that together perform a task": the DAG of Module 2.4.
- An **activity** is one step: *Copy* (move data between stores), *Lookup* (read a value), *Stored Procedure*, *Notebook*, *ForEach*, *If Condition*.
- A **linked service** is "much like" a connection string: where a store is and how to log in.
- A **dataset** is "a named view of data" inside a linked service: one table, one folder, one file pattern.
- A **trigger** starts pipelines: on a wall-clock schedule, on demand, and other types such as tumbling windows and storage events.
- An **integration runtime** is the compute that does the work. The Azure one reaches public endpoints; a **self-hosted integration runtime** is a small program you install inside the company network, so ADF can reach an on-premises SQL Server or a private network without opening it to the internet. Companies that keep data on their own servers, banks among them, connect ADF this way.

Activities pass values with expressions such as `@{activity('LookupOldWaterMarkActivity').output.firstRow.WatermarkValue}`, and every pipeline is stored as JSON, which ADF can keep in Git. Treat that JSON like code: review it, version it, deploy it through CI (Module 3.4), never only click it together in the portal.

**Synapse and Fabric.** Synapse (2019) put a warehouse, Spark and pipelines in one Azure workspace. **Fabric** (2023) goes further: it is software as a service with one lake for every workload. Microsoft says the Fabric engines (T-SQL, Spark, Analysis Services and others) all store tables in OneLake in the open **Delta Parquet** format, so a table written by the warehouse can be read by a Spark notebook without copying. Two Fabric ideas come straight from *Fundamentals of Data Engineering*:
- A **shortcut** is "an object in OneLake that points to other storage locations" (ADLS, S3, Google Cloud Storage and more); it "behaves like a symbolic link". Reading through a shortcut is **data virtualization**: the data stays where it is and is queried in place.
- **Mirroring** "continuously replicates data from an operational database into OneLake as analytics-ready Delta tables": change data capture (Module 3.2) as a managed feature.

Microsoft publishes a migration plan and a *Fabric Migration Assistant* for moving Synapse dedicated SQL pools to Fabric Warehouse, which tells you which way the platform is heading: expect existing Synapse systems in brownfield jobs and Fabric in new projects.

**Practising without a company account.** The next lesson runs Data Factory and a data lake on a real Azure account. The Fabric and Synapse parts of this lesson were not run for this course. Your options: a **Fabric trial** gives free access for 60 days (as an F4 or F64 capacity); **Azure for Students** gives US$100 of credit with no credit card, using an academic e-mail address; a normal Azure account gives some services free for the first 12 months. Everything else runs locally: T-SQL in Docker (Module 1.3), Delta tables with `deltalake` (Module 2.2), Power BI Desktop on Windows (Module 1.4), and the Data Factory pattern below.

**Inheriting a GUI ETL tool.** Besides Data Factory, postings name **SSIS** (SQL Server Integration Services, 6.1%), **Talend** (4.7%), **Informatica** (4.1%) and **Pentaho** (2.0%); counting Data Factory and managed connectors such as Fivetran, **30.2%** name at least one tool of this kind. You will more often maintain or migrate these than start with them, and they share one shape:
- **Connections** (SSIS *connection managers*, ADF *linked services*): where each source and target lives. List them first; they are your lineage.
- **Control flow**: the order of steps and what happens on failure (in SSIS, tasks joined by *precedence constraints*). This is the DAG.
- **Data flow**: source, transformations (lookups, derived columns, conditional splits), destination. Most of the business logic hides here, or in the SQL of an *Execute SQL* task that calls a stored procedure.
- **Parameters and variables**: dates, paths and environment names, the things that change between runs.
- **Schedule**: SSIS packages are usually deployed to the SSIS catalog (`SSISDB`) and started by **SQL Server Agent** jobs; check the Agent history before you change anything.

An SSIS package is a `.dtsx` file, which is XML: you can search it with `grep` for table names and SQL, and diff two versions in Git. To migrate one, do what the strangler fig pattern of Lesson 7 says: rebuild one output at a time, run old and new side by side, compare row counts and totals, and switch only when they agree. Managed connectors (Fivetran, Airbyte, Data Factory's copy activity) only do the *extract and load* part: the transformation moves to SQL or dbt.

> 🛠 **Try it (25 min, SQL Server in Docker from Module 1.3).** Microsoft's tutorial *Incrementally copy a table using Azure portal* builds the most common ADF pattern: two **Lookup** activities read the old watermark (from a `watermarktable`) and the new one (`MAX(LastModifytime)` of the source), a **Copy** activity copies the rows with `LastModifytime > old AND <= new`, and a **Stored Procedure** activity, `usp_write_watermark`, saves the new watermark. Create the tutorial's `data_source_table` (5 people, modified 2017-09-01 to 2017-09-05), its `watermarktable` (starting at 2010-01-01) and `usp_write_watermark` in your `kopiku` database. Then write `usp_run_pipeline @run_no` that does the four activities in order, copying into a `sink_copy` table that records `run_no`. Run it; add the tutorial's rows 6 (2017-09-06 02:23) and 7 (2017-09-07 09:01) and run again; run once more with no change. Last, insert row 8 with `LastModifytime` 2017-09-06 23:00, as if it had been held up somewhere, and run a fourth time. Compare the rows in the source with the rows copied.
>
> **You should see:** run 1 moves the watermark from `2010-01-01` to `2017-09-05 08:06` and copies `5` rows, run 2 copies `2`, run 3 copies `0`. Run 4 also copies `0`: row 8 is stamped before the saved watermark (`2017-09-07 09:01`), so the source ends with `8` rows and the copy with `7`, and no error tells you. A watermark trusts the source's clock. This is the "ties and late updates" problem of Module 1.6, and the cure is the same: re-read a small overlap before the watermark and make the load idempotent, or select by the time rows were loaded rather than a business timestamp, as the dbt model of Module 2.3 does. Measured on SQL Server 2025 (17.0) in Docker.

## @lesson KopiKu on real Azure: a data lake and Data Factory {optional}
> **In short:** You build a data lake and a Data Factory pipeline on real Azure from one file, watch the pipeline fail because it has no permission, fix that, and turn the KopiKu CSV into Parquet. About 90 minutes. This one needs a payment card for the sign-up.

> **Status:** measured on a real free account (Singapore region) on 24 December 2026.

**What it costs, and the card.** Azure asks for a phone number and a credit or debit card (not prepaid) to check who you are, with a temporary hold of about $1. You get $200 of credit for 30 days. By Microsoft's price list, one run of this pipeline costs about $0.02, so the whole lab stays under $1 of that credit. **If you do not want to give a card, skip this lesson**: reading it is enough to follow a job interview, and the pattern runs locally in the previous lesson.

Three rules keep it free: never press **Upgrade** or **Remove spending limit**, make everything in one resource group, and delete that group on the same day.

### Step 1: account and sign-in

1. Sign up at `https://azure.microsoft.com/free` and choose the **free account**, not pay-as-you-go.
2. Install the `az` command (on macOS: `brew install azure-cli`), then close and reopen the terminal:

```bash
cd ~/projects/DECourse && source venv/bin/activate
python -m pip install uv duckdb
uv tool install --python 3.12 --prerelease allow azure-cli
uv tool update-shell
```

3. Sign in (a browser page opens; press Enter if the terminal asks you to choose a subscription) and check your safety net:

```bash
az login
az rest --method get --url "https://management.azure.com/subscriptions/$(az account show --query id -o tsv)?api-version=2022-12-01" --query subscriptionPolicies.spendingLimit
```

The second command must print `"On"`: when the credit is finished, Azure stops your services instead of charging the card. If it prints `"Off"`, stop here.

### Step 2: build everything from one file

Open `labs/mod-2-6/azure/main.bicep` and read the comments. **Bicep** is Azure's language for infrastructure as code, like Terraform in Module 3.4. The file describes a **storage account** with two containers (`raw` and `clean`) and a **Data Factory** with the pieces of the previous lesson: a linked service, two datasets and a pipeline with one Copy activity. Build it, then upload the orders:

```bash
az group create -n kopiku-lab -l southeastasia
az deployment group create -g kopiku-lab -n kopiku -f labs/mod-2-6/azure/main.bicep --query properties.provisioningState
LAKE=$(az storage account list -g kopiku-lab --query '[0].name' -o tsv)
az storage blob upload --account-name $LAKE -c raw -n orders.csv -f data/orders.csv --auth-mode key --overwrite
```

The first build takes two to three minutes and prints `"Succeeded"`. A **resource group** is a folder for everything in one project: you delete the folder, and everything in it is gone. You can look at the pipeline in the browser at `https://adf.azure.com`.

### Step 3: run it, and read the error

```bash
python3 labs/mod-2-6/azure/lab.py run 2026-01-31
```

It fails after about 40 seconds, on purpose: `AdlsGen2ForbiddenError`. The factory exists and the file exists, but nobody told the lake that this factory may open it. This is one of the most common errors in a first week with Azure, so read it once calmly: which container, which path, `Forbidden`.

### Step 4: give the right permission, and not more

Do TODO 1 in `main.bicep`: remove the `//` in front of the lines and choose the role. The factory has a **managed identity**, an account that belongs to the machine. You give that identity a role on the lake, so there is no password or key in the pipeline that somebody could leak.

```bash
az deployment group create -g kopiku-lab -n kopiku -f labs/mod-2-6/azure/main.bicep --query properties.provisioningState
python3 labs/mod-2-6/azure/lab.py run 2026-01-31
python3 labs/mod-2-6/azure/lab.py check
```

**Still `Forbidden`?** A new permission can take some minutes to arrive. If the checker says `PASS` for step 4, your file is right: wait two to five minutes and run the pipeline again.

### Step 5: retry, and one folder per day

Do TODO 2 and TODO 3, build again, and run the same day **twice**:

```bash
az deployment group create -g kopiku-lab -n kopiku -f labs/mod-2-6/azure/main.bicep --query properties.provisioningState
python3 labs/mod-2-6/azure/lab.py run 2026-01-31
python3 labs/mod-2-6/azure/lab.py run 2026-01-31
python3 labs/mod-2-6/azure/lab.py check
```

When we tested this, the retry was useful at once: we did steps 4 and 5 together, and the new permission had not arrived everywhere, so the first try was still `Forbidden`. The retry 30 seconds later copied `3634` rows, and the run ended well with nobody awake. Two runs of one day still give one file with `3634` rows, because both write the same path: the pipeline is idempotent (Module 1.2). The Parquet file is 85 KB, the CSV was 195 KB.

:::ask The pipeline says Forbidden on the lake. What do you give the factory?
@options
the storage account key, saved in the linked service
* a role that can write files, on this one lake only
the Owner role on the subscription, so it never fails
@why
A role on one lake is enough to do the job and nothing else. A saved key opens the whole storage account to anybody who reads it, and Owner on the subscription lets one broken pipeline delete everything. "Least privilege" is the interview word for this.
:::

> 🛠 **Try it (90 min, terminal and browser, needs a free Azure account with a card).** Do steps 1 to 5, then step 6 on the same day.
>
> **You should see:** `7 passed, 0 failed`. The checker downloads your Parquet file, cleans it with the rules of Lab 0.2 and gets 3,582 orders and Rp 1,032,455,000. The last line is a **receipt** for your notes or portfolio README. There is no app proof code for it, because not everybody can open an account.

### Step 6: delete it today

```bash
az group delete -n kopiku-lab --yes
az group list --query '[].name'
az logout
```

Deleting takes some minutes. The list must not show `kopiku-lab` any more: **look, do not assume**. Most surprise cloud bills are things that somebody forgot to delete.

**What you can now say in an interview:** "I deployed a data lake and a Data Factory pipeline with Bicep, gave the factory least-privilege access through its managed identity, and made the daily load idempotent with retries and one folder per day."

## @part The Amazon data stack

## @lesson KopiKu on real AWS: S3, Glue and Athena {optional}
> **In short:** You put the KopiKu file in S3, work as a limited user instead of the all-powerful main login, clean the data with SQL in Athena, and see how a good table layout cuts the bytes you pay for by hundreds of times. About 90 minutes.

> **Status:** measured on a real Free plan account (Singapore region) on 24 December 2026.

**What it costs.** New customers can choose the **Free plan**: $100 of credit, for up to six months, and AWS does not charge you unless you upgrade. Some people are asked for a payment card, some are not. This lab uses less than $0.05 of the credit. Two rules: choose **Free**, not Paid, and never press **Upgrade**. If you already have an older AWS account it may have no Free plan: then real charges are possible, so read this lesson and practise on BigQuery instead.

### Step 1: account, sign-in and a $1 alarm

1. Sign up at `https://aws.amazon.com/free`, choose the **Free plan**, and turn on the second sign-in step (MFA) for the main login. If AWS says "not signed up" for a service, the account is still being activated: finish any open sign-up step and wait.
2. Install the `aws` command (Ubuntu and WSL2; on macOS: `brew install awscli`):

```bash
sudo apt install -y unzip curl
cd ~ && curl -o awscliv2.zip https://awscli.amazonaws.com/awscli-exe-linux-x86_64.zip
unzip -q awscliv2.zip && sudo ./aws/install && rm -r aws awscliv2.zip
```

3. Sign in with your main login. A browser page opens; no password or key is saved. The last command must show `"accountPlanType": "FREE"`:

```bash
aws configure set region ap-southeast-1 --profile kopiku-admin
aws login --profile kopiku-admin
aws freetier get-account-plan-state --profile kopiku-admin --region us-east-1
```

4. Set an alarm **before** you create anything. Put your own e-mail address in place of `YOUR-EMAIL`. You get a message when the use of one month passes $0.50, even while the credit still pays for it:

```bash
cd ~/projects/DECourse
ID=$(aws sts get-caller-identity --profile kopiku-admin --query Account --output text)
aws budgets create-budget --profile kopiku-admin --region us-east-1 --account-id $ID \
  --budget file://labs/mod-2-6/aws/budget.json --notifications-with-subscribers \
  '[{"Notification":{"NotificationType":"ACTUAL","ComparisonOperator":"GREATER_THAN","Threshold":50},"Subscribers":[{"SubscriptionType":"EMAIL","Address":"YOUR-EMAIL"}]}]'
```

### Step 2: build the lab from one file

Read `labs/mod-2-6/aws/stack.yaml`, then build it. **CloudFormation** is the AWS cousin of Terraform (Module 3.4), and a **stack** is everything it built together.

```bash
aws cloudformation deploy --profile kopiku-admin --stack-name kopiku-lab \
  --template-file labs/mod-2-6/aws/stack.yaml --capabilities CAPABILITY_NAMED_IAM
```

It takes about a minute and makes four things:

- **S3 bucket**: the storage, closed to the internet.
- **Glue database**: the **catalog**, a list of tables. It knows names, columns and places; the data stays in S3.
- **Athena workgroup**: the place where SQL runs. Athena has no server to start: you pay for the bytes a query reads. This workgroup stops any query that reads more than 100 MB.
- **A limited user**, `kopiku-lab`.

### Step 3: stop using the main login

The main login (**root**) can delete everything and close the account, so nobody does daily work with it.

1. In the browser open **IAM**, **Users**, `kopiku-lab`, **Security credentials**, **Enable console access**. Choose your own password and leave "must create a new password" **unticked**.
2. Open a **private window** and sign in at `https://YOUR-ACCOUNT-NUMBER.signin.aws.amazon.com/console` as `kopiku-lab` (`echo $ID` shows the number).
3. Connect the terminal as that user. If your normal browser window opens, copy the link from the terminal into the private window, or you will be root again:

```bash
aws configure set region ap-southeast-1 --profile kopiku
aws login --profile kopiku
aws sts get-caller-identity --profile kopiku
aws s3 ls --profile kopiku
```

The third command must end with `user/kopiku-lab`. The last one must **fail** with `AccessDenied`: this user may open the lab's bucket but may not even list the others. An error you wanted is a good result.

### Step 4: raw file, first table

```bash
aws s3 cp data/orders.csv s3://kopiku-lab-$ID/raw/orders/orders.csv --profile kopiku
python3 labs/mod-2-6/aws/lab.py run labs/mod-2-6/aws/1_raw.sql
```

You should see `raw_rows=3634`. Nothing was loaded: an **external table** only says "the files in this folder look like this". That is the difference with BigQuery and Snowflake, where you load first.

### Step 5: clean orders, as Iceberg

Open `labs/mod-2-6/aws/2_orders.sql`. It runs as it is, but four TODOs are missing. Write them and run the checker after each one. The result is an **Iceberg** table (Module 2.2) that Athena writes into your own bucket.

```bash
python3 labs/mod-2-6/aws/lab.py run labs/mod-2-6/aws/2_orders.sql
python3 labs/mod-2-6/aws/lab.py check
```

### Step 6: one row per day

Fill in TODO 5 in `labs/mod-2-6/aws/3_daily_revenue.sql`, then:

```bash
python3 labs/mod-2-6/aws/lab.py run labs/mod-2-6/aws/3_daily_revenue.sql
python3 labs/mod-2-6/aws/lab.py check
```

### Step 7: the bill, in bytes

```bash
python3 labs/mod-2-6/aws/lab.py run labs/mod-2-6/aws/4_cost.sql
```

The same kind of question, three times. We measured:

| Table | Bytes scanned | Compared with the CSV |
|---|---|---|
| Raw CSV | 195,075 | 1 |
| Clean Iceberg table (Parquet inside) | 8,876 | 22 times less |
| Clean table, one day | 298 | 655 times less |

Parquet reads only the column you ask for; the partition reads only the day you ask for. On a table this small the bill is the same, because Athena counts at least 10 MB per query. On 1 TB of CSV it is the difference between about $5 and some cents, for every query, every day.

:::ask An Athena query on a big CSV table is slow and expensive. What do you change first?
@options
use a bigger server for the Athena queries
* save it as Parquet, partitioned by the date
add an index to the customer_id column in S3
@why
Athena bills the bytes it reads, so you make it read less: Parquet skips columns and partitions skip days. There is no server to make bigger and no index to add, because the table is only files in S3.
:::

> 🛠 **Try it (90 min, terminal and browser, needs a free AWS account).** Do steps 1 to 7, then step 8 on the same day.
>
> **You should see:** `10 passed, 0 failed`, with 3,582 orders, 30 days and Rp 1,032,455,000: the same as in Lab 0.2 and in every other cloud. The last line is a **receipt** for your notes or portfolio README. There is no app proof code for it, because not everybody can open an account.

### Step 8: delete it today, keep the alarm

```bash
aws s3 rm s3://kopiku-lab-$ID --recursive --profile kopiku-admin
aws iam delete-login-profile --user-name kopiku-lab --profile kopiku-admin
aws iam detach-user-policy --user-name kopiku-lab --policy-arn arn:aws:iam::aws:policy/IAMUserChangePassword --profile kopiku-admin
aws cloudformation delete-stack --stack-name kopiku-lab --profile kopiku-admin
aws cloudformation wait stack-delete-complete --stack-name kopiku-lab --profile kopiku-admin
aws s3 ls --profile kopiku-admin
aws logout --all
```

The list of buckets must be empty. The third command removes a permission that the browser can add when you enable the password; if it answers `NoSuchEntity`, there was nothing to remove, go on. When we tested this without that line, the wait command said `DELETE_FAILED` and the user stayed behind: a stack can only delete what it made itself. If you see that, run the first three commands again, then the last ones. Keep the $1 alarm: it is free.

**What you can now say in an interview:** "I built a small lakehouse on AWS with S3, Glue and Athena, deployed it with CloudFormation, worked with a least-privilege user instead of root, and cut the bytes scanned by a factor of 655 with Parquet and partitions."

## @part Saved answers

## @lesson Materialized views: save the answer, and know how old it is
Forty people open the same dashboard every morning. Forty times the warehouse adds up the same two billion rows and finds the same number. Why not calculate it once and keep the answer? That is easy. The difficult part comes one minute later, when a new sale arrives and the saved answer is **old**.

### A saved question and a saved answer

| | What is stored | Reading it | Is it new? |
|---|---|---|---|
| **View** | the question (the SQL) | slow: calculates every time | always |
| **Materialized view** | the question **and** the answer | fast | only since the last **refresh** |
| **Your own table** | the answer | fast | when your pipeline has run |

Watch the answer become old. SQLite has no materialized views, so a table plays that part:

:::sqlsteps The answer becomes old
@data kopiku
@stage 1. Save the question and save the answer
CREATE VIEW v_status AS SELECT status, COUNT(*) AS orders FROM orders GROUP BY status; CREATE TABLE saved_status AS SELECT * FROM v_status; SELECT * FROM saved_status ORDER BY status
@say
The view keeps only the SQL. The table keeps these rows.
@stage 2. A new order arrives. Ask the view
INSERT INTO orders VALUES (900, 1, '2026-01-31', 'paid', 'card', 0); SELECT * FROM v_status WHERE status = 'paid'
@say
The view calculates again, so it knows the new order.
@stage 3. Ask the saved answer
SELECT * FROM saved_status WHERE status = 'paid'
@say
One order fewer. Nothing is broken and there is no error: the answer is simply from before.
@stage 4. Refresh: throw the answer away and calculate again
DELETE FROM saved_status; INSERT INTO saved_status SELECT * FROM v_status; SELECT * FROM saved_status WHERE status = 'paid'
@say
Now they are the same again, until the next order.
:::

:::talk Two numbers in one meeting
@teacher The sales manager says: "Today we have 701 million." The finance manager looks at the dashboard and says: "No, 700." Both look at you.
@ask The dashboard reads a materialized view that is refreshed every hour. What do you check first?
@choice Whether the SQL of the dashboard has a mistake | Possible, but it was right yesterday. There is a much quicker check. Try again.
@choice * When the view was last refreshed | Yes. If the last refresh was 40 minutes ago, both numbers are right, each for its own moment. Nobody made a mistake.
@choice Whether somebody deleted one million of revenue | Do not start with the worst idea. Try again.
@teacher Better: make this question unnecessary. Write "as of 09:00" under every number that comes from a saved answer. One small line saves you many meetings.
:::

### Refresh: who has to wait?

In PostgreSQL you say when:

```sql
CREATE MATERIALIZED VIEW mv_daily AS
SELECT day, shop, count(*) AS sales, sum(total_idr) AS revenue_idr FROM sales GROUP BY day, shop;

REFRESH MATERIALIZED VIEW mv_daily;                  -- readers must wait
CREATE UNIQUE INDEX ON mv_daily (day, shop);
REFRESH MATERIALIZED VIEW CONCURRENTLY mv_daily;     -- readers see the old answer until the new one is ready
```

Two things surprise people. PostgreSQL never refreshes by itself: without a schedule the answer stays old for ever. And a refresh calculates **everything** again, even if only one row is new.

### Each warehouse has other rules

The name is the same, the promise is not. This is a favourite interview question:

| | Who refreshes | Can you read an old answer? | Good to know |
|---|---|---|---|
| **PostgreSQL** | you | yes | any query is allowed; always the full calculation |
| **BigQuery** | BigQuery, normally 5 to 30 minutes after a change | no, for the normal (incremental) kind: it adds the newest rows while you read | even a query on the **big** table can use the saved answer by itself (*smart tuning*) |
| **Snowflake** | Snowflake, in the background, and you pay for that work | no | one table only, no joins; needs the Enterprise Edition |

For joins, Snowflake has the **dynamic table**: you write the query and the age you accept (`TARGET_LAG = '1 hour'`), and Snowflake keeps it that fresh.

**We tried it on real accounts** (December 2026, 2 million sales, then one new sale):

| Asked directly after the new sale | Answer | What we saw |
|---|---|---|
| BigQuery, materialized view | new | it read 1,616 bytes: the saved answer plus the one new row |
| Snowflake, materialized view | new | the view itself was 56 seconds behind, and the answer was still right |
| Snowflake, dynamic table with `TARGET_LAG = '1 minute'` | **old** | 30 seconds later it was right |

A materialized view with a join worked in BigQuery. Snowflake said `Join types [INNER_JOIN] not allowed in view definition`. Two things we did not measure and took from the makers' documentation: the 5 to 30 minutes, and the Enterprise Edition (our trial has it; if you chose Standard for the trial in Lesson 10, expect an error). Rules change: read the page again before you decide.

### Or build the small table yourself

Lesson 11 showed the rollup, and Module 2.3 the incremental model of dbt. They are saved answers too, but **you** decide what is calculated again. If only today's sales are new, replace only today:

:::drill sql Refresh only one day
The table `saved_daily` holds one row per day, but the row of `2026-01-10` is wrong (a late order arrived). Replace **only that day**: delete it, then insert it again, calculated from `orders`. Two statements. It must be safe to run twice.
@data kopiku
@verify
SELECT order_date, orders FROM saved_daily WHERE order_date BETWEEN '2026-01-09' AND '2026-01-15' ORDER BY order_date
@starter
CREATE TABLE IF NOT EXISTS saved_daily AS
SELECT order_date, 0 AS orders FROM orders WHERE order_date = '2026-01-10' GROUP BY order_date
UNION ALL
SELECT order_date, COUNT(*) FROM orders WHERE order_date <> '2026-01-10' GROUP BY order_date;
-- write your two statements below this line

@check
/delete\s+from\s+saved_daily\s+where/ ## Delete one day, not the whole table: you need a WHERE.
/insert\s+into\s+saved_daily/ ## Then insert the day again.
@hint
`DELETE FROM saved_daily WHERE order_date = '2026-01-10';` and then `INSERT INTO saved_daily SELECT order_date, COUNT(*) FROM orders WHERE ... GROUP BY order_date;`
@solution
CREATE TABLE IF NOT EXISTS saved_daily AS
SELECT order_date, 0 AS orders FROM orders WHERE order_date = '2026-01-10' GROUP BY order_date
UNION ALL
SELECT order_date, COUNT(*) FROM orders WHERE order_date <> '2026-01-10' GROUP BY order_date;
DELETE FROM saved_daily WHERE order_date = '2026-01-10';
INSERT INTO saved_daily SELECT order_date, COUNT(*) FROM orders WHERE order_date = '2026-01-10' GROUP BY order_date;
:::

### Is it worth it?

A saved answer is not free. Every refresh costs about as much as asking the big question once. It pays when people read **more often** than you refresh:

:::drill python Save the answer, or ask again?
Write `cheaper(reads, refreshes, big, small)` for one day. Without a saved answer, every read costs `big`. With one, every refresh costs `big` and every read costs `small`. Return `"save"` when saving is cheaper, otherwise `"ask"` (also when both cost the same: fewer things to look after).
@starter
# write your function below this line

@check
defines("cheaper") ## Define cheaper(reads, refreshes, big, small).
cheaper(400, 1, 8000, 10) == "save" ## 400 readers, one refresh per night.
cheaper(5, 24, 8000, 10) == "ask" ## Refreshed every hour for five readers: 24 big questions instead of 5.
cheaper(1, 1, 8000, 0) == "ask" ## The same cost: keep it simple.
@hint
Compare `refreshes * big + reads * small` with `reads * big`.
@solution
def cheaper(reads, refreshes, big, small):
    return "save" if refreshes * big + reads * small < reads * big else "ask"
:::

> 🛠 **Try it (15 min, PostgreSQL).** Use the PostgreSQL container of Module 1.3 (`docker start kopiku-pg`, or the `docker run` line in its Lesson 13). The script makes two million sales, a view and a materialized view, and then plays this whole lesson. **Before you run it**, open the file and write down: how much faster is the saved answer, and how long must a reader wait in part 4?
> ```bash
> export DATABASE_URL=postgresql://postgres:dev@localhost:5432/postgres
> python3 labs/tryit/saved_answers.py
> ```
>
> **You should see:** the view and the materialized view both say `700,010,000`, in about `47` ms and less than `0.5` ms. After one new sale the view says `701,010,000` and the materialized view still `700,010,000`. A normal refresh makes the reader wait: `1.0 s`, because the script holds the refresh open for one second. `CONCURRENTLY` first says `cannot refresh materialized view`, because the unique index is missing; with it, the reader waited `0.0 s`. Replacing only one day took about `0.07` s against `0.14` s for everything. That gap grows with the table: with ten years of data, one day is still one day. Measured with PostgreSQL 16.

> 🛠 **Try it (15 min, BigQuery, extra).** If you did Lesson 9, you have a free BigQuery project and the `bq` command. Without billing this costs nothing. You ask the **big** table, and BigQuery decides by itself to use the saved answer. Guess first: how many bytes before, and how many after?
> ```bash
> export P=YOUR-PROJECT-ID
> bq --project_id=$P --location=US mk --dataset --default_table_expiration 86400 $P:mv_test
> sql() { bq --project_id=$P query --use_legacy_sql=false "$@"; }
>
> sql "CREATE TABLE mv_test.sales AS
>      SELECT n AS sale_id, DATE_ADD(DATE '2026-01-01', INTERVAL MOD(n, 100) DAY) AS day,
>             MOD(n, 50) AS shop, 20000 + MOD(n, 7) * 5000 AS total_idr
>      FROM UNNEST(GENERATE_ARRAY(0, 1999)) a, UNNEST(GENERATE_ARRAY(1, 1000)) b, UNNEST([a * 1000 + b]) n"
> sql "CREATE MATERIALIZED VIEW mv_test.mv_daily AS
>      SELECT day, shop, COUNT(*) AS sales, SUM(total_idr) AS revenue_idr FROM mv_test.sales GROUP BY day, shop"
>
> Q="SELECT day, SUM(total_idr) AS revenue_idr FROM mv_test.sales WHERE day = '2026-03-11' GROUP BY day"
> sql --dry_run "$Q"          # before the first refresh is finished
> sleep 60                    # give BigQuery time for the first refresh
> sql --dry_run "$Q"          # the same question again
>
> echo '{"sale_id": 9000001, "day": "2026-03-11", "shop": 7, "total_idr": 1000000}' > one.json
> sql "$Q"
> bq --project_id=$P --location=US load --source_format=NEWLINE_DELIMITED_JSON mv_test.sales one.json
> sql "$Q"                    # is the new sale in it?
>
> bq --project_id=$P rm -r -f --dataset $P:mv_test
> ```
>
> **You should see:** the first dry run says `32000000 bytes`, the second `1600 bytes`, for the same question on the same table. That is smart tuning. The revenue is `700015000`, and directly after the load `701015000`: never old. If the second dry run still says 32000000, the first refresh is not finished: wait another minute. We add the new sale with a load job because the free sandbox does not allow `INSERT`. One warning about money: BigQuery bills at least 10 MB per table, so on a table this small you save less than it looks. On 2 billion rows the difference is real money. Measured on a real project without billing on 29 December 2026.

:::ask A materialized view in PostgreSQL shows yesterday's numbers. No job failed. What is the most likely reason?
@options
the base table was locked during the night
* nobody has planned a `REFRESH` for it
the view needs a new index on the day
@why
PostgreSQL does not refresh by itself. A job that does not exist cannot fail, so nobody gets an alarm. Put the refresh in your orchestrator after the load, and test the age of the answer (freshness, Module 2.5).
:::

## @lab Lab: how a warehouse saves work
Model the mechanisms of this module in plain Python: micro-partitions with zone maps, pruning and scanning, a clustering-quality measure, query cost, distribution styles and join data movement, bulk-load planning, a result cache, and a queue of concurrent queries. The tests (42) check each rule, and let you reproduce the key measurement: the same query scanning 100 of 100 partitions on random data and about 3 of 100 on clustered data.

### @steps
> 💡 **Completed Practice Pauses 1–5?** Your implementations in `labs/mod-2-6/warehouse_lab.py` are already in place, jump straight to **Step 7 / Practice Pause 6** below to run the full test suite and generate your proof token.

1. Install pytest if needed (`pip install -r labs/mod-2-6/requirements.txt`), then read `labs/mod-2-6/warehouse_lab.py` from top to bottom. `value_bytes` is provided; everything else has a docstring that is the specification and names the lesson.
2. Work in file order and run the tests after EACH function:

```bash
pytest labs/mod-2-6/test_lab.py -v
pytest labs/mod-2-6/test_lab.py -v -k "(Prune or Scan) and not test_query_cost"   # one group at a time
```

3. **Partitions first.** Write `build_micro_partitions` and print the `min` and `max` of the `order_date` column for the first three partitions of a random layout and of a clustered one. Say out loud why one of them can be skipped and the other cannot.
4. **Scan and cost.** After `scan` passes, run it on both layouts with a one-week filter and with one column and five columns. Write the four numbers (partitions scanned, bytes billed) in a table, and compute the dollar cost with `query_cost`.
5. **Distribution.** Predict `join_rows_moved` for five combinations of distribution before you implement it, then compare with the tests.
6. **Loading, caching and queueing.** Plan the files for a 10 GiB load on 16 slices, then change the number of slices to 12 and 20 and predict the file count.
7. **Verify and prove.** Run the full test suite (`pytest labs/mod-2-6/test_lab.py -v`) in your own virtual environment to confirm all 42 tests pass, then run `python3 scripts/prove.py mod-2-6` to generate the proof code for the **Proof** box on this lab page.

> 💡 **Practice Pause 6 (Full Verification & Proof Token):**
> 1. In terminal, run the complete test suite:
>    `pytest labs/mod-2-6/test_lab.py -v`
> 2. Generate the verification proof token:
>    `python3 scripts/prove.py mod-2-6`
> 3. **Success Indicator:** All 42 tests report `PASSED` (100% pass rate in < 1 second) and proof token is printed.

### @files
- labs/mod-2-6/warehouse_lab.py :: Your working file: implement the TODO functions and the ResultCache :: starter
- labs/mod-2-6/test_lab.py :: The 42 tests that check your work :: test
- labs/mod-2-6/requirements.txt :: pytest :: config
- labs/mod-2-6/reference/warehouse_lab.py :: One possible solution (try first!) :: reference

### @deliverables
- All 42 tests pass **on your own computer, run from your own terminal**
- You can explain, with your own measured numbers, why clustering changes the partitions scanned and the bytes billed
- You can explain what a co-located join is and which of the five distribution combinations needs the most data movement
- You can explain how to size load files and why the number of files should match the slices

### @verify
```bash
pytest labs/mod-2-6/test_lab.py -v
python3 scripts/prove.py mod-2-6
```

Known-good run: prefix the first command with `LAB_DIR=reference`.

## @chaos The dashboard that scanned the whole table every fifteen minutes
### @scenario
A company's executive dashboard has twelve tiles, each backed by a query on a 20 TB events table in a scan-priced warehouse. The table was loaded in the order events arrived and has no partitioning. Each tile filters on "the last 7 days" and shows two columns, but the queries are written `SELECT * FROM events WHERE event_date >= ...` by an analyst who copied a template, and the dashboard refreshes every 15 minutes.

Nothing is slow, because the warehouse is large, so nobody notices for a month. Then finance asks why the warehouse bill tripled. The most expensive items in the query history are the dashboard's own twelve queries, each billed for scanning most of the table every refresh.

### @cause
Three layout and query mistakes multiplied. The table was not **partitioned or clustered by `event_date`**, so the date filter could not prune partitions (the lab's random layout scanned 100 of 100 partitions; the clustered one 3 of 100). `SELECT *` read **all columns** instead of the two needed (the lab's five columns billed 6.6 times the bytes of one). And the **refresh rate** repeated the waste 96 times a day. With the lab's example price, a tile scanning 2 TB per refresh costs 96 × 2 × $5 = $960 a day; at 3% of that it costs $28.80.

Nobody saw it earlier because the dashboards worked and were fast; cost was visible only on the monthly invoice, with no per-query budget or alert (Module 3.4).

### @fix
1. **Partition the table by `event_date` and cluster it by the most common filter columns**, then verify with the query plan that partitions scanned fall to a few percent.
2. Replace `SELECT *` with the needed columns, and set a policy: lint queries in review, and **require a partition filter** on large tables so an unfiltered query fails instead of billing (BigQuery's `require_partition_filter`).
3. Put a **summary table** (for example daily counts per event type, built by dbt) behind the dashboard, so tiles read thousands of rows instead of terabytes, and lower the refresh rate where the data does not change.
4. Rely on **result caching** and on the BI tool's own cache for identical queries.
5. Add a **budget and a per-query byte limit**, group queries by dashboard with labels or tags, and review the top ten most expensive queries every week.

### @pattern
In a warehouse, cost is the amount of data a query touches. Layout, column choice and refresh rate decide it, not the SQL's cleverness.

## @quiz
### Why can a warehouse skip most of the partitions for `WHERE order_date BETWEEN '2026-03-01' AND '2026-03-07'`?
- [ ] It keeps an index of every order id and uses it to find the seven days of data directly
- [ ] It deletes the other dates from the table while the query runs, so only a week remains
- [x] Each partition stores its min and max date, so partitions that cannot match are never opened
- [ ] It compresses each day into its own file, and files of other days are ignored by the file system

> Zone maps (min and max per partition and column) let the engine prove that a partition holds no match. This only works well if the data is clustered by the filter column.

### The same query scanned 100 of 100 partitions on one layout and 3 of 100 on another. What most likely differs?
- [ ] The first layout uses a faster file format that needs to read more partitions to be quicker
- [x] The second layout is clustered by the filter column, so similar values share partitions
- [ ] The second layout has fewer rows, since pruning only applies when a table is very small in size
- [ ] The first layout is compressed, and compressed partitions must always be read in full

> Random order gives every partition a wide min-max range, so all of them overlap the filter. Sorting by the filter column makes ranges narrow and mostly non-overlapping.

### Why does `SELECT *` often cost much more than selecting two columns in a columnar warehouse?
- [ ] The warehouse converts every column to text before it returns the rows to the client application
- [x] A columnar store reads only the columns you name, so `SELECT *` pays for the bytes of every column
- [ ] `SELECT *` cannot use the result cache, which makes every query recompute its data from the source
- [ ] Wide result sets are always sent to the client through a slower network connection than narrow ones

> In the lab, one column billed 24,000 bytes against 158,041 for five columns on the same clustered table.

### Two large tables are joined on `customer_id`. Which setup moves the fewest rows across the network?
- [ ] Both tables spread evenly in round-robin order, so every node gets the same number of rows
- [ ] Both tables distributed by `order_id`, since it is a unique key that is present in both of them
- [x] Both tables distributed by `customer_id`, so the matching rows already sit on the same node
- [ ] Both tables replicated to every node, because copies are always cheaper than any other layout

> Co-located joins move nothing. Replicating a small dimension helps too, but a copy of a large table everywhere costs storage and load time.

### What does it mean that a cloud warehouse separates storage from compute?
- [ ] Data is stored in a different data centre for every user, and each user pays for storage separately
- [ ] The warehouse can store data but cannot run queries, so another product must be installed to query it
- [x] Data sits in cheap shared storage, while compute clusters are started, sized and stopped separately
- [ ] Compute always runs on the same machines as the data, which is why queries need no network at all

> Independent compute clusters can query the same data without slowing each other, and you pay for compute only while it runs.

### Why plan bulk-load files of roughly 100 to 250 MB, and a number of files that matches the slices?
- [ ] Larger files are rejected by every warehouse, and smaller files cannot be compressed in any way
- [x] It balances per-file overhead against parallelism, and gives each loader the same amount of work
- [ ] The file size sets the clustering key, and the number of files sets the price per terabyte stored
- [ ] Warehouses can read only one file at a time, so many files are needed to make the load progress

> Tiny files add overhead (the small-files problem); one huge file cannot be loaded in parallel; a count that is a multiple of the slices keeps all of them busy.

### A result cache returns the saved answer for a repeated query. When must it NOT be used?
- [ ] When the query text uses upper case letters instead of lower case letters in its keywords
- [ ] When two analysts run the query one after the other in the same warehouse within a few minutes
- [x] When any table the query reads has changed in the meantime since the answer was saved earlier
- [ ] When the query returns more than ten rows to the client application that asked for it

> The cache key is the normalised SQL plus the version of every table it reads. A changed table changes the key, so the old answer is not reused.

### Five 10-second queries arrive together on two slots. When does the last one finish, and what is the standard cure for long waits?
- [ ] At 10 seconds; no cure is needed, because every warehouse runs all queries at the same time
- [ ] At 50 seconds; the cure is to buy a larger single query that runs all five jobs in a single batch
- [x] At 30 seconds; isolate workloads on separate compute, scale out for bursts, shorten heavy queries
- [ ] At 20 seconds; the cure is to delete old results, because queueing is caused by storage that is full

> Two slots run two jobs at a time: 10, 10, 20, 20, 30 seconds. Isolation, auto-scaling and better layout reduce waiting.

### Why does every record that reverse ETL sends to the CRM carry a deterministic idempotency key?
- [ ] So that the CRM can sort incoming records in the order the warehouse computed them
- [ ] To encrypt the customer data while it travels between the warehouse and the CRM
- [x] So that a retry updates the same record instead of triggering the same action again
- [ ] Because CRMs reject any request that does not carry a unique random id in its header

> The tools act on what you send (emails, offers). A key built from the record's content makes a retry harmless: same content, same key, one effect.

### What does the strangler fig pattern ask you to do with an old pipeline you inherit?
- [x] Rebuild one metric at a time, run old and new side by side, explain the gaps, then switch
- [ ] Freeze the old pipeline and rewrite everything in one go over a long weekend with a test plan
- [ ] Keep the old pipeline forever and build the new features in a separate system next to it
- [ ] Delete the old code first, so nobody depends on it any more, then rebuild from the requirements

> Each difference between old and new is either a bug in the new code or an old bug you just found. Consumers move only when the numbers are explained.

### Azure Data Factory must copy tables from a SQL Server inside a bank's private network. What does it need?
- [ ] A public IP address on the SQL Server so the Azure integration runtime can connect
- [x] A self-hosted integration runtime installed inside that network, next to the server
- [ ] A Fabric shortcut pointing at the SQL Server's data files on the server's local disk
- [ ] A tumbling window trigger, because schedule triggers cannot reach private servers

> The Azure integration runtime reaches public endpoints. A self-hosted integration runtime runs inside the private network and connects out to Data Factory, so the database never has to be exposed.

### A dashboard on a PostgreSQL materialized view is blocked for seconds every hour, while the view is refreshed. What repairs it?
- [ ] Refresh every minute, so that each single refresh has less to do
- [x] A unique index on the view, and then `REFRESH ... CONCURRENTLY`
- [ ] Change it into a normal view, because a normal view is never refreshed
- [ ] An index on the big base table

> A normal refresh locks the readers out. `CONCURRENTLY` lets them read the old answer until the new one is ready, and it needs a unique index. Refreshing more often does not help, because each refresh calculates everything again. A normal view would calculate the big question at every click.

## @resources
- [Snowflake documentation: micro-partitions and data clustering](https://docs.snowflake.com/en/user-guide/tables-clustering-micropartitions)
- [BigQuery documentation: partitioned and clustered tables](https://cloud.google.com/bigquery/docs/partitioned-tables)
- [Amazon Redshift documentation: distribution styles](https://docs.aws.amazon.com/redshift/latest/dg/c_choosing_dist_sort.html)
- [Snowflake documentation: preparing data files for loading](https://docs.snowflake.com/en/user-guide/data-load-considerations-prepare)
- [Amazon Redshift: best practices for loading data](https://docs.aws.amazon.com/redshift/latest/dg/c_loading-data-best-practices.html)
- [BigQuery: estimating and controlling costs](https://cloud.google.com/bigquery/docs/best-practices-costs)
