---
title: Capstone: Orchestrate a Daily Pipeline with Apache Airflow
duration: 3 weeks
summary: Build a daily Apache Airflow pipeline for job postings entirely by yourself: five tasks in a chain, a schedule that runs once per day, retries that heal a late file, a quality gate that refuses a broken delivery, and loads that can be repeated or run out of order without duplicating a single row. You get a contract and seven daily deliveries; a checker runs your DAG and verifies the results.
why: Tutorials show a DAG with three print statements. A job gives you a pipeline that must run every night, survive a file that arrives late, refuse a delivery that is mostly garbage, and be rerun for any past day without making the numbers wrong. Airflow appears in roughly a third of the data engineering job posts we sampled, and almost every interview asks what happens when a task is retried.
---

## @outcomes
- Write an Airflow 3 DAG with the TaskFlow API: a daily schedule, a fixed start date, retries, a chain of tasks and small values passed between them
- Use the logical date (`ds`) so that every task is a function of its day, and explain what catchup, backfill and data intervals mean
- Make a load idempotent: the same day can run twice, or out of order, and leave exactly the same data
- Turn a missing file into a retry and a broken delivery into a refused run that changes nothing
- Test a DAG without a scheduler using `dag.test()`, and read task states and attempts
- Lead a 45-minute system design interview: ask, count, draw, break your own design, and say the price of each choice
- Let Airflow make one task per file while the DAG runs, and handle no files, too many files and one broken file

## @prereq
Modules 0.1 (virtual environment), 1.2 (idempotency, retries), 1.6 (ingestion, checkpoints), 2.1 (DuckDB) and 2.4 (orchestration concepts; its lab used Dagster, here you meet Airflow). You need Python 3.10 to 3.13, about 1 GB of free disk space (Airflow alone is about 450 MB) and a few minutes for the install. If your system Python is newer (Python 3.14, for example), let `uv` fetch a separate Python 3.12 without touching the system one: with any venv active run `pip install uv`, then `uv venv --python 3.12 .venv-airflow`, `source .venv-airflow/bin/activate` and `uv pip install -r labs/mod-4-4/requirements.txt --constraint https://raw.githubusercontent.com/apache/airflow/constraints-3.1.8/constraints-3.12.txt`. Measured on a machine with only Python 3.14: Python 3.12 was ready in 4 seconds, Airflow 3.1.8 installed in 10, and the reference DAG passed all 43 checks.

## @lesson How this capstone works
> **Prior Modules Synthesized:** This capstone pulls together **Module 0.1** (isolated Python venv), **Module 1.2** (retries & idempotency), **Module 1.6** (ingestion checkpoints & quarantine), **Module 2.1** (DuckDB analytical storage), and **Module 2.4** (DAG scheduling & backfill semantics, applied in Apache Airflow 3).

You get a **contract**, **seven daily deliveries** of job postings and a **checker**. You decide how to write the DAG. The checker looks only at results: how Airflow sees your DAG file, what your tasks write to the warehouse, and how the run behaves when a file is late or a delivery is broken. As in the other capstones, **you do it yourself**: no copied solution and no AI writing the pipeline for you. The proof code at the end is only worth something if it is honest.

The data is **synthetic**: `fetch_data.py` generates it from a fixed seed to imitate job postings collected from four job sites (the same job on several sites, salaries written in many ways, skills spelled in many ways, broken lines). It is not scraped from any site. What is real is the kind of mess.

How the checker works, so that nothing surprises you:

1. It copies the top-level `.py` files of your workspace into a **private folder** and creates its own Airflow home there (`<workspace>/.check/`, deleted at the end). Your own Airflow settings and database are never touched.
2. It imports your DAG with Airflow and inspects it: schedule, start date, catchup, tasks, order, retries.
3. It runs your DAG with **`dag.test()`** for chosen dates. This executes all tasks of a run in one process, without a scheduler, and honours retries. It sets the environment variables `JOBS_INBOX`, `JOBS_WAREHOUSE` and `JOBS_QUARANTINE`.
4. It compares the warehouse with answers it computes itself from the raw files, and it attacks your pipeline: reruns, a different order of days, a file that arrives a few seconds late, a delivery that is 60% garbage.

**When a check fails, find out whose fault it is.** First run `python3 scripts/doctor.py mod-4-4`: it checks your computer (Python, tools, packages), not your code. If it is happy, rerun only the failing step, for example `python3 labs/mod-4-4/check.py ~/airflow-lab --step 3`, and read the first line of the message: it names the file, the number or the behaviour that is wrong. Add `--keep` to leave the checker's private `.check/` folder in place, so you can read the real logs and output of the failing step. A failure that mentions a missing command, a busy port or no space left is your laptop; a failure that names a number or a file you write is your code.

Setup, once:

```bash
cd ~/projects/DECourse                           # or the folder where you cloned the course
python3 -m venv ~/airflow-lab/venv && source ~/airflow-lab/venv/bin/activate
PYV=$(python -c 'import sys; print(f"{sys.version_info.major}.{sys.version_info.minor}")')
pip install -r labs/mod-4-4/requirements.txt \
  --constraint "https://raw.githubusercontent.com/apache/airflow/constraints-3.1.8/constraints-$PYV.txt"
python3 labs/mod-4-4/fetch_data.py            # generates the seven deliveries and checks their hash
cp labs/mod-4-4/starter/jobs_pipeline.py ~/airflow-lab/jobs_pipeline.py
```

**Is your Python 3.14 or newer?** This Airflow does not install on it, and the block above stops with `404 Client Error`. Make the environment with Python 3.12 instead (your own Python stays as it is), then continue with the `PYV=` line:

```bash
# only if python3 --version says 3.14 or newer: use this INSTEAD of the "python3 -m venv ..." line above
source venv/bin/activate && python -m pip install uv
uv venv --clear --seed --python 3.12 ~/airflow-lab/venv
deactivate; source ~/airflow-lab/venv/bin/activate
```

The `--constraint` file pins the versions Airflow was tested with; installing Airflow without it often ends in conflicts. Expect 2 to 5 minutes. A full check of all five steps takes about two minutes, because Airflow needs several seconds to start for every run.

Hints come in three levels (`--hint 1`, `2`, `3`). Try for at least 30 minutes before you ask. Struggling is how you learn to read Airflow's error messages, and you will read many of them at work.

> 🛠 **Try it (30 min, terminal).** Do the setup above in `~/airflow-lab` (the Airflow install takes a few minutes; keep the constraint file). Before you write a DAG, run `python3 labs/mod-4-4/check.py ~/airflow-lab --step 1`, then `--step 1 --hint 1`. Then look inside `labs/mod-4-4/data/inbox/`: how many files are there, and what does one line of one file look like?
>
> **You should see:** `fetch_data.py` reports `wrote 7 delivery files into .../labs/mod-4-4/data/inbox`. The checker prints `== Step 1: profile the seven deliveries (profile.json)`, `FAIL  profile.json exists in your workspace` and `0 passed, 1 failed`. Hint 1 suggests reading the seven files with `json` and `collections`, counting first and looking at the odd lines by eye. The inbox holds seven files, one per day, and each line is one JSON object.

:::ask How does the checker see your DAG?
@options
it reads the file as text and counts keywords
* it imports the DAG and inspects it, then runs it
it only looks at the screenshots you upload
@why
The checker gives your workspace a private Airflow home, imports the DAG file, inspects its schedule, start date, tasks, order and retries, then runs it, including late and broken deliveries.
:::

