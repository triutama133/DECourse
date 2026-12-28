---
title: Transformation with dbt: SQL Models, Tests and Incremental Loads
duration: 3 weeks
summary: Build a tested, documented transformation layer with dbt: staging and mart models, data tests, an incremental model that survives late-changing data, and snapshots for history, then run it twice and prove the second run is correct.
why: Tutorials show a few models with no tests. In production, raw data changes after it was loaded, an incremental model quietly stops being correct, and nobody notices until a number is wrong in front of the board.
---

## @outcomes
- Explain what dbt does (and does not do) in an ELT stack, and structure a project into sources, staging and marts
- Write models with `ref()` and `source()`, choose materializations, and read dbt's build output
- Add generic and singular tests with the right severity, and use documentation and freshness checks
- Write an incremental model that handles updated and late-arriving rows, and explain why "only new dates" is wrong
- Build a Type 2 history table with a snapshot, and run slim CI so a pull request builds only what it changed

## @prereq
Modules 1.3 and 1.4 (window functions, dimensional modeling) and 2.1 (DuckDB). `pip install -r labs/mod-2-3/requirements.txt` installs dbt Core and the DuckDB adapter; no warehouse account is needed.

## @part dbt basics

## @lesson ELT and where dbt fits
Module 0.2 introduced **ELT**: load raw data into the warehouse first, then transform it *inside* the warehouse with SQL. That is a good idea for the reasons given there (the warehouse is powerful and cheap, and raw data is preserved), but it leaves a practical problem. A transformation layer written as a pile of SQL scripts is fragile: nobody knows which script depends on which, what order to run them in, whether the output is correct, or what any table means.

**dbt** (data build tool) applies software-engineering practice to that SQL layer. You write each transformation as a **model**: one `SELECT` statement in one file. dbt then:

- works out the **dependency graph** (DAG) from references between models, and runs them in the right order;
- **materializes** each model as a view or table (or an incremental table) by wrapping your `SELECT` in `CREATE ... AS`;
- runs **tests** on the results, and generates **documentation** and lineage;
- supports **environments**, so the same code builds in a developer's schema, in CI and in production;
- keeps everything in **Git**: reviewed, versioned, reproducible.

:::talk A table name written by hand
@teacher In a model, someone writes `select * from analytics_prod.stg_orders`. Later a developer builds the project in her own schema, `dev_ani`, to try a change.
@ask Which table does that model read in her run?
@choice * The production table `analytics_prod.stg_orders`: the name is fixed, so her test run reads the real data and she never tests her own upstream change | Yes. A hand-written name ignores the environment. dbt also does not know this model depends on `stg_orders`, so it may build it in the wrong order.
@choice Her own `dev_ani.stg_orders`, because dbt rewrites schema names for her | dbt rewrites only what it understands. A plain table name is just text. Try again.
@choice Nothing: dbt refuses to run a model with a fixed schema name | dbt does not forbid it. The SQL simply runs. Try again.
@teacher With `{{ ref('stg_orders') }}`, dbt fills in the right schema for the current environment and records that this model depends on `stg_orders`. That one habit gives you the graph.
:::

What dbt does *not* do: extract or load data (a different tool brings raw data in; Module 2.4 orchestrates both) and it does not store or compute anything itself. It generates SQL and sends it to your warehouse (Snowflake, BigQuery, Postgres, DuckDB and more, through **adapters**). **dbt Core** is the open-source command-line tool used in this course; dbt Cloud adds a hosted service around it.

A model in full:

```sql
-- models/marts/dim_customers.sql
select
    customer_id,
    full_name,
    coalesce(city, 'Unknown') as city,
    tier
from {{ ref('stg_customers') }}
```

The `{{ ... }}` is **Jinja**, a templating language dbt evaluates before running the SQL. Two Jinja brackets appear in dbt models: `{{ ... }}` evaluates and prints an expression into SQL (such as `{{ ref('stg_customers') }}` or `{{ source(...) }}`), while `{% ... %}` runs template control flow such as `{% if is_incremental() %}` (Lesson 5). `ref('stg_customers')` does two things: it resolves to the correct table name for the current environment (`dev_alice.stg_customers` or `analytics.stg_customers`), and it records a dependency, so dbt builds `stg_customers` first.

> 🛠 **Try it (10 min, Python).** Write four "models" as SQL strings in a Python dict: `stg_orders` (`select * from raw.orders`), `stg_customers` (`select * from raw.customers`), `fct_orders` (a join of `{{ ref('stg_orders') }}` and `{{ ref('stg_customers') }}`) and `mart_daily` (a `group by` over `{{ ref('fct_orders') }}`). Extract each model's dependencies with `re.findall(r"ref\('(\w+)'\)", sql)`, print the dependency dict, and print a build order with `list(graphlib.TopologicalSorter(graph).static_order())`. Then add `{{ ref('mart_daily') }}` inside `stg_customers` and run it again.
>
> **You should see:** `mart_daily` depends on `fct_orders`, `fct_orders` on both staging models, and the staging models on nothing; the build order is the two `stg_` models (either order), then `fct_orders`, then `mart_daily`. After you add the circular reference, `graphlib.CycleError` names the loop (`mart_daily`, `stg_customers`, `fct_orders`). This is exactly what dbt does with `ref()`: it builds the DAG and refuses to run a cycle.

:::ask In dbt, model `orders_clean` selects from `{{ ref('orders_raw') }}`. What does `ref` give you beyond the table name?
@options
a faster query, because ref caches the result
* a dependency edge, so dbt builds raw first
permission to write into the orders_raw table
@why
`ref` is how dbt learns the dependency graph. From the references alone it orders the runs, lets you run a model with its parents, and builds documentation and lineage.
:::

## @lesson Project anatomy and the dbt commands
A project is a folder:

```text
kopiku_dbt/
  dbt_project.yml        project name, folder layout, default configs per folder
  profiles.yml           how to connect (kept outside Git in real projects; the lab reads the path from an env var)
  models/
    sources.yml          declares the raw tables dbt reads but does not build
    staging/             stg_*.sql  (+ schema.yml with tests)
    marts/               dim_*.sql, fct_*.sql
  snapshots/             history tables (SCD Type 2)
  tests/                 singular tests: SQL files that return failing rows
  macros/                reusable Jinja functions
```

Three plain things to know about these files before you run anything:

- The `.yml` files are **YAML**: indentation shows what belongs inside what (Module 0.1, lesson 6 has the rules).
- `dbt_project.yml` says *what* to build; `profiles.yml` says *where* to build it (which database file or server, and the password). The profile stays out of Git because it can hold secrets.
- The lab tells dbt where the database is through an **environment variable** (`export KOPIKU_DB=...`). That variable belongs to the terminal window where you typed it, so set it again in every new terminal. If dbt cannot find the database, run `echo $KOPIKU_DB` first.

