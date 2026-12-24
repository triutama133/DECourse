"""The checks of mission 6 (move to a new warehouse). Run them with check.py --mission 6."""
import hashlib
import shutil
import sqlite3
import subprocess
import sys
from datetime import date, timedelta

import m6_data
from m6_data import OLD_REPORTS, REPORTS

TITLE = "move to a new warehouse"
FILES = ["migrate.py", "compare.py", "switch.sql", *(f"reports/{r}.sql" for r in REPORTS)]
TABLES = {"sales": ["sale_id", "store_id", "customer_id", "sold_at", "payment", "total_idr"], "stores": ["store_id", "name", "city"]}
HINTS = [
    "Work in this order: migrate.py, then compare.py, then the reports. A good compare.py finds the wrong reports for you. Copy the old reports without a change first: some stop with an error, and the dangerous ones give another number without any error.",
    "Four reports need a change, each for another reason: dividing whole numbers (/ and //), adding hours to a time, LIKE with capital letters, and the place of NULL when you sort. The report customers works as it is: leave the empty text alone.",
    "compare.py: bring each value into one form first. None stays None, a text stays a text, a number becomes round(float(x), 6), and everything else (dates) becomes str(x). Then compare lists of tuples. try/except around each report, and "
    "count the differences. switch.sql: count the good nights among the last 5 calendar days with night > (SELECT MAX(night) ...) - 5; it must be 5.",
]


def form(value):
    if value is None or isinstance(value, str):
        return value
    try:
        return round(float(value), 6)
    except (TypeError, ValueError):
        return str(value)


def rows_of(result):
    return [tuple(map(form, r)) for r in result]


