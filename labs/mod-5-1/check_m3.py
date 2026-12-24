"""The checks of mission 3 (change a table that five teams use). Run them with check.py --mission 3."""
from datetime import datetime

import m3_data
from m3_data import OLD, TEAMS, log_line, new_program, old_program, rows

TITLE = "change a table that five teams use"
FILES = ["1_expand.sql", "2_backfill.sql", "3_ready.sql", "4_contract.sql", *(f"new/{t}.sql" for t in TEAMS)]
HINTS = [
    "Expand, fill, check, contract. In the first three steps you only add. Look at how the finance query turns the text into a number: you need the same expression once more, and then never again.",
    "Step 1 is ALTER TABLE ... ADD COLUMN IF NOT EXISTS. Step 2 is an UPDATE with TRY_CAST and WHERE total_idr IS NULL. The new queries are the old ones with total_idr in the place of the long expression.",
    "Step 3 is three SELECTs with UNION ALL. For the log: ran_at > (SELECT MAX(ran_at) FROM query_log) - INTERVAL 7 DAY, and regexp_matches(lower(query_text), '\\btotal\\b'), because LIKE '%total%' "
    "also finds total_idr. Add a second pattern for select\\s+\\* and use DISTINCT for the teams.",
]


def fetch(con, query):
    """The rows of a query, or the text of its error."""
    import duckdb
    try:
        cur = con.execute(query)
        if cur is None:
            return "the file has no SQL yet, only comments"
        return cur.fetchall() if cur.description else []
    except (duckdb.Error, RuntimeError) as e:
        return str(e).strip().splitlines()[0][:200]


def right_answers(data):
    """The five answers, counted in Python from the rows (…, status, text, number)."""
    paid = [r for r in data if r[3] == "paid"]
    months, stores_paid, stores, audit = {}, {}, {}, {}
    for _, store, at, _, _, n in paid:
        month = datetime(at.year, at.month, 1).date()
        months.setdefault(month, []).append(n)
        stores_paid.setdefault(store, []).append(n)
    for _, store, _, status, _, n in data:
        stores.setdefault(store, []).append(n)
        if n is None:
            audit[status] = audit.get(status, 0) + 1

    def known(values):
        return [v for v in values if v is not None]
    return {"finance": [(m, sum(known(v))) for m, v in sorted(months.items())],
            "marketing": [(s, sum(known(v)) / len(known(v))) for s, v in sorted(stores_paid.items())],
            "stores": [(s, len(v), max(known(v))) for s, v in sorted(stores.items())],
            "audit": sorted(audit.items()),
            "support": [(r[0], r[1], r[5]) for r in sorted(data) if r[5] is not None and r[5] >= 1_000_000]}


def same(got, want):
    """Equal answers; an average may differ by the rounding of half a rupiah."""
    if not isinstance(got, list) or len(got) != len(want):
        return False
    return all(len(g) == len(w) and all((abs(float(a) - b) <= 0.51 if isinstance(b, float) and a is not None else a == b) for a, b in zip(g, w)) for g, w in zip(got, want))


def wrong_teams(con, queries, data):
    want = right_answers(data)
    out = []
    for team in TEAMS:
        got = fetch(con, queries[team])
        if not same(got, want[team]):
            out.append(f"{team}: {got if isinstance(got, str) else 'another answer'}")
    return "; ".join(out)


def content(con, columns="order_id, store_id, ordered_at, status, total"):
    return fetch(con, f"SELECT {columns} FROM orders ORDER BY order_id")


