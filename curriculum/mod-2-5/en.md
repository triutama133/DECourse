---
title: Data Quality, Observability and Data Contracts
duration: 2 weeks
summary: Learn to define data quality, put checks in the right layers, agree data contracts with producers, monitor freshness, volume, schema and distribution, and respond to incidents, by building a working quality gate.
why: In tutorials, a pipeline is finished when data lands in a table. In production your credibility depends on trust: did the data arrive on time, is it complete, and are the numbers right? Problems that raise no error are the expensive ones.
---

## @outcomes
- Define data quality in terms of testable dimensions and relate each to a check
- Place checks in the right layer (source contract, ingestion gate, transformation tests, monitoring) and explain what each layer can and cannot catch
- Write a data contract with schema, constraints, ownership and SLAs, and enforce it with a validation gate and quarantine
- Detect freshness, volume, schema and distribution problems with robust statistics, and avoid alert fatigue
- Run a data incident: detect, triage, communicate, fix, and learn, with clear ownership and service levels
- Find the right table with a data catalog, and check automatically that every table has a description and an owner

## @prereq
Modules 0.2 (the five ways data goes wrong), 1.2 (validation and quarantine) and 2.3 (dbt tests). `pip install -r labs/mod-2-5/requirements.txt` installs PyYAML and pytest.

## @part Preventing bad data

## @lesson What "quality" means: dimensions you can test
"Bad data" is too vague to act on. Data quality is **fitness for a specific use**, and it breaks down into dimensions, each of which turns into a check you can run. Using KopiKu's orders:

| Dimension | The question | Example check on orders |
|---|---|---|
| **Completeness** | Is the data that should be there present? | No NULL `order_id`; yesterday has about as many orders as usual |
| **Validity** | Does each value follow the allowed format and range? | `status` is one of five values; `total_idr` is a positive integer; `order_ts` is a real ISO timestamp |
| **Uniqueness** | Is each real-world thing recorded once? | `order_id` appears once |
| **Consistency** | Do related data agree? | The fact table's revenue equals the source's; an order's customer exists |
| **Accuracy** | Does the data reflect reality? | Revenue matches the payment provider's report (needs an outside source of truth) |
| **Timeliness (freshness)** | Is it recent enough for the use? | The newest order is under 24 hours old |
| **Integrity** | Do references hold? | Every `customer_id` exists in the customer table |

Why it matters is practical. Analysts stop trusting a dashboard after one wrong number and then re-derive everything in spreadsheets, which defeats the platform. Machine-learning models trained on duplicated or shifted data degrade silently. Decisions (pricing, stock, spend) follow the numbers. And fixing a quality problem **late costs far more than preventing it early**: an error caught at ingestion is a rejected row; an error found by a customer is an incident, a restatement of reports and a loss of trust.

Where do problems come from? Mostly **upstream and from change**, not from your code: a source team changes a field, a deploy introduces a bug, a partner is late, a definition ("what counts as an active customer?") differs between teams. A data engineer cannot prevent all of that, but can make the problems **visible, early and owned**.

> 🛠 **Try it (15 min, Python).** Generate the sample dataset first if you do not have `data/` yet (`python3 labs/shared/shopgen.py --out data`), then run one check per dimension on `data/orders.csv` and `data/customers.csv`. Read everything as text (`csv.DictReader`), because letting pandas guess types would hide some of the problems. Count: rows with an empty `order_id` (completeness); rows whose `status` is not exactly one of `delivered`, `shipped`, `paid`, `cancelled`, `refunded`, rows whose `total_idr` is not a plain non-negative integer (`re.fullmatch(r"\d+", value)`), and rows whose `order_ts` does not parse with `datetime.strptime(..., "%Y-%m-%dT%H:%M:%S")` (validity); extra copies of an `order_id` (uniqueness); orders whose `customer_id` is missing from the customers file (integrity); and the newest valid `order_ts` (timeliness). Print one line per check.
>
> **You should see:** `0` empty ids; `112` bad statuses, `54` bad totals, `41` bad timestamps; `35` extra copies of an order id; `16` orders with an unknown customer; newest order `2026-01-30T23:59:00`. Which dimension would you have forgotten if the table above had not listed it?

:::ask Every order row has a non-null id and a valid date, but yesterday's file holds 3,000 rows when 30,000 is normal. Which quality dimension failed?
@options
uniqueness: some of the ids are repeated
* completeness: part of the data never arrived
validity: the dates are not real dates
@why
Each row is valid, yet a tenth of the data is missing. Row-level checks cannot see this; it takes a dataset-level check that compares the count with what is normal.
:::

## @lesson Defence in layers
No single check catches everything, so quality is built as layers, each catching what the previous cannot. The principle is **shift left**: catch problems as close to the source as possible.

| Layer | What it does | Catches | Tools |
|---|---|---|---|
| **1. Source agreement** (contract) | Producer and consumer agree the shape and meaning in writing; the producer tests against it before releasing | Breaking changes *before* they ship | Data contracts, schema registries, CI on the producer side |
| **2. Ingestion gate** | Validate incoming data against the contract; quarantine bad rows; fail the load when too much is bad | Bad values, type changes, missing fields | Python validation (Module 1.2), Pydantic, Great Expectations, Soda |
| **3. Transformation tests** | Assert expectations about each model: uniqueness, integrity, business rules | Join fan-out, logic bugs, broken relationships | dbt tests (Module 2.3), reconciliation checks |
| **4. Monitoring** | Watch the data after the fact for anomalies in freshness, volume, schema and distribution | Silent problems nobody wrote a test for | Anomaly detection, observability tools |
| **5. Human process** | Ownership, alerts that reach someone, runbooks, post-incident review | Everything that slipped through | On-call, incident process, SLAs |

:::talk What a row-by-row gate cannot see
@teacher Your gate checks each order row on its own: the total must be a whole number and the timestamp must be real. After the gate, 3,539 orders are accepted. But 34 of them are second copies of an order id that was already accepted.
@ask Why did the gate let the copies through?
@choice The gate rules were set too loosely | Tightening the per-row rules would change nothing: each copy is a perfectly valid row. Try again.
@choice * Each copy is valid on its own: only a check that compares rows, such as "order_id is unique", can see them | Yes. Some problems live between rows, not inside one. That is why quality needs several layers, and why the next layer checks uniqueness and relationships.
@choice Duplicates cannot be detected by software | They can, with one `GROUP BY order_id HAVING COUNT(*) > 1`. You just need a check that looks at more than one row. Try again.
@teacher Quality is a stack: strict rules at the door, then tests across rows and tables, then monitoring of whole days.
:::

Two facts to keep in mind. First, **tests catch the problems you thought of; monitoring catches the ones you did not.** A schema test cannot warn you that one third of the orders vanished because of a checkout bug; a volume monitor can. Second, **a check is only useful if it is wired to action**: a failing test that nobody sees is decoration. Decide for each check whether it should *block* (stop the pipeline so bad data does not spread), *warn* (alert and continue) or only *record*.

The lab builds layers 1 to 4 in miniature, in one gate.

> 🛠 **Try it (15 min, Python).** Write a layer-2 gate for `data/orders.csv`: `gate(rows, max_reject_share)` splits the rows into accepted and rejected (a row is rejected when `total_idr` is not a plain non-negative integer or `order_ts` is not a real ISO timestamp) and raises `ValueError` when the rejected share is above `max_reject_share`. Run it with `0.05` and with `0.02`. Then run two layer-3 style checks on the *accepted* rows: extra copies of an `order_id`, and orders whose customer is not in `data/customers.csv`.
>
> **You should see:** `3539` accepted and `95` rejected (2.61%); the gate passes with `0.05` and raises with `0.02`. The accepted rows still contain `34` extra copies of an order id and `16` orders with an unknown customer: a gate that looks at one row at a time cannot see them, which is why the next layer exists. For each of the three findings, would you block, warn or only record?

:::ask Why does 'shift left' make quality cheaper?
@options
it removes the need for any monitoring at all
it moves every test to the end so they run once
* a bad row stopped at the source never spreads
@why
The later a problem is found, the more tables, reports and decisions it has touched. Catching it near the source costs one fix; catching it in a dashboard costs a clean-up.
:::

## @lesson Data contracts: write the agreement down
A **data contract** is an explicit, versioned agreement between a data **producer** (the checkout team) and its **consumers** (the data team). Without one, the producer changes a column and finds out from an angry email a week later. With one, the change is discussed before it ships.

:::talk The renamed column
@teacher The team that owns the shop database renames the column `total` to `total_amount` in a release. They did not know that your pipeline reads `total`. There is no data contract between the teams yet.
@ask When do you find out?
@choice Before the release, because databases warn their readers | A database does not warn downstream pipelines. Try again.
@choice * After the release, when your job fails or fills the column with NULL: the damage comes before the conversation | Yes. A contract turns this into a conversation before the change: the producer's release is checked against the contract, a break is discussed first, and a new version is agreed.
@choice Never: renaming columns is harmless | It breaks every consumer that uses the old name. Try again.
@teacher A contract is a promise written down and checked by a machine, so that surprises become meetings.
:::

A contract contains:

