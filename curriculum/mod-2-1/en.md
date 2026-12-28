---
title: Columnar Storage, Parquet, DuckDB and Polars
duration: 2 weeks
summary: Understand why analytics engines store data by column, how a Parquet file is organised and skipped over, and use DuckDB and Polars to analyse tens of millions of rows on one machine, with measured memory and speed.
why: Tutorials tell you to spin up a cluster for a 15 GB file. A single modern machine with the right file format and engine handles that in seconds, and knowing why saves months of complexity and a large cloud bill.
---

## @outcomes
- Explain how row and column layouts differ, and why column layout makes analytical scans smaller and faster
- Describe the structure of a Parquet file (row groups, column chunks, pages, footer statistics) and how engines skip data using it
- Convert CSV to Parquet with sensible compression and row group size, and explain how sort order changes both file size and skipping
- Query files directly with DuckDB (SQL) and Polars (lazy dataframes), and read their plans to confirm filters and column pruning
- Choose between pandas, Polars, DuckDB and a distributed engine for a given data size, using measurements

## @prereq
Modules 1.2 (streaming and memory) and 1.3 (SQL, plans). `pip install -r labs/mod-2-1/requirements.txt` installs DuckDB, Polars, PyArrow and pandas.

## @part How columnar storage works

## @lesson Rows versus columns
A table is a grid. To store it in a file or in memory you must flatten it into a sequence, and there are two ways.

**Row-oriented** storage writes one whole row after another: `(order 1: id, customer, status, amount) (order 2: ...)`. This is what PostgreSQL and CSV do. It is ideal when you work with **whole records**: fetch order 4821, update its status, insert a new order. All the bytes of one record sit together.

**Column-oriented** storage writes all the values of one column together: `(all ids) (all customers) (all statuses) (all amounts)`. Analytical questions rarely need whole records. "Total amount by status" touches **two columns** out of perhaps fifty. With a column layout the engine reads just those two columns and never touches the other 48; with a row layout it must read every byte of every row to get to them.

:::talk Two columns out of fifty
@teacher A table has 50 columns and 100 million rows. Your query needs only two of them: `status` and `total_idr`. In a row-oriented file the values of one row sit together, row after row. In a column-oriented file all the values of one column sit together.
@ask Roughly how much of the file must be read to answer the query?
@choice All of it in both layouts: a file is always read from start to end | That is true for a row file, where every row carries all 50 values. A column file keeps each column in its own place, so the others can stay unread. Try again.
@choice * About 2/50 of the data in a column file, but all of it in a row file | Yes. The column layout lets the engine read only the two columns it needs, so the work, and the cloud bill, shrinks by up to 25 times here.
@choice About half of it in both layouts | Neither layout gives "half". Try again.
@teacher That is why analytics uses columns and an online shop uses rows: the shop reads one whole order, analytics reads a few columns of millions of orders.
:::

Three benefits stack up:

1. **Less I/O.** Reading 2 of 50 columns is roughly 4% of the data. In the 7-column benchmark example in Lesson 5 you will see the engine report `PROJECT 3/7 COLUMNS`: only three of seven columns are read.
2. **Better compression.** Values of one column are the same type and often similar (`'mobile'`, `'mobile'`, `'desktop'`, ...), which compresses far better than a row mixing text, numbers and dates. Techniques such as **dictionary encoding** (store each distinct string once, then small integer codes), **run-length encoding (RLE)** (store `'mobile' x 1000` once instead of repeating `'mobile'` 1,000 times), **delta encoding** (store differences between sorted timestamps) and **bit-packing** (use only as many bits as the values need) shrink columns dramatically.
3. **Faster computation.** Summing a column is a tight loop over a contiguous array of numbers, which modern CPUs execute with **SIMD** instructions (Single Instruction, Multiple Data: adding 4 to 16 numbers in one CPU tick instead of one row at a time).

The trade-off is the mirror image: updating or fetching **one whole record** touches every column's data, so columnar files suit analytics and bulk loads, not frequent single-row writes. That is why you keep an OLTP database for the application (Module 0.2) and a columnar format for analysis.

Real numbers from an illustrative 5,000,000-row benchmark table with seven columns (ids, timestamps, a few categories and an amount), written with DuckDB and Parquet (separate from the smaller 1,000,000-row test table in `test_lab.py`; here **Snappy** prioritises fast decompression speed and **Zstd / Zstandard** achieves smaller files at similar speed):

| Format | Size on disk |
|---|---|
| CSV | 273 MB |
| Parquet, snappy compression, sorted by time | 65 MB |
| Parquet, zstd compression, sorted by time | **40 MB** |
| Parquet, zstd compression, rows in random order | 66 MB |

The last two rows show something important: the *same* data, in a different row order, is 65% larger, because sorted timestamps and repeated values sit next to each other and compress better. How you order data before writing it is a performance decision.

> 🛠 **Try it (10 min, Python).** Run `pip install pandas pyarrow`, then import `os`, `import pandas as pd`, and `import pyarrow.parquet as pq`. Load `data/orders.csv` with `pd.read_csv(..., dtype={"customer_id": "string"})` and save it with `df.to_parquet("orders.parquet")`. Compare the two file sizes with `os.path.getsize`. Then open `pq.ParquetFile("orders.parquet").metadata.row_group(0)` and, for every `column(i)`, print `path_in_schema` and `total_compressed_size`. Which column is biggest, which are smallest, and why? Finally work out what share of the Parquet bytes a "total by status" query (columns `status` and `total_idr`) has to read, and compare that with the CSV, where every byte must be read.
>
> **You should see:** the CSV is `195075` bytes and the Parquet file roughly 77,000 (the exact number moves a little with the library version), well under half. `order_ts` is the biggest column (about 37 KB: almost every value is different), `status` and `payment_method` are the smallest (1 to 2 KB: a handful of repeated values), and `status` plus `total_idr` are about 9% of the Parquet bytes.

:::ask A table has 50 columns and 100 million rows. A query only adds up the `amount` column. Which layout reads the least data?
@options
* column layout: reads only the amount values
row layout: reads each full record in order
both read the same, the files are equally big
@why
Column storage keeps all values of one column together, so the engine reads just that column's bytes (about 1/50 of the table). A row layout has to read every whole row to reach one field in each.
:::

:::trace From rows to columns
@code
rows = [(1, "paid", 150), (2, "cancelled", 90), (3, "paid", 25)]
ids = [r[0] for r in rows]
statuses = [r[1] for r in rows]
amounts = [r[2] for r in rows]
print(sum(amounts))
@notes
1 | **Row layout**: each tuple is one whole record. To total one field you still have to step through every record.
2 | **Column layout, step 1**: all the ids side by side.
4 | **Column layout, step 3**: all the amounts side by side. A query for the total touches only this list.
5 | The sum reads one list and ignores the other two. Same data, a different order on disk.
:::

