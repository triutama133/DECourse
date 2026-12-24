#!/usr/bin/env python3
"""Mission 1: one pipeline, two environments.

    python pipeline.py --env dev  --input sales_2026-03-01.csv --home HOME
    python pipeline.py --env prod --input sales_2026-03-01.csv --home HOME

The rules (the checker tests each one):
  1. --env is required and is dev or prod. There is no default. A missing or unknown value: exit code 2, nothing written.
  2. Everything that differs between dev and prod comes from config.json, the file next to this one. No database path in the code.
     "database" is a path inside HOME. "max_store_id" limits the stores (null means all stores).
  3. The table is daily_store_sales(store_id INTEGER, sale_date DATE, orders BIGINT, revenue_idr BIGINT).
     Running the same day twice leaves the same rows.
  4. A sale is rejected when total_idr is not a whole number above 0. If more than max_reject_rate of the rows of this environment are
     rejected: exit code 3, and the database is not touched.
  5. After a good dev run, write a ticket: HOME/releases/<fingerprint>.json. The fingerprint is the SHA-256 of pipeline.py + config.json,
     so a changed file has a different fingerprint. The ticket holds {"fingerprint": ..., "tested_input": <file name>}.
  6. prod first looks for the ticket of its own fingerprint. No ticket: exit code 4, and prod is not touched.
"""
import argparse
import hashlib  # noqa: F401
import json  # noqa: F401
import sys
from pathlib import Path

import duckdb  # noqa: F401

HERE = Path(__file__).resolve().parent


def fingerprint():
    """SHA-256 (hex text) of the bytes of pipeline.py followed by the bytes of config.json."""
    raise NotImplementedError("TODO rule 5: fingerprint")


def main():
    parser = argparse.ArgumentParser()
    # TODO rule 1: --env must be required, with only two possible values (argparse can do both; it exits with code 2 by itself)
    parser.add_argument("--env")
    parser.add_argument("--input", required=True)
    parser.add_argument("--home", required=True)
    args = parser.parse_args()

    # TODO rule 2: read the settings of args.env from config.json
    # TODO rule 6: prod without a ticket stops here with exit code 4
    # TODO rule 4: count the rows and the rejected rows; too many rejected: exit code 3
    # TODO rule 3: write daily_store_sales, safe to run twice
    # TODO rule 5: a good dev run writes the ticket
    print("not written yet: " + str(args.env), file=sys.stderr)
    return 1


if __name__ == "__main__":
    sys.exit(main())