## @lesson Meet the deliveries
Every day one file arrives in the inbox: `jobs_2026-03-01.jsonl` to `jobs_2026-03-07.jsonl`. One line is one posting as a JSON object:

```json
{"source": "glints", "source_job_id": "gl-164", "title": "qa engineer", "company": "Rajawali Energi", "location": "Jakarta",
 "salary_text": "Rp 12-15jt", "posted_at": "2026-03-02", "skills": ["Power BI", "SQL", " Communication ", "leadership"]}
```

What is wrong with these files, on purpose:

- **Broken lines.** Some lines are cut in the middle (invalid JSON), some have an empty or missing required field, some have a `posted_at` that is not a date (`31/02/2026`, `yesterday`).
- **One day is mostly garbage.** Look at the share of unusable lines per file: the delivery of one day is far worse than the others. A pipeline must notice.
- **The same job on several sites.** The same company, title and location can appear on two, three or four job sites, each line with its own `source_job_id`. Title and company are written in different capital letters and with extra spaces.
- **Salary in many styles**, as text: `Rp 8.000.000 - 12.000.000/Bulan`, `IDR 7,000,000 - 9,000,000 per month`, `Rp 5-10jt`, `Rp 6,5-8,5jt`, `Rp 9.000.000/Bulan`, and often nothing, or words such as `Negotiable`.
- **Skills spelled in many ways**: `SQL`, `sql`, ` Sql `, `powerbi`, `Power-BI`, `postgres`, `gcp`.
- **Reposts.** A job can appear again on a later day. That is a new posting on that day.

Questions to answer before you write any code (step 1 asks you for nine numbers about these files): how many lines are there, how many are unusable and for which of the three reasons, how many sources exist, which is the busiest, how many lines carry a salary, and which day is the worst. Work them out with a few lines of Python. Do not skip this: the counts are your first reconciliation numbers, the ones you compare your pipeline against.

> 💡 **Practice Pause 1 (Step 1: Delivery Profiling & profile.json Creation):**
> 1. Create `profile.json` in your workspace folder (`~/airflow-lab/profile.json`) using your text editor.
> 2. Compute the 9 statistical metrics across all 7 delivery files in inbox: `files`, `lines_total`, `invalid_json_lines`, `lines_missing_required`, `lines_bad_date`, `distinct_sources`, `busiest_source`, `lines_with_salary`, and `worst_day`.
> 3. Run the step 1 check in terminal:
>    `python3 labs/mod-4-4/check.py ~/airflow-lab --step 1`
> 4. **Success Indicator:** All 9 metrics report `PASS`, confirming your delivery profiling matches reference truth.

:::drill python Why is this line unusable?
Each day's file has one JSON object per line. (A warm-up on a made-up sensor file, not the capstone's own data.) Write `line_status(line)`: return `"invalid_json"` if the line is not a JSON object; `"missing_field"` if `sensor` or `value` is missing or empty after trimming; `"bad_date"` if `day` is not an ISO date `YYYY-MM-DD`; otherwise `"ok"`. Check in that order.
@starter
import json
from datetime import date
# write your function below this line

@check
defines("line_status") ## Define line_status(line).
line_status('{"sensor": "a1", "value": "5", "day": "2026-03-01"}') == "ok" ## A good line.
line_status('{"sensor": "a1", "val') == "invalid_json" ## Cut in the middle.
line_status('[1, 2]') == "invalid_json" ## Valid JSON, but not an object.
line_status('{"sensor": "  ", "value": "5", "day": "2026-03-01"}') == "missing_field" ## Blank after trimming.
line_status('{"sensor": "a1", "day": "2026-03-01"}') == "missing_field" ## No value at all.
line_status('{"sensor": "a1", "value": "5", "day": "31/02/2026"}') == "bad_date" ## Not an ISO date.
@hint
Check the rules in order: first parse JSON inside `try/except` and verify the parsed result is a dict; next verify both required fields exist and are non-empty after stripping whitespace; finally parse `"day"` with `date.fromisoformat` inside `try/except`.
@solution
import json
from datetime import date
def line_status(line):
    try:
        obj = json.loads(line)
    except ValueError:
        return "invalid_json"
    if not isinstance(obj, dict):
        return "invalid_json"
    for field in ("sensor", "value"):
        if not str(obj.get(field) or "").strip():
            return "missing_field"
    try:
        date.fromisoformat(str(obj.get("day")))
    except ValueError:
        return "bad_date"
    return "ok"
:::

:::ask One day's delivery is mostly garbage (more than half unusable). What should the pipeline do with that day?
@options
load whatever lines parse and say nothing
delete all earlier days to stay consistent
* refuse it loudly without loading anything
@why
A delivery where more than half the lines fail points to an upstream bug. Failing `validate` before anything is written makes it visible and leaves earlier days untouched; individual bad lines are only quarantined on days that pass the 50% quality gate.
:::

## @lesson Airflow in fifteen minutes
**Apache Airflow** runs and watches workflows that you define in Python. You describe the work; Airflow schedules it, runs it in order, retries failures, records every attempt and shows it all in a web page.

- A **DAG** (directed acyclic graph) is a workflow: tasks and the order between them, with no loops. A DAG is defined in an ordinary Python file that Airflow **imports again and again** to see whether it changed. Therefore the top level of a DAG file must be light and free of side effects: no database connections, no reading of files, no network calls, no `datetime.now()` in a setting. Real work belongs *inside* the tasks, which run only when scheduled.
- A **task** is one unit of work. In the TaskFlow API you write a normal function and decorate it with `@task`; its name becomes the task id. Calling tasks like functions (`validate(extract())`) defines both the order and how data moves.
- **Passing data.** The return value of a task travels to the next one through Airflow's metadata database (an *XCom*). That is meant for **small** values: a path, a count, a date. Never return a data set of thousands of rows; write it to a file or table and return where it is.
- **Schedule and logical date.** `schedule="@daily"` creates one run per day. Each run has a *logical date*, and tasks can receive it as a text `ds` (`"2026-03-02"`) by naming a parameter `ds` in the function. **Use it instead of today's date**: the run for 2 March must process 2 March's file whether it runs on 2 March, on 9 March (late) or during a backfill.
- **Start date and catchup.** `start_date` is where the schedule begins; it must be a fixed, timezone-aware date, never `now()` (a start date that moves every time the file is imported makes the schedule meaningless). `catchup=True` would create a run for every missed day since `start_date` as soon as the DAG is switched on; with `catchup=False` you start new runs only and run history deliberately yourself (a *backfill*).
- **Retries.** `retries` and `retry_delay` (in `default_args`) say how often and after how long a failed task is tried again. A task that *raises an exception* has failed and is retried. A task that quietly returns something wrong has succeeded, and nobody will ever know. In real systems the delay is minutes; in this lab it must be at most 5 seconds, because the checker waits for it.
- **States.** A task is `success`, `failed`, `up_for_retry`, or `upstream_failed` (it did not run because something before it failed). A run is `success` or `failed`.
- **`max_active_runs=1`** lets only one run of this DAG be active at a time, so that two days do not write into the same tables at once.

The `@dag` decorator takes `dag_id`, `schedule`, `start_date`, `catchup`, `max_active_runs`, `default_args` and `tags`. You import the decorators with `from airflow.sdk import dag, task`. To try things yourself: `airflow standalone` starts the whole system with a web page (the terminal prints the login); `dag.test(logical_date=...)` runs one run in your own process, which is what the checker uses and what you should use while developing. We measured about 10 seconds for a complete run of a five-task DAG, most of it Airflow starting up.