:::drill python Rows to columns
Write `to_columns(rows, names)`: `rows` is a list of tuples, `names` the column names. Return a dictionary that maps each name to the list of that column's values, in row order.
@starter
# write your function below this line

@check
defines("to_columns") ## Define to_columns(rows, names).
to_columns([(1, "a"), (2, "b")], ["id", "tag"]) == {"id": [1, 2], "tag": ["a", "b"]} ## Each name gets the list of its column.
to_columns([], ["x"]) == {"x": []} ## No rows: every column is an empty list.
to_columns([(5, 6, 7)], ["a", "b", "c"]) == {"a": [5], "b": [6], "c": [7]} ## It works for any number of columns.
@hint
Pair each column index `i` with its column name using `enumerate(names)`, and map each name to a list collecting `row[i]` from every tuple in `rows`.
@solution
def to_columns(rows, names):
    return {name: [row[i] for row in rows] for i, name in enumerate(names)}
:::

## @lesson Inside a Parquet file
**Apache Parquet** is the standard open columnar file format for analytics, read by DuckDB, Polars, Spark, pandas, Snowflake, BigQuery and almost every other tool. A Parquet file has a layered structure:

```text
file
 ├─ row group 0           (a horizontal slice: about 100,000 to 1,000,000 rows)
 │    ├─ column chunk: event_id   ─ pages (compressed, encoded)
 │    ├─ column chunk: event_ts   ─ pages
 │    └─ ...
 ├─ row group 1
 │    └─ ...
 └─ footer                (schema + for every column chunk: offset, size, encoding, min, max, null count)
```

- A **row group** is a horizontal slice of the table. Within it, each column is stored as a **column chunk**, and a chunk is divided into **pages** (the unit of compression and encoding).
- The **footer** at the end of the file is the key to speed. It holds the schema and, for every column chunk of every row group, **statistics**: the minimum and maximum value, and the number of nulls. A reader fetches the footer first (a few kilobytes), and then knows where every column lives and what range of values every chunk contains.
- Data is **typed** (integers, decimals, timestamps, strings, nested structures); CSV's "everything is text" problem disappears.
- Compression is chosen per file or column: **snappy** (fast, moderate savings), **zstd** (slower to write, much smaller, an excellent default today), **gzip** (older, slow).

> 💡 **Practice Pause: Converting CSV to Parquet with DuckDB**
> 1. Open `labs/mod-2-1/analytics.py` in your text editor (VS Code / Cursor). Do not execute python source files directly in bash without an interpreter.
> 2. Locate function `to_parquet(csv_path, parquet_path, row_group_size=100_000)`. Run DuckDB SQL from Python with `duckdb.connect().execute("...")` (covered in full in Lesson 4), using `COPY (SELECT * FROM read_csv('...', header=true)) TO '...' (FORMAT PARQUET, COMPRESSION zstd, ROW_GROUP_SIZE ...)` to convert CSV to zstd-compressed Parquet with the requested row group size. Remember that the target path clause in `COPY ... TO` does not accept a bound `?` parameter, so format it as an escaped f-string.
> 3. Open your terminal and run the Parquet conversion unit tests:
> `pytest labs/mod-2-1/test_lab.py -v -k TestToParquet`
> 4. Ensure all 4 tests pass (`4 passed`). Observe how column data types are inferred automatically and ZSTD compression is applied across row groups.

:::talk Skipping without reading
@teacher A Parquet file is cut into row groups, and its footer stores the smallest and largest `order_ts` of each group. You ask for the orders of one single hour on 12 January.
@ask When can the engine skip most of the row groups?
@choice Never: skipping only works with a database index | Parquet has no index, but the min/max statistics do the same job when the data is in order. Try again.
@choice Always, because the footer lists every group | The footer only says each group's smallest and largest value. If every group holds times from the whole month, none can be ruled out. Try again.
@choice * When the file is sorted by `order_ts`, so each group covers a narrow time range | Yes. In sorted data a group's range is narrow, so the footer proves that most groups cannot contain that hour. In a randomly ordered file every group's range overlaps the hour, and nothing is skipped.
@teacher So how you order the data when you write it decides how much a query can skip later, without any extra file or index.
:::

**Two optimisations make Parquet fast**, both visible in query plans:

- **Projection pushdown (column pruning).** Read only the columns the query uses.
- **Predicate pushdown (filter pushdown).** Before reading any data, compare the filter with each row group's min/max statistics and **skip row groups that cannot contain a match**. If a row group's timestamps run from 09:00 to 09:15 and you want 14:00 to 15:00, it is skipped without being read.

The second one depends entirely on **sort order**. In the 5-million-row benchmark example (50 row groups of 100,000 rows) a one-hour window of timestamps needed only **5 of 50** row groups when the file was sorted by time, and **all 50** when rows were in random order: every row group's min/max range spans the whole day, so none can be skipped, and the engine reads everything. The statistics are the same; the layout decided whether they were useful. You can implement this decision yourself in the lab (`row_groups_to_read`, where `test_lab.py` checks a smaller 1-million-row, 20-row-group table and expects 1 to 3 row groups on sorted data): given only the footer, return which row groups might contain values in a range.

Practical consequences:

- **Sort or cluster by the column you filter on most** (usually time) when writing.
- **Row group and file size.** Row groups of roughly 100,000 to a few million rows balance skipping granularity against metadata overhead. Files of roughly 100 MB to 1 GB are a good target. Thousands of tiny files are slow (each needs an open, a footer read, and bookkeeping); this is the **small files problem**, fixed by compaction (Module 2.2).
- **Parquet files are immutable.** You cannot change one row in place; you rewrite the file. Table formats (Module 2.2) build safe updates on top of this.

:::drill python Why a sorted column becomes tiny
Parquet writes a value that repeats only once, together with how often it repeats (run-length encoding). Write `run_length(values)`: return a list of `(value, count)` for neighbours that are equal.
@starter
# write your function below this line

@check
defines("run_length") ## Define run_length(values).
run_length(["paid", "paid", "paid", "sent"]) == [("paid", 3), ("sent", 1)] ## Four values become two pairs.
run_length(["paid", "sent", "paid", "sent"]) == [("paid", 1), ("sent", 1), ("paid", 1), ("sent", 1)] ## The same kind of values, mixed: nothing is saved. That is why sorting helps.
run_length([7] * 1000) == [(7, 1000)] ## A thousand values, one pair.
run_length([]) == [] ## Nothing in, nothing out.
@hint
Keep a list `out`. If the last pair has the same value, replace it with a count one higher; otherwise append `(value, 1)`.
@solution
def run_length(values):
    out = []
    for v in values:
        if out and out[-1][0] == v:
            out[-1] = (v, out[-1][1] + 1)
        else:
            out.append((v, 1))
    return out
