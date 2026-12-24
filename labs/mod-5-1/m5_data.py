"""Builds the incident of mission 5: landing files, logs and a warehouse with holes. Used by make_incident.py and check_m5.py. Everything is invented."""
import random
from datetime import date, datetime, timedelta
from pathlib import Path

REGIONS = [f"region_{n:02d}" for n in range(1, 11)]
FIRST, NIGHTS = date(2026, 3, 1), 14
# the real incident: which region came too late in which nights
REGION, LATE = "region_07", [date(2026, 3, d) for d in (10, 11, 13, 14)]


def days(first=FIRST, nights=NIGHTS):
    return [first + timedelta(days=i) for i in range(nights)]


def sales_of(day, seed):
    """{region: [(sale_id, store_id, sold_at, total)]}. Sundays are quiet."""
    rng = random.Random(f"{seed}-{day}")
    out, sale_id = {}, (day - date(2026, 1, 1)).days * 10_000
    for r, region in enumerate(REGIONS):
        rows = []
        for store in range(r * 50 + 1, r * 50 + 51):
            for _ in range(rng.randint(1, 3) if day.weekday() == 6 else rng.randint(3, 9)):
                sale_id += 1
                rows.append((sale_id, store, datetime(day.year, day.month, day.day, 7) + timedelta(seconds=rng.randrange(50_000)), rng.randrange(18, 240) * 1000))
        out[region] = rows
    return out


def write_landing(home, day, data):
    folder = Path(home) / "landing" / str(day)
    folder.mkdir(parents=True, exist_ok=True)
    for region, rows in data.items():
        lines = ["sale_id,store_id,sold_at,total_idr", *(f"{i},{s},{at.isoformat()},{t}" for i, s, at, t in rows)]
        (folder / f"{region}.csv").write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")


def summary(rows):
    """(stores, orders, revenue) of a list of sales"""
    return len({r[1] for r in rows}), len(rows), sum(r[3] for r in rows)


def build(home, region=REGION, late=LATE, seed=5, first=FIRST, nights=NIGHTS):
    """Write landing files and the damaged warehouse. Returns {day: {region: rows}}, the full truth."""
    import duckdb
    home = Path(home)
    home.mkdir(parents=True, exist_ok=True)
    truth, sales, revenue = {}, [], []
    for day in days(first, nights):
        data = truth[day] = sales_of(day, seed)
        write_landing(home, day, data)
        loaded = {r: rows for r, rows in data.items() if not (r == region and day in late)}
        sales += [(i, r, s, day, t) for r, rows in loaded.items() for i, s, _, t in rows]
        revenue.append((day, *summary([x for rows in loaded.values() for x in rows])))
    con = duckdb.connect(str(home / "warehouse.duckdb"))
    con.execute("CREATE TABLE sales (sale_id INTEGER, region VARCHAR, store_id INTEGER, day DATE, total_idr BIGINT)")
    con.execute("CREATE TABLE daily_revenue (day DATE, stores BIGINT, orders BIGINT, revenue_idr BIGINT)")
    tmp = home / "sales.tmp.csv"
    tmp.write_text("\n".join(",".join(map(str, r)) for r in sales) + "\n", encoding="utf-8")
    con.execute("INSERT INTO sales SELECT * FROM read_csv(?, header = false, columns = {'a': 'INTEGER', 'b': 'VARCHAR', 'c': 'INTEGER', 'd': 'DATE', 'e': 'BIGINT'})", [str(tmp)])
    con.executemany("INSERT INTO daily_revenue VALUES (?, ?, ?, ?)", revenue)
    con.close()
    tmp.unlink()
    return truth


def write_logs(home):
    """The logs of 14 nights, the arrival times of the files, the list of changes, and the alert."""
    logs = Path(home) / "logs"
    logs.mkdir(parents=True, exist_ok=True)
    rng = random.Random(55)
    arrivals = ["day,file,arrived_at"]
    for day in days():
        night = day + timedelta(days=1)
        lines = [f"{night} 02:00:00 INFO    pipeline started for {day}"]
        if rng.random() < 0.4:
            lines.append(f"{night} 02:00:01 WARNING disk is {rng.randint(71, 78)}% full")
        for n, region in enumerate(REGIONS):
            is_late = region == REGION and day in LATE
            at = datetime(night.year, night.month, night.day, 2, rng.randint(14, 21), rng.randrange(60)) if is_late else datetime(night.year, night.month, night.day, 1, rng.randint(5, 44), rng.randrange(60))
            arrivals.append(f"{day},{region}.csv,{at}")
            stamp = f"{night} 02:00:{4 + n * 3:02d}"
            lines.append(f"{stamp} WARNING {region}: no file, skipped" if is_late else f"{stamp} INFO    {region}: loaded")
            if rng.random() < 0.05:
                lines.append(f"{stamp} WARNING slow answer from the file server, tried again, fine")
        lines.append(f"{night} 02:00:41 INFO    finished: SUCCESS")
        (logs / f"pipeline_{day}.log").write_text("\n".join(lines) + "\n", encoding="utf-8")
    (logs / "arrivals.csv").write_text("\n".join(arrivals) + "\n", encoding="utf-8")
    (logs / "changes.md").write_text("""# Changes, March 2026
- 2026-03-04  Dashboard: new colours for the revenue chart
- 2026-03-08  Database server: 200 GB more disk
- 2026-03-10  Stores in region 07: new cash register system. The export of the day now starts at 02:10 on most nights (before: 01:10)
- 2026-03-12  Finance: new column "cost centre" in the budget sheet
""", encoding="utf-8")
    (Path(home) / "ALERT.txt").write_text("""2026-03-15 06:40  From: finance on duty
The revenue of last week looks too low. On some days the total is about 10% under our own numbers from the cash registers, on other days it is right.
The nightly pipeline is green: SUCCESS every night. The weekly report goes to the board at 09:00. Can you look at it?
""", encoding="utf-8")