- **Schema**: field names, types, whether each is required, and constraints (minimum values, allowed values, formats, uniqueness).
- **Semantics**: what each field *means* (is `total_idr` before or after discount? is `order_ts` UTC or local?). Many outages come from agreed schemas and unagreed meanings.
- **Service levels (SLAs)**: freshness ("delivered within 24 hours of the order"), completeness, availability.
- **Ownership**: who owns the data and who to call.
- **Versioning and change rules**: how changes are announced and which are allowed.

The lab's contract, a YAML file the validation code reads:

```yaml
name: orders
version: 1.0.0
owner: checkout-team
fields:
  - name: order_id
    type: integer
    required: true
    unique: true
    minimum: 1
  - name: status
    type: string
    required: true
    allowed: [paid, shipped, delivered, cancelled, refunded]
  - name: total_idr
    type: integer
    required: true
    minimum: 1
sla:
  freshness_hours: 24
  max_reject_rate: 0.10
```

Because it is machine-readable, the same file can drive **both sides**: the producer's CI checks that a new release still satisfies it, and the consumer's ingestion gate validates every delivery against it. (Open standards exist for this: the *Open Data Contract Standard* and the *datacontract* specification define common formats and tools. The lab uses a minimal version so that you can see every moving part.)

**Breaking versus non-breaking changes.** Adding an optional field is usually safe. Removing or renaming a field, changing a type, narrowing allowed values or changing a meaning is **breaking** and needs a new major version, a notice period and a migration. The rule of thumb for versions: patch for fixes, minor for compatible additions, major for breaking changes. Agree who may approve a breaking change before anyone needs to.

Contracts are not about blame; they make **expectations testable**. They work only when producers see them as part of their own definition of done, which is a people problem as much as a technical one.

> 💡 **Practice Pause 1 (Defining the YAML Data Contract):**
> 1. In your text editor (VS Code / Cursor), open `labs/mod-2-5/contracts/orders.yaml` (do not run `.yaml` files directly in bash).
> 2. Complete the contract specification: specify `name: orders`, `version: 1.0.0`, `owner: checkout-team`, declare all 6 fields (`order_id`, `customer_id`, `order_ts`, `status`, `payment_method`, `total_idr`) with constraints, and configure the SLA block (`freshness_hours: 24`, `max_reject_rate: 0.10`).
> 3. Open `labs/mod-2-5/quality.py` and implement the 1-line `load_contract(path)` (`return yaml.safe_load(Path(path).read_text())`) so the test fixture can load your YAML file.
> 4. Verify the contract definition in terminal:
>    `pytest labs/mod-2-5/test_lab.py -k TestContractFile -v`
> 5. **Success Indicator:** Both `TestContractFile` tests report `PASSED`, verifying schema and SLA completeness.

:::drill python Check a row against a contract
A contract says which fields are required and which type each has. Write `violations(row, contract)`: `contract` maps a field name to a type (for example `{"id": int, "email": str}`). Return a sorted list of the field names that are **missing** from `row` or have the **wrong type**. A row that obeys the contract gives `[]`.
@starter
# write your function below this line

@check
defines("violations") ## Define violations(row, contract).
violations({"id": 1, "email": "a@b.c"}, {"id": int, "email": str}) == [] ## A valid row has no violations.
violations({"id": "1", "email": "a@b.c"}, {"id": int, "email": str}) == ["id"] ## "1" is text, the contract wants int.
violations({"id": 1}, {"id": int, "email": str}) == ["email"] ## email is missing.
violations({}, {"b": int, "a": str}) == ["a", "b"] ## Everything missing; the list is sorted.
@hint
Loop over each field name and expected type in the contract. Collect the name whenever the key is absent from the row or its value fails an `isinstance` check, then return the collected names sorted alphabetically.
@solution
def violations(row, contract):
    bad = []
    for name, kind in contract.items():
        if name not in row or not isinstance(row[name], kind):
            bad.append(name)
    return sorted(bad)
:::

## @lesson The ingestion gate: strict at the door, quarantine what fails
At the boundary, validate **strictly** against the contract and send failing rows to a **quarantine** with reasons (the pattern from Module 1.2). Strictness here is deliberate: the contract says `total_idr` is an integer, so `"Rp 1.250.000"` is a violation to report to the producer, not something to guess at. Cleaning and normalising for known messiness belongs in the staging layer (Module 2.3), where you do it explicitly and knowingly.

Run on the KopiKu orders file (3,634 rows), the lab's gate produces:

| Result | Rows |
|---|---|
| Valid | 3,394 |
| Quarantined | 240 (6.6%) |
| of which: status not an allowed value (`PAID`, `Shipped`...) | 112 |
| of which: timestamp not ISO (`31/01/2026 14:03`) | 41 |
| of which: total not an integer (`Rp 1.250.000`) | 37 |
| of which: duplicate `order_id` | 33 |
| of which: total below the minimum (negative) | 17 |

Notice what you now have: **a specific, countable list of problems to send back to the producer**, by type, instead of a vague feeling that "the data is dirty". Each row carries its own reasons, so a person can decide whether to repair, re-request or discard.

Design decisions of a gate:

- **Report all errors of a row**, not only the first, so the producer can fix everything in one round.
- **A rejected row must not "use up" its key.** If a row with `order_id` 5 fails because of a bad status, a later *valid* row with the same id must not be called a duplicate. (The lab tests this subtle case.)
- **A threshold turns volume of errors into a decision.** A few percent of messy rows is normal and goes to quarantine; when the **reject rate** exceeds the contract's limit (here 10%), the feed itself is broken and the *whole load fails* rather than pushing a mostly empty table downstream.
- **Order matters, and stopping early is fine.** If the schema has drifted (a column renamed), row-level checks are meaningless: fail immediately with a clear reason.
- **Keep the evidence**: write the quarantine file and a report (counts by reason) for each run so trends are visible.

:::ask A row arrives with a negative order total. The contract says totals must be positive. What should the ingestion gate do?
@options
drop it silently so the report stays clean
* quarantine it with a reason and count it
reject the whole file because of one row
@why
Strict at the door does not mean throwing the batch away or hiding the problem. A quarantine keeps the bad row with its reason, the pipeline continues, and a quality report says how many rows were set aside, so nothing disappears without a trace.
:::

> 💡 **Practice Pause 2 (Building the Ingestion Gate & Quarantine):**
> 1. Open `labs/mod-2-5/quality.py` in your text editor.
> 2. Implement `validate_rows(rows, contract)` (`load_contract(path)` is already done from Practice Pause 1): enforce field constraints strictly (missing, wrong type, minimum, allowed, duplicate) and route invalid rows to `quarantined` with detailed error messages.
> 3. Test row validation in terminal:
>    `pytest labs/mod-2-5/test_lab.py -k TestValidateRows -v`
> 4. **Success Indicator:** All 13 tests in `TestValidateRows` report `PASSED`, confirming 3,394 valid rows and 240 quarantined rows on the real shop dataset.

## @part Detecting and responding

## @lesson Monitoring: freshness, volume, schema, distribution
Row-level checks see one row at a time. **Dataset-level monitoring** looks at the *shape of the whole delivery* and catches problems that make every row individually valid. The common pillars of **data observability**:

1. **Freshness**: how old is the newest data? `check_freshness(latest, now, 24h)`. Catches a stalled upstream or a job that quietly did not run. Ignore rows dated in the future: one typo (the year 2099) would make a dead feed look fresh for years.
2. **Volume**: how many rows arrived compared with normal? Catches a producer bug that drops a segment of data, a partial file, or a runaway duplicator.
3. **Schema**: did the columns or types change? Catches drift before it breaks queries.
4. **Distribution**: did the *content* shift? The share of each status, the null rate of a column, the range of a number. Catches subtle breakage such as a fallback value flooding a column.
5. **Lineage**: which upstream tables and jobs feed this one, and what depends on it? Not a check but what makes the other four actionable (below).

:::talk Mean or median?
@teacher The daily row counts of the last six days are 100, 102, 98, 101, 5000 and 99. The 5000 was a one-off bulk reload. You want a number for "the normal level", to alert when a day is far from it.
@ask Which statistic gives a sensible normal level?
@choice The mean, about 917 | One huge day drags the mean far above every normal day, so a normal day of 100 would look like a collapse. Try again.
@choice * The median, about 100.5: a single odd day does not move it | Yes. The median ignores how big the outlier is. That is why monitoring uses the median (and its cousin, MAD) instead of the mean and standard deviation.
@choice The maximum, 5000 | The maximum is exactly the odd day. Try again.
@teacher For checks that must stay sensible after a bad day, use statistics that outliers cannot stretch.
:::

**Volume checks need robust statistics.** The textbook approach flags a value more than 3 standard deviations from the mean. The weakness: the mean and standard deviation are themselves distorted by past outliers, so one bad day in the history widens the band until real problems pass. The robust alternative uses the **median** and the **MAD** (median absolute deviation: the median of `|x - median|`), which ignore outliers. For a tiny example `[10, 12, 14]`: median is `12`, distances from `12` are `[2, 0, 2]`, so `MAD = 2`. Now add a wild day of `1000`: the median and MAD of `[10, 12, 14, 1000]` are `13` and `2`, almost unchanged, whereas the standard deviation explodes!