:::

:::ask A Parquet file has 3 row groups. The footer says `total` is 0 to 100 in group 0, 100 to 200 in group 1 and 200 to 300 in group 2. You query `WHERE total > 250`. How many row groups must the engine read?
@options
all three groups, to be sure
* only one (group 2)
none, the footer cannot be trusted
@why
Each row group stores min/max statistics in the footer. Groups 0 and 1 have a maximum below 250, so the engine **skips** them without reading their data. This is predicate pushdown, and why sorted data (tight ranges) skips more.
:::

> 💡 **Practice Pause: Implementing Predicate Pushdown by Hand**
> 1. In your text editor in `labs/mod-2-1/analytics.py`, locate function `row_groups_to_read(parquet_path, column, lo, hi)`.
> 2. Inspect the file metadata using `pq.ParquetFile(parquet_path).metadata`. Find the target column index, then iterate over each row group. Check `statistics`: if statistics are missing or lack min/max bounds, the row group must be read (add it to your list); if present, check whether the range `[stats.min, stats.max]` overlaps `[lo, hi]` (`stats.max >= lo and stats.min <= hi`).
> 3. Test your pushdown skipping logic in your terminal:
> `pytest labs/mod-2-1/test_lab.py -v -k TestPushdown`
> 4. Ensure all 3 tests pass (`3 passed`). Notice how time-sorted data requires inspecting only 1 to 3 row groups, whereas shuffled data forces the engine to read nearly all row groups.

## @lesson Arrow and vectorised execution
**Apache Arrow** is a columnar format for data **in memory**, the counterpart of Parquet on disk. Its value is a shared standard: DuckDB, Polars, pandas (with PyArrow), Spark and databases can hand each other Arrow data **without converting or copying** it. That is why `duckdb_result.pl()` (to Polars) and `.arrow()` are nearly instant, and why a stack made of several tools does not pay a heavy translation tax between them.

How does an engine compute on columns quickly? Older databases processed **one row at a time** ("tuple-at-a-time"), paying function-call and branching overhead per value. Modern analytical engines are **vectorised**: they process a **batch of values** (DuckDB uses vectors of 2,048 values) at once, in tight loops over arrays. Benefits: data stays in the CPU cache, the overhead is amortised over thousands of values, the compiler can use **SIMD** instructions (one CPU instruction operating on several numbers), and filters are evaluated before the other columns are even read (**late materialisation**). Combined with multiple threads (each handles different row groups), a laptop saturates its memory bandwidth on a scan.

The practical takeaway is not the mechanism but the habit: **express work as whole-column operations** (SQL, dataframe expressions) and let the engine run the loop. A Python `for` loop over rows pays interpreter overhead per value (Module 1.2); the same logic as a SQL aggregate or a Polars expression runs orders of magnitude faster.

> 🛠 **Try it (5 min, Python).** Run `pip install duckdb`. Add up `x * 2` for every `x` from 0 to 1,999,999 where `x % 3 == 0`, twice: once with a Python `for` loop over `range(2_000_000)`, and once with a single DuckDB query via `duckdb.sql("SELECT sum(x * 2) FROM range(2000000) t(x) WHERE x % 3 = 0").fetchall()[0][0]` (in DuckDB SQL, `range(N) t(x)` is a built-in table generator producing rows `0..N-1` in column `x`, covered further in Lesson 4). Time each with `time.perf_counter()` and check that the two answers are equal.
>
> **You should see:** both answers are `1333332666666`; the loop takes roughly 90 to 160 ms and DuckDB roughly 20 ms. The first DuckDB query also pays a one-time start-up cost (about 45 ms on our laptop), so run it a second time to see its real speed. The ratio depends on your machine (expect somewhere between 2 and 15 times), but the direction never changes: the same logic as one column operation beats the row-by-row loop.

:::ask A job loops over 10 million rows in a Python `for` loop to add 1 to each price. What is the better habit?
@options
keep the loop and run it on a bigger machine
* write a whole-column expression
convert the prices to text so adding is simpler
@why
A whole-column operation runs the loop inside compiled code over contiguous memory, often tens of times faster than the Python loop, which pays interpreter overhead per value.
:::

## @part Tools and layout

## @lesson DuckDB: SQL on files, in your process
:::talk A database without a server
@teacher A learner wants to run SQL on a 2 GB Parquet file on her laptop. A colleague says: "just use DuckDB". She asks whether she must first install a database server and load the file into it.
@ask What is the answer?
@choice Yes: install a server, create a table and load the file first | That is how a classic database works, but DuckDB is different. Try again.
@choice * No: DuckDB runs inside her Python process and can query the file directly, with no server and no loading step | Yes. `duckdb.sql("SELECT ... FROM 'orders.parquet'")` reads only the columns and row groups it needs. That is why it suits files, notebooks and tests.
@choice No, but only for files smaller than 100 MB | There is no such limit: DuckDB can spill to disk for data larger than memory. Try again.
@teacher An embedded database is a library, not a service: the engine lives in your program.
:::

**DuckDB** is an analytical database that runs **inside your Python process**, like SQLite but built for scans and aggregations (columnar, vectorised, parallel). No server, nothing to install beyond the package, and it queries files directly:

```python
import duckdb

duckdb.sql("SELECT device, count(*) AS n FROM 'ev.parquet' GROUP BY device ORDER BY device").show()

# many files at once, with a glob; Hive-style folders (month=2026-01/) become columns
duckdb.sql("SELECT * FROM read_parquet('lake/*/*.parquet', hive_partitioning = true) LIMIT 5")

# CSV works the same way, with automatic type detection
duckdb.sql("SELECT * FROM read_csv('orders.csv')")
```

Move results between worlds without copying through text: `rel.df()` gives a pandas DataFrame, `rel.pl()` a Polars DataFrame, `rel.arrow()` an Arrow table. Write files with `COPY`, optionally split by a column into folders:

```python
con = duckdb.connect()
con.sql("""COPY (SELECT * FROM read_csv('events.csv'))
           TO 'lake' (FORMAT PARQUET, COMPRESSION zstd, PARTITION_BY (event_type))""")
```

