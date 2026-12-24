"""The checks of mission 1 (separate dev and production). Run them with check.py --mission 1."""
import csv
import hashlib
import json
import subprocess
import sys

TITLE = "separate dev and production"
FILES = ["pipeline.py", "config.json"]
HINTS = [
    "Work from rule 1 to rule 6 and run the checker after each rule. Refuse first, write last: every reason to stop comes before the database is opened.",
    "argparse does rule 1 for you: required=True and choices=['dev', 'prod']. For rule 2, load config.json with json.loads and take settings[args.env]; "
    "Path(__file__).resolve().parent is the folder of your code. For rule 3, delete the days of this file and insert them again in one transaction.",
    "Order inside main(): read the settings; if prod and the ticket file is missing, return 4; load the CSV into a table of text columns (read_csv with all_varchar = true) in an in-memory DuckDB and convert from that table; keep only "
    "the allowed stores; count rows and rows whose TRY_CAST(total_idr AS BIGINT) is NULL or <= 0; above the limit return 3; group by store and day; "
    "BEGIN, DELETE the days, INSERT, COMMIT; and only then, in dev, write the ticket.",
]


def is_good(total):
    return total.isdigit() and int(total) > 0


def expected(path, max_store=None):
    """An independent count: {(store, day): (orders, revenue)}."""
    want = {}
    with open(path, newline="", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if is_good(r["total_idr"]) and (max_store is None or int(r["store_id"]) <= max_store):
                key = (int(r["store_id"]), r["sold_at"][:10])
                n, s = want.get(key, (0, 0))
                want[key] = (n + 1, s + int(r["total_idr"]))
    return want


def table(database):
    """What the learner's database holds, as {(store, day): (orders, revenue)}; None if there is no such table; 'duplicates' if a key is there twice."""
    import duckdb
    if not database.is_file():
        return None
    con = duckdb.connect(str(database), read_only=True)
    try:
        rows = con.execute("SELECT store_id, CAST(sale_date AS VARCHAR), orders, revenue_idr FROM daily_store_sales").fetchall()
    except duckdb.Error:
        return None
    finally:
        con.close()
    out = {(s, d[:10]): (n, int(r)) for s, d, n, r in rows}
    return out if len(out) == len(rows) else "duplicates"


def tree(folder):
    """A fingerprint of every file below a folder, to prove that nothing changed."""
    return {str(p.relative_to(folder)): hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(folder.rglob("*")) if p.is_file()} if folder.exists() else {}


def run(check, code, tmp, data):
    day1, day2 = data / "sales_2026-03-01.csv", data / "sales_2026-03-02.csv"
    home = tmp / "home"
    home.mkdir()

    def pipe(env, source, where=home):
        args = [sys.executable, str(code / "pipeline.py"), "--input", str(source), "--home", str(where)] + (["--env", env] if env else [])
        p = subprocess.run(args, capture_output=True, text=True, timeout=120, cwd=tmp)
        return p.returncode, (p.stderr or p.stdout).strip()[-250:]

    # rule 1: no default environment
    rc, _ = pipe(None, day1)
    check("rule 1: without --env it stops with exit code 2 and writes nothing", rc == 2 and not tree(home), f"exit code {rc}. A default is dangerous: one day somebody forgets --env")
    rc, _ = pipe("production", day1)
    check("rule 1: an unknown environment stops with exit code 2 and writes nothing", rc == 2 and not tree(home), f"exit code {rc}")

    try:
        config = json.loads((code / "config.json").read_text(encoding="utf-8"))
        ok = isinstance(config["dev"]["max_store_id"], int) and config["prod"]["max_store_id"] is None and config["dev"]["database"] != config["prod"]["database"]
    except (ValueError, KeyError, TypeError):
        ok = False
    if not check("rule 2: config.json has a small dev (stores 1 to 50) and a full prod, with different databases", ok and config["dev"]["max_store_id"] == 50,
                 "dev needs \"max_store_id\": 50, prod needs null"):
        return
    dev_db, prod_db = home / config["dev"]["database"], home / config["prod"]["database"]

    # rule 6 before anything was tested
    rc, _ = pipe("prod", day1)
    check("rule 6: prod is refused (exit code 4) while nothing has passed in dev, and nothing is written", rc == 4 and not tree(home), f"exit code {rc}")

    # rule 3 and 5: dev
    rc, err = pipe("dev", day1)
    if not check("a dev run works", rc == 0, f"exit code {rc}: {err}"):
        return
    check("rule 3: dev holds the right orders and revenue, for stores 1 to 50 only", table(dev_db) == expected(day1, 50), "compare one store by hand; rejected rows do not count")
    check("the dev run did not create or touch prod", not prod_db.exists(), f"{config['prod']['database']} exists after a dev run")
    want_fp = hashlib.sha256((code / "pipeline.py").read_bytes() + (code / "config.json").read_bytes()).hexdigest()
    ticket = home / "releases" / f"{want_fp}.json"
    try:
        body = json.loads(ticket.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        body = {}
    if not check("rule 5: the good dev run wrote releases/<fingerprint>.json with fingerprint and tested_input",
                 body.get("fingerprint") == want_fp and body.get("tested_input") == day1.name, "the fingerprint is the SHA-256 of the bytes of pipeline.py followed by config.json"):
        return

    # prod with the ticket
    dev_before = tree(dev_db.parent)
    rc, err = pipe("prod", day1)
    check("rule 6: with the ticket, prod runs", rc == 0, f"exit code {rc}: {err}")
    check("rule 3: prod holds the right orders and revenue for all 500 stores", table(prod_db) == expected(day1), "prod has no store limit (null)")
    check("the prod run did not touch dev", tree(dev_db.parent) == dev_before, "a run changes only its own environment")
    pipe("prod", day2)
    pipe("prod", day1)
    check("rule 3: a second day is added and a repeated day changes nothing", table(prod_db) == {**expected(day1), **expected(day2)},
          "delete the days of this file and insert them again, in one transaction; do not touch other days")

    # rule 4: a broken delivery. In prod it would be 5% bad; the bad rows are in stores above 50, so dev does not see them
    bad = tmp / "sales_broken.csv"
    lines = day1.read_text(encoding="utf-8").splitlines()
    for i in range(1, len(lines)):
        part = lines[i].split(",")
        if int(part[1]) > 50 and i % 18 == 0:
            lines[i] = ",".join(part[:3] + ["oops"])
    bad.write_text("\n".join(lines) + "\n", encoding="utf-8")
    before = tree(prod_db.parent)
    rc, _ = pipe("prod", bad)
    check("rule 4: prod refuses a delivery with too many bad rows (exit code 3) and stays exactly as it was", rc == 3 and tree(prod_db.parent) == before,
          f"exit code {rc}. Count the rejected rows before you open the database")
    for i in range(1, len(lines)):
        part = lines[i].split(",")
        if int(part[1]) <= 50 and i % 18 == 0:
            lines[i] = ",".join(part[:3] + ["-5000"])
    bad.write_text("\n".join(lines) + "\n", encoding="utf-8")
    fresh = tmp / "home2"
    fresh.mkdir()
    rc, _ = pipe("dev", bad, fresh)
    rc2, _ = pipe("prod", day1, fresh)
    check("rule 5: a refused dev run (exit code 3) writes no ticket, so prod stays closed (exit code 4)", rc == 3 and rc2 == 4, f"dev {rc}, prod {rc2}")

    # rule 6: any change needs a new dev run; first the config, then the code
    settings = json.loads((code / "config.json").read_text(encoding="utf-8"))
    settings["prod"]["database"] = "prod/sales_v2.duckdb"
    settings["prod"]["max_store_id"] = 400     # 100 stores are not open yet
    settings["dev"]["max_store_id"] = 20
    (code / "config.json").write_text(json.dumps(settings, indent=2), encoding="utf-8")
    rc, _ = pipe("prod", day1)
    check("rule 6: after a change in config.json, prod is refused until dev has passed again", rc == 4, f"exit code {rc}. The fingerprint must cover config.json")
    pipe("dev", day2)
    rc, _ = pipe("prod", day2)
    dev_table = table(dev_db)
    check("rule 2: the new settings are followed: new prod database, prod on stores 1 to 400, dev on 1 to 20",
          rc == 0 and table(home / "prod/sales_v2.duckdb") == expected(day2, 400) and isinstance(dev_table, dict)
          and {k: v for k, v in dev_table.items() if k[1] == "2026-03-02"} == expected(day2, 20),
          "the code must not know any path or limit by heart: read both from config.json")
    with open(code / "pipeline.py", "a", encoding="utf-8") as f:
        f.write("\n# one more line\n")
    rc, _ = pipe("prod", day1)
    check("rule 6: after a change in pipeline.py, prod is refused until dev has passed again", rc == 4, f"exit code {rc}")
