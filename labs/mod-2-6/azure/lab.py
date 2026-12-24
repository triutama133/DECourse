#!/usr/bin/env python3
"""Helper for the Azure lab (Module 2.6), through the official `az` command (resource group: kopiku-lab).

    python3 labs/mod-2-6/azure/lab.py run 2026-01-31    # start the pipeline for a day, wait, and show the result
    python3 labs/mod-2-6/azure/lab.py check             # check your lab (reads only; needs: python -m pip install duckdb)
"""
import json
import os
import re
import subprocess
import sys
import tempfile
import time

GROUP = "kopiku-lab"
DAY = "2026-01-31"
RAW, CLEAN, REVENUE = 3634, 3582, 1032455000   # the numbers of Lab 0.2
WRITER = "ba92f5b4-2d11-453d-a403-e96b0029c9fe"
passed = failed = 0


def az(*args, missing_ok=False):
    try:
        r = subprocess.run(["az", *args, "--only-show-errors", "-o", "json"], capture_output=True, text=True, timeout=180)
    except FileNotFoundError:
        sys.exit("The `az` command was not found. Do step 1 of the lab first.")
    except subprocess.TimeoutExpired:
        sys.exit("Azure did not answer within three minutes. Try again.")
    if r.returncode:
        if missing_ok:
            return None
        sys.exit("Azure said: " + r.stderr.strip()[-500:] + "\nNot signed in? Run  az login  again.")
    return json.loads(r.stdout or "null")


def find(kind):
    found = az("resource", "list", "-g", GROUP, "--resource-type", kind, missing_ok=True)
    return found[0] if found else None


def call(method, path, body=None):
    args = ["rest", "--method", method, "--url", f"https://management.azure.com{path}{'&' if '?' in path else '?'}api-version=2018-06-01"]
    return az(*args, *(["--body", json.dumps(body)] if body is not None else []))


def run(day):
    if not re.fullmatch(r"\d{4}-\d\d-\d\d", day):
        sys.exit("Write the day like this: 2026-01-31")
    f = find("Microsoft.DataFactory/factories")
    if not f:
        sys.exit("There is no Data Factory in kopiku-lab yet. Do step 2 first.")
    run_id = call("post", f["id"] + "/pipelines/copy_orders/createRun", {"run_date": day})["runId"]
    print(f"started  copy_orders for {day}", flush=True)
    while True:
        time.sleep(8)
        p = call("get", f"{f['id']}/pipelineruns/{run_id}")
        if p["status"] not in ("Queued", "InProgress"):
            break
        print("         " + p["status"], flush=True)
    window = {"lastUpdatedAfter": "2020-01-01T00:00:00Z", "lastUpdatedBefore": "2100-01-01T00:00:00Z"}
    for a in call("post", f"{f['id']}/pipelineruns/{run_id}/queryActivityruns", window)["value"]:
        out = a.get("output") or {}
        print(f"{a['status']}  {a['activityName']}  {round((a.get('durationInMs') or 0) / 1000)} s"
              f"  rows read={out.get('rowsRead')} written={out.get('rowsCopied')}")
        if (a.get("error") or {}).get("message"):
            print("         " + a["error"]["message"][:700])
    return p["status"] != "Succeeded"


def check(ok, text, hint=""):
    global passed, failed
    passed, failed = passed + bool(ok), failed + (not ok)
    print(("PASS  " if ok else "FAIL  ") + text + ("" if ok else "\n      " + hint))
    return ok


def check_all():
    try:
        import duckdb
    except ImportError:
        sys.exit("This check reads Parquet with DuckDB. Run:  python -m pip install duckdb")
    lake, f = find("Microsoft.Storage/storageAccounts"), find("Microsoft.DataFactory/factories")
    if not check(lake and f, "step 2: the data lake and the Data Factory exist", "do step 2 first"):
        return done()
    def files(container):
        return az("storage", "blob", "list", "--account-name", lake["name"], "-c", container, "--auth-mode", "key", "--query", "[].name", missing_ok=True) or []
    if not check("orders.csv" in files("raw"), "step 2: orders.csv is in the raw container", "upload it: the last command of step 2"):
        return done()
    who = az("resource", "show", "--ids", f["id"])["identity"]["principalId"]
    roles = [r["roleDefinitionId"].split("/")[-1] for r in az("role", "assignment", "list", "--scope", lake["id"]) if r["principalId"] == who]
    check(roles == [WRITER], "step 4: the factory may write files, and nothing more", "see TODO 1")
    act = call("get", f["id"] + "/pipelines/copy_orders")["properties"]["activities"][0]
    check(act["policy"].get("retry") == 2, "step 5: the copy tries again 2 times", "see TODO 2")
    path = f"orders/run_date={DAY}/orders.parquet"
    if not check(path in files("clean"), f"step 5: clean/{path} exists", f"see TODO 3, deploy, then: lab.py run {DAY}"):
        return done()
    with tempfile.TemporaryDirectory() as tmp:
        local = os.path.join(tmp, "orders.parquet")
        az("storage", "blob", "download", "--account-name", lake["name"], "-c", "clean", "-n", path, "-f", local, "--auth-mode", "key", "--no-progress")
        n = duckdb.sql(f"SELECT COUNT(*) FROM '{local}'").fetchall()[0][0]
        clean, total = duckdb.sql(f"""
            WITH typed AS (
              SELECT order_id, LOWER(TRIM(status)) AS status, order_ts,
                     TRY_CAST(REGEXP_REPLACE(total_idr, '(Rp|[ .])', '', 'g') AS BIGINT) AS total_idr FROM '{local}'),
            one AS (
              SELECT * FROM typed WHERE total_idr > 0 AND order_ts <> ''
              QUALIFY ROW_NUMBER() OVER (PARTITION BY order_id ORDER BY order_ts) = 1)
            SELECT COUNT(*), SUM(total_idr) FILTER (status NOT IN ('cancelled', 'refunded')) FROM one""").fetchall()[0]
    check(n == RAW, f"step 5: the Parquet file has {RAW} rows, also after two runs", f"it has {n}")
    check((clean, total) == (CLEAN, REVENUE), f"step 5: cleaned with Lab 0.2's rules: {CLEAN} orders, Rp {REVENUE:,}", f"you have {clean} orders, Rp {total:,}")
    return done()


def done():
    print(f"\n{passed} passed, {failed} failed")
    if failed:
        print("Fix the first FAIL and run this again.")
        return 1
    print(f"\nReceipt: KopiKu on Azure, {RAW} rows from CSV to Parquet with Data Factory, Rp {REVENUE:,}.")
    return 0


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "run":
        sys.exit(run(sys.argv[2]))
    elif sys.argv[1:] == ["check"]:
        sys.exit(check_all())
    else:
        sys.exit(__doc__)
