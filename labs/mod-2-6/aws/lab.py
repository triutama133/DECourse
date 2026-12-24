#!/usr/bin/env python3
"""Helper for the AWS lab (Module 2.6), through the official `aws` command (profile: kopiku, the limited user).

    python3 labs/mod-2-6/aws/lab.py run labs/mod-2-6/aws/1_raw.sql    # run a SQL file in Athena, show the bytes scanned
    python3 labs/mod-2-6/aws/lab.py check                             # check your lab (reads only)

Standard library only.
"""
import json
import re
import subprocess
import sys
import time

RAW, CLEAN, DAYS, REVENUE, FIRST = 3634, 3582, 30, 1032455000, 36725000   # the numbers of Lab 0.2
passed = failed = 0


def aws(*args, missing_ok=False):
    try:
        r = subprocess.run(["aws", *args, "--profile", "kopiku", "--output", "json", "--no-cli-pager"], capture_output=True, text=True, timeout=120)
    except FileNotFoundError:
        sys.exit("The `aws` command was not found. Do step 1 of the lab first.")
    except subprocess.TimeoutExpired:
        sys.exit("AWS did not answer within two minutes. Try again.")
    if r.returncode:
        if missing_ok:
            return None
        sys.exit("AWS said: " + r.stderr.strip()[-500:] + "\nNot signed in? Run  aws login --profile kopiku  again.")
    return json.loads(r.stdout or "{}")


def me():
    who = aws("sts", "get-caller-identity")
    return who["Arn"], f"kopiku-lab-{who['Account']}"


def sql(statement):
    """Returns (rows, error, bytes scanned)."""
    q = aws("athena", "start-query-execution", "--work-group", "kopiku", "--query-execution-context", "Database=kopiku", "--query-string", statement)["QueryExecutionId"]
    while True:
        time.sleep(1)
        e = aws("athena", "get-query-execution", "--query-execution-id", q)["QueryExecution"]
        if e["Status"]["State"] not in ("QUEUED", "RUNNING"):
            break
    scanned = e.get("Statistics", {}).get("DataScannedInBytes", 0)
    if e["Status"]["State"] != "SUCCEEDED":
        return None, e["Status"].get("StateChangeReason", e["Status"]["State"]), scanned
    if not statement.lstrip().upper().startswith("SELECT"):
        return [], None, scanned
    rows = [[c.get("VarCharValue") for c in row["Data"]] for row in aws("athena", "get-query-results", "--query-execution-id", q)["ResultSet"]["Rows"]]
    return [dict(zip(rows[0], row)) for row in rows[1:]], None, scanned


def run(path):
    _, bucket = me()
    text = re.sub(r"(?m)--.*$", "", open(path, encoding="utf-8").read()).replace("BUCKET", bucket)
    for st in (s.strip() for s in text.split(";")):
        if not st:
            continue
        rows, err, scanned = sql(st)
        first = " ".join(st.split())[:70]
        if err:
            sys.exit(f"FAILED  {first}\n        {err[:500]}")
        print(f"done    {first}\n        scanned {scanned:,} bytes")
        for r in rows[:10]:
            print("        " + "  ".join(f"{k}={v}" for k, v in r.items()))


def check(ok, text, hint=""):
    global passed, failed
    passed, failed = passed + bool(ok), failed + (not ok)
    print(("PASS  " if ok else "FAIL  ") + text + ("" if ok else "\n      " + hint))
    return ok


def check_all():
    arn, bucket = me()
    if not check(arn.endswith(":user/kopiku-lab"), "step 3: you work as the limited user", f"you are {arn.split(':')[-1]}: do step 3"):
        return done()
    b = aws("s3api", "get-public-access-block", "--bucket", bucket, missing_ok=True)
    check(b and all(b["PublicAccessBlockConfiguration"].values()), "step 2: nobody on the internet can read the bucket", "build the stack again")
    r, err, _ = sql("SELECT COUNT(*) AS n FROM orders_raw")
    if not check(r and int(r[0]["n"]) == RAW, f"step 4: orders_raw has {RAW} rows", f"it has {r[0]['n']}" if r else "do step 4 first"):
        return done()
    r, err, _ = sql("SELECT COUNT(*) AS n, COUNT(DISTINCT order_id) AS ids, COUNT_IF(status <> LOWER(TRIM(status))) AS messy FROM orders")
    if not r:
        check(False, "step 5: orders exists", "run 2_orders.sql first")
        return done()
    n, ids, messy = int(r[0]["n"]), int(r[0]["ids"]), int(r[0]["messy"])
    parts, _, _ = sql('SELECT COUNT(DISTINCT "$path") AS files, COUNT(DISTINCT order_date) AS days FROM orders WHERE "$path" LIKE \'%/order_date=%\'')
    check(parts and parts[0]["days"] == str(DAYS), "step 5: the files are in one folder per day", "see TODO 1")
    check(messy == 0, "step 5: every status is lower case", f"{messy} rows are not: see TODO 2")
    check(ids == CLEAN, f"step 5: {CLEAN} clean orders, as in Lab 0.2", f"you have {ids}: see TODO 3")
    check(n == ids, "step 5: one row per order", f"{n} rows but {ids} different orders: see TODO 4")
    r, err, _ = sql("SELECT COUNT(*) AS days, SUM(revenue_idr) AS total, SUM(IF(order_date = DATE '2026-01-01', revenue_idr, 0)) AS first FROM daily_revenue")
    if not r:
        check(False, "step 6: daily_revenue exists", "run 3_daily_revenue.sql first")
        return done()
    days, total, first = (int(r[0][c] or 0) for c in ("days", "total", "first"))
    check(days == DAYS, f"step 6: {DAYS} days", f"you have {days}")
    check(first == FIRST, f"step 6: 1 January is Rp {FIRST:,}, the number you know from Lab 0.2", f"you have Rp {first:,}: see TODO 5")
    check(total == REVENUE, f"step 6: total revenue is Rp {REVENUE:,}", f"you have Rp {total:,}: see TODO 5")
    return done()


def done():
    print(f"\n{passed} passed, {failed} failed")
    if failed:
        print("Fix the first FAIL and run this again.")
        return 1
    print(f"\nReceipt: KopiKu on AWS, {CLEAN} orders, {DAYS} days, Rp {REVENUE:,}.")
    return 0


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "run":
        run(sys.argv[2])
    elif sys.argv[1:] == ["check"]:
        sys.exit(check_all())
    else:
        sys.exit(__doc__)
