#!/usr/bin/env python3
"""Mission 5: put the incident into your workspace.

    python3 labs/mod-5-1/make_incident.py ~/bigco            # makes ~/bigco/m5/home (the damaged system) and copies the starter files
    python3 labs/mod-5-1/make_incident.py ~/bigco --again    # builds ~/bigco/m5/home again, as it was at 06:40. Your own files stay
    python3 labs/mod-5-1/make_incident.py ~/bigco --query "SELECT * FROM daily_revenue ORDER BY day"      # ask the warehouse (it only reads)
"""
import argparse
import shutil
import sys
from pathlib import Path


def main():
    ap = argparse.ArgumentParser(description="The incident of mission 5")
    ap.add_argument("workspace")
    ap.add_argument("--again", action="store_true")
    ap.add_argument("--query")
    args = ap.parse_args()
    import duckdb
    m5 = Path(args.workspace).expanduser() / "m5"
    home = m5 / "home"
    if args.query:
        if not (home / "warehouse.duckdb").is_file():
            print(f"{home} has no warehouse yet. First run this command without --query")
            return 1
        con = duckdb.connect(str(home / "warehouse.duckdb"), read_only=True)
        try:
            cur = con.execute(args.query)
        except duckdb.Error as e:
            print(f"error: {e}")
            return 1
        print(" | ".join(d[0] for d in cur.description))
        for row in cur.fetchmany(40):
            print(" | ".join(str(v) for v in row))
        return 0
    if home.exists() and not args.again:
        print(f"{home} is already there. To start again from 06:40, add --again")
        return 1
    if home.exists():
        for part in ("landing", "logs"):
            shutil.rmtree(home / part, ignore_errors=True)
        (home / "warehouse.duckdb").unlink(missing_ok=True)
    import m5_data
    m5_data.build(home)
    m5_data.write_logs(home)
    for f in sorted((Path(__file__).resolve().parent / "starter" / "m5").iterdir()):
        if f.is_file() and not (m5 / f.name).exists():
            shutil.copy(f, m5 / f.name)
    print(f"The incident is in {home}")
    print((home / "ALERT.txt").read_text(encoding="utf-8"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