Two habits that matter more than any operator: **make every task a function of its date and its inputs only**, and **make every write replace rather than append**. The rest of this module is about exactly that.

> 💡 **Practice Pause 2 (Step 2: DAG Structure & Task Chain Contract Settings):**
> 1. Open `jobs_pipeline.py` in your workspace (`~/airflow-lab/jobs_pipeline.py`) using your text editor.
> 2. Define the `@dag` with `dag_id="jobs_pipeline"`, `schedule="@daily"`, `catchup=False`, `max_active_runs=1`, fixed `start_date` (e.g., 2026-03-01 UTC), and five `@task` functions chained sequentially: `extract` → `validate` → `transform` → `load` → `publish_mart` with retries >= 2 and retry_delay <= 5s.
> 3. Run the step 2 check in terminal:
>    `python3 labs/mod-4-4/check.py ~/airflow-lab --step 2`
> 4. **Success Indicator:** All DAG configuration checks report `PASS`, ensuring the DAG file imports cleanly and top-level parsing finishes quickly.

:::ask Airflow imports your DAG file again and again. What belongs at the top level of that file?
@options
* light code only: imports and the DAG itself
a database connection, opened once for all tasks
a loop that reads the whole inbox
@why
The top level runs every time Airflow parses the file, not only when a task runs. Opening connections or reading files there slows the scheduler and breaks in odd ways; do that work inside the tasks.
:::

## @lesson The contract
This lesson is the specification. The checker follows it to the letter.

**Files and environment.** Your workspace holds `jobs_pipeline.py` (the DAG; helper modules are allowed, but only as `.py` files next to it, not in sub-folders) and `profile.json`. The checker sets three environment variables; read them **inside the tasks**, when they run, not when the file is imported: `JOBS_INBOX` (folder with `jobs_YYYY-MM-DD.jsonl`), `JOBS_WAREHOUSE` (path of the DuckDB file to write), `JOBS_QUARANTINE` (folder for rejected lines). Staging files for passing data between tasks go in a sub-folder of the warehouse folder.

:::talk Switching on an old DAG
@teacher Your Airflow DAG has `start_date` three months ago and `catchup=True`. You switch it on today, on a daily schedule.
@ask What does Airflow do immediately?
@choice Runs only today's day | That is what `catchup=False` does. With `catchup=True` the past counts. Try again.
@choice * Schedules a run for every day since the start date, about ninety runs at once, which can overload the source | Yes. Catching up is useful for a deliberate backfill, and dangerous as a surprise. Set `catchup=False` and backfill the days you want on purpose, in controlled batches.
@choice Nothing, until you trigger it by hand | A schedule starts creating runs as soon as the DAG is on. Try again.
@teacher Make the backfill a decision, not a side effect.
:::

**The DAG.** `dag_id` `jobs_pipeline`; one run per day (`@daily`); a fixed, timezone-aware `start_date` no later than 2026-03-01; `catchup` off; `max_active_runs` 1; every task with `retries` of at least 2 and a `retry_delay` of more than 0 and at most 5 seconds. Five tasks, in a chain, with exactly these ids: `extract` → `validate` → `transform` → `load` → `publish_mart`.

**What each task does for the day `ds`.**

1. `extract`: finds `jobs_<ds>.jsonl` in the inbox. If the file does not exist, **raise an exception** (the delivery may simply be late; Airflow will retry).
2. `validate`: reads the lines (ignore blank lines) and rejects a line when, in this order: it is not a JSON object (`invalid_json`); one of `source`, `source_job_id`, `title`, `company` is missing or empty after trimming (`missing_field`); `posted_at` is not an ISO date `YYYY-MM-DD` (`bad_date`). If **more than 50%** of the lines are rejected, **raise**: the delivery is refused. Otherwise write the rejected lines to `JOBS_QUARANTINE/rejected_<ds>.jsonl`, one JSON object per line with a `reason` and the original `line`, and pass the valid ones on.
3. `transform`: for every valid line build `job_key` = `company|title|location`, each part trimmed, with runs of whitespace collapsed to one space and lower-cased. Lines with the same `job_key` are **one job** (the same posting on several sites): keep the values of the first one in file order and count the distinct `source` values as `n_sources`. `title`, `company` and `location` are stored in that cleaned form. Parse `salary_text` into a minimum and a maximum **in IDR per month**: take the numbers in the text; if the text contains `jt` they are millions with a decimal comma, otherwise dots and commas are thousand separators; one number means minimum = maximum; no number means both NULL.

   | `salary_text` | min | max |
   |---|---|---|
   | `Rp 8.000.000 - 12.000.000/Bulan` | 8000000 | 12000000 |
   | `IDR 7,000,000 - 9,000,000 per month` | 7000000 | 9000000 |
   | `Rp 5-10jt` | 5000000 | 10000000 |
   | `Rp 6,5-8,5jt` | 6500000 | 8500000 |
   | `Rp 9.000.000/Bulan` | 9000000 | 9000000 |
   | `Negotiable`, empty, missing | NULL | NULL |

   Normalise every skill: trim, collapse whitespace, lower-case, then apply the aliases `postgres` → `postgresql`, `powerbi` → `power bi`, `power-bi` → `power bi`, `py` → `python`, `gcp` → `google cloud`, `amazon s3` → `s3`. A job lists each skill once.
4. `load`: writes the tables below **for this `ds` only**, replacing whatever that date held before, and either all of it or none of it.
5. `publish_mart`: rebuilds `mart_skill_demand(skill, job_postings, share_pct)` from the tables, for all loaded days: `job_postings` is the number of rows of `job_skills` with that skill, `share_pct` is `100 * job_postings / (number of rows in jobs)` rounded to 1 decimal.

**Tables** in `JOBS_WAREHOUSE`: `jobs(ds DATE, job_key, title, company, location, salary_min_idr BIGINT, salary_max_idr BIGINT, n_sources INTEGER)` with one row per `ds` and `job_key`, and `job_skills(ds DATE, job_key, skill)`.

> 💡 **Practice Pause 3 (Step 3: One-Day End-to-End Run: Validation, Transformation & Warehouse):**
> 1. Open `jobs_pipeline.py` in your workspace using your text editor.
> 2. Complete all five task implementations using logical date `ds`: quarantine bad lines, normalize salaries and skill aliases, load into DuckDB tables `jobs` and `job_skills`, and rebuild `mart_skill_demand`.
> 3. Run the step 3 check in terminal:
>    `python3 labs/mod-4-4/check.py ~/airflow-lab --step 3`
> 4. **Success Indicator:** All step 3 checks report `PASS`, confirming a single-day run produces 100% accurate warehouse rows and mart metrics.

:::ask The delivery file for the day has not arrived when `extract` runs. What should the task do?
@options
return an empty result and let the run turn green
* raise an exception, so Airflow waits and retries
create an empty file so the next task can run
@why
A missing file may just be late. Raising makes Airflow retry after the delay, and a file that arrives seconds later is picked up. Returning empty would give a green run and an empty day.
:::

