#!/usr/bin/env python3
"""Loads a range of days again with pipeline.py. One bad day does not stop the others.

    python backfill.py --home HOME --from 2026-03-10 --to 2026-03-14
"""
import argparse
import subprocess
import sys
from datetime import date, timedelta
from pathlib import Path


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--home", required=True)
    ap.add_argument("--from", dest="first", required=True, type=date.fromisoformat)
    ap.add_argument("--to", dest="last", required=True, type=date.fromisoformat)
    args = ap.parse_args()
    pipeline = Path(__file__).resolve().parent / "pipeline.py"
    failed, day = [], args.first
    while day <= args.last:
        if subprocess.run([sys.executable, str(pipeline), "--home", args.home, "--day", str(day)]).returncode != 0:
            failed.append(str(day))
        day += timedelta(days=1)
    if failed:
        print("failed: " + ", ".join(failed), file=sys.stderr)
        return 3
    return 0


if __name__ == "__main__":
    sys.exit(main())
