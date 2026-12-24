#!/usr/bin/env python3
"""Mission 1 reference solution (try on your own first!)."""
import argparse
import hashlib
import json
import sys
from pathlib import Path

import duckdb

HERE = Path(__file__).resolve().parent


def fingerprint():
    return hashlib.sha256((HERE / "pipeline.py").read_bytes() + (HERE / "config.json").read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--env", required=True, choices=["dev", "prod"])
    parser.add_argument("--input", required=True)
    parser.add_argument("--home", required=True)
    args = parser.parse_args()

    home = Path(args.home)
    settings = json.loads((HERE / "config.json").read_text(encoding="utf-8"))[args.env]
    ticket = home / "releases" / f"{fingerprint()}.json"
    if args.env == "prod" and not ticket.is_file():
        print("REFUSED: this exact code and config have not passed in dev. Run --env dev first.", file=sys.stderr)
        return 4

    mem = duckdb.connect()   # read and check in memory first: a refused file never reaches the real database
    mem.execute("CREATE TABLE raw AS SELECT * FROM read_csv(?, header = true, all_varchar = true)", [args.input])   # text first, convert after
    mem.execute("CREATE TABLE sales AS SELECT CAST(store_id AS INTEGER) AS store_id, CAST(sold_at AS TIMESTAMP) AS sold_at, "
                "TRY_CAST(total_idr AS BIGINT) AS total_idr FROM raw")
    if settings["max_store_id"] is not None:
        mem.execute("DELETE FROM sales WHERE store_id > ?", [settings["max_store_id"]])
    rows, rejected = mem.execute("SELECT count(*), count(*) FILTER (WHERE total_idr IS NULL OR total_idr <= 0) FROM sales").fetchone()
    if rows == 0 or rejected / rows > settings["max_reject_rate"]:
        print(f"REFUSED: {rejected} of {rows} rows rejected, limit {settings['max_reject_rate']:.0%}", file=sys.stderr)
        return 3
    result = mem.execute("SELECT store_id, CAST(sold_at AS DATE), count(*), sum(total_idr) FROM sales WHERE total_idr > 0 GROUP BY 1, 2").fetchall()
    days = sorted({r[1] for r in result})

    database = home / settings["database"]
    database.parent.mkdir(parents=True, exist_ok=True)
    con = duckdb.connect(str(database))
    con.execute("CREATE TABLE IF NOT EXISTS daily_store_sales (store_id INTEGER, sale_date DATE, orders BIGINT, revenue_idr BIGINT)")
    con.execute("BEGIN")
    con.executemany("DELETE FROM daily_store_sales WHERE sale_date = ?", [[d] for d in days])
    con.executemany("INSERT INTO daily_store_sales VALUES (?, ?, ?, ?)", result)
    con.execute("COMMIT")
    con.close()

    if args.env == "dev":
        ticket.parent.mkdir(parents=True, exist_ok=True)
        ticket.write_text(json.dumps({"fingerprint": fingerprint(), "tested_input": Path(args.input).name}), encoding="utf-8")
    print(f"{args.env}: {rows} rows, {rejected} rejected, {len(result)} store days written to {settings['database']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