That writes `lake/event_type=purchase/data_0.parquet`, and so on. (A gotcha: the target path of `COPY ... TO` is part of the SQL text; it cannot be a bound `?` parameter.) To keep data, `duckdb.connect("warehouse.duckdb")` uses a persistent database file; for temporary analysis, files alone are enough. DuckDB can also read from S3 and HTTP (the `httpfs` extension), reading only the footer and the needed column chunks via range requests, so a query over a multi-gigabyte remote file may transfer a small fraction of it.

**Read its plan.** `EXPLAIN` shows what the engine will do. For `SELECT device, sum(amount) FROM read_parquet('ev.parquet') WHERE event_type = 'purchase' GROUP BY device`, the scan node reads:

```text
READ_PARQUET
  Projections: device, amount
  Filters: event_type='purchase'
```

Both the **projection** (only two columns) and the **filter** are part of the scan itself: pushdown in action. If the filter appeared in a separate node *above* the scan, it would mean rows were read first and discarded later. `EXPLAIN ANALYZE` adds timings per node.

**Larger than memory.** DuckDB spills to disk when a query exceeds its budget: `SET memory_limit = '2GB'; SET temp_directory = '/tmp/duck'`. In a test, sorting all 5,000,000 rows under a 200 MB limit completed in 0.3 seconds with a peak of 194 MB, instead of being killed (Module 1.1). Other useful settings: `SET threads = 4` (limit CPU use in a shared container).

**Files on object storage.** In a real platform these Parquet files live in object storage such as Amazon S3, not on a laptop, and every file DuckDB opens is a network request that costs time and, on S3, money. You can see this without an AWS account: **moto** is an open-source program that answers like S3 on your own computer (Module 3.4 uses it for Terraform). Start it in its own terminal and leave it running, then point DuckDB at it:

```bash
python -m pip install "moto[server]"
moto_server -p 5055          # every request is printed here, one line each
```

```python
import boto3, duckdb
boto3.client("s3", endpoint_url="http://127.0.0.1:5055", aws_access_key_id="test", aws_secret_access_key="test",
             region_name="ap-southeast-3").create_bucket(Bucket="kopiku-raw", CreateBucketConfiguration={"LocationConstraint": "ap-southeast-3"})
con = duckdb.connect()
con.execute("INSTALL httpfs; LOAD httpfs")
con.execute("""CREATE SECRET local_s3 (TYPE s3, KEY_ID 'test', SECRET 'test', REGION 'ap-southeast-3',
               ENDPOINT '127.0.0.1:5055', URL_STYLE 'path', USE_SSL false)""")
```

> 🛠 **Try it (20 min, Python, needs the fake S3 above).** Write 200,000 orders to `s3://kopiku-raw/orders` with `COPY ... TO`, partitioned by `order_date`, from `SELECT range AS order_id, 10000 + (range * 37) % 500000 AS total_idr, DATE '2026-11-01' + CAST(range % 30 AS INTEGER) AS order_date FROM range(200000)`. Then, each time with a **new** connection and the same secret (DuckDB caches files it has read), count the rows for `order_date = DATE '2026-11-21'`, for all days, and for `total_idr > 400000`, reading with `hive_partitioning = true`. Count the request lines moto prints for each query.
>
> **You should see:** `6666` rows from **3** requests for one day: one listing of the folder, the first file (to learn the column names) and that day's file. All days return `200000` rows from **31** requests: the listing plus all 30 files. The `total_idr` filter returns `41892` rows but also needs **31**: only the partition column lets DuckDB skip files without opening them. On S3 every request is billed and adds delay, so a table's partition column should be the one its queries filter on most. Measured with DuckDB 2.0.1 and moto 5.2.5.

:::ask A Parquet file has 50 columns and your query uses 3 of them. What does the engine read?
@options
the whole file, all 50 columns
only the first 3 rows of the table
* mainly those 3 columns, plus the footer
@why
Columnar storage keeps each column's values together, so reading 3 of 50 columns reads about 3/50 of the data. This is why analytical queries are fast on Parquet and why `SELECT *` is a bad habit on wide tables.
:::

> 💡 **Practice Pause: Columnar SQL Analysis with DuckDB**
> 1. In your text editor in `labs/mod-2-1/analytics.py`, open function `revenue_by_month_roast_duckdb(data_dir)`.
> 2. Write a DuckDB SQL query reading `order_items.parquet`, `orders.parquet`, and `products.parquet` via `read_parquet(...)`. Join all three tables, group by month `strftime(o.order_ts, '%Y-%m')` and `p.roast_level`, and sum revenue `SUM(i.qty * i.unit_price_idr)` cast to `BIGINT` (integer). Order the results by month and roast level (`ORDER BY 1, 2`).
> 3. Run the DuckDB tests in your terminal:
> `pytest labs/mod-2-1/test_lab.py -v -k "test_duckdb_result or test_revenue_is_an_int"`
> 4. Verify that both tests pass (`2 passed`). Confirm that revenue is returned as an integer without decimal floating-point inaccuracies.

## @lesson Polars, and choosing between the tools
**Polars** is a dataframe library written in Rust, built on Arrow, with an **expression** API:

```python
import polars as pl

q = (
    pl.scan_parquet("ev.parquet")                  # lazy: nothing is read yet
      .filter(pl.col("event_type") == "purchase")
      .group_by("device")
      .agg(pl.len().alias("n"), pl.col("amount").sum().alias("total"))
)
print(q.explain())      # the optimised plan
df = q.collect()        # run it now
```

:::talk Nothing has run yet
@teacher In Polars you write: `q = pl.scan_parquet("events.parquet").filter(pl.col("status") == "delivered").select("payment_method", "total_idr")`. The file has 50 columns and 100 million rows. The line finishes instantly.
@ask Has Polars read the data yet?
@choice Yes, but it is very fast | A scan of 100 million rows is not instant. Try again.
@choice * No: `scan_parquet` is lazy, so `q` is only a plan, and the reading happens at `.collect()` | Yes. Because nothing ran yet, the optimiser can still push the filter and the two columns into the scan, so most of the file is never read.
@choice It has read only the first few rows to guess the types | It reads the file's footer for the schema, not the data. Try again.
@teacher Lazy means "describe first, run once": the tool sees the whole question before it touches the data.
:::

The key idea is **lazy evaluation**. `scan_parquet` and the chain of operations only build a *plan*; `.collect()` optimises and runs it. The optimiser applies the same pushdowns, and `explain()` shows them:

```text
Parquet SCAN [ev.parquet]
PROJECT 3/7 COLUMNS
SELECTION: col("event_type") == "purchase"
```

Three of seven columns, and the filter inside the scan. (`pl.read_parquet` is the *eager* version: it loads everything first and forfeits these optimisations; prefer `scan_*` for files.) Polars runs on all cores by default and has a streaming mode for larger-than-memory work.