## @lesson Designing it so that it survives
:::talk Monday's run, Wednesday's execution
@teacher The run for the logical date 2 March fails at night because the delivery file was late. Nobody notices until 9 March, when you clear the failed run so that Airflow executes it again.
@ask Which file should `extract` read now?
@choice The file of 9 March, because that is today | The run belongs to 2 March, whatever the clock says. Reading today's file would load the wrong day under 2 March's name. Try again.
@choice * The file of 2 March, taken from the run's logical date (`ds`), because the run belongs to that day | Yes. Everything is a function of the logical date, never of the clock. That is what lets you re-run or backfill any past day and get the right data.
@choice The newest file in the folder | "Newest" depends on when you ask, so a rerun would give a different result. Try again.
@teacher Ask the run which day it is for. Never ask the clock.
:::

**Everything is a function of the date.** If a task asks "what is today?" instead of "which day is this run for?", rerunning an old day gives a wrong answer. Every file name, every `WHERE`, every output path in this pipeline is built from `ds`.

:::talk A crash after 1,000 rows
@teacher Your Airflow task inserts the day's orders into a table, one transaction per row. It writes 1,000 of 3,000 rows and the worker dies. Airflow retries the task, as configured.
@ask What should the task do to make the retry safe?
@choice Insert all 3,000 rows again | Then the first 1,000 rows exist twice, and every total for that day is wrong. Try again.
@choice * Delete that date's rows and insert them again, all in one transaction | Yes. Whatever state the previous attempt left, the result of the retry is the same: exactly the day's rows once. This is "replace, never append".
@choice Skip the task: part of the data is better than none | A silent partial day looks complete in every report. Try again.
@teacher A retry is only safe when running the task twice leaves the same result as running it once.
:::

**Replace, never append.** The classic Airflow bug: a task appends its rows, a retry runs it again, and the rows exist twice. The remedy is the idempotence of Module 1.2 applied to a date partition: inside one transaction, *delete the rows of this date, then insert them*. Run it once or five times, the table is the same. Do it in a transaction so that a crash between the delete and the insert leaves yesterday's content, not a hole. The mart is rebuilt completely from the tables instead of being added to, for the same reason. A rerun in the middle of a backfill, or starting with 4 March before 3 March, then cannot make the numbers wrong.

**Failure is information; silence is not.** A missing file must make `extract` raise: Airflow then waits `retry_delay` and tries again, and a file that arrives a few seconds late is picked up by the retry. If `extract` returned an empty result instead, the run would be green and the day would be empty. The same logic applies to a delivery that is mostly garbage: loading the good 40% quietly would put a partial day into the warehouse. Raise in `validate`, before anything is written; Airflow marks the task failed, the tasks after it end as `upstream_failed`, and yesterday's data and the mart stay exactly as they were. Someone is notified (in production by an alert) and decides.

**Small values between tasks, real data in storage.** Return paths and counts. Staging files named after the date are fine, and a retry simply overwrites them.

**Light imports.** Airflow parses your file constantly. Imports of `os`, `json`, `duckdb` are fine; connecting to a database or reading the inbox at the top of the file is not.

**Test with `dag.test()` early and often.** After each task you write, run the DAG for one date yourself and look at the warehouse. The checker uses exactly this, so what you see is what it sees.

:::ask The DAG for logical date `2026-01-05` runs twice (a manual rerun). What must be true afterwards?
@options
* the same results as after one run
two copies of the day's results exist
the second run fails with an error
@why
Orchestrators rerun things: retries, backfills, manual clears. Every task must be **idempotent per logical date**, writing to a path or partition for that date and replacing it, so a rerun can never double anything.
:::

> 💡 **Practice Pause 4 (Step 4: Rerun Idempotence & Out-of-Order Backfill):**
> 1. Open `jobs_pipeline.py` in your workspace using your text editor.
> 2. Ensure task `load` follows the replace pattern (DELETE rows matching `ds` before INSERT inside one DuckDB transaction) and `publish_mart` fully rebuilds the mart from base tables.
> 3. Run the step 4 check in terminal:
>    `python3 labs/mod-4-4/check.py ~/airflow-lab --step 4`
> 4. **Success Indicator:** All step 4 checks report `PASS`, verifying repeated reruns and arbitrary backfill execution order never duplicate records.

:::drill python Replace the day, never append
A table holds rows from many days. A retry must not duplicate a day. Write `replace_day(table, ds, new_rows)`: `table` is a list of `(day, value)` tuples. Return a new list in which every row of day `ds` is **removed** and then the `new_rows` (a list of values) are added as `(ds, value)`. Rows of other days stay as they are.
@starter
# write your function below this line

@check
defines("replace_day") ## Define replace_day(table, ds, new_rows).
replace_day([], "d1", [1, 2]) == [("d1", 1), ("d1", 2)] ## An empty table: just the new rows.
replace_day([("d1", 9)], "d1", [1]) == [("d1", 1)] ## The old rows of d1 are replaced, not kept.
replace_day([("d0", 5), ("d1", 9)], "d1", [1]) == [("d0", 5), ("d1", 1)] ## Another day is untouched.
replace_day(replace_day([], "d1", [1, 2]), "d1", [1, 2]) == [("d1", 1), ("d1", 2)] ## Running twice gives the same table: idempotent.
@hint
First filter `table` to keep only tuples whose day does not equal `ds`, then append a `(ds, value)` tuple for every value in `new_rows`.
@solution
def replace_day(table, ds, new_rows):
    kept = [row for row in table if row[0] != ds]
    return kept + [(ds, value) for value in new_rows]
:::

:::ask A task asks 'what is today's date?' to find its input file. Why does that break reruns of old days?
@options
dates are not available inside Airflow tasks
Airflow forbids reading any files in a task
* a rerun would read today's file, not that day's
@why
Every file name, WHERE clause and output path must be built from the run's date (`ds`), not from the clock. Then rerunning 5 March processes 5 March, however late you run it.
:::

## @lesson The take-home project: what a reviewer looks for

Many companies give you a small project to do at home, often with 48 hours of time. The person who reads it has little time and ten others to read. So they do not look for clever code first. They ask three simple questions: Does it run on my computer? Is it tested? Can I run it twice?

:::talk What a reviewer opens first
@teacher A hiring manager has 30 minutes for each of ten take-home submissions. They open yours, a repository with a pipeline, tests and a Dockerfile.
@ask What do they check before anything else?
@choice The most advanced tool in your stack | Fancy tools do not matter if the project does not run. Try again.
@choice * Whether it runs from a fresh clone with the commands in the README, and whether the README says what you decided and why | Yes. A project that does not run, or cannot be understood in five minutes, usually ends the review. Then they look for safety on reruns, what happens to bad rows, and what a run reports.
@choice The number of commits | A few meaningful commits help, but they do not make a project run. Try again.
@teacher Write the README for the stranger who has thirty minutes and no way to ask you a question.
:::

Here are ten things a reviewer checks. Use them as your own checklist, for a take-home and for your portfolio. You have already built every one of them in this course.

