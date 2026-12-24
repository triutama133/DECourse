"""The checks of mission 5 (a night incident). Run them with check.py --mission 5."""
import hashlib
import json
import re
import subprocess
import sys
from datetime import date
from pathlib import Path

import m5_data

TITLE = "a night incident"
FILES = ["answer.json", "pipeline.py", "backfill.py", "monitor.sql", "REPORT.md"]
HINTS = [
    "Do not start with the code. Start with the table daily_revenue: which column is different on the bad days? Then open the log of one bad day and one good day, and compare them line by line. Then look at arrivals.csv and changes.md.",
    "missing_revenue_idr is the sum of total_idr in the files of that region, on the bad days only: read_csv('.../landing/2026-03-DD/region_XX.csv'). For the pipeline: check all ten files before the first write, "
    "and delete the day from BOTH tables before you insert it again, in one transaction.",
    "backfill.py: a loop over the days, subprocess.run([sys.executable, pipeline, '--home', home, '--day', str(day)]), collect the days whose returncode is not 0, and return 3 at the end if there are any. "
    "monitor.sql needs only the column stores.",
]


def warehouse(home):
    """(all sales, daily_revenue) as sorted lists, or the text of an error"""
    import duckdb
    try:
        con = duckdb.connect(str(home / "warehouse.duckdb"), read_only=True)
        try:
            return (con.execute("SELECT sale_id, region, store_id, day, total_idr FROM sales ORDER BY ALL").fetchall(),
                    con.execute("SELECT day, stores, orders, revenue_idr FROM daily_revenue ORDER BY ALL").fetchall())
        finally:
            con.close()
    except duckdb.Error as e:
        return str(e).splitlines()[0]


def expected(truth, holes=()):
    """What the warehouse should hold; holes = {(day, region)} that are still missing"""
    sales, revenue = [], []
    for day, data in truth.items():
        got = {r: rows for r, rows in data.items() if (day, r) not in holes}
        sales += [(i, r, s, day, t) for r, rows in got.items() for i, s, _, t in rows]
        revenue.append((day, *m5_data.summary([x for rows in got.values() for x in rows])))
    return sorted(sales), sorted(revenue)


