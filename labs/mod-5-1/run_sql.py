#!/usr/bin/env python3
"""Mission 3: run your SQL files on a fresh practice database and see the result.

    python3 labs/mod-5-1/run_sql.py ~/bigco 1_expand.sql                                    # the table after your first file
    python3 labs/mod-5-1/run_sql.py ~/bigco 1_expand.sql 2_backfill.sql 3_ready.sql         # several files, in this order
    python3 labs/mod-5-1/run_sql.py ~/bigco 1_expand.sql 2_backfill.sql new/finance.sql

Each call builds the database again (in memory), so you cannot break anything.
"""
import argparse
import sys
from pathlib import Path


def show(cur, limit=8):
    names = [d[0] for d in cur.description]
    data = cur.fetchall()
    print(" | ".join(names))
    for row in data[:limit]:
        print(" | ".join(str(v) for v in row))
    print(f"({len(data)} rows{f', the first {limit} are shown' if len(data) > limit else ''})")


def main():
    ap = argparse.ArgumentParser(description="Run your mission 3 files on a fresh practice database")
    ap.add_argument("workspace")
    ap.add_argument("files", nargs="+")
    args = ap.parse_args()
    import duckdb

    import m3_data
    con = duckdb.connect()
    m3_data.build(con)
    for name in args.files:
        path = Path(args.workspace).expanduser() / "m3" / name
        if not path.is_file():
            print(f"{path} does not exist")
            return 1
        print(f"\n== {name}")
        try:
            cur = con.execute(path.read_text(encoding="utf-8"))
            if cur is None:
                print("(no SQL in this file yet, only comments)")
            elif name.startswith(("3_", "new/")):
                show(cur)
        except duckdb.Error as e:
            print(f"error: {e}")
            return 1
    print("\n== the table orders now")
    show(con.execute("SELECT * FROM orders ORDER BY order_id"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
