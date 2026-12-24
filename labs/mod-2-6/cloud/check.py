#!/usr/bin/env python3
"""Checks your BigQuery lab (Module 2.6) by asking your real project, through Google's own `bq` tool.

    python3 labs/mod-2-6/cloud/check.py

It only reads: it never creates, changes or deletes anything. Its queries scan far less than 1 MB of the free 1 TB a month.
At the end it prints a short receipt for your notes or portfolio. The lab is optional, so no module proof depends on it.
"""
import json
import os
import shlex
import subprocess
import sys

BQ = shlex.split(os.environ.get("DF_BQ", "bq"))      # tests point this at a local emulator
RAW, CLEAN, DAYS, REVENUE, FIRST = 3634, 3582, 30, 1032455000, 36725000   # the numbers of Lab 0.2
passed = failed = 0


def bq(*args):
    try:
        r = subprocess.run([*BQ, "--quiet", "--format=json", *args], capture_output=True, text=True, timeout=120)
    except FileNotFoundError:
        sys.exit("The `bq` command was not found. Do step 1 of the lab first (install the Google Cloud CLI).")
    except subprocess.TimeoutExpired:
        return None, "BigQuery did not answer within two minutes"
    text = (r.stdout + r.stderr).strip()
    return (r.stdout, "") if r.returncode == 0 else (None, text)


def explain(err):
    low = err.lower()
    if "not found: dataset" in low:
        return "the dataset `kopiku` does not exist yet in this project (step 2)"
    if "not found: table" in low:
        return "that table does not exist yet: run its step first"
    if "login" in low or "credential" in low or "reauth" in low:
        return "you are not signed in: run  gcloud auth login"
    if "project" in low and ("required" in low or "not set" in low or "cannot determine" in low):
        return "no project chosen: run  gcloud config set project YOUR-PROJECT-ID"
    return err.splitlines()[-1][:220] if err else "no answer"


def rows(sql):
    out, err = bq("query", "--use_legacy_sql=false", sql)
    if out is None:
        return None, explain(err)
    try:
        return json.loads(out or "[]"), ""
    except ValueError:
        return None, out[:200]


def check(ok, good, hint):
    global passed, failed
    if ok:
        passed += 1
        print("PASS  " + good)
    else:
        failed += 1
        print("FAIL  " + good + "\n      " + hint)
    return ok


def scanned(sql):
    out, _ = bq("query", "--use_legacy_sql=false", "--dry_run", sql)
    try:
        d = json.loads(out)
        d = d[0] if isinstance(d, list) else d
        return int(d["statistics"]["totalBytesProcessed"])
    except (TypeError, ValueError, KeyError, IndexError):
        return None


def main():
    r, err = rows("SELECT COUNT(*) AS n FROM kopiku.orders_raw")
    n = int(r[0]["n"]) if r else None
    if not check(n == RAW, f"step 2: kopiku.orders_raw has {RAW} rows", err or f"it has {n}. Load the file again with --replace."):
        return finish(None)

    r, err = rows("SELECT COUNT(*) AS n, COUNT(DISTINCT order_id) AS ids, COUNTIF(status != LOWER(TRIM(status))) AS messy FROM kopiku.orders")
    if r is None:
        check(False, "step 3: kopiku.orders exists", err)
        return finish(None)
    n, ids, messy = (int(r[0][k]) for k in ("n", "ids", "messy"))
    if n == 0:
        check(False, "step 3: kopiku.orders has rows", "it is EMPTY. The sandbox deletes partitions older than 60 days: is order_date the moved date?")
        return finish(None)
    check(n == ids, "step 3: one row per order", f"{n} rows but {ids} different orders: see TODO 4")
    check(ids == CLEAN, f"step 3: {CLEAN} clean orders, as in Lab 0.2", f"you have {ids}: orders written as 'Rp ...' are probably lost, see TODO 3")
    check(messy == 0, "step 3: every status is lower case", f"{messy} rows are not: see TODO 2")

    out, err = bq("show", "kopiku.orders")
    part = (json.loads(out).get("timePartitioning") or {}) if out else {}
    split = check(part.get("field") == "order_date", "step 3: the table is partitioned by order_date", "see TODO 1")

    r, err = rows("SELECT COUNT(*) AS days, SUM(revenue_idr) AS total, SUM(IF(original_date = DATE '2026-01-01', revenue_idr, 0)) AS first FROM kopiku.daily_revenue")
    if r is None:
        check(False, "step 4: kopiku.daily_revenue exists", err)
    else:
        days, total, first = (int(r[0][k] or 0) for k in ("days", "total", "first"))
        check(days == DAYS, f"step 4: {DAYS} days", f"you have {days}")
        check(first == FIRST, f"step 4: 1 January is Rp {FIRST:,}, the number you know from Lab 0.2", f"you have Rp {first:,}: see TODO 5")
        check(total == REVENUE, f"step 4: total revenue is Rp {REVENUE:,}", f"you have Rp {total:,}: see TODO 5")

    full = scanned("SELECT SUM(total_idr) FROM kopiku.orders")
    day = scanned("SELECT SUM(total_idr) FROM kopiku.orders WHERE order_date = DATE_SUB(CURRENT_DATE(), INTERVAL 1 DAY)")
    if split and full and day is not None:
        check(day < full / 5, f"step 5: one day scans {day:,} bytes, the whole table {full:,}", "a filter on order_date should skip the other days")
    return finish((full, day))


def finish(cost):
    print(f"\n{passed} passed, {failed} failed")
    if failed:
        print("Fix the first FAIL and run this again.")
        return 1
    print(f"\nReceipt: KopiKu on BigQuery, {CLEAN} orders, {DAYS} days, Rp {REVENUE:,}; one-day query {cost[1]} of {cost[0]} bytes.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
