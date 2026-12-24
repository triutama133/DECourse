#!/usr/bin/env python3
"""Compares the old and the new warehouse, number by number.

    python compare.py --old old.sqlite --new new.duckdb --old-reports reports_old --new-reports reports

It prints one line for each table (sales, stores) and for each *.sql file in the folder of the old reports:
    OK    daily
    DIFF  basket: ...what is different, in your own words...
Exit code 0 if every line says OK, and 1 if there is at least one DIFF.

  - Tables: compare all rows, not only the number of rows.
  - Reports: the same rows in the same order. 25000 and 25000.0 are the same number; a date and the text 2026-03-01 are the same day; NULL and '' are NOT the same.
  - A report that is missing in the new folder, or that stops with an error, is a DIFF. The comparison goes on with the next one.
  - Always show all differences, not only the first one.
"""
import sys

# TODO rule 3
print("not written yet", file=sys.stderr)
sys.exit(2)