**What about pandas?** pandas is everywhere and perfect for small data, exploration and the ecosystem (plotting, scikit-learn). Its costs appear at scale: it loads whole tables into memory, older versions keep strings as Python objects (expensive; pandas 3 stores text more compactly), and mostly runs on one core. Measured on the same illustrative 5-million-row, 7-column benchmark table from Lesson 1 (separate from the smaller 1-million-row test table in `test_lab.py`), each in a fresh process (for the pandas runs, peak memory includes the roughly 100 to 150 MB baseline of importing Python with `pandas` and `pyarrow`; standalone `duckdb` has a smaller import footprint):

| Task: sum of `amount` by `event_type` | Time | Peak memory |
|---|---|---|
| pandas: `read_csv`, then group by | 3.5 s | 662 MB |
| pandas: `read_parquet` (all columns), group by | 0.8 s | 1,081 MB |
| pandas: `read_parquet(columns=[2 columns])` | 0.6 s | 576 MB |
| DuckDB over the CSV | 0.5 s | 332 MB |
| DuckDB over the Parquet | **0.1 s** | **80 MB** |
| Polars lazy over the Parquet | 0.2 s | 160 MB |

Notice the second row: reading Parquet into pandas used *more* memory than reading the CSV, because pandas must materialise all seven columns as in-memory objects. Reading only the columns you need (`columns=[...]`) cut that in half. The engines that push work into the scan never build the full table at all. (Exact numbers depend on your machine and library versions; measure your own, as Step 6 of the lab does. The ratios are the lesson.)

A practical guide:

| Situation | Reach for |
|---|---|
| A few hundred thousand rows, exploring, plotting | pandas |
| SQL-minded analysis on files; joins and aggregations; "SELECT on a Parquet folder" | **DuckDB** |
| Python data pipelines with chains of transformations; reusable code | **Polars** |
| Data too large for one machine's disk and time budget; many concurrent writers | A distributed engine (Spark, Module 3.1) or a cloud warehouse |

DuckDB and Polars interoperate through Arrow, so you can mix them: SQL for the heavy aggregation, Polars for the Python-side shaping. The honest rule of thumb is that **a single machine takes you much further than most teams expect**, into the hundreds of gigabytes with good file layout, so move to a cluster when measurement shows you must, not by default.

> 💡 **Practice Pause: Lazy Columnar Analysis with Polars**
> 1. In your text editor in `labs/mod-2-1/analytics.py`, open function `revenue_by_month_roast_polars(data_dir)`.
> 2. Implement the identical analytical pipeline **lazily** using `pl.scan_parquet(...)`. Chain `.join(orders, on="order_id").join(products, on="product_id")` to combine the tables, add derived columns with `.with_columns(month=pl.col("order_ts").dt.strftime("%Y-%m"), line=pl.col("qty") * pl.col("unit_price_idr"))`, group with `.group_by("month", "roast_level")`, aggregate with `.agg(pl.col("line").sum().alias("revenue"))`, sort with `.sort("month", "roast_level")`, execute the plan with `.collect()`, and convert the result rows to plain Python tuples with `.iter_rows()`.
> 3. Run the engine test suite in your terminal:
> `pytest labs/mod-2-1/test_lab.py -v -k TestEngines`
> 4. Ensure all 3 engine tests pass (`3 passed`). Observe how two distinct modern engines (DuckDB and Polars) produce 100% identical outputs matching independent SQLite calculations.

:::ask In Polars you write `scan_parquet(...).filter(...).select(...)` and nothing seems to happen. Why?
@options
the file is empty, so there is nothing to run
it waits for a background thread to load data
* it only builds a plan; collect() runs it
@why
That is lazy evaluation: the chain describes work, and `.collect()` triggers it. Because the optimiser sees the whole plan, it can push the filter into the scan and read only the selected columns.
:::

## @lesson Layout, types and the traps to avoid
:::talk Partition by customer?
@teacher An analyst reasons: "queries often filter by customer, so I will partition the dataset by day and by `customer_id`". There are 100,000 customers and 30 days of data.
@ask What does the folder layout turn into?
@choice * Up to three million tiny files, so listing and opening them is slow | Yes: 30 days times 100,000 customers. Each file is tiny, each open is a request, and the overhead swamps any benefit from pruning.
@choice A handful of big files, because Parquet merges small partitions by itself | Nothing merges them for you: one folder per value means one small file per value. Try again.
@choice Just 30 folders, because a partition is only one day | Not when you also partition by `customer_id`: every day then splits again into one folder per customer. Try again.
@teacher Partition by a column with few distinct values that queries filter on, such as the day. For the rest, sort the data inside the files and let min/max statistics skip what is not needed.
:::

**Partitioning.** Splitting data into folders by a column's value (`month=2026-01/`) lets an engine skip entire folders when you filter on that column (partition pruning). Rules: partition on a **low-cardinality column that queries filter on** (date, region), not on ids; avoid partitions that produce tiny files (100 customers x 365 days = tens of thousands of small files); and prefer **sorting within files** for high-cardinality filters, since row group statistics handle those. Over-partitioning is the most common mistake.

**Types matter.** A few that bite:

- **Money.** Do not store currency as floating point (`0.1 + 0.2 != 0.3`). Use integers in the smallest unit (rupiah or cents, as KopiKu does) or a fixed-precision `DECIMAL`. The lab's revenue must come back as an integer for this reason.
- **Timestamps and time zones.** Decide whether a column is local time or UTC and store it consistently; a `TIMESTAMP` without a zone is ambiguous. Prefer UTC at storage.
- **Identifiers as numbers.** CSV type inference reads a phone number or postcode `00123` as the integer 123. Declare such columns as text explicitly. Inference samples the start of the file, so a column that is numeric for the first 10,000 rows and text later breaks it; set the types or sample more rows.
- **Schema drift.** A column that is `int` in January's files and `string` in March's makes a multi-file read fail or coerce. Validate the schema at ingestion (Module 2.5).

