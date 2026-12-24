#!/usr/bin/env python3
"""Checks your Snowflake lab (Module 2.6). It only reads, through the official `snow` command (connection: kopiku).

    python3 labs/mod-2-6/snowflake/check.py

Standard library only.
"""
import json
import subprocess
import sys

RAW, CLEAN, DAYS, REVENUE, FIRST = 3634, 3582, 30, 1032455000, 36725000   # the numbers of Lab 0.2
passed = failed = 0


def sql(query):
    """Returns the first row, or None when the table does not exist yet."""
    try:
        r = subprocess.run(["snow", "sql", "-c", "kopiku", "--warehouse", "kopiku_wh", "--format", "json", "-q", query],
                           capture_output=True, text=True, timeout=300)
    except FileNotFoundError:
        sys.exit("The `snow` command was not found. Do step 1 of the lab first.")
    except subprocess.TimeoutExpired:
        sys.exit("Snowflake did not answer within five minutes. Did a sign-in page open in your browser? Try again.")
    if r.returncode:
        message = (r.stderr + r.stdout).strip()
        if "does not exist" in message:
            return None
        sys.exit("Snowflake said: " + message[:500] + "\nNot signed in? Run step 1's  snow connection test  line again.")
    rows = json.loads(r.stdout[r.stdout.index("["):])
    return {k.lower(): v for k, v in rows[0].items()} if rows else None


def check(ok, text, hint=""):
    global passed, failed
    passed, failed = passed + bool(ok), failed + (not ok)
    print(("PASS  " if ok else "FAIL  ") + text + ("" if ok else "\n      " + hint))
    return ok


def main():
    k = "kopiku.public."
    w = sql("SHOW WAREHOUSES LIKE 'KOPIKU_WH'")
    if not check(w and str(w["auto_suspend"]) == "60", "step 2: the warehouse goes to sleep after 60 seconds",
                 f"it is of type {w['type']} with auto_suspend {w['auto_suspend']}: run 9_cleanup.sql, then 0_setup.sql again" if w else "run 0_setup.sql first"):
        return done()
    r = sql(f"SELECT COUNT(*) AS n FROM {k}orders_raw")
    if not check(r and int(r["n"]) == RAW, f"step 3: orders_raw has {RAW} rows", f"it has {r['n']}" if r else "run 1_raw.sql first"):
        return done()
    r = sql(f"SELECT COUNT(*) AS n, COUNT(DISTINCT order_id) AS ids, COUNT_IF(status <> LOWER(TRIM(status))) AS messy FROM {k}orders")
    if not r:
        check(False, "step 4: orders exists", "run 2_orders.sql first")
        return done()
    n, ids, messy = int(r["n"]), int(r["ids"]), int(r["messy"])
    check(messy == 0, "step 4: every status is lower case", f"{messy} rows are not: see TODO 1")
    check(ids == CLEAN, f"step 4: {CLEAN} clean orders, as in Lab 0.2", f"you have {ids}: see TODO 2")
    check(n == ids, "step 4: one row per order", f"{n} rows but {ids} different orders: see TODO 3")
    r = sql(f"SELECT COUNT(*) AS days, SUM(revenue_idr) AS total, SUM(IFF(order_date = '2026-01-01', revenue_idr, 0)) AS first FROM {k}daily_revenue")
    if not r:
        check(False, "step 5: daily_revenue exists", "run 3_daily_revenue.sql first")
        return done()
    days, total, first = (int(r[c] or 0) for c in ("days", "total", "first"))
    check(days == DAYS, f"step 5: {DAYS} days", f"you have {days}")
    check(first == FIRST, f"step 5: 1 January is Rp {FIRST:,}, the number you know from Lab 0.2", f"you have Rp {first:,}: see TODO 4")
    check(total == REVENUE, f"step 5: total revenue is Rp {REVENUE:,}", f"you have Rp {total:,}: see TODO 4")
    return done()


def done():
    print(f"\n{passed} passed, {failed} failed")
    if failed:
        print("Fix the first FAIL and run this again.")
        return 1
    print(f"\nReceipt: KopiKu on Snowflake, {CLEAN} orders, {DAYS} days, Rp {REVENUE:,}.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