| # | Question | Bad sign | Good sign |
|---|---|---|---|
| **1** | Does it run on a fresh copy? | a path like `/Users/budi/Desktop/data.csv` | one command from the README, for example `make run` |
| **2** | Can it run twice? | the second run doubles the revenue | it replaces the day, and a test proves it |
| **3** | Where do bad rows go? | they vanish, or one bad row stops everything | to a quarantine file, each with its reason |
| **4** | What is one row? | one wide table without a key | clear layers, and the grain written for each table |
| **5** | What does a query read? | `SELECT *` over all years | tables partitioned by date, only the needed columns |
| **6** | What do the tests try? | no tests, or only three clean rows | NULLs, duplicates, negative values, late rows |
| **7** | Where are the passwords? | in the code | in the environment, with an `.env.example`; cloud things in Terraform |
| **8** | Who runs the tests? | nobody | GitHub Actions, on every push |
| **9** | What does a run tell you? | `print("done")` | rows read, loaded, refused, and the total |
| **10** | Why did you build it like this? | a README with only a list of tools | one page `DESIGN.md` (Module 2.5; some teams write an **ADR**, an Architecture Decision Record, instead): the problem, a drawing, what you chose and what it costs |

**How to use 48 hours.** Make the simplest version run from start to end first, even with one table. Then rows 2, 3 and 6, because they show that you know real life. Write the README last, but keep two hours for it. When the time is over and something is missing, write it down: "With more time I would ..." That is a good sign too.

> 🛠 **Try it (15 min, terminal).** Make a deliberately weak repository: `git init`, a `README.md` with only a title, and a `pipeline.py` that reads `/Users/budi/Desktop/data.csv` and prints `done`, in one commit. Run `python3 scripts/verify_portfolio.py proj-1 <that folder>`. Then go through the ten rubric rows above and mark each one: did the verifier check it, or does it need a person to read the code?
>
> **You should see:** `Not yet: 7 check(s) failed`: fewer than 3 commits, no `.gitignore`, no decision record in the README, no CI workflow, no tests of your own code, no lakehouse tools, and no dashboard. Rows 6, 7, 8 and 10 have a machine check, and 4 and 5 partly. Rows 1 (does it run on a fresh clone?), 2 (is it safe to run twice?), 3 (where do bad rows go?) and 9 (what does a run report?) need a reviewer to read and run your code, which is why the take-home needs the README and design doc that explain them.

:::ask A reviewer has five minutes for your take-home project. What do they check first?
@options
* hygiene: README, tests, no secrets
how clever and complex the algorithm is
how many cloud tools the whole stack uses
@why
Reviewers have little time per submission, so they scan for signs that you can be trusted with production: a clear README, tests, safe reruns and no secrets in the repository.
:::

## @lesson System design: draw a pipeline in 45 minutes

In a **system design** interview nobody asks for code. You get one sentence, such as "Design the data platform for a coffee shop app", and a whiteboard. There is no single right answer. They want to see **how you think**: do you ask first, do you count, do you know what breaks? You have built every piece already. This lesson gives you the order to use them.

| Minutes | Step | What you say or draw |
|---|---|---|
| 0–8 | **1. Ask** | Who uses it, how fresh, how big, how exact, what is private? |
| 8–13 | **2. Count** | Events per second, GB per day, TB per year |
| 13–28 | **3. Draw** | Source, raw, clean, model, serve |
| 28–38 | **4. Break it** | Late, twice, wrong, too much, again |
| 38–45 | **5. Say the price** | What you chose, what it costs, when you would change it |

### Step 1. Ask before you draw

:::talk The first five minutes
@teacher The interviewer says: "KopiKu now has 2 million orders a day. Design our sales reporting."
@ask What do you say first?
@choice "I would use Kafka, Spark and Snowflake" | These are tools, and you do not know the problem yet. Maybe one nightly job is enough. Try again.
@choice "How many computers do you want to buy?" | That is your job to find out, from the size and the freshness. Try again.
@choice * "Who reads it, and how old may the numbers be?" | Yes. The answer decides almost everything else: nightly files or a live stream, cheap or expensive.
@teacher The interviewer answers: "Finance needs exact numbers every morning at 7. Operations wants a live screen of the last hour, and there a small error is fine." Now you have **two** readers with two different needs.
:::

Five questions fit almost every case. Learn them by heart:

1. **Who** uses it, and to decide what?
2. **How fresh** must it be: a day, an hour, a few seconds?
3. **How much** data, today and in two years?
4. **How exact**: money to the last rupiah, or a trend?
5. **What is private**, and who may not see it?

### Step 2. Count, roughly but out loud

A day has 86,400 seconds; you may say "about 100,000". One order creates about 5 events (placed, paid, packed, shipped, delivered), so 2 million orders are 10 million events. Say one event is 1 KB.

:::drill python Two numbers for every design
Write two functions. `per_second(events_per_day, peak)` returns the events per second at the busiest time: the average (a day has 86,400 seconds) times `peak`, rounded to a whole number. `gb_per_day(events_per_day, kb_each)` returns the size of one day in GB. Count 1 GB as 1,000,000 KB.
@starter
# write your functions below this line

@check
defines("per_second") ## Define per_second(events_per_day, peak).
defines("gb_per_day") ## Define gb_per_day(events_per_day, kb_each).
per_second(10_000_000, 1) == 116 ## 10 million events a day are about 116 per second on average.
per_second(10_000_000, 5) == 579 ## Five times busier at lunch: about 579 per second.
gb_per_day(10_000_000, 1) == 10 ## 10 million events of 1 KB are 10 GB.
gb_per_day(200_000, 5) == 1 ## 200,000 events of 5 KB are 1 GB.
@hint
`round(events_per_day / 86_400 * peak)` and `events_per_day * kb_each / 1_000_000`
@solution
def per_second(events_per_day, peak):
    return round(events_per_day / 86_400 * peak)

def gb_per_day(events_per_day, kb_each):
    return events_per_day * kb_each / 1_000_000
:::

So: about 580 events per second at the busiest time, 10 GB a day, 3.65 TB a year. Now say what the numbers **mean**: "One day fits on one normal computer. We do not need a big cluster for the nightly job. Three years are about 11 TB, so the tables must be partitioned by day."

:::drill python What does the dashboard cost?
A warehouse asks for money per TB that a query reads. Write `monthly_cost(gb_read, runs_per_day, usd_per_tb)`: the cost of 30 days, rounded to a whole number. Count 1 TB as 1,000 GB. Look at the difference between the two examples: one reads the whole year, one reads only today.
@starter
# write your function below this line

@check
defines("monthly_cost") ## Define monthly_cost(gb_read, runs_per_day, usd_per_tb).
monthly_cost(3650, 96, 5) == 52560 ## Every 15 minutes over the whole year: 52,560 dollars a month.
monthly_cost(10, 96, 5) == 144 ## The same screen, only today's partition: 144 dollars.
monthly_cost(1000, 1, 5) == 150 ## 1 TB once a day: 150 dollars.
@hint
`gb_read / 1000 * runs_per_day * 30 * usd_per_tb`, inside `round(...)`.
@solution
def monthly_cost(gb_read, runs_per_day, usd_per_tb):
    return round(gb_read / 1000 * runs_per_day * 30 * usd_per_tb)
:::

### Step 3. Draw five boxes

Almost every data platform is the same five boxes. Draw them first, from left to right, and only then write a tool into each one:

```text
SOURCE  ->  RAW        ->  CLEAN      ->  MODEL      ->  SERVE
shop DB     as it came     checked,       facts and      dashboard,
app         never          no double      dimensions     live screen
            changed        rows
            --------- orchestrator, checks, alerts ---------
```

Then let the **freshness** choose the road, one road per reader:

| The numbers may be | The road | Lesson |
|---|---|---|
| a day old | one job per night: simple, cheap, easy to run again | Module 2.4 |
| 15 minutes to an hour old | the same job, more often, only the new rows | Module 1.6 |
| a few seconds old | a stream: more parts, more work at night | Modules 3.2 and 3.3 |

