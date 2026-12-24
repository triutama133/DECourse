"""The old warehouse of mission 6: a SQLite file with two tables and five reports. Everything is invented."""
import random
import sqlite3
from datetime import datetime, timedelta
from pathlib import Path

LAB = Path(__file__).resolve().parent
REPORTS = ["basket", "daily", "qris", "cities", "customers"]
OLD_REPORTS = LAB / "m6_reports"
CITIES = ["Bandung", "Denpasar", "Jakarta", "Makassar", "Medan", "Semarang", "Surabaya"]


def sales(rng, first_id, count, start, days):
    out = []
    for i in range(first_id, first_id + count):
        at = start + timedelta(seconds=rng.randrange(days * 86400))
        customer = "" if rng.random() < 0.2 else f"C-{rng.randint(1, 900):04d}"
        payment = rng.choices(["QRIS", "qris", "Qris-static", "cash", "card"], [4, 2, 1, 4, 3])[0]
        out.append((i, rng.randint(1, 30), customer, at.strftime("%Y-%m-%d %H:%M:%S"), payment, rng.randrange(18, 240) * 1000 + rng.choice([0, 0, 500])))
    return out


def build(path, seed=6, count=6000):
    """Makes the old warehouse. Also usable as `yesterday`: add_night() then adds one more night."""
    rng = random.Random(seed)
    path = Path(path)
    path.unlink(missing_ok=True)
    con = sqlite3.connect(path)
    con.execute("CREATE TABLE stores (store_id INTEGER PRIMARY KEY, name TEXT, city TEXT)")
    con.execute("CREATE TABLE sales (sale_id INTEGER PRIMARY KEY, store_id INTEGER, customer_id TEXT, sold_at TEXT, payment TEXT, total_idr INTEGER)")
    con.executemany("INSERT INTO stores VALUES (?, ?, ?)", [(n, f"KopiKu {n:02d}", None if n > 27 else CITIES[(n * (seed % 5 + 1)) % 7]) for n in range(1, 31)])
    con.executemany("INSERT INTO sales VALUES (?, ?, ?, ?, ?, ?)", sales(rng, 1, count, datetime(2026, 1, 20), 45))
    con.commit()
    con.close()


def add_night(path, seed=66):
    """One more night in the old warehouse: 200 new sales, and one old sale is corrected."""
    con = sqlite3.connect(path)
    last = con.execute("SELECT MAX(sale_id) FROM sales").fetchone()[0]
    con.executemany("INSERT INTO sales VALUES (?, ?, ?, ?, ?, ?)", sales(random.Random(seed), last + 1, 200, datetime(2026, 3, 6), 1))
    con.execute("UPDATE sales SET total_idr = total_idr + 5000 WHERE sale_id = 17")
    con.commit()
    con.close()


def report(name):
    return (OLD_REPORTS / f"{name}.sql").read_text(encoding="utf-8")
