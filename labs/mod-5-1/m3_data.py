"""The database of mission 3: a table with an awkward column, and a log of who reads it. Used by check_m3.py and run_sql.py. Everything is invented."""
import random
from datetime import datetime, timedelta
from pathlib import Path

TEAMS = ["finance", "marketing", "stores", "audit", "support"]
OLD = {t: (Path(__file__).resolve().parent / "m3_teams" / f"{t}.sql").read_text(encoding="utf-8") for t in TEAMS}
BAD = ["", "n/a", "free"]


def rupiah(n, form):
    """The four forms in which the old programs wrote the total."""
    dots = f"{n:,}".replace(",", ".")
    return [f"Rp {dots}", f"Rp{dots}", str(n), f"Rp {dots},00"][form]


def rows(seed, first_id, count):
    """[(order_id, store_id, ordered_at, status, total text, the right number or None)]"""
    rng = random.Random(seed)
    out = []
    for i in range(first_id, first_id + count):
        n = rng.randrange(18, 2400) * 500
        bad = rng.random() < 0.02
        out.append((i, rng.randint(1, 12), datetime(2026, 1, 1, 7) + timedelta(minutes=rng.randrange(120_000)), rng.choices(["paid", "cancelled"], [9, 1])[0],
                    rng.choice(BAD) if bad else rupiah(n, rng.choices(range(4), [6, 2, 1, 1])[0]), None if bad else n))
    return out


def log_line(con, team, day, query):
    con.execute("INSERT INTO query_log VALUES (?, ?, ?)", [team, datetime(2026, 4, 1, 9) + timedelta(days=day), query])


def old_program(con, data):
    """The program of today writes only the old column."""
    con.executemany("INSERT INTO orders (order_id, store_id, ordered_at, status, total) VALUES (?, ?, ?, ?, ?)", [r[:5] for r in data])


def new_program(con, data):
    """The new program writes both columns while both exist."""
    con.executemany("INSERT INTO orders (order_id, store_id, ordered_at, status, total, total_idr) VALUES (?, ?, ?, ?, ?, ?)", data)


def build(con, seed=3, count=3000):
    """The state of today. Returns the rows with the right numbers."""
    con.execute("CREATE TABLE orders (order_id INTEGER PRIMARY KEY, store_id INTEGER NOT NULL, ordered_at TIMESTAMP NOT NULL, status VARCHAR NOT NULL, total VARCHAR NOT NULL)")
    con.execute("CREATE TABLE query_log (team VARCHAR, ran_at TIMESTAMP, query_text VARCHAR)")
    data = rows(seed, 1, count)
    con.execute("BEGIN")
    old_program(con, data)
    con.execute("COMMIT")
    for day in range(10):
        for team in TEAMS:
            log_line(con, team, day, OLD[team])
    return data