def run(check, code, tmp, data_dir):
    import duckdb

    def call(script, *args):
        try:
            p = subprocess.run([sys.executable, str(code / script), *map(str, args)], capture_output=True, text=True, timeout=120, cwd=tmp)
            return p.returncode, p.stdout, p.stderr.strip()[-250:]
        except subprocess.TimeoutExpired:
            return -1, "", "stopped after 120 seconds"

    def old_rows(path, sql):
        con = sqlite3.connect(path)
        try:
            return rows_of(con.execute(sql).fetchall())
        finally:
            con.close()

    def new_rows(path, sql):
        try:
            con = duckdb.connect(str(path), read_only=True)
            try:
                cur = con.execute(sql)
                return rows_of(cur.fetchall()) if cur is not None and cur.description else "the file has no query"
            finally:
                con.close()
        except duckdb.Error as e:
            return str(e).splitlines()[0][:200]

    def tables_equal(old, new):
        """'' or the first difference"""
        for table, columns in TABLES.items():
            sql = f"SELECT {', '.join(columns)} FROM {table} ORDER BY 1"
            a, b = old_rows(old, sql), new_rows(new, sql)
            if a != b:
                return f"{table}: " + (b if isinstance(b, str) else f"{len(a)} rows in the old one, {len(b)} in the new one" if len(a) != len(b)
                                       else "first difference: " + str(next((x, y) for x, y in zip(a, b) if x != y)))
        return ""

    # rule 1: migrate
    old, new = tmp / "old.sqlite", tmp / "new.duckdb"
    m6_data.build(old, seed=8, count=4000)
    before = hashlib.sha256(old.read_bytes()).hexdigest()
    rc, _, err = call("migrate.py", "--old", old, "--new", new)
    diff = tables_equal(old, new) if new.exists() else "there is no new file"
    if not check("rule 1: migrate.py copies every row and every value ('' stays '', NULL stays NULL)", rc == 0 and not diff, f"exit code {rc} {err}; {diff}"):
        return
    types = dict(tuple(r) for r in new_rows(new, "SELECT column_name, data_type FROM information_schema.columns WHERE table_name = 'sales'"))
    check("rule 1: sold_at is a TIMESTAMP and total_idr a BIGINT", types.get("sold_at") == "TIMESTAMP" and types.get("total_idr") == "BIGINT", f"{types}")
    check("rule 1: the old file is not changed", hashlib.sha256(old.read_bytes()).hexdigest() == before, "open it with mode=ro")
    m6_data.add_night(old)
    con = sqlite3.connect(old)
    con.execute("DELETE FROM sales WHERE sale_id = 23")
    con.commit()
    con.close()
    rc, _, err = call("migrate.py", "--old", old, "--new", new)
    diff = tables_equal(old, new)
    check("rule 1: the next night it gives the current state: new sales, a corrected sale and a deleted sale", rc == 0 and not diff, f"exit code {rc} {err}; {diff}")

    # rule 2: the reports, on a copy that the checker made by itself
    wrong = []
    for r in REPORTS:
        a, b = old_rows(old, m6_data.report(r)), new_rows(new, (code / "reports" / f"{r}.sql").read_text(encoding="utf-8"))
        if a != b:
            wrong.append(f"{r}: " + (b if isinstance(b, str) else f"old {len(a)} rows, new {len(b)} rows" if len(a) != len(b) else "old and new row: " + str(next((x, y) for x, y in zip(a, b) if x != y))))
    for r in REPORTS:
        mine = [w for w in wrong if w.startswith(r + ":")]
        check(f"rule 2: the report {r} gives exactly the old answer", not mine, "; ".join(mine))

    # rule 3: compare.py, tested with reports that are certainly right and then with planted differences
    right = tmp / "right"
    right.mkdir()
    for name, text in RIGHT.items():
        (right / f"{name}.sql").write_text(text, encoding="utf-8")

    def compare(new_file, reports=right, old_reports=OLD_REPORTS):
        rc, out, err = call("compare.py", "--old", old, "--new", new_file, "--old-reports", old_reports, "--new-reports", reports)
        lines = [line.split(None, 1) for line in out.splitlines() if line.startswith(("OK", "DIFF"))]
        return rc, {x[1].split(":")[0].strip() for x in lines if len(x) == 2 and x[0] == "OK"}, {x[1].split(":")[0].strip() for x in lines if len(x) == 2 and x[0] == "DIFF"}, err

    everything = {*REPORTS, *TABLES}
    rc, ok, bad, err = compare(new)
    if not check("rule 3: compare.py prints OK for 2 tables and 5 reports when all is equal, exit code 0", rc == 0 and ok == everything and not bad, f"exit code {rc}, OK: {sorted(ok)}, DIFF: {sorted(bad)} {err}"):
        return

    def planted(change):
        copy = tmp / "planted.duckdb"
        copy.unlink(missing_ok=True)
        shutil.copy(new, copy)
        con = duckdb.connect(str(copy))
        con.execute(change)
        con.close()
        return compare(copy)

    rc, ok, bad, _ = planted("UPDATE sales SET total_idr = total_idr + 1 WHERE sale_id = 100; UPDATE sales SET total_idr = total_idr - 1 WHERE sale_id = 101")
    check("rule 3: it finds two sales that are wrong by one rupiah, although the number of rows and the sum are right", rc == 1 and "sales" in bad and "stores" in ok, f"exit code {rc}, DIFF: {sorted(bad)}")
    rc, ok, bad, _ = planted("UPDATE sales SET customer_id = NULL WHERE customer_id = ''")
    check("rule 3: it sees that NULL is not the same as an empty text", rc == 1 and {"sales", "customers"} <= bad and "daily" in ok, f"exit code {rc}, DIFF: {sorted(bad)}")
    rc, ok, bad, _ = planted("DELETE FROM sales WHERE sale_id = 500")
    check("rule 3: it finds one missing sale, and shows every report that is different", rc == 1 and {"sales", "daily"} <= bad and "stores" in ok, f"exit code {rc}, DIFF: {sorted(bad)}")
    broken = tmp / "broken"
    shutil.copytree(right, broken)
    (broken / "basket.sql").write_text("SELECT this is not sql", encoding="utf-8")
    (broken / "cities.sql").unlink()
    (broken / "daily.sql").write_text(RIGHT["daily"].replace("ORDER BY day", "ORDER BY day DESC"), encoding="utf-8")
    rc, ok, bad, err = compare(new, broken)
    check("rule 3: an error, a missing report and another order are differences, and the others are still compared", rc == 1 and bad == {"basket", "cities", "daily"} and ok == everything - bad,
          f"exit code {rc}, OK: {sorted(ok)}, DIFF: {sorted(bad)} {err}")
    more = tmp / "more_reports"
    shutil.copytree(OLD_REPORTS, more)
    (more / "extra.sql").write_text("SELECT COUNT(*) FROM stores", encoding="utf-8")
    rc, ok, bad, _ = compare(new, right, more)
    check("rule 3: it reads the list of reports from the old folder, so a forgotten report is found", rc == 1 and bad == {"extra"}, f"exit code {rc}, DIFF: {sorted(bad)}")

    # rule 4: switch
    def decide(nights):
        """nights = {days ago: {report: differences}}"""
        con = duckdb.connect()
        con.execute("CREATE TABLE compare_log (night DATE, report VARCHAR, differences INTEGER)")
        con.executemany("INSERT INTO compare_log VALUES (?, ?, ?)", [(date(2026, 5, 3) - timedelta(days=d), r, n) for d, rs in nights.items() for r, n in rs.items()])
        try:
            cur = con.execute((code / "switch.sql").read_text(encoding="utf-8"))
            got = cur.fetchall() if cur is not None and cur.description else "no query"
            return got[0][0] if len(got) == 1 and len(got[0]) == 1 else got
        except duckdb.Error as e:
            return str(e).splitlines()[0]
        finally:
            con.close()

    good = dict.fromkeys(REPORTS, 0)
    one = {**good, "daily": 3}
    short = {r: 0 for r in REPORTS[:4]}
    week = {d: good for d in range(5)}
    got = decide({**week, 5: one, 6: one, 8: short})
    check("rule 4: 'go' after 5 good nights, also when there were differences before", got == "go", f"it says: {got}")
    cases = {"a difference 4 nights ago": {**week, 4: one}, "a difference in the last night": {**week, 0: one}, "one report was not compared": {**week, 2: short},
             "one night has no comparison": {d: good for d in (0, 1, 3, 4, 5, 6)}, "only 4 nights so far": {d: good for d in range(4)}, "plus 1 and minus 1 in one night": {**week, 1: {**good, "daily": 1, "qris": 2}}}
    wrong = [f"{name}: {got}" for name, nights in cases.items() if (got := decide(nights)) != "wait"]
    check("rule 4: 'wait' when one of the last 5 nights has a difference, a missing report, or no comparison", not wrong, "; ".join(wrong))


RIGHT = {
    "basket": "SELECT store_id, CAST(floor(SUM(total_idr)::DOUBLE / COUNT(*)) AS BIGINT) AS a, (SUM(total_idr) * 100) // (SELECT SUM(total_idr) FROM sales) AS p FROM sales GROUP BY store_id ORDER BY store_id",
    "daily": "SELECT CAST(sold_at + INTERVAL 7 HOUR AS DATE) AS day, COUNT(*)::DOUBLE AS n, SUM(total_idr) AS r FROM sales GROUP BY 1 ORDER BY day",
    "qris": "SELECT COUNT(*), SUM(total_idr) FROM sales WHERE lower(payment) LIKE 'qris%'",
    "cities": "SELECT city, COUNT(DISTINCT stores.store_id), SUM(total_idr) FROM stores JOIN sales USING (store_id) GROUP BY city ORDER BY city NULLS FIRST LIMIT 5",
    "customers": "SELECT strftime(sold_at, '%Y-%m') AS month, COUNT(DISTINCT customer_id) FROM sales GROUP BY month ORDER BY month",
}