```text
spread = max(1.4826 * MAD, 5% of median, 1)     # 1.4826 makes MAD comparable to a standard deviation
band   = median ± 3 * spread
```

On the lab data, the 14 days before the last one had a median of 113.5 orders. The band came out as **96.5 to 130.5**; the latest day had 115 (fine). When 40% of that day's orders were removed in a test, the count fell to about 69 and was flagged. Another test shows the point of robustness: with a history of `[120] * 13 + [1200]` (one wild day), a mean-and-standard-deviation rule would accept 400 as normal; the median-and-MAD rule still rejects it. The floors (`5% of median`, `1`) stop the band from collapsing to zero width when history is perfectly constant.

Practical tuning:

- **Seasonality.** Orders on Saturdays differ from Tuesdays. Compare with the same weekday of past weeks, or with a model that includes day-of-week, or you will page people every weekend.
- **Distribution shift** can be measured simply with the **total variation distance** between two category distributions: `0.5 * sum(|share_after - share_before|)` (half the sum of absolute differences in shares). It runs from 0 (identical) to 1 (completely different). For example, `{paid: 0.8, cancelled: 0.2}` against `{paid: 0.6, cancelled: 0.4}` gives `0.5 * (|0.8 - 0.6| + |0.2 - 0.4|) = 0.2`: a fifth of the orders changed status mix, worth a look.
- **Alert fatigue is the enemy.** Too many noisy alerts train people to ignore them, and then the real one is missed. Start with few, high-value checks; set severity (`block`, `warn`); require a human-actionable message ("volume on 2026-01-30 was 69, expected 96 to 130"); and review thresholds after every false alarm.

> 💡 **Practice Pause 3 (Dataset Monitoring & Robust Statistics):**
> 1. Open `labs/mod-2-5/quality.py` in your text editor.
> 2. Implement the dataset monitoring helpers: `check_schema(header, contract)`, `check_freshness(latest, now, max_age_hours)`, `volume_anomaly(history, today, k=3.0)` using Median and MAD with safety floors, and `distribution_shift(before, after)` using Total Variation Distance (note: `daily_counts(rows)` is already provided in `quality.py`).
> 3. Run the statistical monitoring tests in terminal:
>    `pytest labs/mod-2-5/test_lab.py -k TestSmallChecks -v`
> 4. **Success Indicator:** All 6 tests in `TestSmallChecks` report `PASSED`, proving detection resilience against outliers and drift.

:::drill python Is the data stale?
Write `is_stale(latest, now, max_hours)`: `latest` and `now` are `datetime` objects, `max_hours` a number. Return `True` when the newest data is **more than** `max_hours` old, otherwise `False`.
@starter
from datetime import datetime
# write your function below this line

@check
defines("is_stale") ## Define is_stale(latest, now, max_hours).
is_stale(datetime(2026, 1, 5, 6), datetime(2026, 1, 6, 8), 24) == True ## 26 hours old, limit 24.
is_stale(datetime(2026, 1, 5, 6), datetime(2026, 1, 6, 5), 24) == False ## 23 hours old, fine.
is_stale(datetime(2026, 1, 5, 6), datetime(2026, 1, 6, 6), 24) == False ## Exactly 24 hours is not more than 24.
@hint
Subtract `latest` from `now` to get a `timedelta`, convert its total seconds into hours by dividing by 3600, and compare strictly (`>`) against `max_hours`.
@solution
from datetime import datetime
def is_stale(latest, now, max_hours):
    return (now - latest).total_seconds() / 3600 > max_hours
:::

:::drill python A volume check that outliers cannot fool
Write `volume_ok(today, history, tolerance)`: `history` is a list of past daily row counts. Return `True` when `today` is within `tolerance` (a fraction such as `0.5`) of the **median** of the history, else `False`. Use the median, not the mean: one past outage must not hide a real drop.
@starter
import statistics
# write your function below this line

@check
defines("volume_ok") ## Define volume_ok(today, history, tolerance).
volume_ok(30000, [29000, 30000, 31000], 0.5) == True ## Close to the median 30000.
volume_ok(3000, [29000, 30000, 31000], 0.5) == False ## A tenth of normal: far outside the band.
volume_ok(3000, [29000, 30000, 31000, 100, 28000], 0.5) == False ## One past outage (100) must not drag the median down.
volume_ok(15000, [30000, 30000, 30000], 0.5) == True ## Exactly half is the edge of the band, still ok.
@hint
Compute the median of `history` using the `statistics` module, then check whether the absolute distance between `today` and that median is at most `tolerance` times the median.
@solution
import statistics
def volume_ok(today, history, tolerance):
    m = statistics.median(history)
    return abs(today - m) <= tolerance * m
:::

## @lesson Lineage, tools and service levels
**Lineage** records how data flows: this dashboard reads this mart, built from these staging models, from these raw tables, loaded by this job. It answers two operational questions. *Impact analysis*: "this source is broken, which reports are affected?" *Root cause*: "this number is wrong, where did it come from?" Orchestrators and dbt produce lineage (Modules 2.3 and 2.4), and **OpenLineage** is an open standard for emitting it: each job run sends an event describing the run, the job, and its input and output datasets.

```json
{ "eventType": "COMPLETE", "eventTime": "2026-01-31T02:10:00Z",
  "run":  { "runId": "3c1f..." },
  "job":  { "namespace": "kopiku", "name": "build_fct_order_items" },
  "inputs":  [ { "namespace": "warehouse", "name": "stg_orders" } ],
  "outputs": [ { "namespace": "warehouse", "name": "fct_order_items" } ] }
```

(Simplified; real events carry more facets, such as schema and row counts.) A **data catalog** adds ownership, descriptions and search on top (you build one in Lesson 13).

**Tools.** You rarely build all this by hand. *Great Expectations* and *Soda* define expectations (checks) as code or YAML and run them in a pipeline; *dbt tests* cover the transformation layer; *pandera* validates DataFrames; *Elementary* and commercial *observability platforms* add anomaly detection and lineage. The concepts are identical to what you build in the lab. A sensible path: dbt tests plus a handful of ingestion checks first, anomaly monitoring on your most important tables next, and a platform when manual upkeep stops scaling.

**Service levels for data.** Borrowing from reliability engineering: an **SLI** is a measurement (hours since the newest order), an **SLO** is the target ("under 24 hours for 99% of days"), and an **SLA** is an agreement with consequences. They make quality negotiable and measurable instead of aspirational. Track **data downtime** (time the data was wrong or missing) and how long it took to detect and to fix. Define **ownership** for every important dataset: a named team that gets the alert.

> 🛠 **Try it (10 min, Python).** Write the lineage as a dict from each dataset to the datasets built from it: `raw_orders` to `stg_orders`; `raw_customers` to `stg_customers`; `stg_orders` and `stg_customers` to `fct_orders`; `fct_orders` to `mart_daily` and `mart_tier`; `mart_daily` to `dashboard_revenue`; `mart_tier` to `dashboard_loyalty`. Write `downstream(node)` (everything affected by a broken node) and `upstream(node)` (everything a node was built from), then print `downstream("raw_customers")`, `downstream("stg_orders")` and `upstream("dashboard_loyalty")`.
>
> **You should see:** `downstream("raw_customers")` has `6` datasets (`stg_customers`, `fct_orders`, `mart_daily`, `mart_tier`, `dashboard_revenue`, `dashboard_loyalty`), `downstream("stg_orders")` has `5`, and `upstream("dashboard_loyalty")` has `6` (`mart_tier`, `fct_orders`, `stg_orders`, `stg_customers`, `raw_orders`, `raw_customers`). The first two are *impact analysis*, the third is *root cause*.

:::ask A dashboard shows a wrong number. Which question does lineage answer fastest?
@options
* which upstream tables and jobs feed it
which analyst first built the dashboard
how many rows the dashboard shows on screen
@why
Lineage records how data flows from raw tables through models to the dashboard. Read backwards it points to the suspects; read forwards it shows who is hit when a table is wrong.
:::

## @lesson When it breaks: incident response
Quality problems will reach production. What distinguishes a mature team is the response.

1. **Detect.** Automated checks alert before consumers notice. Measure how often users find problems *before* you do: that is your detection gap.
2. **Triage.** How bad? Who is affected (use lineage)? Is it still happening? Stop the bleeding first: pause the downstream refresh or add a banner on affected dashboards rather than letting wrong numbers spread.
3. **Communicate.** Tell consumers early and plainly: what is wrong, which reports, what to do meanwhile, when the next update is. Trust survives a bug that was announced; it does not survive one that was discovered.
4. **Fix and repair.** Fix the cause, then **repair the data**: reprocess the affected partitions (this is where idempotent pipelines pay off, Module 2.4) and verify with reconciliation.
5. **Learn.** A short **blameless post-mortem**: timeline, impact, root cause, what detected it, what would have detected it sooner, and concrete actions with owners (a new check, a contract clause, an alert threshold). Focus on the system, not the person.

A few habits make this easier: keep a **runbook** per critical dataset (how to check health, how to re-run, who to ask); keep **quarantine and reports** for every run so you can see when a problem began; and add a **regression check** for every incident, so the same problem is caught automatically next time.