def run(check, code, tmp, data_dir):
    import duckdb
    sql = {f: (code / f).read_text(encoding="utf-8") for f in FILES}
    new = {t: sql[f"new/{t}.sql"] for t in TEAMS}
    con = duckdb.connect()
    data = m3_data.build(con)

    # step 1: expand
    err = fetch(con, sql["1_expand.sql"])
    again = fetch(con, sql["1_expand.sql"])
    columns = dict(fetch(con, "SELECT column_name, data_type FROM information_schema.columns WHERE table_name = 'orders'"))
    if not check("step 1: orders has a new column total_idr BIGINT", isinstance(err, list) and columns.get("total_idr") == "BIGINT", err if isinstance(err, str) else f"columns: {columns}"):
        return
    check("step 1: the file can run twice", isinstance(again, list), str(again))
    check("step 1: the old columns and rows are untouched", content(con) == [r[:5] for r in data] and len(columns) == 6, "only add; the old column stays until the last step")
    late = rows(31, 5001, 40)
    try:
        old_program(con, late)
        err = ""
        data = data + late
    except duckdb.Error as e:
        err = str(e).splitlines()[0]
    if not check("step 1: the old program can still add orders", not err, f"{err}. A new column that must be filled (NOT NULL) stops every program that does not know it"):
        return
    bad = wrong_teams(con, OLD, data)
    check("step 1: the five old queries still give the right answers", not bad, bad)

    # the new program starts: it writes both columns. One of its orders was corrected by hand, only in the new column
    fresh = rows(32, 6001, 40)
    fresh = [r for r in fresh if r[5] is not None]
    corrected = fresh[0]
    new_program(con, [(*corrected[:5], corrected[5] + 500), *fresh[1:]])

    # step 2: backfill
    err = fetch(con, sql["2_backfill.sql"])
    got = dict(content(con, "order_id, total_idr"))
    wrong = [r for r in data if got.get(r[0]) != r[5]]
    check("step 2: every usable text became the right number, and an unusable text stays NULL", isinstance(err, list) and not wrong,
          err if isinstance(err, str) else f"{len(wrong)} orders are wrong, for example {[(r[4], got.get(r[0])) for r in wrong[:3]]}")
    check("step 2: a number that the new program wrote is not changed", got.get(corrected[0]) == corrected[5] + 500, "fill only the rows where total_idr IS NULL")
    before = content(con, "*")
    err = fetch(con, sql["2_backfill.sql"])
    check("step 2: a second run changes nothing", isinstance(err, list) and content(con, "*") == before, str(err))
    check("step 2: the old column still has the old texts", content(con) == [r[:5] for r in sorted(data + fresh)], "the five teams still read it")

    # step 3: ready?
    def reasons():
        got = fetch(con, sql["3_ready.sql"])
        return sorted((str(r[0]), str(r[1])) for r in got) if isinstance(got, list) and all(len(r) == 2 for r in got) else got

    teams = [("old query", t) for t in TEAMS]
    want = sorted([*teams, ("different", str(corrected[0]))])
    got_r = reasons()
    check("step 3: it names the five teams (each one once) and the order whose text and number differ", got_r == want, f"expected {want[:2]}..., got {got_r[:3] if isinstance(got_r, list) else got_r}")
    late2 = rows(33, 7001, 30)
    old_program(con, late2)
    data = data + late2
    usable = [("not converted", str(r[0])) for r in late2 if r[5] is not None]
    check("step 3: orders that the old program added after the backfill are reported as not converted", reasons() == sorted(want + usable), "NULL with a usable text is a reason to wait; NULL with '' or 'n/a' is not")
    fetch(con, sql["2_backfill.sql"])
    check("step 2 again: the backfill catches the late orders too", reasons() == want, "run it as often as needed until the old program has stopped")

    # the teams move, one by one
    con.execute("UPDATE orders SET total = ? WHERE order_id = ?", [m3_data.rupiah(corrected[5] + 500, 0), corrected[0]])
    full = sorted(data + [(*corrected[:4], m3_data.rupiah(corrected[5] + 500, 0), corrected[5] + 500), *fresh[1:]])
    bad = wrong_teams(con, new, full)
    check("step 4: the five new queries give the same answers while both columns exist", not bad, bad)
    for day in range(10, 14):
        for team in TEAMS:
            log_line(con, team, day, OLD[team] if team == "stores" else "SELECT order_id, TOTAL_IDR FROM orders" if team != "audit" else "SELECT MAX(Total) FROM orders")
    log_line(con, "support", 13, "select  *\nfrom orders where order_id = 17")
    log_line(con, "marketing", 13, "SELECT COUNT(*) FROM orders")
    for day in range(14, 20):
        for team in TEAMS:
            log_line(con, team, day, "SELECT SUM(total_idr) AS revenue FROM orders" if team != "audit" else "SELECT MAX(Total) FROM orders")
    got_r = reasons()
    check("step 3: total_idr and COUNT(*) are fine; Total in capitals and SELECT * of the last 7 days are not",
          got_r == [("old query", t) for t in ("audit", "stores", "support")], f"expected audit, stores and support; got {got_r}")
    for day in range(20, 28):
        for team in TEAMS:
            log_line(con, team, day, "SELECT SUM(total_idr) AS revenue FROM orders")
    got_r = reasons()
    if not check("step 3: no rows when everybody has moved and all numbers agree", got_r == [], f"still: {got_r[:3] if isinstance(got_r, list) else got_r}. Old lines of the log do not count"):
        return

    # step 5: contract
    err = fetch(con, sql["4_contract.sql"])
    again = fetch(con, sql["4_contract.sql"])
    kept = content(con, "order_id, store_id, ordered_at, status, total_idr")
    check("step 5: the column total is gone, and every order still has everything else", isinstance(err, list) and kept == [(*r[:4], r[5]) for r in full]
          and [c[0] for c in fetch(con, "DESCRIBE orders")] == ["order_id", "store_id", "ordered_at", "status", "total_idr"], str(err) if isinstance(err, str) else "only the old column may disappear")
    check("step 5: the file can run twice", isinstance(again, list), str(again))
    bad = wrong_teams(con, new, full)
    check("step 4: the five new queries still give the same answers without the old column", not bad, bad)
    con.close()
