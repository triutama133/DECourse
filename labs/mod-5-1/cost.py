#!/usr/bin/env python3
"""Mission 4: what do your queries cost? Measures the bytes that each query really reads and prints the bill of 30 days, today and with your files.

    python3 labs/mod-5-1/cost.py ~/bigco            # your bill next to the bill of today
    python3 labs/mod-5-1/cost.py ~/bigco --files    # and the files that your layout.sql wrote, with their sizes
"""
import argparse
import sys
import tempfile
from pathlib import Path


def main():
    ap = argparse.ArgumentParser(description="The bill of mission 4")
    ap.add_argument("workspace")
    ap.add_argument("--files", action="store_true")
    args = ap.parse_args()
    try:
        import duckdb
        import fsspec  # noqa: F401
    except ImportError as e:
        print(f"The package {e.name} is missing. Run:  pip install -r labs/mod-5-1/requirements.txt")
        return 1
    from m4_bill import KEPT, full_bill, old_bytes, read_schedule, run_layout
    from m4_data import fill, make_raw
    from m4_meter import measured
    ws = Path(args.workspace).expanduser() / "m4"
    if not (ws / "layout.sql").is_file():
        print(f"{ws} has no layout.sql. Copy labs/mod-5-1/starter/m4 into your workspace first")
        return 1
    plan = read_schedule(ws / "schedule.csv")
    if isinstance(plan, str):
        print(plan)
        return 1
    with tempfile.TemporaryDirectory(prefix="kopiku_cost_") as tmp:
        raw, out = Path(tmp) / "sales.parquet", Path(tmp) / "out"
        out.mkdir()
        today = make_raw(raw)
        old, new, name = old_bytes(raw, today), {}, "layout.sql"
        try:
            night = run_layout((ws / name).read_text(encoding="utf-8"), raw, out)
            for q in KEPT:
                name = f"queries/{q}.sql"
                new[q] = measured(fill((ws / name).read_text(encoding="utf-8"), f"meter://{raw}", f"meter://{out}", today))[1]
        except duckdb.Error as e:
            print(f"{name} stops with an error: {e}")
            return 1
        new["campaign"] = old["campaign"]
        print(full_bill(old, new, plan, night, raw, out)[0])
        if args.files:
            files = sorted(p for p in out.rglob("*") if p.is_file())
            print(f"\n{len(files)} file(s) in {{out}}:")
            for p in files[:12]:
                print(f"  {p.relative_to(out)}  {p.stat().st_size / 1e6:.2f} MB")
    return 0


if __name__ == "__main__":
    sys.exit(main())