> 💡 **Practice Pause 4 (Quality Gate Orchestration & Incident Prevention):**
> 1. Open `labs/mod-2-5/quality.py` in your text editor.
> 2. Implement `run_gate(data_dir, contract_path, now, out_dir)`: read `<data_dir>/orders.csv`, execute hierarchical checks (schema, row validation, freshness, volume, storing `"day"` and `"count"` alongside the keys returned by `volume_anomaly(...)` inside `report["checks"]["volume"]`), write `orders_valid.ndjson` and `quarantine.ndjson` in `out_dir`, and return an evaluation dictionary with status `pass`, `warn`, or `fail`.
> 3. Test gate orchestration in terminal:
>    `pytest labs/mod-2-5/test_lab.py -k TestRunGate -v`
> 4. **Success Indicator:** All 5 tests in `TestRunGate` report `PASSED`, confirming fail-fast behavior on schema drift and reject rate breaches.

:::ask Users reported the wrong numbers before any alert fired. What does a mature team do first with that fact?
@options
ask the users to stop reporting problems
* a detection gap: add a check that catches it
turn the dashboard off for good to be safe
@why
How often users find problems before you do is a measure of your detection. Each such incident should end with a new check or monitor, so the same failure is caught automatically next time.
:::

## @part Metadata, privacy and master data

## @lesson Beyond quality: metadata, personal data, erasure and master data
> **In short:** Data quality is one part of *data management*. The others that matter most in practice: metadata (so people can find and understand data), protecting personal data (pseudonymise it at the door, with a secret key), deleting a person when the law requires it, and master data management (one record per real customer, built from many systems).

