#!/usr/bin/env python3
"""Loads a range of days again with your repaired pipeline.py (the file next to this one).

    python backfill.py --home HOME --from 2026-04-01 --to 2026-04-05

Rules: both days are included. If one day fails, the others are still loaded; the days that failed are printed on stderr, and the exit code is 3.
If all days are good, the exit code is 0.
"""
import sys

# TODO: read the three options, go through the days, run pipeline.py for each one (subprocess.run with sys.executable), remember the days that failed
print("not written yet", file=sys.stderr)
sys.exit(1)