For KopiKu: change data capture takes every change out of the shop's database into a log (Module 3.2). A stream job counts the last hour for operations. The same log is written to raw files, and a nightly job builds the exact tables for finance. The night corrects what the stream had to guess.

:::ask The marketing team reads one report every Monday morning. A candidate draws Kafka and Flink for it. What is the problem?
@options
Kafka is too slow for a report on Mondays
* a stream costs much, and nobody needs it
Flink cannot write its results to a table
@why
The report may be a day old, so one nightly job is enough. A stream runs all day, needs more care and costs more. Choosing the simple road, and saying why, is what a senior engineer does.
:::

### Step 4. Break your own drawing

Do not wait for the interviewer to find the holes. Walk through these six and answer each in one sentence:

| What if... | A good answer |
|---|---|
| a file or event comes **late**? | The job rebuilds the last 3 days each night. The live screen accepts 10 minutes, then the night repairs it. |
| the same thing comes **twice**? | Each order has an id. The load replaces, it does not add. |
| the data is **wrong**? | Checks between raw and clean. Bad rows go to quarantine; too many bad rows stop the run. |
| a column **changes**? | A contract with the shop team, and a check that fails loudly on the first day. |
| we must **do it again** for last month? | Raw files are never changed, so each day can be built again from them. |
| there is **10 times more**? | 100 GB a day. Partitions keep the queries small; the nightly job moves to several machines. |

### Step 5. Say the price of your choice

Every choice costs something. Say it yourself, with one sentence pattern:

> "I choose **X** because **the need**. The price is **Y**. I would change it when **Z**."

For example: "I choose one nightly job for finance, because 7 o'clock is early enough. The price is that a mistake is seen only the next morning. I would change it when finance needs numbers during the day."

> 🛠 **Try it (45 min, paper and a timer).** Set a timer and speak out loud, as if somebody listens. The question: "A food delivery app has 500,000 orders a day. While an order is on the road, the driver's phone sends its position every 10 seconds, for 30 minutes on average. Customers want to see the driver on a map. The boss wants a report on delivery times every morning. Design it." Use the five steps and the minutes from the table. Then give yourself one point for each line below.
>
> **You should see:** (1) you asked at least four questions before drawing. (2) You counted 180 positions per order, so 90 million a day, about 1,042 per second on average, and several times that at dinner. (3) With 0.2 KB each this is 18 GB a day. (4) The map and the report have different roads: the map needs only the **newest** position, a small fast store that is overwritten, and not the warehouse. (5) The report is an accumulating snapshot, one row per order (Module 1.4, Lesson 9). (6) You said what happens when a phone has no signal and sends its positions late or twice. (7) You said that positions of people are private, and after how many days you delete them. (8) You named the price of one choice. Six points or more: you are ready for a first real one. Fewer: read the step you missed, and do it again tomorrow with a different app.

:::ask The interviewer asks: "And if the same event arrives twice?" What do they want to hear?
@options
* the load replaces by id, so a repeat changes nothing
the network is good, so this does not really happen
we count the rows every month and delete the extra
@why
Repeats are normal: a phone sends again, a task is retried. A design where a repeat is harmless (idempotent) is worth more than a promise that it never happens.
:::

## @lesson As many tasks as there are files: dynamic tasks in Airflow
Your DAG has five tasks, today and every day. Real deliveries are not so polite: on Monday three shops send a file, on Tuesday five, on Sunday none. How many tasks should the DAG have? Airflow can decide that **while it runs**. This is called **dynamic task mapping**, and interviewers for Airflow jobs like to ask about it.

:::talk File 37 of 40
@teacher One task, `load_all`, goes through 40 files in a loop. Each file takes one minute. File 37 is broken, so the task fails after 36 minutes. The shop sends a new file 37, and you press retry.
@ask What happens?
@choice Airflow continues with file 37 | Airflow knows only one task, and that task failed. It does not know about files. Try again.
@choice * All 40 files are loaded again, from the first one | Yes: 36 good minutes are lost. And in the web page you saw only one red box, not which file was broken.
@choice Only the broken file is skipped | Nobody told the task to skip anything, and a silent hole would be worse. Try again.
@teacher We want one box per file: 39 green, one red, and a retry only for the red one.
:::

### expand: one task for each thing in a list

```python
from airflow.sdk import task

@task
def list_files(ds=None):
    return sorted(str(p) for p in (INBOX / ds).glob("*.json"))   # paths, not the data

@task(max_active_tis_per_dagrun=4)                               # at most 4 at once
def load_file(path):
    return len(json.loads(Path(path).read_text(encoding="utf-8")))

@task(trigger_rule="none_failed")
def report(counts):
    print("rows loaded:", sum(counts or []))

report(load_file.expand(path=list_files()))
```

Read the last line slowly. `load_file(path=...)` would make **one** task. `load_file.expand(path=...)` makes one task **for each item** of the list, and `report` gets all their answers together. In plain Python you already know this idea:

:::trace What expand does, in plain Python
@code
files = ["shop_1", "shop_2", "shop_3"]
counts = []
for path in files:
    rows = len(path)
    counts.append(rows)
print(len(counts), sum(counts))
@notes
1 | `list_files` finds out how many there are. Nobody knew it this morning.
3 | In Airflow each round is a task of its own, with its own log, its own retry and its own colour.
4 | Here we only count letters. A real task would load the file.
6 | `report` starts when all of them are finished.
:::

The copies have numbers: `load_file [0]`, `load_file [1]` and so on. In the web page you open the red one, read its log, and clear **only that one**.

**Why not a normal `for` loop at the top of the DAG file?** Because that loop runs every time Airflow reads the file, not when the run starts. It would look into the inbox again and again, and it sees the inbox of **now**, not of the day `ds`. A loop there is fine for things that never change by themselves, such as three fixed countries.

### A value that is the same for all: partial

```python
from airflow.sdk import task

@task
def load_file(table, path):
    print("loading", path, "into", table)

load_file.partial(table="orders").expand(path=list_files())      # table: the same for all; path: one each
```

:::ask You write `copy.expand(shop=["A", "B", "C"], day=["Mon", "Tue"])`. How many tasks does Airflow make?
@options
3, one for each shop in the list
5, one for each value in both
* 6, each shop with each day
@why
Two lists in one `expand` are combined: every shop with every day, 3 times 2. That is useful, and dangerous: 200 shops and 365 days are 73,000 tasks. When the pairs belong together, give one list of dictionaries to `expand_kwargs` instead.
:::

### Four things that go wrong

1. **No files at all.** An empty list makes zero tasks. Airflow marks `load_file` as `skipped`, and normally everything after it is skipped too. `trigger_rule="none_failed"` lets `report` run anyway. Then decide with a person: is a day without files normal, or should somebody be called?
2. **Too many files.** One `expand` may make at most 1,024 copies (the setting `max_map_length`). And every task has a cost: in our test about 1.5 seconds each, only for starting and saving. For 5,000 small files, give each task a **batch** of 100.
3. **Too many at once.** 300 tasks open 300 connections, and the source falls over. `max_active_tis_per_dagrun=4` says: at most 4 of these at the same time.
4. **All write into one place.** DuckDB lets only one program write at a time, so parallel tasks that write to the same DuckDB file fail. Let each task write **its own** file or its own slice, and let one task after them put it together. Then a retry replaces only its own part.