**Other habits.** Avoid `SELECT *` on columnar data (it defeats column pruning); filter early and on the sorted column; write Parquet with explicit compression and row group size; prefer a few large files to many small ones; keep raw data and the converted copy separate (Module 0.2's raw layer); and measure with `EXPLAIN` and a stopwatch before believing any claim, including the ones in this lesson.

> 💡 **Practice Pause: Full Columnar Test Suite Verification**
> 1. Once all four functions in `labs/mod-2-1/analytics.py` are implemented, run the entire test suite in your terminal:
> `pytest labs/mod-2-1 -v`
> 2. Ensure all 10 tests pass cleanly without errors (`10 passed`).
> 3. Generate your completion proof code by running:
> `python3 scripts/prove.py mod-2-1`
> 4. Note that `pytest` verifies correctness only, to measure and compare execution time and peak memory across pandas, DuckDB, and Polars, complete the benchmark in Step 6 of the lab below.

:::ask Your table has 5 years of daily data, and queries almost always filter on one date. Which partition column is the sensible choice?
@options
* the date or month, which queries filter on
the order id, so each row gets a folder
the customer name, since it is descriptive
@why
Partition on a column you filter by and that has a modest number of values. An id would create millions of tiny folders and files, which is the small-files problem again.
:::

:::ask A pipeline stores money as floating point. Total revenue sometimes comes out as 0.30000000000000004 instead of 0.3. What is the fix?
@options
round every value to 12 decimals when read
* integer rupiah or cents, or a fixed DECIMAL
switch to a larger 128-bit floating point
@why
Binary floats cannot represent most decimal fractions exactly, so errors creep in. Integers in the smallest currency unit, or DECIMAL, are exact.
:::

## @lesson Which file format when, and why Cassandra writes so fast {optional}
Two questions that come back in every design meeting: "Which file format do we use here?" and "Why does that database write so fast, and read slower?" This is an extra lesson: you can skip it on your first pass.

### Question 1. Which format?

Turning data in memory into bytes for a file or a network is called **serialization**. Ask one thing first: will the reader want **a few columns of many rows**, or **whole rows, one by one**?

| Format | Stored by | Use it for |
|---|---|---|
| **Parquet** | column | analysis: the normal choice for a lake or warehouse |
| **ORC** | column | the same, in older Hive systems |
| **Avro** | row | messages in Kafka, where a schema changes over time |
| **Protobuf** | row | small, fast messages between programs |
| **Arrow** | column, in memory | passing a table from one tool to another without copying it |
| **CSV, JSONL** | row, as text | what others send you; turn it into Parquet early |

**And the compression?** **Zstd** is a good first choice for Parquet: small and quick to read. **Snappy** is a little bigger and very light for the CPU. One trap is worth remembering: a big `.csv.gz` **cannot be split**. A hundred computers wait while one of them unpacks it from the start. Many smaller files, or Parquet, solve this.

:::ask A partner sends one file `orders.csv.gz` of 40 GB. Your cluster has 100 cores, but only one of them works. Why?
@options
a cluster can read only Parquet in parallel
* gzip can only be unpacked from the beginning
40 GB is too small to share between the cores
@why
To know what is in the middle of a gzip file, you must unpack everything before it. So one core does all the work. Plain CSV can be cut in pieces, and Parquet is made of row groups that are compressed one by one.
:::

### Question 2. Why do some databases write so fast?

Think of two ways to keep a phone book on paper.

- **The tidy book (B-tree: PostgreSQL, MySQL).** Every new name goes to its right place at once. Writing is slower, because you must find the page. Reading is fast: one look, one place.
- **The stack of notes (LSM-tree: Cassandra, RocksDB, Bigtable).** You write each new name on the top note. When it is full, you put the sorted note on the stack and never change it again. Writing is very fast. Reading is more work: look at the top note, then the next, then the next. In quiet hours you merge old notes into one (**compaction**).

The top note is called the **MemTable** (in memory), the finished notes are **SSTables** (files). A small helper, the **Bloom filter**, can say "this name is surely **not** in this note", so most notes are never opened.

:::drill python Read from a stack of notes
Write `read_key(memtable, sstables, key)`. `memtable` is a dictionary, `sstables` is a list of dictionaries, the **newest first**. Return the newest value of `key`, or `None` when nobody has it.
@starter
# write your function below this line

@check
defines("read_key") ## Define read_key(memtable, sstables, key).
read_key({"ani": 3}, [{"ani": 2}, {"ani": 1}], "ani") == 3 ## The memory holds the newest value.
read_key({}, [{"budi": 7}, {"ani": 1, "budi": 5}], "budi") == 7 ## The newest file wins, the old value is only covered.
read_key({}, [{"budi": 7}, {"ani": 1}], "ani") == 1 ## Sometimes you must look in the oldest file.
read_key({"ani": 0}, [{"ani": 9}], "ani") == 0 ## The value 0 is a value too.
read_key({}, [], "ani") is None ## Nothing written yet.
@hint
Loop over `[memtable] + sstables` and return at the first one where `key in table`.
@solution
def read_key(memtable, sstables, key):
    for table in [memtable] + sstables:
        if key in table:
            return table[key]
    return None
:::

**For your pipeline:** do not copy such databases with a big `SELECT *` during the day. Both kinds first write every change to a log, and you can read the log instead: change data capture, in Module 3.2.

> 🛠 **Try it (15 min, Python with `pandas` and `pyarrow`).** Read `data/orders.csv` as text, keep the rows whose `total_idr` is all digits and make `order_id`, `customer_id` and `total_idr` integers, then repeat the rows 30 times. Write the same table six ways: CSV, gzipped CSV, and Parquet with `compression=` `"none"`, `"snappy"`, `"gzip"` and `"zstd"` (`pyarrow.parquet.write_table`). Compare the file sizes, and before you look, guess the order.
>
> **You should see:** `107400` rows. CSV `5,650,952` bytes, gzipped CSV `1,419,659`, Parquet without compression `770,696`, Snappy `402,243`, gzip `168,852` and Zstd `163,042`. Parquet's own encodings (dictionary and run-length) make it seven times smaller than the CSV before any codec runs, and Zstd edges out gzip here while decompressing faster. Measured with pyarrow 26.0.1 on the course's default data.

## @part Under the abstractions

## @lesson Block, file and object storage, consistency, and caches
Chapter 6 of *Fundamentals of Data Engineering* starts below the warehouse and the lake, with the "raw ingredients" every storage system is built from. Three kinds of storage show up in every architecture discussion, and mixing them up leads to slow or broken pipelines.

| | **Block storage** | **File storage** | **Object storage** |
|---|---|---|---|
| What you get | A raw disk of fixed-size blocks, formatted by one machine's operating system | A shared tree of folders and files over the network (NFS, SMB) | A flat bucket of whole objects, each found by its key, over HTTP |
| Cloud examples | AWS EBS, Azure Managed Disks, Google Persistent Disk | AWS EFS, Azure Files, Google Filestore | S3, Azure Blob and ADLS Gen2, Google Cloud Storage |
| Change part of it | Yes: rewrite any block | Yes: append to or edit a file | No: replace the whole object |
| Rename a folder | One operation | One operation | No real folders: copy and delete every object (ADLS Gen2 with a hierarchical namespace is the exception) |
| Typical use | Database data files, a VM's boot disk | Shared home folders, tools that need a POSIX file system (standard Unix/Linux file-and-folder API) | Data lakes, lakehouse tables, backups, anything large |
| Cost and scale | Highest per GB, one machine at a time (mostly) | In between | Cheapest per GB, practically unlimited |

Two older names you will meet in **brownfield** jobs (projects modernising existing legacy systems rather than starting from scratch): **RAID** combines several disks into one, for speed (striping), for safety (mirroring or parity), or both; a **SAN** (storage area network) serves block storage to many servers over a dedicated network. Cloud block storage is the same idea as a managed service.

**Why object storage shaped the lakehouse.** Since objects cannot be edited or renamed cheaply, the old Hadoop habit of writing results to a temporary folder and renaming it at the end becomes thousands of copy requests on S3. Table formats such as Delta Lake and Iceberg (Module 2.2) never rename data files: they write new files and then commit one small metadata change, which is why they work on object storage.

**Consistency: when does a reader see a write?** A system is **strongly consistent** when every read after a successful write sees that write. It is **eventually consistent** when readers may see old data for a while, until every copy catches up. Distributed systems choose between them because waiting for all copies costs latency and availability. Examples: S3 has given strong read-after-write consistency for all objects since December 2020 (before that, a list right after a write could miss the new object); DynamoDB reads are eventually consistent unless you ask for a strongly consistent read; Cassandra lets each query choose how many replicas must answer. When a pipeline "sometimes" misses fresh data, ask which kind of consistency the store gives.

**Caches and CDNs.** A **cache** keeps a copy of data in faster storage (memory instead of disk, a nearby server instead of a far one), trading freshness for speed: Module 1.7's Redis and the query result caches of cloud warehouses are caches. A **CDN** (content delivery network, Appendix B of the book) caches files on servers close to the users, which is how a dashboard's images or a public dataset download stays fast worldwide. Every cache needs a rule for when its copy is too old.

> 🛠 **Try it (15 min, Python with `boto3` and `moto[s3]`).** Inside `with mock_aws():` (moto's in-process fake S3, no account needed), create a bucket and put 1,500 small objects under `raw/2026-01/`. Count the API requests with `s3.meta.events.register("before-call.s3", counter)`, then "rename the folder" to `archive/2026-01/`: list the keys (with the paginator), copy each object to its new key, and delete the old ones with `delete_objects` (at most 1,000 keys per call). Do the same with 1,500 files on your own disk and `os.rename`.
>
> **You should see:** `1504` requests for the object store (`2` list pages, `1500` copies, `2` batch deletes), with `0` objects left under `raw/` and `1500` under `archive/`; the file system needs one `os.rename`. On real S3 each of those requests is billed and takes milliseconds over the network, which is why lake layouts are designed so that nothing is ever renamed. Measured with moto 5.2.5 and boto3 1.44.9.

:::ask Why did object storage push the lakehouse toward table formats such as Iceberg and Delta?
@options
object storage is too slow to hold any table
object storage accepts only CSV files
* renames copy data, so commits need a log
@why
Writing to a temporary folder and renaming it works on a file system, but on object storage a rename copies every object. A table format commits a change by writing one small metadata file instead.
:::

## @lab Lab: from CSV to Parquet, two engines, and pushdown by hand
Convert the KopiKu tables to Parquet, answer the same business question with DuckDB and with Polars (and prove both give the independently calculated answer), and implement predicate pushdown yourself from nothing but a Parquet footer. Then measure on a bigger dataset and compare engines.

### @steps
> **Already completed Practice Pauses 1–5?** Your `labs/mod-2-1/analytics.py` is already implemented and passing all 10 tests! Jump straight to Step 6 (the pandas vs. DuckDB vs. Polars benchmark), Step 7, and **@verify** (`python3 scripts/prove.py mod-2-1`) below.

1. Install the requirements and look at the tests first; they explain every rule:

```bash
python -m pip install -r labs/mod-2-1/requirements.txt
pytest labs/mod-2-1 -v          # all fail at first
```

2. Open `labs/mod-2-1/analytics.py`. Implement `to_parquet` with DuckDB's `COPY (SELECT * FROM read_csv(...)) TO ... (FORMAT PARQUET, COMPRESSION zstd, ROW_GROUP_SIZE ...)`. The tests check row counts, zstd, inferred types, and that a small `row_group_size` produces several row groups.
3. Implement `revenue_by_month_roast_duckdb`: join order lines, orders and products (the three Parquet files) and return `(month, roast_level, revenue)` as plain tuples sorted by month and roast. Revenue must be an integer.
4. Implement the same in Polars, **lazily** (`scan_parquet` ... `collect()`). The same expected result proves two different engines agree with a third, independent calculation done in SQLite.
5. Implement `row_groups_to_read(path, column, lo, hi)` using only `pyarrow.parquet.ParquetFile(path).metadata` and each row group's `statistics`. A row group may be skipped only if its max is below `lo` or its min is above `hi`. Run the pushdown tests: on time-sorted data you should need 1 to 3 row groups; on shuffled data nearly all, which is the point.
6. Measure for yourself. Generate a larger file and compare, with your own numbers, the time and peak memory of pandas, DuckDB and Polars for one aggregation (use `/usr/bin/time -v python script.py` on Linux, or `resource.getrusage` inside a *fresh* process):

```python
import duckdb
duckdb.sql("""COPY (SELECT i AS event_id, 1767225600 + i // 100 AS event_ts, (hash(i) % 20000)::INT AS customer_id,
                    CASE i % 3 WHEN 0 THEN 'purchase' WHEN 1 THEN 'view' ELSE 'click' END AS event_type,
                    CASE i % 2 WHEN 0 THEN 'mobile' ELSE 'desktop' END AS device,
                    round((hash(i * 17) % 100000) / 100.0, 2) AS amount
             FROM range(5000000) t(i) ORDER BY event_ts)
             TO 'events.parquet' (FORMAT PARQUET, COMPRESSION zstd, ROW_GROUP_SIZE 100000)""")
```

7. Compare the same file with `ORDER BY hash(event_id)` (shuffled) and read the size and the number of row groups a one-hour filter touches.

### @files
- labs/mod-2-1/analytics.py :: Your working file: four functions to implement :: starter
- labs/mod-2-1/test_lab.py :: The tests (they build the data and check your work) :: test
- labs/mod-2-1/requirements.txt :: duckdb, polars, pyarrow, pandas, pytest :: config
- labs/mod-2-1/reference/analytics.py :: One possible solution (try first!) :: reference

### @deliverables
- All 10 tests pass
- You can show, with `EXPLAIN` (DuckDB) and `.explain()` (Polars), that both engines push the projection and the filter into the scan
- You have a short table of your own measurements (time and peak memory for three tools on one aggregation) and one sentence explaining the biggest difference

### @verify
```bash
pytest labs/mod-2-1 -v
python3 scripts/prove.py mod-2-1
```

Known-good run: `LAB_DIR=reference pytest labs/mod-2-1 -v`.

## @chaos The cluster that was never needed
### @scenario
A team's nightly job aggregates 40 GB of CSV event logs. It runs on a 16-node cluster, takes 55 minutes, and costs about Rp 8 million per month in compute. A new engineer notices that most of the 55 minutes is spent reading and parsing CSV and that the dashboards only use five of the 38 columns.

A colleague argues that "big data needs big infrastructure", and that Parquet would not help because "the cluster is fast anyway".

### @cause
Three avoidable costs compound. CSV is text: every run parses 40 GB of characters into types, wasting CPU. CSV is row-oriented, so all 38 columns are read even though 5 are used (about 13% of the data is useful). And without sorting or statistics there is no way to skip data, so a query for one day still scans everything. The cluster is not the solution to any of these; it is only making a wasteful plan finish sooner.

### @fix
1. Convert once, at ingestion: land the raw CSV, then write **zstd Parquet** (typed, a fraction of the size) sorted or partitioned by event date.
2. Read only the five columns used (projection pushdown) and filter by date so row groups or partitions can be skipped (predicate pushdown).
3. Benchmark the same aggregation on one machine with DuckDB or Polars. Typically a few gigabytes of compressed Parquet processes in seconds to minutes on a single node.
4. Keep the cluster only for jobs that measurement shows really exceed one machine, and track cost per job so waste is visible.

### @pattern
Fix the format and the layout before you scale the hardware. Columnar, typed, sorted files plus a pruning-aware engine turn many "big data" jobs into single-machine jobs.

## @quiz
### Why is a columnar file usually much smaller and faster than a CSV for a query that uses 2 of 50 columns?
- [ ] Columnar files store the numbers in a binary form, so the text rows are never parsed again by any engine
- [x] It reads only the needed column chunks and compresses each column well because its values are alike
- [ ] The engine keeps the whole file in memory permanently, which makes every later read instant
- [ ] Columnar files delete all rows that the query does not need while they are written to disk

> Column layout allows column pruning (reading 2 of 50 columns) and better compression since each column holds similar values. Updating whole records is the weak side.

### What are the min/max statistics in a Parquet footer used for?
- [ ] They tell the engine which compression method was used so that it can choose the right decoder
- [x] They let the engine skip row groups whose value range cannot contain the filter's matches
- [ ] They store the sorted order of the table so that no further ORDER BY is ever needed by queries
- [ ] They verify that the file was not corrupted when it was copied between storage systems

> Predicate pushdown compares the filter with each row group's min and max and skips groups that cannot match, without reading their data pages.

### The same 5 million rows were written twice, once sorted by timestamp and once in random order. What differs when you filter on a one-hour window?
- [ ] Nothing, because the footer statistics are calculated from the same set of values in both files
- [ ] The random file is faster, since random order spreads the matching rows evenly over many threads
- [x] The sorted file lets most row groups be skipped, while in the random file every group's range overlaps
- [ ] The sorted file cannot be filtered at all, because filters need a column with randomly distributed values

> Statistics only help when values are clustered. In the benchmark example, 5 of 50 row groups were needed for sorted data and all 50 for shuffled data (and in the lab's 1M-row / 20-row-group test, 1–3 of 20 for sorted data vs nearly all for shuffled).

### In a DuckDB plan, where should a `WHERE event_type = 'purchase'` filter appear for the best performance?
- [ ] In a separate FILTER node after the aggregation, so that fewer groups have to be calculated
- [ ] In a node after the join, because filters are always applied last, once all the rows are available
- [x] Inside the READ_PARQUET scan node, so rows are discarded while reading and not afterwards
- [ ] Filters are never visible in plans, since the optimiser always removes them to save time

> A filter shown in the scan node's `Filters:` list has been pushed down, so non-matching row groups or rows are dropped at the source. A filter above the scan means rows were read first.

### What is the main difference between `pl.read_parquet` and `pl.scan_parquet` in Polars?
- [ ] `scan_parquet` only works with local files, and `read_parquet` is needed for cloud storage
- [ ] `read_parquet` is lazy and builds a plan, while `scan_parquet` loads the whole file at once
- [x] `scan_parquet` is lazy, so the optimiser can push filters and columns down before any reading
- [ ] There is no difference except the name, since Polars always optimises every query before it runs

> `scan_*` returns a LazyFrame whose plan is optimised on `.collect()`. `read_*` is eager: it loads everything first and cannot prune columns or rows.

### Why should money be stored as an integer in the smallest unit instead of a float?
- [ ] Integers use less disk space in Parquet than floating point numbers do in every case
- [ ] Floating point numbers cannot be summed together by engines such as DuckDB and Polars
- [x] Binary floating point cannot store many decimal fractions exactly, so sums drift apart
- [ ] Parquet does not support floating point columns, so they would be converted to text on writing

> `0.1 + 0.2 != 0.3` in binary floating point. Integers (rupiah or cents) or fixed-precision decimals keep totals exact and reconcilable.

### You partition a Parquet dataset by `customer_id` (100,000 distinct values) and by day. What is the likely result?
- [ ] Queries become faster because each customer's rows live in their own small folder
- [ ] The dataset becomes smaller because partition folders are compressed with a dedicated codec
- [x] Millions of tiny files, with slow listing, slow opens and little benefit from pruning
- [ ] Nothing changes, since engines merge small partitions into large ones during every query

> Partition on low-cardinality columns that queries filter on. High-cardinality partitioning creates the small files problem; sorting inside files serves high-cardinality filters.

### A teammate says "we need a cluster, our data is 20 GB". What is the best first response?
- [ ] Agree, since any dataset larger than the memory of a laptop requires a distributed system
- [ ] Reject the idea, because clusters are always slower than a single machine for any workload
- [x] Convert to sorted zstd Parquet and measure one aggregation in DuckDB or Polars before deciding
- [ ] Load the whole 20 GB into pandas first, because pandas is the standard tool for all data analysis

> Measurement should decide. With a columnar format and a pruning engine, 20 GB often processes on one machine in seconds, and larger-than-memory spilling is supported. Move to a cluster when the numbers say so.

## @resources
- [Apache Parquet documentation](https://parquet.apache.org/docs/)
- [DuckDB documentation](https://duckdb.org/docs/)
- [Polars user guide](https://docs.pola.rs/)
- [Apache Arrow documentation](https://arrow.apache.org/docs/)
