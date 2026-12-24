#!/usr/bin/env python3
"""Helper for the Databricks lab (Module 3.1), through the official `databricks` command (profile: kopiku).

    python3 labs/mod-3-1/databricks/lab.py run labs/mod-3-1/databricks/0_setup.sql    # run a SQL file in your workspace
    python3 labs/mod-3-1/databricks/lab.py check                                      # check your tables (reads only)

You can also paste a SQL file into the SQL Editor of your workspace: the result is the same. Standard library only.
"""
import json
import os
import re
import subprocess
import sys

PROFILE = os.environ.get("DATABRICKS_CONFIG_PROFILE", "kopiku")
RAW, CLEAN, DAYS, REVENUE, FIRST = 3634, 3582, 30, 1032455000, 36725000   # the numbers of Lab 0.2
passed = failed = 0


def cli(*args):
    try:
        r = subprocess.run(["databricks", *args, "--profile", PROFILE, "-o", "json"], capture_output=True, text=True, timeout=180)
    except FileNotFoundError:
        sys.exit("The `databricks` command was not found. Do step 1 of the lab first.")
    except subprocess.TimeoutExpired:
        sys.exit("Databricks did not answer within three minutes. Try again.")
    if r.returncode:
        sys.exit("Databricks said: " + (r.stderr or r.stdout).strip()[:400] + "\nNot signed in? Run step 1's  databricks auth login  line again.")
    return json.loads(r.stdout or "{}")


def warehouse():
    found = cli("warehouses", "list")
    if not found:
        sys.exit("No SQL warehouse in this workspace. Open SQL Warehouses in the browser and create one.")
    return found[0]["id"]


def sql(statement, wid):
    """Returns (rows, error). The first call wakes the warehouse, which can take some seconds."""
    d = cli("api", "post", "/api/2.0/sql/statements", "--json",
            json.dumps({"warehouse_id": wid, "statement": statement, "wait_timeout": "50s"}))
    while d["status"]["state"] in ("PENDING", "RUNNING"):
        d = cli("api", "get", "/api/2.0/sql/statements/" + d["statement_id"])
    if d["status"]["state"] != "SUCCEEDED":
        return None, d["status"].get("error", {}).get("message", d["status"]["state"])
    names = [c["name"] for c in (d.get("manifest", {}).get("schema", {}).get("columns") or [])]
    return [dict(zip(names, row)) for row in (d.get("result", {}).get("data_array") or [])], None


def run(path):
    text = re.sub(r"(?m)--.*$", "", open(path, encoding="utf-8").read())
    wid = warehouse()
    for st in (s.strip() for s in text.split(";")):
        if not st:
            continue
        rows, err = sql(st, wid)
        first = " ".join(st.split())[:70]
        if err:
            sys.exit(f"FAILED  {first}\n        {err[:500]}")
        print("done    " + first)
        for r in rows[:10]:
            print("        " + "  ".join(f"{k}={v}" for k, v in r.items()))


def check(ok, text, hint=""):
    global passed, failed
    passed, failed = passed + bool(ok), failed + (not ok)
    print(("PASS  " if ok else "FAIL  ") + text + ("" if ok else "\n      " + hint))
    return ok


def check_all():
    wid, k = warehouse(), "workspace.kopiku."
    r, err = sql(f"SELECT COUNT(*) AS n FROM {k}orders_raw", wid)
    n = int(r[0]["n"]) if r else None
    if not check(n == RAW, f"step 3: orders_raw has {RAW} rows", "it does not exist yet: do steps 2 and 3" if err else f"it has {n}"):
        return done()
    r, err = sql(f"SELECT COUNT(*) AS n, COUNT(DISTINCT order_id) AS ids, COUNT_IF(status <> LOWER(TRIM(status))) AS messy FROM {k}orders", wid)
    if not r:
        check(False, "step 4: orders exists", "run 2_silver.sql first")
        return done()
    n, ids, messy = int(r[0]["n"]), int(r[0]["ids"]), int(r[0]["messy"])
    check(n == ids, "step 4: one row per order", f"{n} rows but {ids} different orders: see TODO 4")
    check(ids == CLEAN, f"step 4: {CLEAN} clean orders, as in Lab 0.2", f"you have {ids}: see TODO 3")
    check(messy == 0, "step 4: every status is lower case", f"{messy} rows are not: see TODO 2")
    d, _ = sql(f"DESCRIBE DETAIL {k}orders", wid)
    check("order_date" in str((d or [{}])[0].get("clusteringColumns")), "step 4: the table is clustered by order_date", "see TODO 1")
    r, err = sql(f"SELECT COUNT(*) AS days, SUM(revenue_idr) AS total, SUM(IF(order_date = DATE'2026-01-01', revenue_idr, 0)) AS first FROM {k}daily_revenue", wid)
    if not r:
        check(False, "step 5: daily_revenue exists", "run 3_gold.sql first")
        return done()
    days, total, first = (int(r[0][c] or 0) for c in ("days", "total", "first"))
    check(days == DAYS, f"step 5: {DAYS} days", f"you have {days}")
    check(first == FIRST, f"step 5: 1 January is Rp {FIRST:,}, the number you know from Lab 0.2", f"you have Rp {first:,}: see TODO 5")
    check(total == REVENUE, f"step 5: total revenue is Rp {REVENUE:,}", f"you have Rp {total:,}: see TODO 5")
    return done()


def done():
    print(f"\n{passed} passed, {failed} failed")
    if failed:
        print("Fix the first FAIL and run this again.")
        return 1
    print(f"\nReceipt: KopiKu on Databricks, {CLEAN} orders, {DAYS} days, Rp {REVENUE:,}.")
    return 0


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "run":
        run(sys.argv[2])
    elif sys.argv[1:] == ["check"]:
        sys.exit(check_all())
    else:
        sys.exit(__doc__)