def run(check, code, tmp, data_dir):
    import duckdb

    def call(script, *args):
        try:
            p = subprocess.run([sys.executable, str(code / script), *map(str, args)], capture_output=True, text=True, timeout=120, cwd=tmp)
            return p.returncode, p.stderr.strip()
        except subprocess.TimeoutExpired:
            return -1, "stopped after 120 seconds"

    # part 1: what happened
    truth = {d: m5_data.sales_of(d, 5) for d in m5_data.days()}
    missing = sum(m5_data.summary(truth[d][m5_data.REGION])[2] for d in m5_data.LATE)
    try:
        answer = json.loads((code / "answer.json").read_text(encoding="utf-8"))
        if not isinstance(answer, dict):
            answer = {}
    except ValueError as e:
        check("answer.json can be read", False, str(e))
        answer = {}
    region = re.sub(r"\D", "", str(answer.get("region")))
    check("part 1: the region with the problem", region != "" and int(region) == int(m5_data.REGION[-2:]), "compare the log of a bad day with the log of a good day")
    want = [str(d) for d in m5_data.LATE]
    listed = answer.get("bad_days")
    check("part 1: exactly the days that are not complete", isinstance(listed, list) and sorted(map(str, listed)) == want, "look at every day by itself, also in the middle: SELECT * FROM daily_revenue ORDER BY day")
    check("part 1: the first bad day", str(answer.get("first_bad_day")) == want[0], "format: 2026-03-01")
    check("part 1: the missing revenue", answer.get("missing_revenue_idr") == missing, "add up total_idr in the files of that region, only for the bad days; a whole number without quotes")

    # part 2: the pipeline. The checker uses other data, another region and other days
    home = tmp / "home"
    late = [date(2026, 5, 5), date(2026, 5, 7)]
    truth = m5_data.build(home, "region_04", late, seed=77, first=date(2026, 5, 3), nights=6)
    all_days, holes = list(truth), {(d, "region_04") for d in late}
    file = home / "landing" / str(late[0]) / "region_04.csv"
    good_text = file.read_text(encoding="utf-8")
    before = hashlib.sha256((home / "warehouse.duckdb").read_bytes()).hexdigest(), warehouse(home)
    file.unlink()
    rc, err = call("pipeline.py", "--home", home, "--day", late[0])
    check("part 2: a missing file stops the run with exit code 3, and stderr names region_04", rc == 3 and "region_04" in err, f"exit code {rc}, stderr: {err[-200:]}")
    check("part 2: after that the warehouse is as it was", warehouse(home) == before[1], "check all ten files before you delete or insert anything")
    file.write_text(good_text.splitlines()[0] + "\n", encoding="utf-8")
    rc, err = call("pipeline.py", "--home", home, "--day", late[0])
    check("part 2: a file with only a header stops the run too", rc == 3 and "region_04" in err and warehouse(home) == before[1], f"exit code {rc}. A file that is there can still be empty")
    file.write_text(good_text, encoding="utf-8")
    rc, err = call("pipeline.py", "--home", home, "--day", late[0])
    got = warehouse(home)
    ok = rc == 0 and got == expected(truth, holes - {(late[0], "region_04")})
    check("part 2: when the file is there, the day is loaded again: complete, no sale twice, one line in daily_revenue", ok,
          f"exit code {rc}: {err[-200:]}. Rows in sales: {len(got[0]) if not isinstance(got, str) else got}, expected {len(expected(truth, holes - {(late[0], 'region_04')})[0])}")
    extra = date(2026, 5, 9)
    m5_data.write_landing(home, extra, m5_data.sales_of(extra, 77))
    rc, err = call("pipeline.py", "--home", home, "--day", extra)
    truth[extra] = m5_data.sales_of(extra, 77)
    check("part 2: a normal new day still works", rc == 0 and warehouse(home) == expected(truth, holes - {(late[0], "region_04")}), f"exit code {rc}: {err[-200:]}")

    # part 3: the backfill, on a fresh copy of the damaged system
    home = tmp / "home2"
    outside = [date(2026, 4, 30), date(2026, 5, 8)]       # damaged too, but not in the first range
    truth = m5_data.build(home, "region_04", late + outside, seed=78, first=date(2026, 4, 29), nights=10)
    all_days, holes = list(truth), {(d, "region_04") for d in outside}
    broken = date(2026, 5, 6)                             # the file of region 09 of this day is lost
    lost = home / "landing" / str(broken) / "region_09.csv"
    text = lost.read_text(encoding="utf-8")
    lost.unlink()
    rc, err = call("backfill.py", "--home", home, "--from", late[0], "--to", late[1])
    check("part 3: one day fails, the other days of the range are repaired, exit code 3, and stderr names the day", rc == 3 and str(broken) in err and warehouse(home) == expected(truth, holes),
          f"exit code {rc}, stderr: {err[-200:]}. Do not stop at the first bad day")
    lost.write_text(text, encoding="utf-8")
    rc, err = call("backfill.py", "--home", home, "--from", all_days[0], "--to", all_days[-1])
    rc2, _ = call("backfill.py", "--home", home, "--from", late[1], "--to", late[1])
    check("part 3: a backfill over the end of the month repairs all days, and one more run changes nothing (exit code 0)", rc == 0 and rc2 == 0 and warehouse(home) == expected(truth), f"exit codes {rc} and {rc2}: {err[-200:]}")

    # part 4: the monitor
    def rings(revenue):
        con = duckdb.connect()
        con.execute("CREATE TABLE daily_revenue (day DATE, stores BIGINT, orders BIGINT, revenue_idr BIGINT)")
        con.executemany("INSERT INTO daily_revenue VALUES (?, ?, ?, ?)", revenue)
        try:
            cur = con.execute((code / "monitor.sql").read_text(encoding="utf-8"))
            return sorted(str(r[0])[:10] for r in cur.fetchall()) if cur is not None and cur.description else "no query"
        except duckdb.Error as e:
            return str(e).splitlines()[0]
        finally:
            con.close()

    fine = expected(truth)[1]
    damaged = expected(truth, {(late[0], "region_04"), (late[1], "region_01"), (all_days[4], "region_10")})[1]
    got = rings(damaged)
    check("part 4: the monitor names every incomplete day, also a Sunday", got == sorted(map(str, (late[0], late[1], all_days[4]))), f"it gives: {got}")
    one_store = [(d, n - 1, o - 5, r - 300_000) if d == all_days[2] else (d, n, o, r) for d, n, o, r in fine]
    got = rings(one_store)
    check("part 4: it also rings when only one store is missing", got == [str(all_days[2])], f"it gives: {got}")
    got = rings(fine)
    check("part 4: it is silent when all days are complete, also on quiet Sundays", got == [], f"it gives: {got}. An alarm that rings for nothing is soon ignored")

    # part 5: the report
    report = (code / "REPORT.md").read_text(encoding="utf-8")
    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))
    import check_writing
    check("part 5: REPORT.md has the form of a good post-mortem", check_writing.check("postmortem", report, quiet=True), "see what is missing: python3 scripts/check_writing.py postmortem ~/bigco/m5/REPORT.md")
    numbers = {re.sub(r"\D", "", n) for n in re.findall(r"\d[\d.,\u00a0]*\d", report)}
    check("part 5: the report gives the missing revenue as a full number, and names the region", str(missing) in numbers and re.search(r"region[_ ]0?7\b|wilayah 0?7\b", report, re.I), "for example: Rp 12.345.000 in region 01")