:::ask You set `export KOPIKU_DB=...` and `dbt run` works. Next morning you open a new terminal and `dbt run` says it cannot find the database. What do you check first?
@options
reinstall dbt, because the installation is probably damaged
rewrite the SQL models, because they must be wrong
* run `echo $KOPIKU_DB` to see if it is unset
@why
Nothing in your project changed overnight; only the terminal did. An exported variable lives in one terminal window, so a new window starts without it. Check it with `echo`, set it again, and retry.
:::

Two functions connect SQL to the graph:

- **`source('raw', 'orders')`** refers to a table dbt does not own (loaded by someone else). Declaring sources in `sources.yml` documents them, names them in one place, and lets dbt check their **freshness**.
- **`ref('model')`** refers to another model, as above.

The commands you will use:

| Command | What it does |
|---|---|
| `dbt run` | Build the models (create views/tables) |
| `dbt test` | Run all tests |
| `dbt build` | Run models, tests, snapshots and seeds (small static CSV lookup tables loaded by dbt) **in dependency order**, skipping children of failures |
| `dbt compile` | Render the Jinja to plain SQL without running it (`target/compiled/`) |
| `dbt ls --select ...` | List what a selection matches |
| `dbt docs generate` | Build the documentation site and lineage graph |

Select parts of the graph with `--select`: `stg_orders` (one model), `stg_orders+` (it and everything downstream), `+fct_daily_revenue` (it and everything upstream), `tag:daily`, `state:modified+` (what changed since a saved state; see CI below). The output of the lab's first build on the KopiKu data:

```text
Done. PASS=21 WARN=1 ERROR=0 SKIP=0 NO-OP=0 REUSED=0 TOTAL=22
```

Twenty-two items in the reference project: seven models (four views, three tables, one of them incremental), one snapshot and fourteen tests (following only the starter TODOs creates 11 data tests, `PASS=18 WARN=1`, `TOTAL=19`, and adding the three extra `not_null` checks brings it to 14 and `TOTAL=22`). If a model fails, `dbt build` marks the models and tests downstream of it as `SKIP`, so bad data never flows on to the marts silently.

:::ask What does `{{ ref('stg_orders') }}` give you that a hard-coded table name does not?
@options
* dependency tracking and schema selection
nothing: it just prints the same table name
it makes the query itself run faster
@why
`ref()` is how dbt builds its graph of models: it knows `fct_orders` needs `stg_orders` first, builds in the right order, skips children of a failed model, and points at the dev or prod schema automatically.
:::

> 💡 **Practice Pause 1 (CLI Discovery & Project Structure):**
> 1. From the course folder, activate your virtual environment (the one from Module 0.1, for example `source venv/bin/activate`) and install the lab dependencies if you have not already:
>    `python -m pip install -r labs/mod-2-3/requirements.txt`
> 2. Prepare the raw KopiKu data and initialize DuckDB:
>    `python3 labs/shared/shopgen.py --out data`
>    `export KOPIKU_DB=$PWD/kopiku.duckdb`
>    `python3 labs/mod-2-3/load_raw.py data $KOPIKU_DB`
> 3. Check that dbt can read the project and reach the database:
>    `dbt debug --project-dir labs/mod-2-3/kopiku_dbt --profiles-dir labs/mod-2-3/kopiku_dbt`
>    `dbt ls --project-dir labs/mod-2-3/kopiku_dbt --profiles-dir labs/mod-2-3/kopiku_dbt`
> 4. **Success Indicator:** `dbt debug` ends with `All checks passed!`, and `dbt ls` lists the 7 stub models and 5 sources cleanly. Once finished, the starter TODOs create 11 data tests (`TOTAL=19`, `PASS=18 WARN=1`) and 1 snapshot; adding the three extra `not_null` checks brings it to 14 data tests (`TOTAL=22`).

## @lesson Layers and materializations
A convention that has proved itself in thousands of projects is three layers:

1. **Staging** (`stg_`): one model per source table, a thin cleaning layer. Rename columns, cast types, parse formats, remove exact duplicates, pick the latest version of each key. No joins, no business logic. Materialized as **views** (cheap, always fresh).
2. **Intermediate** (`int_`, optional): reusable building blocks that join or reshape staging models.
3. **Marts** (`dim_`, `fct_`): business entities ready for analysts, shaped as the dimensional models of Module 1.4. Materialized as **tables** (or incremental tables), because people query them directly.

(People map these loosely to the *medallion* names: raw is bronze, staging and intermediate are silver, marts are gold. The names matter less than keeping the layers separate and the dependencies one-directional.)

:::talk View or table?
@teacher A model `fct_orders` joins and cleans 2 TB of data. Five dashboards query it all day. It is materialised as a view, so every dashboard query runs the join again.
@ask What is the better choice?
@choice Keep the view: it is always up to date | It is up to date, but each query pays the full cost of the join, five dashboards over. Try again.
@choice * Materialise it as a table: pay the build cost once per run and let the queries read ready-made rows | Yes. A table moves the cost from query time to build time. Use a view for cheap or rarely used models, a table for expensive models many people read.
@choice Make it incremental right away | Incremental is an optimisation of a table, and it adds risk. First choose table over view. Try again.
@teacher Choose by who pays: a view makes every reader pay, a table makes the build pay once.
:::

A **materialization** decides how a model is stored:

| Materialization | Stored as | Build cost | Query cost | Use for |
|---|---|---|---|---|
| `view` | A saved query | None | Re-runs the query each time | Staging, light logic |
| `table` | A full table, rebuilt each run | Whole table each run | Fast | Marts of modest size |
| `incremental` | A table updated with only new/changed rows | Only the new data | Fast | Large, append-heavy facts |
| `ephemeral` | Inlined as a CTE, never created | None | Part of the downstream query | Tiny helper logic |

Set defaults per folder in `dbt_project.yml` (`staging: +materialized: view`) and override per model with `{{ config(materialized='incremental') }}`.

**A real staging model** from the lab. The raw `orders` table is append-only: an update to an order arrives as a *new row* with a later `_loaded_at`. Staging must keep the latest version of each order and clean the mess from Module 0.2, here in DuckDB's SQL dialect:

```sql
with ranked as (
    select
        order_id::bigint as order_id,
        customer_id::bigint as customer_id,
        coalesce(try_strptime(order_ts, '%Y-%m-%dT%H:%M:%S'),
                 try_strptime(order_ts, '%d/%m/%Y %H:%M')) as order_ts,
        lower(trim(status)) as status,
        trim(payment_method) as payment_method,
        try_cast(replace(regexp_replace(total_idr, '^\s*[Rr][Pp]\s*', ''), '.', '') as bigint) as total_idr,
        _loaded_at,
        row_number() over (partition by order_id order by _loaded_at desc) as rn   -- latest version wins (Module 1.3)
    from {{ source('raw', 'orders') }}
)
select
    order_id, customer_id, order_ts, cast(order_ts as date) as order_date,
    status, payment_method, total_idr, _loaded_at
from ranked
where rn = 1 and order_ts is not null and total_idr > 0
```

