#!/usr/bin/env python3
"""KopiKu's nightly pipeline. It loads the ten region files of one day into the warehouse.

    python pipeline.py --home HOME --day 2026-04-01

HOME/landing/<day>/region_01.csv ... region_10.csv   (sale_id, store_id, sold_at, total_idr); 50 stores in each region
HOME/warehouse.duckdb                                sales(sale_id, region, store_id, day, total_idr) and daily_revenue(day, stores, orders, revenue_idr)

This is the version that ran in the night of the incident. After your fix:
  1. A file that is missing, or that has no rows, stops the run: exit code 3, the name of the region (for example region_02) on stderr,
     and the warehouse stays exactly as it was.
  2. A day can be loaded again: the result is the same as after one run, and other days do not change.
  3. A good run ends with exit code 0.
"""
import argparse
import sys
from pathlib import Path

import duckdb

REGIONS = [f"region_{n:02d}" for n in range(1, 11)]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--home", required=True)
    ap.add_argument("--day", required=True)
    args = ap.parse_args()
    home = Path(args.home)
    con = duckdb.connect(str(home / "warehouse.duckdb"))
    con.execute("CREATE TABLE IF NOT EXISTS sales (sale_id INTEGER, region VARCHAR, store_id INTEGER, day DATE, total_idr BIGINT)")
    con.execute("CREATE TABLE IF NOT EXISTS daily_revenue (day DATE, stores BIGINT, orders BIGINT, revenue_idr BIGINT)")
    for region in REGIONS:
        file = home / "landing" / args.day / f"{region}.csv"
        if not file.exists():
            print(f"WARNING {region}: no file, skipped")
            continue
        con.execute("INSERT INTO sales SELECT sale_id, ?, store_id, CAST(sold_at AS DATE), total_idr FROM read_csv(?, header = true)", [region, str(file)])
        print(f"INFO    {region}: loaded")
    con.execute("""INSERT INTO daily_revenue
                   SELECT day, COUNT(DISTINCT store_id), COUNT(*), SUM(total_idr) FROM sales WHERE day = CAST(? AS DATE) GROUP BY day""", [args.day])
    con.close()
    print("INFO    finished: SUCCESS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
