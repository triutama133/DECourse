#!/usr/bin/env python3
"""Checks the missions of Module 5.1 (KopiKu grows to 500 stores), one mission at a time.

    python3 labs/mod-5-1/check.py ~/bigco --mission 1            # check mission 1
    python3 labs/mod-5-1/check.py ~/bigco --mission 1 --hint 1   # a hint (1, 2, 3: the higher, the closer to the answer)
    python3 labs/mod-5-1/check.py ~/bigco --mission all          # every mission (this is what the proof code runs)

~/bigco is YOUR workspace. Mission 1 lives in ~/bigco/m1, mission 2 in ~/bigco/m2, and so on. The checker never changes your files: it copies
a mission into a private folder, runs it there on data it prepares, and compares the results with answers it computes by itself.
"""
import argparse
import importlib
import re
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

LAB = Path(__file__).resolve().parent
sys.path.insert(0, str(LAB))
MISSIONS = {1: "check_m1", 2: "check_m2", 3: "check_m3", 4: "check_m4", 5: "check_m5", 6: "check_m6"}

passed = failed = 0


def check(name, ok, hint=""):
    """Print PASS or FAIL for one requirement."""
    global passed, failed
    if ok:
        passed += 1
        print(f"PASS  {name}")
    else:
        failed += 1
        print(f"FAIL  {name}" + (f"\n      hint: {hint}" if hint else ""))
    return bool(ok)


def check_all(workspace):
    """Every mission in its own process, three at a time, printed in order."""
    def one(n):
        p = subprocess.run([sys.executable, str(Path(__file__).resolve()), workspace, "--mission", str(n)], capture_output=True, text=True)
        return p.returncode, p.stdout, p.stderr

    good = bad = 0
    with ThreadPoolExecutor(3) as pool:
        for n, (code, out, err) in zip(MISSIONS, pool.map(one, MISSIONS)):
            total = re.search(r"^Summary: (\d+) passed, (\d+) failed$", out, re.M)
            print(out[:total.start()].rstrip("\n") if total else out + err)
            good, bad = good + int(total[1]) if total else good, bad + int(total[2]) if total else bad + 1
            if code and total and total[2] == "0":
                bad += 1
    print(f"\nSummary: {good} passed, {bad} failed")
    return 1 if bad else 0


def main():
    ap = argparse.ArgumentParser(description="Checker for the missions of Module 5.1")
    ap.add_argument("workspace", help="your workspace folder, for example ~/bigco")
    ap.add_argument("--mission", required=True, choices=[*map(str, MISSIONS), "all"])
    ap.add_argument("--hint", type=int, choices=[1, 2, 3])
    args = ap.parse_args()
    numbers = list(MISSIONS) if args.mission == "all" else [int(args.mission)]

    if args.hint:
        for n in numbers:
            print(f"[mission {n}, hint {args.hint}] {importlib.import_module(MISSIONS[n]).HINTS[args.hint - 1]}")
        return 0
    try:
        import duckdb  # noqa: F401
    except ImportError:
        print("DuckDB is missing. Activate your virtual environment and run:  pip install -r labs/mod-5-1/requirements.txt")
        return 1
    if not list((LAB / "data").glob("sales_*.csv")):
        print("The data is missing. Run:  python3 labs/mod-5-1/fetch_data.py")
        return 1

    if args.mission == "all":
        return check_all(args.workspace)
    ws = Path(args.workspace).expanduser().resolve()
    for n in numbers:
        module = importlib.import_module(MISSIONS[n])
        print(f"\n== Mission {n}: {module.TITLE}")
        missing = [f for f in module.FILES if not (ws / f"m{n}" / f).is_file()]
        if not check(f"your files are in {ws / f'm{n}'}", not missing,
                     f"missing: {', '.join(missing)}. Copy labs/mod-5-1/starter/m{n} into your workspace first"):
            continue
        tmp = Path(tempfile.mkdtemp(prefix=f"kopiku_m{n}_"))
        try:
            code = tmp / "code"
            code.mkdir()
            for f in module.FILES:
                (code / f).parent.mkdir(parents=True, exist_ok=True)
                shutil.copy(ws / f"m{n}" / f, code / f)
            module.run(check, code, tmp, LAB / "data")
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
    print(f"\nSummary: {passed} passed, {failed} failed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
