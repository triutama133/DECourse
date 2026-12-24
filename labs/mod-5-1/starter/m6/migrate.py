#!/usr/bin/env python3
"""Mission 6: copy the old warehouse (SQLite) into the new one (DuckDB).

    python migrate.py --old old.sqlite --new new.duckdb

The rules of the mission (the checker tests each one, also with other data):
  1. migrate.py     The new file has the tables stores and sales with the same columns and the same rows. sold_at is a TIMESTAMP, total_idr a BIGINT.
                    An empty text stays an empty text, and NULL stays NULL. It runs every night: a second run gives the current state, with nothing twice.
                    The old file is never changed.
  2. reports/*.sql  The five reports of the old warehouse in the language of the new one. Every number, every row and the order are the same.
                    First the same, then better: do not "repair" an old report during the move.
  3. compare.py     Runs both sides and compares them. The rules are in that file.
  4. switch.sql     Decides if KopiKu can switch. The rule is in that file.
"""
import argparse
import sys


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--old", required=True)
    ap.add_argument("--new", required=True)
    args = ap.parse_args()
    # TODO rule 1. Python has the module sqlite3; open the old file with sqlite3.connect(f"file:{args.old}?mode=ro", uri=True), which can only read
    print(f"not written yet: {args.old} -> {args.new}", file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main())
