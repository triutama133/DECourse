#!/usr/bin/env python3
"""Compares the old (SQLite) and the new (DuckDB) warehouse, number by number. Exit code 0: all the same. 1: at least one difference.

    python compare.py --old old.sqlite --new new.duckdb --old-reports reports_old --new-reports reports
"""
import argparse
import sqlite3
import sys
from pathlib import Path

import duckdb

TABLES = {"sales": "sale_id, store_id, customer_id, sold_at, payment, total_idr", "stores": "store_id, name, city"}


def same_form(value):
    """One form for values that mean the same: numbers as rounded floats, dates and texts as text, NULL as None."""
    if value is None or isinstance(value, str):
        return value
    try:
        return round(float(value), 6)
    except (TypeError, ValueError):
        return str(value)


def difference(old_rows, new_rows):
    """'' if both are the same, otherwise the first difference in words."""
    a = [tuple(map(same_form, r)) for r in old_rows]
    b = [tuple(map(same_form, r)) for r in new_rows]
    if len(a) != len(b):
        return f"{len(a)} rows in the old one, {len(b)} in the new one"
    wrong = [i for i, (x, y) in enumerate(zip(a, b)) if x != y]
    return f"{len(wrong)} rows differ, first row {wrong[0] + 1}: old {old_rows[wrong[0]]}, new {new_rows[wrong[0]]}" if wrong else ""


def main():
    ap = argparse.ArgumentParser()
    for option in ("--old", "--new", "--old-reports", "--new-reports"):
        ap.add_argument(option, required=True)
    args = ap.parse_args()
    old = sqlite3.connect(f"file:{args.old}?mode=ro", uri=True)
    new = duckdb.connect(args.new, read_only=True)

    checks = {t: (f"SELECT {columns} FROM {t} ORDER BY 1", f"SELECT {columns} FROM {t} ORDER BY 1") for t, columns in TABLES.items()}
    for file in sorted(Path(args.old_reports).glob("*.sql")):
        other = Path(args.new_reports) / file.name
        checks[file.stem] = (file.read_text(encoding="utf-8"), other.read_text(encoding="utf-8") if other.is_file() else None)

    differences = 0
    for name, (old_sql, new_sql) in checks.items():
        if new_sql is None:
            text = "this report does not exist in the new warehouse"
        else:
            try:
                text = difference(old.execute(old_sql).fetchall(), new.execute(new_sql).fetchall())
            except (duckdb.Error, sqlite3.Error, AttributeError) as e:
                text = f"stops with an error: {str(e).splitlines()[0]}"
        differences += bool(text)
        print(f"DIFF  {name}: {text}" if text else f"OK    {name}")
    return 1 if differences else 0


if __name__ == "__main__":
    sys.exit(main())