`try_strptime` and `try_cast` return NULL instead of failing on bad input, which lets you filter or quarantine explicitly. (Dialects differ: Snowflake and BigQuery have `try_to_timestamp`, `safe_cast`. A **macro**, below, can hide such differences.)

:::ask Which materialization stores no data and runs its SELECT again every time someone queries it?
@options
table
* view
incremental
@why
A **view** is just a saved query: cheap to build and always fresh, but each read pays the full cost. A **table** stores the result (fast to read, rebuilt on each run), and an **incremental** table only processes new or changed data.
:::

> 💡 **Practice Pause 2 (Building Staging & Core Mart Models):**
> 1. In your text editor (VS Code / Cursor), open and implement all four staging models in `labs/mod-2-3/kopiku_dbt/models/staging/`: `stg_orders.sql`, `stg_customers.sql`, `stg_order_items.sql`, and `stg_products.sql` (follow the `-- TODO` spec in each file; use a `ranked` CTE with `row_number() over (partition by ... order by _loaded_at desc)` for `stg_orders` and `stg_customers`, and do not run `.sql` files directly in bash).
> 2. Implement the two non-incremental mart models in `labs/mod-2-3/kopiku_dbt/models/marts/`: `dim_customers.sql` and `fct_order_items.sql` (leave `fct_daily_revenue.sql` for Lesson 5).
> 3. Compile and materialize staging plus those two marts:
>    `dbt run --exclude fct_daily_revenue --project-dir labs/mod-2-3/kopiku_dbt --profiles-dir labs/mod-2-3/kopiku_dbt`
> 4. **Success Indicator:** Terminal confirms `OK` for all four staging views (`main.stg_orders`, `main.stg_customers`, `main.stg_order_items`, `main.stg_products`) and both mart tables (`main.dim_customers`, `main.fct_order_items`) without SQL errors.

## @part Trust and change

## @lesson Tests and documentation: trust, written down
dbt's tests turn "the data should satisfy X" into code that runs on every build. Two kinds:

**Generic tests**, declared in YAML next to the model, are parameterised checks that ship with dbt:

```yaml
models:
  - name: stg_orders
    columns:
      - name: order_id
        data_tests: [unique, not_null]
      - name: status
        data_tests:
          - accepted_values:
              arguments:
                values: [paid, shipped, delivered, cancelled, refunded]
  - name: fct_order_items
    columns:
      - name: customer_id
        data_tests:
          - relationships:
              arguments: { to: ref('dim_customers'), field: customer_id }
              config: { severity: warn }
```

:::talk Green tests, wrong number
@teacher All your dbt tests are green: `unique` and `not_null` on `order_id`, `accepted_values` on `status`. Yet the founder says revenue on the dashboard is 12% too high.
@ask What is the most likely explanation?
@choice A green test proves that the whole model is right | No test proves "everything is right": each test checks only the rule it states. Try again.
@choice * No test looks at the amounts: the tests protect the keys and the status values, so a wrong join or a duplicated line can slip through | Yes. Add tests for what the business cares about: revenue reconciles with the source, totals are never negative, and the row count does not grow after a join.
@choice dbt is miscounting the rows | dbt runs exactly the SQL you wrote, nothing more. Try again.
@teacher Tests are only as good as the questions they ask. After every bug, add the test that would have caught it.
:::

