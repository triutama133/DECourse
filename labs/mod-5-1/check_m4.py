"""The checks of mission 4 (cut the cloud bill). Run them with check.py --mission 4."""
import hashlib

from m4_data import QUERIES, RUNS, USD_PER_TB, fill, make_log, make_raw, shown

TITLE = "cut the cloud bill"
KEPT = ["dashboard", "stores", "finance", "support"]
FILES = ["bill.sql", "layout.sql", "schedule.csv", *(f"queries/{q}.sql" for q in KEPT)]
HINTS = [
    "Look at the bill first: python3 labs/mod-5-1/cost.py ~/bigco. One query is most of the money. There are three ways to save: run less often, read less, and stop what nobody uses. Use all three.",
    "bill.sql: count runs and views in two separate CTEs and join them with a LEFT JOIN. Layout: three queries need only sums per day, store and payment method, so one small table is enough for all three. "
    "Support needs its own file: only the columns of the screen (and customer_id), sorted by customer.",
    "Sorting helps only if the engine can skip: COPY (SELECT customer_id, sale_id, sold_at, store_id, total_idr FROM read_parquet('{raw}') ORDER BY customer_id) TO '{out}/by_customer.parquet' "
    "(FORMAT parquet, ROW_GROUP_SIZE 10000). In schedule.csv: 1 for dashboard, stores and finance, 200 for support, 0 for campaign.",
]


def run(check, code, tmp, data_dir):
    try:
        import fsspec  # noqa: F401
    except ImportError:
        check("the package fsspec is installed", False, "run: pip install -r labs/mod-5-1/requirements.txt")
        return
    import duckdb
    from m4_bill import full_bill, old_bytes, read_schedule, run_layout
    from m4_meter import measured
    sql = {f: (code / f).read_text(encoding="utf-8") for f in FILES if f.endswith(".sql")}

    def attempt(work):
        """(result, '') or (None, the error)"""
        try:
            return work(), ""
        except duckdb.Error as e:
            return None, str(e).strip().splitlines()[0][:250]

    raw = tmp / "sales.parquet"
    today = make_raw(raw)
    old = old_bytes(raw, today)

    # rule 1: the bill
    def bill(extra=False):
        con = duckdb.connect()
        make_log(con, old)
        if extra:
            con.execute("INSERT INTO runs VALUES ('forgotten', TIMESTAMP '2026-03-05', 999000000000000)")
        cur = con.execute(sql["bill.sql"])
        got = cur.fetchall() if cur is not None and cur.description else []
        want = con.execute(f"""SELECT r.query, COUNT(*), SUM(bytes_read) / 1e12 * {USD_PER_TB}, (SELECT MAX(viewed_at) FROM views v WHERE v.query = r.query)
                               FROM runs r GROUP BY r.query ORDER BY 3 DESC""").fetchall()
        con.close()
        return got, want

    def equal(pair):
        got, want = pair
        return len(got) == len(want) and all(len(g) == 4 and g[:2] == w[:2] and g[2] is not None and abs(float(g[2]) - w[2]) < 0.006 and g[3] == w[3] for g, w in zip(got, want))

    pair, err = attempt(bill)
    check("rule 1: bill.sql shows (query, runs, usd, last_viewed), the most expensive query first", pair and equal(pair),
          err or f"your first row: {pair[0][0] if pair[0] else 'none'}. If runs is far too high, the join multiplied the rows")
    pair, err = attempt(lambda: bill(extra=True))
    check("rule 1: a query that nobody ever viewed is in the list too", pair and equal(pair), err or "an inner join loses it, and it is exactly the one you are looking for")

    # rule 4: the schedule
    plan = read_schedule(code / "schedule.csv")
    if not check("rule 4: schedule.csv has a number for each of the five queries", isinstance(plan, dict), str(plan)):
        return
    check("rule 4: dashboard, stores and finance run at least once a day, and support 200 times", min(plan["dashboard"], plan["stores"], plan["finance"]) >= 1 and plan["support"] >= RUNS["support"],
          "finance opens its report once a month, but it does open it: rarely viewed is not the same as never viewed")

    # rule 2 and 3: the layout and the queries
    out = tmp / "out"
    out.mkdir()
    before = hashlib.sha256(raw.read_bytes()).hexdigest()
    night, err = attempt(lambda: run_layout(sql["layout.sql"], raw, out))
    if not check("rule 2: layout.sql runs and writes files into {out}", not err and any(p.is_file() for p in out.rglob("*")), err or "no file was written"):
        return

    def compare(raw, out, today, customers):
        """(names of the queries with another answer, bytes per query)"""
        wrong, size = [], {}
        for q in KEPT:
            for customer in customers if q == "support" else customers[:1]:
                got, err = attempt(lambda: measured(fill(sql[f"queries/{q}.sql"], f"meter://{raw}", f"meter://{out}", today, customer)))
                if err or got[0] != shown(q, raw, today, customer):
                    wrong.append(f"{q}: {err or 'another answer'}")
                    break
                size[q] = max(size.get(q, 0), got[1])
        return wrong, size

    wrong, new = compare(raw, out, today, [4711, 1, 9000, 77])
    if not check("rule 3: the four queries give exactly the same answers as before", not wrong, "; ".join(wrong)):
        return

    # the next night: other data, one more day. The job runs on the same {out}
    day2 = make_raw(raw, days=91, per_day=1200, seed=5)
    again, err = attempt(lambda: run_layout(sql["layout.sql"], raw, out))
    wrong, _ = compare(raw, out, day2, [4712, 8999]) if not err else ([err], {})
    check("rule 2: the job runs again the next night, and the queries then show the new data", not wrong,
          "; ".join(wrong)[:300] + ". Overwrite your files; do not add to the old ones. With PARTITION_BY, COPY needs the option OVERWRITE")
    make_raw(raw)
    check("rule 2: {raw} is not changed", hashlib.sha256(raw.read_bytes()).hexdigest() == before, "")
    night, err = attempt(lambda: run_layout(sql["layout.sql"], raw, out))

    # rule 5: the bill
    new["campaign"] = old["campaign"]
    text, a, b = full_bill(old, new, plan, night or 0, raw, out)
    print("\n" + text + "\n")
    check("rule 5: the new bill is at most 5% of the old one", b <= 0.05 * a, f"it is {b / a:.1%}. The largest line in the column 'new' is the next thing to look at")