:::drill python Batches for the tasks
Write `batches(files, size)`: cut the list into pieces of at most `size` files, in the same order. Each piece becomes one task with `load_batch.expand(paths=batches(files, 100))`. No files means no pieces.
@starter
# write your function below this line

@check
defines("batches") ## Define batches(files, size).
batches(["a", "b", "c", "d", "e"], 2) == [["a", "b"], ["c", "d"], ["e"]] ## The last piece may be smaller.
batches([], 100) == [] ## No files, no tasks.
batches(["a", "b"], 100) == [["a", "b"]] ## Fewer files than one batch.
len(batches(list(range(5000)), 100)) == 50 ## 5,000 files become 50 tasks, far below 1,024.
@hint
`range(0, len(files), size)` gives the start of each piece; `files[start:start + size]` is the piece.
@solution
def batches(files, size):
    return [files[start:start + size] for start in range(0, len(files), size)]
:::

> 🛠 **Try it (20 min, Airflow).** You have Airflow from this module. Open `labs/tryit/many_files_dag.py` (it is the DAG above) and `labs/tryit/many_files.py`, which runs it for four days: 3 files, 5 files, no files, and 4 files of which `shop_2` is broken. **Before you run it**, write down for each day: how many `load_file` tasks, which colour, and does `report` run?
> ```bash
> source ~/airflow-lab/venv/bin/activate
> python3 labs/tryit/many_files.py
> ```
> Then change the DAG twice. Remove `trigger_rule="none_failed"` and look at 3 March. Put it back, give `report` the rule `"all_done"`, and look at 4 March.
>
> **You should see:** after about half a minute, `[0] success, [1] success, [2] success` for 1 March and five of them for 2 March. On 3 March `load_file` is `skipped`, `report` is `success`, and the run is a success. On 4 March only `[1] failed` (the counting starts at 0), the other three are `success`, and `report` is `upstream_failed`. Without the rule, `report` is `skipped` on 3 March. With `all_done`, `report` runs on 4 March and **the whole run is green, although a file is missing**. That is a trap: use `all_done` only when `report` itself counts what is missing and raises an error. This script runs the tasks one after the other; the real Airflow runs up to four together. Measured with Airflow 3.1.8.

:::ask One of 40 mapped tasks failed, because the shop sent a broken file. The shop has sent a new one. What do you do?
@options
start the whole run of that day again
* clear only that one copy of the task
load the file by hand from your laptop
@why
The other 39 are green and stay green. After the clear, the one copy runs again, and then `report`, which was waiting for it. A load by hand leaves no trace in Airflow, and next time nobody knows how it was done.
:::

## @lab Lab: five steps to a pipeline Airflow can run every night
Build `jobs_pipeline.py` and `profile.json` in your own workspace, one step at a time, with the checker after each step. The checker runs your DAG on the seven deliveries and on broken ones, and compares the warehouse with answers it computes independently.