`unique` and `not_null` check keys; `accepted_values` checks a closed set; `relationships` checks referential integrity (every fact's customer exists in the dimension). Under the hood each is a SQL query that **returns the rows that violate the rule**; the test passes when it returns none.

**Singular tests** are your own SQL files in `tests/`, again returning bad rows:

```sql
-- tests/assert_line_total_matches_qty_times_price.sql
select order_id, line_no
from {{ ref('fct_order_items') }}
where line_total_idr <> qty * unit_price_idr
```

**Severity** is a design decision: `error` (default) fails the build and, with `dbt build`, skips downstream models; `warn` reports and continues. Use `error` for things that make the data *wrong* (duplicate keys), and `warn` for things you want to **see without blocking** the business. In the lab, the `relationships` test raises `WARN 32`: 32 order lines belong to customers who are missing from the customer extract, the same orphans found in Module 1.4. Blocking the whole pipeline for them would be harmful; ignoring them silently would be worse. Options such as `store_failures: true` save the failing rows to a table so someone can investigate.

More checks worth knowing: **source freshness** (`freshness: {warn_after: {count: 12, period: hour}}` with a `loaded_at_field` raises an alert when a raw table has not been updated), **unit tests** (since dbt 1.8: give a model small mock inputs and assert the output, testing your logic, not your data), and **model contracts** (`contract: {enforced: true}` with declared column names and types: the build fails if a model's output stops matching, which protects consumers from accidental schema changes; Module 2.5 covers contracts in depth).

**Documentation** lives beside the code: `description:` fields in the YAML, and `dbt docs generate` produces a browsable site with a **lineage graph** showing which models feed which. A model without a description of its **grain** is unfinished.

:::ask A dbt test is a query that looks for bad rows. When does the test pass?
@options
* when it returns zero rows
when it returns at least one row
when it finishes quickly
@why
A test is written to **find failures**: `unique` looks for duplicated values, `not_null` for nulls, a singular test for whatever rule you wrote. Zero rows found means nothing broke the rule; any row returned is a failure to investigate.
:::

> 💡 **Practice Pause 3 (Data Quality Testing & Singular Tests):**
> 1. Make sure all four staging models plus `dim_customers.sql` and `fct_order_items.sql` from Practice Pause 2 are implemented before testing.
> 2. In your text editor, **write** the generic test definitions (following the `# TODO:` comments and replacing `models: []`) into `labs/mod-2-3/kopiku_dbt/models/staging/schema.yml` and `labs/mod-2-3/kopiku_dbt/models/marts/schema.yml`, including `unique`, `not_null`, `accepted_values`, and the `relationships` rule with `config: { severity: warn }`.
> 3. Create `labs/mod-2-3/kopiku_dbt/tests/assert_line_total_matches_qty_times_price.sql` (the `tests/` folder holds only a README) with the singular test from the lesson, so that no line total can differ from quantity times unit price.
> 4. Build and test everything except the not-yet-implemented incremental model:
>    `dbt build --exclude fct_daily_revenue --project-dir labs/mod-2-3/kopiku_dbt --profiles-dir labs/mod-2-3/kopiku_dbt`
> 5. **Success Indicator:** every test passes except exactly one `WARN`: the `relationships` test reports 32 rows (order lines whose customer is not in the customer list) and the build still completes.

## @lesson Incremental models: the part where correctness is easy to lose
A table model rebuilds everything on every run. When the fact table has billions of rows, that is slow and expensive. An **incremental model** processes only new or changed data and applies it to the existing table:

```sql
{{ config(materialized='incremental', unique_key='order_date', incremental_strategy='delete+insert') }}

select ...
from {{ ref('fct_order_items') }}
{% if is_incremental() %}
where <only the data that is new or changed since the last run>
{% endif %}
```

- `is_incremental()` is true when the target table exists and you are not running with `--full-refresh`.
- `{{ this }}` refers to the table being built, so you can ask it "what is the latest thing you already have?" (the **watermark**).
- `unique_key` plus an **incremental strategy** say how new rows are applied: `append` (just insert; correct only if rows can never repeat), `merge` (update matching keys, insert new ones), or `delete+insert` (delete the keys being rewritten, then insert; works well on engines without MERGE).

The classic mistake is choosing the wrong **watermark**. The tempting version is "only process dates after the latest date in the table", and it is wrong whenever existing data can change. In the lab, a second load arrives containing 50 new orders on a new day, **and** 20 refunds and cancellations for orders from 25 January that were already loaded. They arrive as new rows (later `_loaded_at`) in the append-only raw table. A naive model that only adds new dates keeps the old numbers for the 25th: 106 orders and Rp 39,370,000, when the true figures are **86 orders and Rp 32,585,000**, an overstatement of **20.8%** that never corrects itself because the model never looks at that day again.

The correct logic recomputes **every date that had any order loaded since the last run**:

```sql
with orders as (
    select order_date, _loaded_at from {{ ref('stg_orders') }}
),
lines as (
    select * from {{ ref('fct_order_items') }}
    {% if is_incremental() %}
    where order_date in (
        select distinct order_date from orders
        where _loaded_at > (select max(max_loaded_at) from {{ this }})
    )
    {% endif %}
)
select order_date, count(distinct ...) as orders, sum(...) as revenue_idr, max(loaded_at) as max_loaded_at
from lines group by order_date
```

Three details that the lab will teach you the hard way:

- **Use the ingestion time as the watermark** (`_loaded_at`, when the row *arrived*), not the business time (`order_date`). Business time says when something happened; ingestion time says what is new to you. Late and updated data has an old business date and a new ingestion time.
- **`ref()` must be outside the `is_incremental()` block.** dbt reads every `ref` when it builds the graph, before it knows whether the run is incremental. A `ref` hidden inside the condition fails with "dbt was unable to infer all dependencies"; declare it in a CTE above (or add a `-- depends_on: {{ ref('...') }}` hint).
- **Prove it.** The lab's tests compare the incrementally maintained table with a from-scratch calculation on the raw data after the second load. Any incremental model deserves exactly that test, because an incorrect incremental model looks perfectly healthy. `dbt run --full-refresh` rebuilds from scratch (use it after logic changes) and a periodic full refresh is a cheap safety net. It also covers a gap this model has: if a correction moves an order to **another date**, only the new date is rebuilt, and the old date keeps the order until the next full refresh.

### See it: which dates must be recomputed?

:::talk A late update
@teacher An incremental model loads only the dates newer than the latest date already in the target table. The table's latest date is 8 January. On 9 January an order dated 5 January is changed to `refunded` in the source.
@ask Does that change reach the model on the next run?
@choice Yes: dbt notices every change in the source by itself | dbt only runs the SQL you wrote. It does not watch the source for changes. Try again.
@choice Yes, because dbt rebuilds the whole table each night | That is true for a table model, not for an incremental one: the point of incremental is to skip old rows. Try again.
@choice * No: the order's date, 5 January, is not newer than 8 January, so the filter skips it and the table goes stale | Yes. The model never looks back, so the refund is missed and revenue stays too high. A common fix is to reprocess a lookback window of recent days, and to reconcile with a full recalculation now and then.
@teacher Incremental models are fast because they skip old rows, and risky for exactly the same reason. Decide on purpose how late a change may arrive.
:::

The daily table was built after the first load. A second load has arrived in the append-only raw table: one **new** order, and a **refund** for an order of 25 January that was already counted. Watch what each kind of watermark finds:

:::sqlsteps Two watermarks, two answers
@data late_orders
@stage 1. What the daily table says after the first load
SELECT order_date, orders, revenue_idr, max_loaded_at FROM daily_revenue ORDER BY order_date
@say
25 January: 3 orders, Rp 400,000 (orders 2, 3 and 4).
@stage 2. What arrived since the last run (watermark: _loaded_at, the INGESTION time)
SELECT order_id, order_date, status, _loaded_at FROM raw_orders WHERE _loaded_at > (SELECT MAX(max_loaded_at) FROM daily_revenue)
@say
Two new rows: the new order 5 **and** the refund of order 3, whose business date is the 25th.
@stage 3. The tempting WRONG watermark: only dates after the latest date in the table
SELECT order_id, order_date, status, _loaded_at FROM raw_orders WHERE order_date > (SELECT MAX(order_date) FROM daily_revenue)
@say
Only the new order shows up. The refund has an **old** business date (25 January), so it is silently missed and the 25th keeps its old, wrong numbers.
@stage 4. The right logic: every date that had any row loaded since the last run
SELECT DISTINCT order_date FROM raw_orders WHERE _loaded_at > (SELECT MAX(max_loaded_at) FROM daily_revenue) ORDER BY order_date
@say
These two dates are recomputed from scratch (the 25th and the 26th). Late and updated data has an old business date and a **new ingestion time**.
@stage 5. The recomputed days (the latest version of every order; refunds do not count)
WITH latest AS (SELECT *, ROW_NUMBER() OVER (PARTITION BY order_id ORDER BY _loaded_at DESC) AS rn FROM raw_orders) SELECT order_date, COUNT(*) AS orders, SUM(amount_idr) AS revenue_idr FROM latest WHERE rn = 1 AND status <> 'refunded' AND order_date IN ('2026-01-25', '2026-01-26') GROUP BY order_date ORDER BY order_date
@say
The 25th is now 2 orders and Rp 250,000 instead of 3 and Rp 400,000. An incremental model with the wrong watermark would never have noticed.
:::

:::ask Which column should the incremental watermark use: `order_date` (business time) or `_loaded_at` (ingestion time)?
@options
`order_date`: it is when the order happened
* `_loaded_at`: late or updated rows get a new one
either one gives exactly the same result
@why
Business time says when something happened; ingestion time says what *arrived*. A refund for an old order arrives late: its `order_date` is old, its `_loaded_at` is new, so only the ingestion watermark sees it.
:::

:::drill sql New rows since the last run
Show the `order_id` and `order_date` of the raw rows loaded **after** the latest `max_loaded_at` in `daily_revenue`.
@data late_orders
@names
@starter
-- write your query below this line

@check
/_loaded_at/ ## Filter on _loaded_at (the ingestion time).
/max\s*\(/ ## Compare with the latest max_loaded_at of daily_revenue: (SELECT MAX(max_loaded_at) FROM daily_revenue).
@hint
Compare `_loaded_at` in `raw_orders` against a scalar subquery that returns `MAX(max_loaded_at)` from `daily_revenue`.
@solution
SELECT order_id, order_date FROM raw_orders WHERE _loaded_at > (SELECT MAX(max_loaded_at) FROM daily_revenue);
:::

:::drill sql Dates to recompute
Show the **different** `order_date` values that have any row loaded after the latest `max_loaded_at` in `daily_revenue`: these are the days an incremental model must recompute. Sort them.
@data late_orders
@names
@ordered
@starter
-- write your query below this line

@check
/distinct/ ## Each date once: DISTINCT.
/_loaded_at/ ## Filter on _loaded_at, not on order_date.
@hint
Use `SELECT DISTINCT order_date` with the same `_loaded_at` filter as the previous drill, then add `ORDER BY` at the end.
@solution
SELECT DISTINCT order_date FROM raw_orders WHERE _loaded_at > (SELECT MAX(max_loaded_at) FROM daily_revenue) ORDER BY order_date;
:::

:::drill sql How many rows does the wrong watermark miss?
Show one number, `missed_rows`: the number of rows found by the correct watermark (`_loaded_at` after the latest `max_loaded_at`) **minus** the number found by the wrong one (`order_date` after the latest `order_date` of `daily_revenue`).
@data late_orders
@names
@starter
-- write your query below this line

@check
/_loaded_at/ ## Count the rows of the correct watermark (_loaded_at).
/order_date\s*>/ ## And the rows of the wrong watermark (order_date > ...).
@hint
Write two `SELECT COUNT(*)` subqueries on `raw_orders`, one filtered by `_loaded_at` and one filtered by `order_date`, and subtract the second from the first with `AS missed_rows`.
@solution
SELECT (SELECT COUNT(*) FROM raw_orders WHERE _loaded_at > (SELECT MAX(max_loaded_at) FROM daily_revenue)) - (SELECT COUNT(*) FROM raw_orders WHERE order_date > (SELECT MAX(order_date) FROM daily_revenue)) AS missed_rows;
:::

> 💡 **Practice Pause 4 (Incremental Models with Ingestion Watermarks):**
> 1. In your text editor, open `labs/mod-2-3/kopiku_dbt/models/marts/fct_daily_revenue.sql`.
> 2. Configure the model header: `{{ config(materialized='incremental', unique_key='order_date', incremental_strategy='delete+insert') }}`.
> 3. Declare `ref('stg_orders')` and `ref('fct_order_items')` outside `{% if is_incremental() %}` and filter to dates affected by `_loaded_at > (select max(max_loaded_at) from {{ this }})` (not filtering `order_date`).
> 4. Execute the initial run in terminal (with your staging models, `dim_customers`, and `fct_order_items` already built):
>    `dbt run --select +fct_daily_revenue --project-dir labs/mod-2-3/kopiku_dbt --profiles-dir labs/mod-2-3/kopiku_dbt`
> 5. **Success Indicator:** `OK created sql incremental model main.fct_daily_revenue`. The command selects the model and everything it depends on. Once you add the snapshot in Lesson 6 and all 13 `pytest` tests pass, record your verified completion with `python3 scripts/prove.py mod-2-3`.

## @lesson Snapshots, macros and CI
:::talk Two runs between two snapshots
@teacher A dbt snapshot records the history of the `customers` table. It runs once a night. During one day a customer's tier changes from Bronze to Silver in the morning and to Gold in the afternoon.
@ask How many versions of this customer does the snapshot hold after the night run?
@choice Three: Bronze, Silver and Gold | The snapshot only looks at the table when it runs. It cannot see changes that happened between two runs. Try again.
@choice * Two: the old Bronze row, and one new row that says Gold; the Silver in between was never seen | Yes. A snapshot compares the table with its stored copy at each run. Changes between runs are invisible, so run it as often as the history needs to be detailed, or capture changes at the source.
@choice One: snapshots keep only the latest version | Keeping the old versions is the whole point of a snapshot. Try again.
@teacher A snapshot is as detailed as its schedule. For a full history, capture every change at the source.
:::

**Snapshots** capture the history of a table that is overwritten in place, producing a **Type 2 slowly changing dimension** (Module 1.4) without hand-written SQL:

```sql
{% snapshot customers_snapshot %}
{{ config(target_schema='snapshots', unique_key='customer_id', strategy='check', check_cols=['city', 'tier']) }}
select customer_id, city, tier from {{ ref('stg_customers') }}
{% endsnapshot %}
```

Each run compares the current rows with the stored versions. With the `check` strategy, if `city` or `tier` differs, dbt closes the old row (`dbt_valid_to` set) and inserts a new one (`dbt_valid_from` set, `dbt_valid_to` NULL). (The `timestamp` strategy uses an `updated_at` column instead and is more efficient when one exists.) In the lab, after the second load in which 5 customers moved, the snapshot table holds **1,005 rows**: 1,000 current plus the 5 old versions. Two cautions: a snapshot only knows what it *saw* (changes between two runs are invisible, so run snapshots often), and it is hard to rebuild if lost, so treat the table as precious.

**Macros** are Jinja functions that generate SQL, for logic you repeat:

```sql
{% macro parse_rupiah(column) -%}
    try_cast(replace(regexp_replace({{ column }}, '^\s*[Rr][Pp]\s*', ''), '.', '') as bigint)
{%- endmacro %}

-- used as:   {{ parse_rupiah('total_idr') }} as total_idr
```

dbt **packages** (such as `dbt_utils` and `dbt_expectations`) bundle ready-made macros and tests; install them via `packages.yml` and `dbt deps`. Do not over-use Jinja: SQL that is readable beats clever templates.

**CI/CD.** Because dbt code is plain files in Git, a pull request can run a CI job: build the changed models into a temporary schema and run their tests, so a broken model never merges. Building the whole project on every pull request is slow and costly, so use **state comparison** (slim CI). Save the production run's `manifest.json`; on a pull request run `dbt build --select state:modified+ --defer --state path/to/prod-state`. `state:modified+` means "models whose code changed, and everything downstream of them"; `--defer` makes unchanged upstream models read from production instead of rebuilding. In the lab project, changing only `stg_order_items` selects that model and the models downstream of it (`fct_order_items` and `fct_daily_revenue`) together with their tests, while `dim_customers` and `stg_customers` are left out.

A healthy workflow: develop in a personal schema, open a pull request, let CI run slim `dbt build`, get a code review, merge, and let the orchestrator run production on a schedule (Module 2.4). Document the grain and the tests with the code, and treat a failing test as an incident, not noise.

> 💡 **Practice Pause 5 (SCD Type 2 Snapshots for Customer Mutations):**
> 1. In your text editor, create `labs/mod-2-3/kopiku_dbt/snapshots/customers_snapshot.sql` (the `snapshots/` folder holds only a README).
> 2. Declare `{% snapshot customers_snapshot %}` with `strategy='check'` and `check_cols=['city', 'tier']` reading from `{{ ref('stg_customers') }}`.
> 3. Execute the snapshot in terminal:
>    `dbt snapshot --project-dir labs/mod-2-3/kopiku_dbt --profiles-dir labs/mod-2-3/kopiku_dbt`
> 4. **Success Indicator:** `OK snapshotted snapshots.customers_snapshot`, ready to capture city moves and tier changes when the second batch is loaded.

:::ask A customer moves from Jakarta to Bandung. With a dbt snapshot (check strategy on `city`), what happens at the next run?
@options
the old row is overwritten with Bandung
the run fails because the city has changed
* the old row is closed and a new row is added
@why
A snapshot builds a Type 2 history: the previous version stays, with an end timestamp, and the new version starts. Overwriting would lose the fact that the customer once lived in Jakarta.
:::

## @lesson dbt in a big company: rebuild only what changed {optional}
Your dbt project has a handful of models and runs in seconds. At work it may have 300 models over terabytes, and every run costs money. Three habits keep it fast, cheap and safe. This is an extra lesson: you can skip it on your first pass.

### Habit 1. Choose how new rows go in

An incremental model adds only the new days. But **how**? With `merge`, the warehouse must find each order in the old table first. On a big table without a limit it reads **all** of it, and you pay for that, only to change three days.

| Strategy | In plain words | Good when |
|---|---|---|
| `merge` | find each row, then change or add it | changes are spread over many days. Add a date limit with `incremental_predicates` |
| `insert_overwrite` | throw away the day, put the new day in | tables by day in BigQuery or Spark. Often much cheaper |
| `delete+insert` | delete these keys, then insert them | Redshift, Snowflake |
| `microbatch` | many small runs, one per day (dbt 1.9 and later) | a year to fill again: only the failed days repeat |

### Habit 2. A promise, and a test without real data

You know data tests such as `not_null`: they run **after** the table is built. Two others come **before**:

- A **contract** is a promise about column names and types. If the model breaks the promise, dbt refuses to build it, and the dashboard keeps the old, correct table.
- A **unit test** gives the SQL two or three invented rows and says what must come out. It checks your logic in seconds and reads no real data.

```yaml
version: 2

models:
  - name: fct_orders
    config:
      contract:
        enforced: true        # Fails build immediately if column names or data types change!
    columns:
      - name: order_id
        data_type: string
        constraints:
          - type: not_null
      - name: net_revenue_idr
        data_type: int64

unit_tests:
  - name: test_net_revenue_excludes_refunded_and_subtracts_tax
    model: fct_orders
    given:
      - input: ref('stg_orders')
        rows:
          - {order_id: 'O-1', status: 'paid',     gross_idr: 100000, discount_idr: 10000, tax_idr: 9000}
          - {order_id: 'O-2', status: 'refunded', gross_idr: 250000, discount_idr: 0,     tax_idr: 25000}
    expect:
      rows:
        - {order_id: 'O-1', net_revenue_idr: 81000}
        - {order_id: 'O-2', net_revenue_idr: 0}
```

### Habit 3. Slim CI: check only the part that changed

You change 2 models of 400 and open a pull request. Building all 400 to check it is slow and expensive. **Slim CI** builds the changed models **and everything that reads from them**, because those can break too. For all the others it looks at the tables that already exist in production (`--defer`).

```bash
# Run inside GitHub Actions PR check: builds & tests ONLY modified models + downstream children!
dbt build \
  --select state:modified+ \
  --defer \
  --state ./prod-manifest-artifacts \
  --target ci_pr_${GITHUB_PR_NUMBER}
```

The `+` after `modified` means "and all children". The folder holds the `manifest.json` of the last production run: that is how dbt knows what changed.

:::drill python What must be built again?
Do what `state:modified+` does. Write `to_build(children, changed)`. `children` says which models read from a model, for example `{"stg_orders": ["fct_orders"]}`. `changed` is a list of changed models. Return a **sorted** list of the changed models and everything below them, each only once.
@starter
# write your function below this line

@check
defines("to_build") ## Define to_build(children, changed).
to_build({"stg": ["fct"], "fct": ["mart"]}, ["fct"]) == ["fct", "mart"] ## The model above (stg) is not built again.
to_build({"stg": ["fct"], "fct": ["mart"]}, ["stg"]) == ["fct", "mart", "stg"] ## Children of children too.
to_build({"a": ["c"], "b": ["c"]}, ["a", "b"]) == ["a", "b", "c"] ## Two roads lead to c, but it is built once.
to_build({}, ["mart"]) == ["mart"] ## Nobody reads from it.
to_build({"stg": ["fct"]}, []) == [] ## Nothing changed, nothing to do.
@hint
Keep a set `done` and a list `todo`. Take a model from `todo`; if it is not in `done`, add it and put its children (`children.get(model, [])`) on `todo`.
@solution
def to_build(children, changed):
    done, todo = set(), list(changed)
    while todo:
        model = todo.pop()
        if model not in done:
            done.add(model)
            todo.extend(children.get(model, []))
    return sorted(done)
:::

> 🛠 **Try it (20 min, your Lab 2.3 dbt project).** After `dbt build` passes, add `models/marts/unit_tests.yml` with a unit test for `fct_daily_revenue`: give `ref('stg_orders')` one row (an `order_date` and a `_loaded_at`) and `ref('fct_order_items')` four lines on that date: two `delivered` lines of one order (50,000 and 20,000), one `cancelled` order (90,000) and one `refunded` order (40,000). Expect one row with `orders: 1` and `revenue_idr: 70000`. Run `dbt test --select test_type:unit --profiles-dir .` from `labs/mod-2-3/kopiku_dbt` (with `KOPIKU_DB` exported). Then remove `'refunded'` from the model's filter and run it again. Put the filter back afterwards.
>
> **You should see:** first a parsing error, because the model is incremental: dbt wants to know which branch to test, so add `overrides: {macros: {is_incremental: false}}` to the test. Then `PASS`. With the broken filter the test fails and dbt prints the difference, `orders 1→2` and `revenue_idr 70000→110000`, without reading a single row of your real data. Measured with dbt-core 1.12.7 and dbt-duckdb 1.11.1.

:::ask A pull request changes `stg_orders`. Why must CI also build `fct_orders`, which nobody edited?
@options
* it reads from the changed model, so it can break
dbt always builds every model that is in a project
a fact table has to be built again on every single day
@why
A renamed column in `stg_orders` breaks the models that read it. That is the meaning of the `+` in `state:modified+`. Models above it or beside it are not touched and come from production.
:::

## @lab Lab: a tested dbt project, run twice
You get a DuckDB database of raw KopiKu tables (append-only, dirty, with duplicates) and a dbt project with sources configured and every model stubbed. Fill in the staging layer, the marts, the incremental model, the tests and a snapshot. The tests run `dbt build`, then simulate a **second load** (new orders, orders that changed status, customers who moved) and run it again, comparing your incremental table with a full recalculation.

### @steps
> **Already finished Practice Pauses 1–5?** Your models, tests, and snapshot are already in place, jump straight to Step 6 to simulate the second load and run the automated test suite.

1. In the terminal, go to the course folder and activate your venv (`cd ~/projects/DECourse`, then `source venv/bin/activate`; the prompt starts with `(venv)`). Install and load the raw data:

```bash
python -m pip install -r labs/mod-2-3/requirements.txt
python3 labs/shared/shopgen.py --out data
export KOPIKU_DB=$PWD/kopiku.duckdb
python3 labs/mod-2-3/load_raw.py data $KOPIKU_DB
```

   `export` lasts only in this terminal window. **In every new terminal**, go back to the course folder, activate the venv and run the `export` line again before any `dbt` command. Without it dbt does not complain at first: it quietly creates an empty `kopiku.duckdb` inside `kopiku_dbt/`, and as soon as a model reads the raw data it fails with `Catalog Error: Table with name "raw.orders" does not exist because schema "raw" does not exist.`
2. Explore the raw tables with DuckDB from Python (`pip install duckdb` gives you the Python library, not a `duckdb` command, so typing `duckdb` in the terminal says `command not found`). From the course folder:

```bash
python3 -c "import duckdb; duckdb.connect('kopiku.duckdb').sql('select count(*), count(distinct order_id) from raw.orders').show()"
```

   With the default data you see `3634` rows but only `3599` distinct orders. Explore further the same way, or in a file in `~/practice/`. Find the problems: duplicate rows, two timestamp formats, `Rp` totals, mixed-case statuses.
3. Work inside `labs/mod-2-3/kopiku_dbt/`. Each stub model has a comment that is its specification. Build **staging first** (`stg_customers`, `stg_products`, `stg_orders`, `stg_order_items`) and check as you go:

```bash
cd labs/mod-2-3/kopiku_dbt
dbt run --select staging --profiles-dir .
```

4. Build the marts: `dim_customers`, `fct_order_items` (grain: one row per order line), then `fct_daily_revenue` as an **incremental** model. Re-read the lesson on watermarks before you write its filter.
5. Add the tests in the two `schema.yml` files (the TODO comments list them), one singular test in `tests/`, and the snapshot in `snapshots/`. Run everything:

```bash
dbt build --profiles-dir .
```

   Expect passes and one warning for the orphan customers.
6. Simulate the later load. First look at the numbers you have now, still inside `labs/mod-2-3/kopiku_dbt/`:

```bash
python3 -c "import duckdb, os; duckdb.connect(os.environ['KOPIKU_DB']).sql(\"select order_date, orders, revenue_idr from fct_daily_revenue where order_date in ('2026-01-25', '2026-01-31') order by 1\").show()"
```

   You should see one row: 25 January with `106` orders and `39370000`. Now load the second batch, build again, and run the same query once more:

```bash
python3 ../load_raw.py ../../../data $KOPIKU_DB --next
dbt build --profiles-dir .
```

   The 25th must now show `86` orders and `32585000` (the late refunds and cancellations arrived), and 31 January appears with `50` orders and `6225000`. If the 25th still says 106, your watermark misses late changes. Last, prove it with a rebuild from zero, then run the query a third time:

```bash
dbt run --select fct_daily_revenue --full-refresh --profiles-dir .
```

   The numbers must not change: your incremental table equals a full recalculation.

7. Return to the course root and run the lab's tests, which do all of the above in a clean temporary copy:

```bash
cd ../../..
pytest labs/mod-2-3 -v
```

> 💡 **Practice Pause 6 (Two-Cycle Verification & Reconciliation Test):**
> 1. In your terminal (from the course root), run the full automated test suite:
>    `pytest labs/mod-2-3 -v`
> 2. Pytest executes the initial build, simulates the second batch load (`load_raw.py --next`), runs the second build, and validates reconciliation against raw data.
> 3. **Success Indicator:** All 13 tests report `PASSED` (`TestFirstBuild` and `TestSecondLoad`).

8. Optional: from `labs/mod-2-3/kopiku_dbt` (or by passing `--project-dir labs/mod-2-3/kopiku_dbt --profiles-dir labs/mod-2-3/kopiku_dbt`), save `target/manifest.json` to a folder, change one staging model, and run `dbt ls --select state:modified+ --state <folder> --profiles-dir .` to see slim CI's selection. Then break the incremental model on purpose (filter on `order_date` instead of `_loaded_at`), return to the course root, re-run `pytest labs/mod-2-3 -v`, and watch exactly which test catches it.

### @files
- labs/mod-2-3/kopiku_dbt/dbt_project.yml :: Project configuration (provided) :: config
- labs/mod-2-3/kopiku_dbt/models/sources.yml :: Declares the raw tables (provided) :: config
- labs/mod-2-3/kopiku_dbt/models/staging/stg_orders.sql :: Staging stub: the most interesting cleaning (fill in) :: starter
- labs/mod-2-3/kopiku_dbt/models/staging/stg_customers.sql :: Staging stub (fill in) :: starter
- labs/mod-2-3/kopiku_dbt/models/staging/stg_order_items.sql :: Staging stub: typed order lines (fill in) :: starter
- labs/mod-2-3/kopiku_dbt/models/staging/stg_products.sql :: Staging stub: typed product catalog (fill in) :: starter
- labs/mod-2-3/kopiku_dbt/models/marts/dim_customers.sql :: Mart stub: customer dimension with 'Unknown' for NULL city :: starter
- labs/mod-2-3/kopiku_dbt/models/marts/fct_order_items.sql :: Mart stub: one row per order line :: starter
- labs/mod-2-3/kopiku_dbt/models/marts/fct_daily_revenue.sql :: Incremental model stub (the hard part) :: starter
- labs/mod-2-3/kopiku_dbt/models/staging/schema.yml :: Add the staging tests here :: starter
- labs/mod-2-3/kopiku_dbt/models/marts/schema.yml :: Add the mart tests here :: starter
- labs/mod-2-3/load_raw.py :: Loads raw tables and simulates a later load (provided) :: data
- labs/mod-2-3/test_lab.py :: The tests: build, second load, build, compare :: test
- labs/mod-2-3/reference/kopiku_dbt/models/marts/fct_daily_revenue.sql :: Reference incremental model (try first!) :: reference
- labs/mod-2-3/reference/kopiku_dbt/models/staging/stg_orders.sql :: Reference staging model :: reference
- labs/mod-2-3/reference/kopiku_dbt/snapshots/customers_snapshot.sql :: Reference snapshot :: reference

### @deliverables
- All 13 tests pass, including the one that compares the incremental table with a full recalculation after the second load
- `dbt build` shows passing tests and exactly one warning (orphan customers)
- You can explain why the incremental filter uses `_loaded_at` and why `ref()` sits outside the `is_incremental()` block

### @verify
```bash
pytest labs/mod-2-3 -v        # about 30 seconds: it runs dbt twice
python3 scripts/prove.py mod-2-3
```

Known-good run: `LAB_DIR=reference pytest labs/mod-2-3 -v`.

## @chaos The revenue that was never corrected
### @scenario
KopiKu's daily revenue table is an incremental model: "each night, add the days that are newer than the latest day already in the table". The dashboard works, the tests pass, and nobody has touched the model in months.

Finance reconciles a month-end and finds that the dashboard's revenue for the 25th is 20.8% higher than the payment provider's: 106 orders and Rp 39.4 million, against 86 orders and Rp 32.6 million. Digging in, the team finds that on the 26th, 20 orders from the 25th were refunded or cancelled. Every refund ever issued has had the same effect: the day's number is frozen at what it was when the day first loaded.

### @cause
The watermark is business time (`order_date`). Late changes to existing orders have an old `order_date` and so fall outside "newer than the latest day", and the model never reprocesses that day. The raw table recorded the refunds correctly, as new rows with a later load time; the incremental logic simply never asked "what changed since the last run?".

The model passed every test because the tests checked structure (unique dates, no nulls), not that the table equals what a full recalculation would give.

### @fix
1. Change the watermark to **ingestion time** (`_loaded_at`), and recompute **every date touched by rows loaded since the last run**, using `delete+insert` on the date key so the result replaces the old row.
2. Repair history: `dbt run --select fct_daily_revenue --full-refresh` rebuilds all days from the corrected raw data; tell finance that the earlier figures were restated.
3. Add a **reconciliation test** that compares the incremental table with a full recalculation (or a sample of days) and run it on every build.
4. Schedule a periodic full refresh as a safety net, and alert on large day-over-day changes in a closed period.
5. Document the model's incremental logic and the assumption it makes about late-arriving data.

### @pattern
An incremental model is only correct if it handles rows that change after they first arrive. Choose the watermark by when data *arrived*, and prove correctness against a full rebuild.

## @quiz
### In a dbt project, what does `{{ ref('stg_orders') }}` do?
- [ ] It copies the model's data into the current file so that the query can run without needing any join
- [x] It resolves the table name for the current environment and records a dependency on that model
- [ ] It refreshes the model's source data from the original system every time the query is executed
- [ ] It marks the model as private so that no other model in the project is able to read it

> `ref()` makes dbt build the referenced model first and substitutes the right schema and table name per environment (developer, CI or production).

### Which statement about `dbt build` is correct?
- [ ] It only creates the models and leaves it to the user to run the tests separately afterwards
- [ ] It loads the raw data from the source systems into the warehouse before transforming it later on
- [x] It runs models, tests and snapshots in dependency order, skipping what depends on a failure
- [ ] It deletes and recreates the whole warehouse so that each run starts from a clean state again

> `build` combines run, test, snapshot and seed in DAG order. If a model or its test fails, the downstream nodes are skipped so bad data does not flow on.

### Why use `severity: warn` on the `relationships` test between orders and customers in the lab?
- [ ] Warnings are faster to run than errors, which keeps the build time of the project low
- [ ] The test would otherwise delete the orphan rows from the fact table to keep it consistent
- [x] The orphans should be visible and tracked, but they should not stop the whole pipeline
- [ ] A relationships test is not able to fail, so it can only ever produce warnings

> Severity is a design choice. Errors fail the build for data that is wrong; warnings make known, tolerable problems visible without blocking the business.

### An incremental model loads "dates newer than the latest date in the table". What is the flaw?
- [ ] It runs too slowly because it must scan the entire table to find the latest date each time
- [ ] It cannot work with the delete+insert strategy, which needs a primary key to be unique anywhere
- [x] Changes to rows with old dates arrive later and are never reprocessed, so the data goes stale
- [ ] It creates a new table on every run, which breaks the references from other models

> Business-time watermarks miss late and updated rows. Use ingestion time to detect what is new and recompute the affected business dates.

### Why does dbt report "unable to infer all dependencies" when a `ref()` is placed inside `{% if is_incremental() %}`?
- [ ] The `is_incremental()` function is only available in dbt Cloud, and not in the dbt Core command line
- [ ] Jinja does not allow SQL keywords to appear inside a conditional block of a model file at all
- [x] dbt reads every ref when it builds the graph, before it knows whether the run is incremental or not
- [ ] The referenced model is not materialized as a table, so it cannot be used inside an incremental model

> Refs are collected at parse time. Declare them outside the conditional (for example in a CTE) or add a depends_on comment.

### What does a dbt snapshot with `strategy='check'` do on each run?
- [ ] It deletes the table and rebuilds it so that only the latest version of each row remains
- [x] It compares chosen columns with the stored rows and adds a new version when they differ
- [ ] It checks that the source table has no duplicate rows and stops the run if it finds any
- [ ] It copies the whole source table into a new schema with a timestamp in the table name

> The check strategy closes the old version (sets `dbt_valid_to`) and inserts a new row (`dbt_valid_from`) whenever the monitored columns change, which gives a Type 2 dimension.

### What does `dbt build --select state:modified+ --defer --state prod-state` achieve in CI?
- [ ] It builds every model in the project, and then compares the result with the production tables afterwards
- [ ] It builds the models that were modified in production, to test them against the new data coming in
- [x] It builds only changed models and their downstream models, reading unchanged parents from production
- [ ] It skips all tests to make the pull request build finish as quickly as it can possibly manage

> `state:modified+` selects changed models plus everything downstream of them. `--defer` lets those models read unchanged upstream models from the production state, saving time and cost.

### The incremental model's tests all pass, yet the numbers are wrong. What is the most valuable test to add?
- [ ] A not_null test on every column of the table, so that missing values are found early on in the build
- [ ] A test that the table has more rows today than it had yesterday after each run of the project
- [x] A reconciliation of the incremental table with a full recalculation from the raw data each run
- [ ] A uniqueness test on the date column, which proves the model has no duplicates in it at all

> Structural tests cannot detect stale or missing updates. Comparing with a from-scratch calculation catches an incorrect incremental logic directly.

## @resources
- [dbt documentation](https://docs.getdbt.com/)
- [dbt: incremental models](https://docs.getdbt.com/docs/build/incremental-models)
- [dbt: data tests](https://docs.getdbt.com/docs/build/data-tests)
- [dbt: snapshots](https://docs.getdbt.com/docs/build/snapshots)
- [dbt-duckdb adapter](https://github.com/duckdb/dbt-duckdb)