Chapters 2 and 10 of *Fundamentals of Data Engineering* treat security and data management as undercurrents of every stage. In the TalentHub job database, 39% of the 1,130 data engineering postings mention data governance and 16% mention privacy or personal data (GDPR, PII or Indonesia's UU PDP).

**1. Four kinds of metadata.** A data catalog holds:
- *business* metadata: what a table means, who owns it, whether it holds personal data;
- *technical* metadata: schemas, types, partitions, keys;
- *operational* metadata: when jobs ran, how many rows, how many were rejected, how long it took;
- *reference* metadata: shared code lists such as country, currency or cost-centre codes.

**2. Personal data: pseudonymise with a secret.** Emails, phone numbers and ID numbers should not sit in plain text in the analytics platform, where every analyst query can see them. Replacing them with a hash keeps them joinable: the same email always gives the same token. But a plain `sha256(phone)` is not protection. A mobile number with a known prefix, such as 0812 followed by eight digits, has only 100 million possibilities, and hashing all of them took about two minutes in plain Python on one laptop core (measured for this lesson); after that, every "protected" number can be looked up. Mix in a secret key that only the pipeline knows, kept in a secret store, never in the code. In production use HMAC (`hmac.new(key.encode(), email.encode(), "sha256")`), the standard way to hash with a key. The exercise below uses the simpler `sha256(salt + ":" + email)` so that the check can recompute it. Show only what people need, such as the last four digits of a phone. And remember that encrypting a disk does not stop anyone who is allowed to query the table: who may see which rows and columns is a separate control (row- and column-level security).

**3. Erasure and master data.**
- *The right to be forgotten.* GDPR (and the UU PDP) let a person ask to be deleted. The GDPR deadline is one month. The person must disappear from the tables that hold them, and you keep a record of *which source records* you erased, without keeping the personal data you were asked to remove.
- *Master data management (MDM).* The same customer is `stripe_1` in the payment system (Jakarta, Silver) and `crm_99` in the CRM (Bandung, Gold). MDM merges the records that belong to one real person into a *golden record*, using *survivorship rules* such as "the most recently updated record wins", and remembers which source records it came from.

```python
import hashlib, re

def pseudonymize_email(email, secret_salt):
    norm = str(email).strip().lower()
    return hashlib.sha256(f"{secret_salt}:{norm}".encode("utf-8")).hexdigest()

def mask_phone(phone):
    digits = re.sub(r"\D+", "", str(phone or ""))
    return f"***-***-{digits[-4:]}" if len(digits) >= 4 else "***-***-****"
```

> 🛠 **Try it (20 min, in your own terminal).** Save `~/practice/privacy_gate.py` and write `process_privacy_and_mdm(records, erasure_emails, salt)`. Each record has `source_id`, `email`, `phone`, `city`, `tier` and `updated_at`. Return `{"golden_records": [...], "erased_audit": [...]}`:
> each golden record has exactly the keys `pii_token, phone_masked, city, tier, updated_at, source_ids`, with the token and the mask made as in the code above; golden records are sorted by `pii_token`, and `source_ids` is a sorted list without repeats; `erased_audit` is the sorted list of the `source_id`s you erased.
> Decide for yourself: when two emails belong to the same person, what does "the same" mean; which record's city, tier and phone survive; and what must never appear in the output.
> Check it: `python3 labs/tryit/check.py 2.5-1 ~/practice` (stuck? add `--hint 1`, then 2 and 3)

:::drill python Pseudonymise with a secret
Write `pseudonymise(value, secret)`: both are strings. Return the hexadecimal HMAC-SHA256 of the value, keyed with the secret (`hmac.new(key, message, "sha256").hexdigest()`; encode both strings as UTF-8 bytes). The same value and secret must always give the same output, and a different secret a different one.
@starter
import hmac
# write your function below this line

@check
defines("pseudonymise") ## Define pseudonymise(value, secret).
pseudonymise("a@b.c", "s1") == pseudonymise("a@b.c", "s1") ## Same input, same output: you can still join on it.
pseudonymise("a@b.c", "s1") != pseudonymise("a@b.c", "s2") ## A different secret gives a different token.
pseudonymise("a@b.c", "s1") != pseudonymise("x@y.z", "s1") ## A different person gives a different token.
len(pseudonymise("a@b.c", "s1")) == 64 ## SHA-256 in hex is 64 characters.
"a@b.c" not in pseudonymise("a@b.c", "s1") ## The original value is not visible.
@hint
Encode both `secret` and `value` into UTF-8 bytes, pass them with `"sha256"` into `hmac.new(...)`, and call `.hexdigest()` on the result.
@solution
import hmac
def pseudonymise(value, secret):
    return hmac.new(secret.encode("utf-8"), value.encode("utf-8"), "sha256").hexdigest()
:::

## @part Communicating about data

## @lesson Writing that people act on: design docs, incident updates and post-mortems
Communication is not a soft extra in this job. "Communication" or "stakeholders" appears in **64.1%** of the 1,130 data engineering postings measured in TalentHub (2026-07-23 to 2026-11-20), more often than data modelling (59.0%) or Spark (45.8%). Most of it is writing, because the people who depend on your data rarely sit next to you. Three documents cover most of what a data engineer writes:

| Document | When | Reader | Length |
|---|---|---|---|
| **Design doc** | Before you build something that is hard to undo | Your team and the people who will use it | About one page |
| **Incident update** | While something is broken | Everyone who uses the affected data | Four or five lines, repeated until it is fixed |
| **Post-mortem** | After it is fixed | Your team and leadership | About one page |

**Rules that apply to all three.** Put the answer first: the decision, the impact, the action. Use numbers, not adjectives: "the job takes 47 minutes and must finish by 06:00" lets a reader decide, "the job is slow" does not. Write for the reader, not for yourself: a finance manager needs to know which report to trust, not which join you changed. And keep it short enough to be read: one page is read, five pages are skimmed.

**A design doc** says what you will build and, just as important, what you rejected and why. The rejected alternatives are what reviewers check first, because they show you understood the problem rather than reaching for the first tool you knew. Write it before you code: changing a paragraph costs minutes, changing a pipeline costs weeks.

**An incident update** goes out early and again at regular times, even when there is nothing new: what is wrong, which reports and tables are affected, what people should do meanwhile, and your **ETA** (estimated time of arrival, when the fix or next update will come). Lesson 7 explained why: trust survives a bug that was announced, not one that was discovered.

**A post-mortem** is **blameless**. "Human error" is never a root cause: it is the start of the question "what allowed one person's mistake to reach a published report?" A blamed engineer hides the next mistake; a team that asks what the system allowed fixes the system. Every action item has an owner and a date, or it will not happen.

The course gives you templates (English and Indonesian) in `labs/shared/writing/`, an example of each (the incident from Module 1.4 and the design that fixed it), and a checker for the structure: `python3 scripts/check_writing.py design FILE` or `python3 scripts/check_writing.py postmortem FILE`. It checks the sections, the length, numbers instead of adjectives, rejected alternatives in a design, and a timeline with times, measured impact, owned and dated action items and no blame words in a post-mortem. It cannot judge your reasoning: that needs a person.

> 🛠 **Try it (25 min, terminal and editor).** Run the checker on the weak draft: `python3 scripts/check_writing.py postmortem labs/shared/writing/postmortem_draft.md` (Indonesian: `postmortem_draft_id.md`). Read which checks fail and why. Then rewrite the draft in your own words, using the facts from the incident in Module 1.4 (Rp 97.7 million published on 5 January, Rp 104.5 million on 9 February, 210 tier changes, a Type 1 overwrite), until every check passes. Only then compare with `postmortem_example.md`.
>
> **You should see:** the draft passes the 6 section checks and fails 6 others: it is too short (`97` words), has `0` numbers, no times in the timeline, an unmeasured impact, `0 of 2` action items with an owner and a date, and blame words (`careless`, `fault`, `human error`). Your rewrite should end with `Structure looks right`. The difference between the two versions is what a hiring manager notices first in a take-home assignment.

:::ask Which opening of an incident update is most useful to a manager who reads only the first line?
@options
the history of how the pipeline was first built
an apology and a list of the tools you have tried
* impact and ETA: 'Revenue 8% low; fix by 14:00'
@why
Put the answer first, with numbers: what is affected, how much, and what happens next. Details and the story of the investigation can follow below for the readers who want them.
:::

## @lesson Day-1 brownfield survival: the 5-step wrong-number root-cause trace and zero-downtime schema deprecation

In most data engineering jobs your first 90 days are **brownfield**: you inherit hundreds of existing tables and wake up to a Slack message from Finance saying, *"Yesterday's revenue on the Executive Dashboard looks 12% too low, can you check?"*

**1. The 5-Step Lineage Root-Cause Trace (Debugging Wrong Numbers Backwards).** Never guess or randomly re-run pipelines when a dashboard number looks wrong. Trace the lineage **backwards from the glass to the source** in five deterministic hops:

| Hop | Layer to Inspect | Exact Diagnostic Query / Check | Classic Bug Found at This Hop |
|---|---|---|---|
| **Hop 1** | **BI Dashboard / Cache Layer** (`Tableau / Looker / Power BI`) | Inspect the exact SQL generated by the BI tile (`Query History`), active dashboard filters, and BI extract/result cache timestamp. | Dashboard filter excluded a new payment method (`'QRIS'`), or the BI extract refreshed *before* the warehouse dbt job finished. |
| **Hop 2** | **Gold / Semantic Metric Layer** (`mart_daily_revenue`) | Compare `SUM(net_revenue_idr)` and `COUNT(*)` against `COUNT(DISTINCT order_id)` in the Gold table for the affected date. | Metric drift: Gold mart subtracted `discount_idr` twice after a schema change, or included `status = 'pending'`. |
| **Hop 3** | **Silver Joins & SCD2 History** (`int_orders_enriched`) | Check if `COUNT(*)` after joining `stg_orders` to `dim_customers` or `dim_stores` is larger than `COUNT(*)` in `stg_orders`. | **Join Fan-Out (1:N)** because `dim_customers` had duplicate active rows (`is_current = TRUE` broken) or missing point-in-time SCD2 bounds. |
| **Hop 4** | **Incremental Watermark & Timezone Boundary** (`stg_orders`) | Check `MIN(order_ts)`, `MAX(order_ts)`, and `MAX(ingested_at)` for yesterday's partition. | **Timezone shift (`UTC` vs `Asia/Jakarta UTC+7`)** cut off the last 7 hours of the day, or an incremental watermark without a lookback window dropped late-arriving orders. |
| **Hop 5** | **Bronze Raw Landing & Dead-Letter Quarantine (DLQ)** (`raw_orders`, `dlq.jsonl`) | Check yesterday's quarantine rejection rate and upstream source API/CDC lag. | Upstream checkout team renamed `"total_idr"` to `"amount_idr"`, causing 12% of payloads from the new mobile app version to land in the Dead-Letter Quarantine. |

**2. Zero-Downtime Schema Deprecation (*Expand → Migrate → Contract*).** When you need to rename or change the type of a column (for example, replacing float `total_amount` with integer `total_idr`) on a table queried by 15 analysts and 8 dashboards, **never drop or rename the column in one commit**. Use the 3-phase **Expand → Migrate → Contract** protocol:
1. **Phase 1: Expand:** Add the new column `total_idr` alongside the old `total_amount` column (both populated in the model). Announce a 14-day deprecation window in `#data-announcements`.
2. **Phase 2: Migrate:** Audit query logs (such as `INFORMATION_SCHEMA.JOBS_BY_USER`, BigQuery's query-history system view covered in Module 2.6) and **dbt exposures** (YAML declarations of downstream dashboards in dbt) to find every downstream dashboard or script still referencing `total_amount`, and migrate them to `total_idr`.
3. **Phase 3: Contract:** Only after query logs show **zero reads** of `total_amount` for 7 consecutive days, remove `total_amount` from the model.

> 🛠 **Try it (15 min, SQL on your Lab 1.4 `warehouse.db`).** Finance says "revenue by current city" is too high. A colleague's query gets each line's `customer_id` through `customer_sk`, then joins `dim_customer` a second time on `customer_id` to read the city, and forgot `is_current = 1`. Walk hop 3 of the trace: count the rows and sum `line_total_idr` of `fact_order_items` alone, then through the colleague's join, then with `is_current = 1` added. Find out how many customers make the difference.
>
> **You should see:** the fact alone has `7123` lines and `1208770000`. The colleague's join has `8584` rows and `1459220000`, about 21% too high, and nothing errors. With `is_current = 1` it is back to `7123` and `1208770000`. The cause: `100` customers have more than one version in the SCD Type 2 dimension, so their lines are counted once per version. Measured with the lab's reference warehouse on the course's default data.

:::ask A dashboard number looks wrong. What does the lineage root-cause trace tell you to do first?
@options
* start at the dashboard and walk backwards
re-run every pipeline until the number changes
ask the source team to restate last month
@why
Never guess or re-run at random. Start at the visible symptom and walk back through the mart, the staging models and the raw tables; the first step whose output is already wrong is where the fault entered.
:::

:::ask You must replace the float column `total_amount` with integer `total_idr` without breaking any dashboard. Which order is safe?
@options
drop the old column first so no one can use it
* expand, migrate the readers, then contract
rename it in place and tell everyone afterwards
@why
Expand, migrate, contract keeps both columns alive during the move, so every consumer can switch at its own pace. The old column is dropped only after nobody reads it.
:::

## @part Ethics and data products

## @lesson Data ethics, re-identification, and data as a product
*Fundamentals of Data Engineering* lists **ethics and privacy** under data management, an undercurrent of every stage: the question is not only "may we, by law?" but "should we, and what could go wrong for the people in this data?" Lesson 8 covered the legal side (pseudonymisation, erasure under GDPR and Indonesia's UU PDP). This lesson covers three things the law does not do for you.

:::talk No names, so nobody can find her?
@teacher You share a customer table with the names and emails removed. It keeps only `city`, `tier` and the exact `signup_date`. In the real data of 1,000 customers, 846 are the only person with their combination of those three values. A neighbour knows you live in Bandung, are a Gold member, and signed up on 14 January.
@ask Can the neighbour find your row?
@choice No, because the table has no names or emails | Names are not the only identifier. A rare combination of ordinary details can point at exactly one person. Try again.
@choice Only if the neighbour is a data engineer | No special skill is needed: it is a lookup of three values. Try again.
@choice * Yes: that combination is probably unique, so one row matches | Yes. This is re-identification: 846 of the 1,000 customers could be found this way with details a friend or neighbour already knows.
@teacher Removing names is the start, not the end. Count how many people share each combination of the columns you release, and coarsen them (a month instead of a date) until nobody is alone.
:::

**1. Removing names does not make data anonymous.** A table without names or emails can still point at one person through **quasi-identifiers**: ordinary columns such as city, birth date, gender or signup date that are harmless alone and identifying together. Latanya Sweeney showed in 2000 that ZIP code, birth date and sex alone were enough to single out about 87% of the US population. The standard test is **k-anonymity**: every combination of quasi-identifiers in a released table must be shared by at least *k* people. Before you hand a "de-identified" extract to a partner, a vendor or a public dashboard, count the groups; if some are smaller than *k*, coarsen the columns (month instead of date, region instead of city) or drop them.

**2. Ethics questions a data engineer can actually ask.**
- **Purpose:** what will this data be used for, and is that what the people in it would expect? Data collected to deliver coffee is not automatically fit for credit scoring.
- **Minimisation:** does the consumer need every column, every row and every year? The safest personal data is the data you never copied.
- **Bias:** does the dataset under-represent some groups (a city with few customers, a payment method used mostly by one age group), so that a model or a KPI built on it treats them worse?
- **Access and retention:** who can see the raw table, and when is it deleted? Write both down in the data contract.

These are engineering decisions as much as legal ones: the columns you select, the grain you publish and the retention you set are where they get made.

**3. Data as a product.** Data mesh (Module 2.6) hands data ownership to domain teams, and one of its principles is *data as a product*: treat a published dataset as a **data product**, something with users, an owner and a promise, like any product. A table becomes a product when it has:
- an **owner** who answers questions and fixes it;
- a **contract**: schema, grain, meaning of each column, and what will never change without notice (Lesson 3 of this module);
- a **service level**: how fresh it is and by when (Lesson 6 of this module);
- **documentation** and a place in the catalog, so people can find it without asking you;
- known **consumers**, so a change can be announced to the people it affects.

A dataset without these is a file someone once made; with them it is something the business can depend on.

> 🛠 **Try it (15 min, Python with DuckDB).** Load `data/customers.csv` with `all_varchar=true` and keep one row per `customer_id` (the file has repeats). Pretend you will share a table without names or emails, keeping only `city`, `tier` and `signup_date`. For three candidate releases, (city, tier), (city, tier, signup month) and (city, tier, signup date), count the groups, the size of the smallest group, how many customers are alone in their group, and how many are in groups smaller than 5.
>
> **You should see:** `1000` customers. City and tier alone give `26` groups, the smallest with `3` people. Adding the signup month makes `80` customers unique and puts `353` in groups smaller than 5. With the exact signup date `846` of the 1,000 customers are unique: anyone who knows when a friend signed up, and where they live, can find their row. Only the first release is close to 5-anonymous, and even it has a group of 3. Measured with DuckDB 2.0.1 on the course's default data.

:::ask A table has no names or emails, only postcode, birth date and gender. Is it anonymous?
@options
yes, because no direct identifier is left
yes, as long as the table is stored encrypted
* no: quasi-identifiers can single people out
@why
A combination of ordinary columns can be unique to one person, and joining with another dataset can reveal who it is. Removing names is pseudonymisation at best, not anonymisation.
:::

## @part Working with the people who ask

## @lesson Translating stakeholder requests into data contracts and KPI trees

Most broken pipelines do not fail because of a syntax error; they fail because the engineer started writing SQL or Python before agreeing with the business stakeholder on what the data actually means. When a VP of Operations sends a Slack message asking, *"Can you build me a customer service and retention table by Friday?"*, jumping straight into your code editor guarantees rework.

Good data teams start every pipeline with **three short alignment artifacts**, agreed with the person who asked, before a single table is created. *Fundamentals of Data Engineering* puts the same idea at the start of the lifecycle: first find out who the stakeholders are and what they will do with the data (Module 0.2, Lesson 4).

| Artifact | Question It Answers | Concrete KopiKu Example |
|---|---|---|
| **1. Stakeholder Requirements Spec** | Who is the decision-maker, what concrete action will they take when the number changes, and what freshness SLA do they actually need? | **Owner:** Head of Café Operations.<br/>**Action:** Reallocate morning baristas and trigger win-back vouchers when a store's repeat-order rate drops.<br/>**Freshness SLA:** Daily by `06:00 WIB` (batch ELT; a 10× more expensive Kafka stream is unnecessary). |
| **2. Leading vs. Lagging KPI Tree** | Which metrics measure past outcomes (*lagging*) versus early warning signals we can still influence (*leading*)? | **Lagging KPI:** Monthly Customer Churn Rate (`% of customers with 0 orders in 30 days`).<br/>**Leading KPIs:** `% of orders delayed > 15 min` and `Repeat complaints within 24 hours` (they move before churn does, so the team can still act). |
| **3. Target Table Grain & RACI Contract** | What does **one row** represent, what is the primary key, and who is **R**esponsible, **A**ccountable, **C**onsulted, and **I**nformed when upstream schemas change? | **Target Table:** `mart_daily_store_retention`<br/>**Grain:** One row per `(store_id, order_date)`.<br/>**Net Revenue Formula:** `SUM(gross_idr - discount_idr - tax_idr)` where `status IN ('paid', 'shipped', 'delivered')`. |

:::talk Best customers
@teacher The Marketing Director writes: "Can I get a table of our best customers and their revenue?" It sounds simple, and you can already see the SQL in your head.
@ask What is the best first move?
@choice Write the query for the top customers by total spend, and send it | You would be guessing three things: what "best" means, which period, and what counts as revenue. A wrong guess can cost a week. Try again.
@choice Refuse until she writes a complete specification | That helps nobody: she does not know what you need to know. Ask the questions yourself. Try again.
@choice * Ask a few short questions first: what does "best" mean, over which period, at which grain, and what will she do with the list | Yes. "Best" may mean highest spend, most orders or most recent. The answers change the query completely, and what she plans to do with the list tells you what she really needs.
@teacher Five minutes of questions can save a week of rework. Write the answers down as the contract before you write the SQL.
:::

**The Five-Question Intake Checklist.** Before you accept any data ticket in your first 90 days on the job, ask:
1. **Decision:** *"If this metric goes up or down by 20% tomorrow morning, what specific action will your team take?"* (If the answer is *"nothing, it's just nice to see"*, deprioritize it.)
2. **Grain:** *"In the final table or chart, what is one row: one order line, one order, one customer per day, or one store per month?"*
3. **Inclusions & Edge Cases:** *"Do we include refunded, cancelled, or Rp 0 voucher orders? Which timezone defines the day boundary (`UTC` or `Asia/Jakarta UTC+7`)?"*
4. **Freshness vs. Cost:** *"Is yesterday's data at 06:00 AM sufficient, or is there an automated system acting on this within 60 seconds?"*
5. **Leading vs. Lagging:** *"Are we only measuring the autopsy at the end of the quarter (lagging), or are we tracking the operational cause today (leading)?"*

> 🛠 **Try it (10 min, paper).** A Marketing Director writes: *"Can I get a table of our best customers and their revenue?"* Before reading on, write down every question you would need answered before you could write the SQL, then ask the five intake questions above of this request. Group your questions by the three artifacts: requirements, KPI and grain.
>
> **You should see:** at least three ambiguities. The usual ones: what "best" means (gross spend, net revenue after discounts and refunds, or how often they order), over what time window (lifetime, the last 90 days, this month), and at what grain (one row per customer, or one row per customer per month). Good answers also ask which statuses count as revenue and what Marketing will *do* with the list: a win-back campaign needs different customers from a VIP gift.

:::ask A stakeholder asks for 'active customers'. What should you do before writing any SQL?
@options
* agree the exact definition: which period, which events
build it with the most common definition and move on
ask for a bigger budget before starting
@why
Most wrong numbers are definition mismatches, not code errors. Writing down the definition, grain and period with the requester, as a short contract, avoids building the right thing for the wrong question.
:::

## @part Finding data

## @lesson The data catalog: which table is the right one?
In this course you always know where the data is. At work, the first days are different: 4,000 tables, and nobody has time. A **data catalog** is the place where you can look up what a table means, who takes care of it, and whether you may use it. In this lesson you build a small one, because then you understand all the big ones.

:::talk Four tables with revenue
@teacher Your first week. Your manager wants the revenue of January. You search the warehouse for "revenue" and find `revenue`, `revenue_new`, `revenue_final_v2` and `mart_daily_revenue`. All four have rows. They give four different numbers.
@ask What helps you most to choose?
@choice The name: `final_v2` must be the last one | Everybody who has ever made a `final_v2` smiles now. A name is not a promise. Try again.
@choice The size: the table with the most rows is the most complete | It may also be the one with duplicates. Try again.
@choice * A description, a named owner, and which dashboards read it | Yes. The one that the finance dashboard reads, with a team that answers questions about it, is the one to use. The others are perhaps somebody's test.
@teacher Without a catalog you ask five colleagues, and next month the next new person asks the same five.
:::

### Five questions a catalog must answer

| Question | Example | Who knows it |
|---|---|---|
| What is one row? | "One row per day, cancelled orders included" | a person |
| Who takes care of it? | `team-data` | a person |
| May I use it? | `email` is personal data: ask first | a person, with help from a machine |
| Is it alive? | 56 rows, loaded today at 02:10 | a machine |
| Where does it come from? | built from `orders` (lineage, Lesson 6) | a machine |

Look at the last column. A machine can fill **half** of the catalog, every night, without anybody typing. The other half only people know. A company that buys a tool and forgets this has an expensive list of empty descriptions.

### The machine's half: the database describes itself

Every database has tables **about** its tables. In PostgreSQL and the warehouses they are called `information_schema.tables` and `information_schema.columns`; SQLite has `sqlite_master` and `pragma_table_info`. The program that reads them every night is called a **crawler**. It is only a query:

:::sqlsteps A crawler in two queries
@data kopiku
@stage 1. Which tables are there?
SELECT name FROM sqlite_master WHERE type = 'table' ORDER BY name
@say
The database answers a question about itself. No documentation was needed.
@stage 2. Which columns does each table have?
SELECT m.name AS table_name, p.name AS column_name, p.type FROM sqlite_master m JOIN pragma_table_info(m.name) p WHERE m.type = 'table' AND m.name = 'customers'
@say
Without the last condition you get every column of every table: the technical half of a catalog.
:::

:::drill sql In which tables is this column?
A colleague wants to change `order_id`. Which tables have a column with that name? Show `table_name`, sorted by name. Ask the database, do not type the names yourself.
@data kopiku
@names
@ordered
@starter
SELECT m.name AS table_name
FROM sqlite_master m
JOIN pragma_table_info(m.name) p
WHERE m.type = 'table'
@check
/sqlite_master/ ## Ask sqlite_master which tables exist.
/p\.name|column_name/ ## Compare the name of the column (p.name).
@hint
Add `AND p.name = 'order_id'` and an `ORDER BY`.
@solution
SELECT m.name AS table_name
FROM sqlite_master m
JOIN pragma_table_info(m.name) p
WHERE m.type = 'table' AND p.name = 'order_id'
ORDER BY m.name;
:::

### The people's half: next to the code

A description in a separate wiki is old after two weeks. Keep it where the table is made. Then the person who changes the table sees it, and changes both in the same pull request:

```sql
COMMENT ON TABLE mart_daily_revenue IS 'One row per day. Revenue in rupiah, cancelled orders included.';
COMMENT ON COLUMN customers.email IS 'personal data';
```

`COMMENT ON` works in PostgreSQL, DuckDB and Snowflake. In dbt it is the `description:` in the YAML file (Module 2.3), and `dbt docs generate` turns it into a small catalog with search and lineage. For a team with one dbt project, that is often enough.

A machine can also **check** the people's half. This is the most useful part, because it can run in CI and stop a new table that nobody wants to own:

:::drill python What is missing?
Write `missing(table)`. `table` is a dictionary with `"about"`, `"owner"` and `"columns"` (column name to its note; an empty text means no note). Return a list of texts, in this order: `"about"` if the description is empty, `"owner"` if the owner is empty, then the name of every column that contains `email` or `phone` and has **no** note.
@starter
# write your function below this line

@check
defines("missing") ## Define missing(table).
missing({"about": "One row per order", "owner": "team-shop", "columns": {"order_id": ""}}) == [] ## Complete. A normal column needs no note.
missing({"about": "", "owner": "", "columns": {}}) == ["about", "owner"] ## Nobody has described it and nobody owns it.
missing({"about": "x", "owner": "y", "columns": {"email": "", "city": ""}}) == ["email"] ## Personal data without a note.
missing({"about": "x", "owner": "y", "columns": {"email": "personal data", "home_phone": ""}}) == ["home_phone"] ## The e-mail has its note, the phone has not.
@hint
Start with an empty list. Two `if`s for `about` and `owner`, then a loop over `table["columns"].items()`.
@solution
def missing(table):
    found = [key for key in ("about", "owner") if not table[key]]
    for column, note in table["columns"].items():
        if ("email" in column or "phone" in column) and not note:
            found.append(column)
    return found
:::

### The tools with big names

| Kind | Names you will hear | When |
|---|---|---|
| Already there | dbt docs | one team, one dbt project |
| Part of the platform | Unity Catalog (Databricks), Horizon (Snowflake), Microsoft Purview, AWS Glue Data Catalog | nearly everything is on that one platform |
| Open source | DataHub, OpenMetadata | many different systems, and somebody who runs the tool |
| Bought | Atlan, Alation, Collibra | a large company with rules and auditors |

DataHub and OpenMetadata are free, and both run on your computer with Docker. We measured them on a laptop with 30 GB of memory: DataHub 1.10 used 4.4 GB of memory and 12 GB of disk, OpenMetadata 2.1 used 5 GB and 11 GB. Their makers ask for more (8 GB and 6 GB), to be safe. You do not need them to learn the idea, but if your computer has 16 GB, look at a real one at the end of this lesson.

**One word, two meanings.** In Module 2.2 a *catalog* was the address book of Iceberg: it tells an engine where the files of a table are. A *data catalog* is for **people**. Some products, such as Unity Catalog, are both. In a meeting, ask which one is meant.

### Why catalogs die, and how yours lives

- **Start with the 20 tables that dashboards read**, not with all 4,000. They answer most questions.
- **Write what surprises people.** "customer_id: the id of the customer" helps nobody. "Cancelled orders included" saves a meeting.
- **The owner is a team, not a person.** People leave, teams stay.
- **Delete.** A table that nobody has read for 90 days and nobody owns: ask, wait, and remove it. The best catalog is a shorter one.

> 🛠 **Try it (20 min, Python with DuckDB).** Run a real little catalog. Generate the data first if `data/` does not exist yet (`python3 labs/shared/shopgen.py --out data`). Then:
> ```bash
> pip install duckdb
> python3 labs/tryit/mini_catalog.py              # what is missing?
> python3 labs/tryit/mini_catalog.py revenue      # search
> ```
> Open the page `catalog.html` that it wrote in your browser and use the search box. Now do the people's half: in part 2 of the script, add a `COMMENT ON TABLE` for `customers` and one for `products`, and a note on `customers.full_name` and `products.name`. Copy the form of the comments that are already there. Run it again. What do you do with `tmp_rina_test`?
>
> **You should see:** first `2 of 5 tables are complete`. `customers` has `no description, no owner, full_name: personal data?`. For `products` the machine also asks `name: personal data?`, and that is a false alarm: it is the name of a coffee. A machine can suspect; a person decides, and writes the note. After your comments it says `4 of 5`. The fifth, `tmp_rina_test`, is a copy of all customers with their e-mail addresses, without an owner. Do not describe it: ask Rina, then delete it. Searching for `email` also finds that copy, and exactly this is why a catalog matters when somebody asks you to erase their data. Measured with DuckDB 2.0.1.

:::ask Your company buys a data catalog. After six months nobody uses it: most descriptions are empty. What would have helped most?
@options
a tool with a faster crawler and more connectors
one person who describes all 4,000 tables alone
* a rule: no new table without an owner and a text
@why
The crawler already fills the technical half. The people's half stays empty until it is part of the normal work: the description comes with the pull request, and CI checks it. One person cannot know what 4,000 tables mean.
:::

> 🛠 **Try it (30 min, Docker, extra).** Put your small catalog into a real one. This needs a computer with 16 GB of memory and about 4 GB of free disk. Without the part that you do not need here (`ingestion`), OpenMetadata is lighter. Stop the PostgreSQL of Module 1.3 first (`docker stop kopiku-pg`), because both want port 5432.
> ```bash
> python3 labs/tryit/mini_catalog.py               # writes catalog.json
> mkdir -p ~/openmetadata && cd ~/openmetadata
> curl -L -o docker-compose.yml https://github.com/open-metadata/OpenMetadata/releases/download/2.1.2-release/docker-compose-postgres.yml
> # only this computer may open it: everybody knows its first password
> sed -i.bak -E 's/^( *- )"([0-9]+:[0-9]+)"/\1"127.0.0.1:\2"/' docker-compose.yml
> docker compose up -d --wait openmetadata-server
> cd - && python3 labs/tryit/big_catalog.py
> ```
> Now open `http://localhost:8585` (e-mail `admin@open-metadata.org`, password `admin`). Search for `revenue`, open the table, and look at **Owners**, **Description** and the tab **Lineage**. When you are finished, remove everything:
> ```bash
> cd ~/openmetadata && docker compose down -v --rmi all
> docker run --rm -v "$PWD:/here" alpine rm -rf /here/docker-volume
> ```
>
> **You should see:** the start takes a few minutes, plus the download. Then `5 tables sent`, `search 'revenue': ['mart_daily_revenue']`, `search 'email': ['customers', 'tmp_rina_test']` and `built from orders: ['mart_daily_revenue']`. In the browser, the owner is `team-data`, and in Lineage an arrow goes from `orders` to `mart_daily_revenue`. It is the same as your small page: a name, a text, an owner, a source. Only bigger, with a login, for 4,000 tables. Measured with OpenMetadata 2.1.2: 3.2 GB of memory, ready after 2 minutes and 20 seconds.

## @lab Lab: build a data quality gate
Write the data contract for the orders feed and implement the gate that enforces it: row validation with quarantine, schema-drift detection, freshness, a robust volume monitor, and a distribution-shift measure. 26 tests check each piece and run the whole gate against deliberately broken versions of the data.

### @steps
> 💡 **Completed Practice Pauses 1–4?** Your contract and gate functions in `labs/mod-2-5/` are already in place, jump straight to **Step 6 / Practice Pause 5** below to run the full test suite and generate your proof token.

1. Install and generate the data, then read the tests to see the expected behaviour:

```bash
python -m pip install -r labs/mod-2-5/requirements.txt
python3 labs/shared/shopgen.py --out data
pytest labs/mod-2-5 -v          # everything fails at first
```

2. **Write the contract.** Open `labs/mod-2-5/contracts/orders.yaml`. Its header lists the six fields and their rules; fill in `fields:` and the `sla:` block. A wrong or missing rule will show up as a failing test, so use them as feedback.
3. In `labs/mod-2-5/quality.py` implement `load_contract` and `validate_rows`. Be strict (the producer promised these types). Return all errors of each row with the exact messages in the docstring, keep input order, and remember that a rejected row must not mark its key as seen.
4. Implement the small checks: `check_schema`, `check_freshness`, `volume_anomaly` (median and MAD, with the floors), and `distribution_shift` (total variation distance).
5. Implement `run_gate`, which runs the checks in order (schema, contract, freshness, volume, making sure `report["checks"]["volume"]` includes `"day"` and `"count"` alongside the `volume_anomaly` keys), writes `orders_valid.ndjson` and `quarantine.ndjson`, and returns a report with a status of `pass`, `warn` or `fail`. Stop at the first failure.
6. Run the tests. Then **use your gate on the real data** and read the report; look at the first lines of the quarantine file and the count of reasons.

> 💡 **Practice Pause 5 (Full Suite Verification & Proof Token):**
> 1. In your terminal, run the complete automated test suite:
>    `pytest labs/mod-2-5 -v`
> 2. Generate your verification proof token:
>    `python3 scripts/prove.py mod-2-5`
> 3. **Success Indicator:** All 26 tests in `test_lab.py` report `PASSED` (100% pass rate in about 1 second) and your proof token is printed.

7. Break the feed yourself and watch the gate respond: rename a column, delete 40% of the last day, change 25% of totals to `Rp ...` text, advance `now` by three days. For each, ask whether the status and the message tell an on-call engineer what to do.
8. Stretch goals: add a null-rate check per column; compare the last day with the same weekday of earlier weeks; write the same contract in the Open Data Contract Standard format; add a `--now` command-line argument and an exit code (0 pass, 1 warn, 2 fail) so the gate can run in a scheduler.

### @files
- labs/mod-2-5/contracts/orders.yaml :: Your contract: fill in the fields and SLA :: starter
- labs/mod-2-5/quality.py :: Your working file: the gate functions to implement :: starter
- labs/mod-2-5/test_lab.py :: The 26 tests :: test
- labs/mod-2-5/requirements.txt :: pyyaml and pytest :: config
- labs/mod-2-5/reference/contracts/orders.yaml :: Reference contract (try first!) :: reference
- labs/mod-2-5/reference/quality.py :: Reference gate :: reference

### @deliverables
- All 26 tests pass
- Your gate on the real file reports 3,394 valid and 240 quarantined rows with the five reasons listed in the lesson
- You can explain why the volume check uses the median and MAD, and what each of the four broken-feed experiments tells the on-call engineer

### @verify
```bash
pytest labs/mod-2-5 -v
python3 scripts/prove.py mod-2-5
```

Known-good run: `LAB_DIR=reference pytest labs/mod-2-5 -v`.

## @chaos The checkout bug that every test passed
### @scenario
A change to the checkout flow has a bug: international orders fail at the payment step and are never created. Domestic orders work. Every order that *does* arrive is perfect: correct types, valid statuses, unique ids, positive totals. The nightly load reports success, every dbt test is green, and the contract validation rejects nothing.

Four days later the finance team notices that revenue is down by about a third and asks whether demand has collapsed. Marketing had already cut a campaign's budget because "conversion is falling".

### @cause
Everything that arrived was valid; what was wrong was what *did not* arrive. Row-level checks and schema tests judge rows that exist; they cannot see an absence. No monitor compared today's volume with the normal level, so a one-third drop sat unnoticed for four days while decisions were made on it. The load's "success" meant the code ran, not that the data was complete.

### @fix
1. Add a **volume monitor** on the orders feed (median and MAD against the same weekday of recent weeks) that **warns** within hours. In the lab, a 40% drop on the last day is flagged against a normal band of 96 to 130 orders.
2. Add a **distribution check** on the segments (domestic versus international share) so the *missing* segment shows up as a shift.
3. Fix the checkout bug, then **recover the missing orders** from the payment attempts and reprocess the affected days.
4. Restate the affected reports, tell the stakeholders (including marketing) what happened, and set an alert threshold on conversion and order volume.
5. Write a short blameless post-mortem with an action: every business-critical feed gets volume and freshness monitors before it is called production-ready.

### @pattern
Tests judge what arrived; monitors judge what should have arrived. A pipeline needs both.

## @quiz
### Which data quality dimension does the check "yesterday's order count is within the normal range" mainly test?
- [ ] Uniqueness, because order identifiers need to be different for every order in the feed
- [ ] Validity, because each field has to follow the allowed formats and value ranges
- [x] Completeness, because missing records are visible only by comparing with normal volume
- [ ] Integrity, because each order must refer to a customer that exists in the customer table

> A volume check detects absent data, which row-level validity or uniqueness tests cannot see. It is a completeness (and monitoring) check.

### What is the main benefit of a data contract between a producer and a consumer team?
- [ ] It makes warehouse queries run faster, since both teams then use exactly the same naming
- [ ] It removes the need for any testing, because the contract itself guarantees that the data is clean
- [x] It makes expectations explicit and testable, so breaking changes are discussed before a release
- [ ] It transfers the responsibility for all quality problems from the producer team to the consumer team

> A contract documents schema, meaning, SLAs and ownership in a machine-readable form, so both sides can test against it and plan changes. It does not remove the need for checks.

### A row has `status = "PAID"` and the contract allows only lower-case `paid`. What should the strict ingestion gate do?
- [ ] Silently convert it to lower case so the row can continue into the warehouse unhindered
- [x] Quarantine the row with its reason, and let staging normalise known cases in a deliberate step
- [ ] Drop the row without keeping any record, because the status is only a cosmetic difference in case
- [ ] Stop the whole load immediately, since a single invalid value is enough to make the feed unusable

> At the boundary, a violation is reported with a reason and kept in quarantine. Cleaning for known messiness happens explicitly in staging. Failing the whole load is for a high reject rate, not one row.

### Why is the median-and-MAD rule better than mean-and-standard-deviation for volume checks?
- [ ] It is cheaper to compute, which matters a lot when the history contains only a handful of values
- [ ] It always produces a narrower band, so that every small change in the volume is detected quickly
- [x] A few past outliers do not stretch the band, so that real anomalies are still detected later on
- [ ] It can be used on categorical data too, while the mean and deviation work only on numeric data

> Mean and standard deviation are pulled by outliers, which widens the band and hides future anomalies. Median and MAD are resistant to them.

### The nightly load reports success and all tests pass, but a third of the orders never reached the table. Which check would most likely have caught this?
- [ ] A uniqueness test on the order identifier of the fact table in the warehouse layer
- [ ] An accepted-values test on the status column of the staging orders model
- [x] A volume anomaly monitor comparing today's row count with the normal level
- [ ] A not-null test on the customer identifier column of the orders feed at ingestion

> The data that arrived was valid. Only a comparison of volume with expectation reveals records that never arrived.

### What does a total variation distance of 0.2 between two status distributions mean?
- [ ] Twenty percent of the rows in the later delivery were rejected by the contract validation step
- [ ] The later delivery has twenty percent more rows than the earlier delivery had in total volume
- [x] About a fifth of the distribution would have to move between categories to make the two match
- [ ] The distributions are close enough to be treated as the same, so no manual review is needed

> Total variation distance is half the sum of absolute differences in shares: the fraction of the distribution that differs. 0 means identical and 1 means completely different.

### After a data incident is fixed, what should come last?
- [ ] Delete the quarantine files and the logs so that the next run starts from a completely clean state
- [ ] Restore the previous version of the dashboard and close the ticket once everybody has been notified
- [x] Hold a blameless post-mortem with concrete actions and owners, such as a new check or contract clause
- [ ] Remove the alert that fired, because it would otherwise keep notifying the team about the very same issue

> Learning closes the loop: identify what detected the problem, what would have detected it sooner, and add a check, alert or contract rule so it is caught automatically next time.

### A gate rejects 35% of a delivery's rows, while the contract allows at most 10%. What is the right response?
- [ ] Load the 65% of rows that are valid, and send the 35% to quarantine without raising any alert
- [x] Fail the whole load and alert, because the feed itself is most likely broken at its source
- [ ] Raise the limit in the contract to 40% so that this delivery passes and the pipeline continues
- [ ] Repair the rejected rows by guessing the intended values, then load them all

> A few percent of messy rows is routine and goes to quarantine. A reject rate far above the agreed limit signals a systemic problem, so the load fails loudly instead of publishing a mostly missing table.

### A pipeline stores `sha256(phone)` instead of the phone number. Why is that not real protection?
- [ ] SHA-256 is an old algorithm that has been broken, so any hash can be reversed quickly
- [x] There are so few possible numbers that an attacker can hash them all and look each one up
- [ ] Hashes are stored next to the original numbers, so anyone who can read the table sees both
- [ ] It is enough; the only risk is that two different phones could get the same hash

> A known prefix plus eight digits is only 100 million possibilities; hashing all of them took about two minutes on one laptop core. Mix in a secret key (HMAC) that only the pipeline knows.

### A customer exercises the right to be forgotten. What should the erasure audit log keep?
- [ ] The customer's email and phone, so that you can prove later exactly whose data was removed
- [ ] Nothing at all, because any record of the request would itself break the deletion
- [x] Which source records were erased and when, without the personal data that was removed
- [ ] A full copy of the deleted rows in a separate, locked table for one year

> You must be able to show the deletion happened, but keeping the personal data you were asked to remove would defeat it. Record source ids and times only.

### A crawler reads `information_schema` every night. Which part of a data catalog can it NOT fill in?
- [ ] The names and the types of all the columns in a table
- [ ] The list of tables that were added to the warehouse since yesterday
- [x] What one row means, and which team answers for the table
- [ ] In how many tables a column named `order_id` exists

> The database knows its own structure, but not its meaning. Description and owner come from people, so keep them next to the code and let CI refuse a table without them.

## @resources
- [Great Expectations documentation](https://docs.greatexpectations.io/)
- [Soda documentation](https://docs.soda.io/)
- [OpenLineage](https://openlineage.io/)
- [Open Data Contract Standard](https://github.com/bitol-io/open-data-contract-standard)
- [dbt: data tests](https://docs.getdbt.com/docs/build/data-tests)