### @steps
1. **Setup.** Follow the setup in the first lesson (virtual environment, install with the constraint file, `fetch_data.py`, copy the starter into your workspace). Open a delivery and read a hundred lines by eye.
2. **Checker step 1: profile.** Create `profile.json` with nine keys, computed from all seven raw files: `files` (number of delivery files), `lines_total` (non-blank lines), `invalid_json_lines`, `lines_missing_required` (valid JSON but a required field is missing or empty), `lines_bad_date` (valid JSON, required fields present, `posted_at` not an ISO date), `distinct_sources` (among lines that are valid JSON), `busiest_source` (the `source` with the most such lines), `lines_with_salary` (valid JSON lines whose `salary_text` is a non-empty text), and `worst_day` (the file's date, like `2026-03-04`, with the highest share of unusable lines). Check: `python3 labs/mod-4-4/check.py ~/airflow-lab --step 1`.
3. **Checker step 2: the DAG file.** Write the DAG with the settings of the contract and the five tasks in a chain, even if the tasks do nothing yet (they may just return a value). Run `--step 2`; fix what the checker lists.
4. **Checker step 3: one day.** Fill in the tasks so that one day goes through: validate, transform, load, mart. Try it yourself first with `dag.test()` for a single date, compare the row counts with the counts you found in step 1, then run `--step 3`.
5. **Checker step 4: reruns and order.** The checker runs four distinct days across six runs in a mixed order, including two repeats. Make sure your load replaces the rows of its date and your mart is rebuilt. Break it on purpose first (remove the delete, run the same day twice) and see what the table looks like. Run `--step 4`.
6. **Checker step 5: survive.** A delivery arrives a few seconds late; one day's delivery is mostly garbage. Make the first heal itself and the second fail without touching anything. Run `--step 5`.
7. **Stuck?** Re-read the matching lesson, look at the data and at the Airflow error text, and only then ask: `python3 labs/mod-4-4/check.py ~/airflow-lab --step 3 --hint 1` (then 2, then 3).
8. **Finish.** When `--step all` passes, run `python3 scripts/prove.py mod-4-4 ~/airflow-lab` for the proof code. Write `NOTES.md` in your workspace: three sentences about what surprised you in Airflow, and what you would monitor if this ran every night (for example the share of rejected lines per day and the age of the newest delivery).

> 💡 **Practice Pause 5 (Step 5: Late Delivery Healing, Quality Gates, & Proof Token):**
> 1. In `jobs_pipeline.py`, ensure task `extract` raises an exception when a file is missing (triggering Airflow retries) and task `validate` raises an exception when rejected lines exceed 50% (halting the run safely without modifying warehouse tables).
> 2. Run step 5 and the complete verification suite in terminal:
>    `python3 labs/mod-4-4/check.py ~/airflow-lab --step all`
> 3. Generate your Capstone verification proof token:
>    `python3 scripts/prove.py mod-4-4 ~/airflow-lab`
> 4. **Success Indicator:** All verification checks report `PASS` and your completion proof token is printed to terminal.

### @files
- labs/mod-4-4/starter/jobs_pipeline.py :: Your working file: copy it to your workspace and build the DAG there :: starter
- labs/mod-4-4/check.py :: The checker: five steps and tiered hints :: test
- labs/mod-4-4/fetch_data.py :: Generates the seven synthetic deliveries and verifies their hash :: config
- labs/mod-4-4/requirements.txt :: Airflow 3.1.8 and DuckDB, with the install command :: config

### @deliverables
- `python3 labs/mod-4-4/check.py ~/airflow-lab --step all` passes **on your own computer, in your own virtual environment**
- You can explain what `ds` is, why a task must use it instead of today's date, and what `catchup=False` changes
- You can explain why `load` deletes and inserts in one transaction, and what would happen to a table that was appended to on every retry
- You can explain why a missing file must raise instead of returning an empty result, and why a refused delivery must fail before anything is written
- Your `NOTES.md` states what surprised you and what you would monitor every night
- Before you write code: a one-page `DESIGN.md` in your workspace (template: `labs/shared/writing/design_doc_template.md`) that passes `python3 scripts/check_writing.py design ~/airflow-lab/DESIGN.md`, then kept up to date when a decision changes

### @verify
```bash
python3 labs/mod-4-4/check.py ~/airflow-lab --step all
python3 scripts/prove.py mod-4-4 ~/airflow-lab
```

## @chaos The retry that doubled the rows
### @scenario
A small team runs a nightly Airflow pipeline that loads job postings into a warehouse for a hiring dashboard. The `load` task reads the day's file and appends the rows to a `jobs` table. It has worked for months.

One night the warehouse is slow and the `load` task times out after it has already inserted most of the rows. Airflow does what it is configured to do: it retries the task. The retry reads the same file and appends the same rows again. On the dashboard, that day shows twice as many postings and a skill-demand chart in which one skill has suddenly doubled. A week later the team notices that the chart for the previous Sunday is also too high: someone had cleared and rerun that day by hand "to be safe", and it was appended too.

### @cause
The task was **not idempotent**. A retry, a manual rerun and a backfill are all the same thing to the data: the same task for the same date, run again. A task that appends turns each of them into a duplicate. The mart added to its previous totals instead of being rebuilt, so one duplicate load changed the dashboard for good.

Contributing causes: the load was not wrapped in a transaction, so a crash left half a day; nobody compared the number of loaded rows with the number of rows in the file; and the pipeline had no test that ran the same date twice.

### @fix
1. **Replace the partition, in one transaction**: delete the rows of the date, insert the new ones, commit. Rerun as often as you like.
2. **Rebuild derived tables** (the mart) from the base tables instead of adding to them.
3. **Test idempotence** in CI: run a date twice and compare a fingerprint of the tables (row counts and a hash), exactly as the checker does.
4. **Reconcile**: log the number of lines read, rejected and loaded per run, and alert when the loaded count does not match.
5. **Repair**: rerun the affected dates. With an idempotent pipeline this is a command, and the corrected numbers appear in the dashboard without any manual SQL.

### @pattern
In an orchestrator, retries, reruns and backfills are normal, not exceptional. Design every task so that running it again for the same date produces the same result: use the date, replace instead of append, and make the write all-or-nothing.

## @quiz
### Why must a DAG's `start_date` be a fixed date and not `datetime.now()`?
- [ ] Airflow refuses to import any DAG file that mentions the current time in a setting
- [ ] A fixed date makes the tasks run faster, since Airflow can cache the schedule on disk
- [x] The file is imported again and again, so a moving date would keep changing the schedule
- [ ] A moving start date is allowed, but it cannot be used together with retries on the tasks

> The DAG file is parsed repeatedly. If the start date changes at every parse, there is no stable schedule and the dates of the runs no longer mean anything.

### A run is for the logical date 2026-03-02 but it executes on 9 March. Which file should `extract` read?
- [ ] The file of 9 March, because that is the day on which the task is actually running
- [x] The file of 2 March, taken from the run's `ds`, because the run belongs to that day
- [ ] The newest file in the inbox, since the newest delivery is always the most correct one
- [ ] Every file of March, because Airflow cannot know which single day the run is meant for

> `ds` is the date the run is for. Using it makes a late run, a rerun and a backfill produce the same result as the original run.

### A task appends 1,000 rows to a table and then crashes. Airflow retries it. What is the right design?
- [ ] Turn retries off for load tasks, since a retry can only make things worse
- [ ] Count the rows after every retry and delete the duplicates by hand during the morning
- [x] Delete that date's rows and insert them again in one transaction, so a retry is safe
- [ ] Append the rows to a second table on each attempt and let the dashboard pick the newest

> Idempotence is the property that matters: the same input for the same date gives the same table, however many times the task runs. A transaction makes the replacement all-or-nothing.

### The delivery file for a day is not there yet when `extract` runs. What should `extract` do?
- [ ] Return an empty result and succeed, so the rest of the pipeline stays green
- [x] Raise an exception, so that Airflow marks the attempt failed and retries it later
- [ ] Create an empty file with the right name so that the later tasks have something to read
- [ ] Skip the task silently and let tomorrow's run fill in the missing day on its own

> A failure is information, an empty success is a silent hole. An exception triggers the retry, which picks the file up when it arrives.

### Why does the pipeline refuse a delivery in which more than half of the lines are rejected?
- [ ] Airflow cannot store more than 50% rejected lines in the quarantine folder
- [ ] DuckDB does not accept tables built from fewer valid rows than rejected rows
- [x] A reject rate that high points to a problem upstream, and a partial day would look complete
- [ ] The retry would otherwise run forever, because rejected lines are retried until they are valid

> The valid 40% would look like a normal day but would be wrong. Failing in `validate`, before anything is written, protects the warehouse, and the downstream tasks end as `upstream_failed`.

### Why should tasks return a path or a count rather than the data itself?
- [ ] Python functions inside tasks cannot return lists, only single numbers and text
- [ ] Airflow deletes every returned list with more than ten items before the next task starts
- [x] Returned values are stored in Airflow's metadata database, meant for small values only
- [ ] Returning data makes the task non-idempotent, since the next task receives a copy of it

> The return value travels through an XCom in the metadata database. Put the data in a file or table and pass where it is.

### Why is a lot of work at the top level of a DAG file, such as opening the database, a bad idea?
- [ ] Top-level code runs only once, so the database would stay open for the whole life of the cluster
- [x] Airflow imports the file repeatedly, so that code would run over and over and slow things down
- [ ] Airflow forbids all imports at the top level of a DAG file, except for the airflow package itself
- [ ] The scheduler skips any DAG whose top-level code takes more than a few milliseconds to run

> Parsing happens continuously and at scale. Keep the top level to imports and the DAG definition; do real work inside the tasks.

### With `catchup=False`, what happens when you switch on a DAG whose `start_date` is three months ago?
- [ ] Airflow runs all the missed days at once, in parallel, to catch up as quickly as possible
- [x] It only schedules new runs from now on; past days are backfilled deliberately if wanted
- [ ] The DAG is paused until someone chooses the days to run in the web interface
- [ ] Airflow deletes the old schedule and picks a new start date at random for the DAG

> Catchup would create a run for each missed interval automatically. Turning it off keeps history under your control, and backfills are explicit.

### In a system design interview you hear "Design our sales reporting". What do you do first?
- [ ] Draw the five boxes at once and write a well-known tool into each of them
- [ ] Explain the pipeline of your last project, because you know it really well
- [x] Ask who reads the numbers, how fresh and how exact they need to be, and why
- [ ] Calculate the cost of a large cluster, so that the budget is clear for everybody

> Freshness and exactness decide between a nightly job and a stream, and between cheap and expensive. A tool chosen before the need is known is a guess.

### A mapped task loads one file per shop. One shop's file is broken. The task after it has `trigger_rule="all_done"`. What do you see the next morning?
- [ ] A red run: one failed copy always makes the whole run fail
- [x] A green run although one shop is missing, unless that task checks it
- [ ] No run at all, because Airflow stops a DAG with a broken file before it starts
- [ ] A run that waits for the file

> The last task decides the colour of the run. With `all_done` it runs in every case, and when it succeeds the run is green. So it must count the missing shops itself and raise an error.

## @resources
- [Airflow: DAGs](https://airflow.apache.org/docs/apache-airflow/stable/core-concepts/dags.html)
- [Airflow: the TaskFlow tutorial](https://airflow.apache.org/docs/apache-airflow/stable/tutorial/taskflow.html)
- [Airflow: best practices](https://airflow.apache.org/docs/apache-airflow/stable/best-practices.html)
- [Airflow: DAG runs (logical date, catchup, backfill)](https://airflow.apache.org/docs/apache-airflow/stable/core-concepts/dag-run.html)
- [Airflow: installing from PyPI (constraint files)](https://airflow.apache.org/docs/apache-airflow/stable/installation/installing-from-pypi.html)
