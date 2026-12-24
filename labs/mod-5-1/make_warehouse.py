#!/usr/bin/env python3
"""Mission 6: put the old warehouse into your workspace.

    python3 labs/mod-5-1/make_warehouse.py ~/bigco            # makes ~/bigco/m6/old.sqlite and ~/bigco/m6/reports_old, and copies the starter files
    python3 labs/mod-5-1/make_warehouse.py ~/bigco --night    # one more night: 200 new sales, and one old sale is corrected
"""
import argparse
import shutil
import sys
from pathlib import Path

import m6_data


def main():
    ap = argparse.ArgumentParser(description="The old warehouse of mission 6")
    ap.add_argument("workspace")
    ap.add_argument("--night", action="store_true")
    args = ap.parse_args()
    m6 = Path(args.workspace).expanduser() / "m6"
    old = m6 / "old.sqlite"
    if args.night:
        if not old.is_file():
            print(f"{old} does not exist. First run this command without --night")
            return 1
        m6_data.add_night(old)
        print("one more night: 200 new sales, and sale 17 was corrected")
        return 0
    m6.mkdir(parents=True, exist_ok=True)
    m6_data.build(old)
    starter = Path(__file__).resolve().parent / "starter" / "m6"
    for src, dst in [(starter, m6), (m6_data.OLD_REPORTS, m6 / "reports_old")]:
        for f in sorted(p for p in src.rglob("*") if p.is_file() and "__pycache__" not in p.parts):
            to = dst / f.relative_to(src)
            if not to.exists():
                to.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy(f, to)
    print(f"the old warehouse is {old}: 6,000 sales, 30 stores\nits five reports are in {m6 / 'reports_old'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
