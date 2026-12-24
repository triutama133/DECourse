#!/usr/bin/env python3
"""KopiKu's nightly pipeline, repaired: a day is complete or it is not loaded, and a day can be loaded again.

    python pipeline.py --home HOME --day 2026-03-10
"""
import argparse
import sys
from pathlib import Path

import duckdb

REGIONS = [f"region_{n:02d}" for n in range(1, 11)]


def rows_in(file):
    """Number of data rows; 0 if the file is missing or has only a header."""
    if not file.is_file():
        return 0
    with open(file, encoding="utf-8") as f:
        return max(sum(1 for line in f if line.strip()) - 1, 0)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--home", required=True)
    ap.add_argument("--day", required=True)
    args = ap.parse_args()
    home = Path(args.home)
    files = {region: home / "landing" / args.day / f"{region}.csv" for region in REGIONS}

    # every reason to stop comes before the first write
    missing = [region for region, file in files.items() if rows_in(file) == 0]
    if missing:
        print(f"ERROR {args.day}: no data from {', '.join(missing)}. Nothing was loaded.", file=sys.stderr)
        return 3

    con = duckdb.connect(str(home / "warehouse.duckdb"))
    con.execute("CREATE TABLE IF NOT EXISTS sales (sale_id INTEGER, region VARCHAR, store_id INTEGER, day DATE, total_idr BIGINT)")
    con.execute("CREATE TABLE IF NOT EXISTS daily_revenue (day DATE, stores BIGINT, orders BIGINT, revenue_idr BIGINT)")
    con.execute("BEGIN")
    con.execute("DELETE FROM sales WHERE day = CAST(? AS DATE)", [args.day])
    con.execute("DELETE FROM daily_revenue WHERE day = CAST(? AS DATE)", [args.day])
    for region, file in files.items():
        con.execute("INSERT INTO sales SELECT sale_id, ?, store_id, CAST(sold_at AS DATE), total_idr FROM read_csv(?, header = true)", [region, str(file)])
    con.execute("""INSERT INTO daily_revenue
                   SELECT day, COUNT(DISTINCT store_id), COUNT(*), SUM(total_idr) FROM sales WHERE day = CAST(? AS DATE) GROUP BY day""", [args.day])
    con.execute("COMMIT")
    con.close()
    print(f"INFO    {args.day}: all 10 regions loaded")
    return 0


if __name__ == "__main__":
    sys.exit(main())
