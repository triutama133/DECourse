#!/usr/bin/env python3
"""Copies the old warehouse (SQLite) into the new one (DuckDB). Every run gives the current state of the old one.

    python migrate.py --old old.sqlite --new new.duckdb
"""
import argparse
import sqlite3
import sys

import duckdb

TABLES = {
    "stores": [("store_id", "INTEGER"), ("name", "VARCHAR"), ("city", "VARCHAR")],
    "sales": [("sale_id", "INTEGER"), ("store_id", "INTEGER"), ("customer_id", "VARCHAR"), ("sold_at", "TIMESTAMP"), ("payment", "VARCHAR"), ("total_idr", "BIGINT")],
}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--old", required=True)
    ap.add_argument("--new", required=True)
    args = ap.parse_args()
    old = sqlite3.connect(f"file:{args.old}?mode=ro", uri=True)
    new = duckdb.connect(args.new)
    new.execute("BEGIN")
    for table, columns in TABLES.items():
        names = [name for name, _ in columns]
        rows = old.execute(f"SELECT {', '.join(names)} FROM {table}").fetchall()
        new.execute(f"CREATE OR REPLACE TABLE {table} ({', '.join(f'{n} {t}' for n, t in columns)})")
        if rows:      # one list per column is much faster than one INSERT per row
            new.execute(f"INSERT INTO {table} SELECT {', '.join(f'CAST(unnest(?) AS {t})' for _, t in columns)}", [list(c) for c in zip(*rows)])
        copied = new.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]
        if copied != len(rows):
            print(f"{table}: {len(rows)} rows in the old file, {copied} in the new one. Nothing was changed.", file=sys.stderr)
            return 1
        print(f"{table}: {copied} rows")
    new.execute("COMMIT")
    return 0


if __name__ == "__main__":
    sys.exit(main())
