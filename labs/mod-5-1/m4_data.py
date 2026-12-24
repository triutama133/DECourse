"""The data and the price list of mission 4. Everything is invented.

The practice table is a scale model: 1 MB on your disk stands for 10 GB at KopiKu. So your laptop can show a bill of a large company.
"""
from datetime import date, datetime, timedelta
from pathlib import Path

LAB = Path(__file__).resolve().parent
QUERIES = ["dashboard", "stores", "finance", "support", "campaign"]
RUNS = {"dashboard": 96, "stores": 24, "finance": 24, "support": 200, "campaign": 24}      # runs per day, today
OLD = {q: (LAB / "m4_queries" / f"{q}.sql").read_text(encoding="utf-8") for q in QUERIES}
# what the reader of each query really sees on the screen
SHOWN = {"support": "sale_id, sold_at, store_id, total_idr"}
SCALE = 10_000                # 1 MB here = 10 GB at KopiKu
USD_PER_TB = 6.0              # reading
USD_PER_TB_MONTH = 20.0       # storage
FIRST_DAY = date(2026, 1, 1)


def usd(bytes_here):
    return bytes_here * SCALE / 1e12 * USD_PER_TB


def make_raw(path, days=90, per_day=3500, seed=0):
    """One big Parquet file, in the order in which 500 stores happen to send their sales: no useful order at all."""
    import duckdb
    con = duckdb.connect()
    n = days * per_day
    con.execute(f"""
        COPY (
            WITH r AS (SELECT i, (i * 1103515245 + {12345 + seed}) % 2147483648 AS a, (i * 69069 + {987 + seed}) % 1073741827 AS b FROM range({n}) AS t(i))
            SELECT i + 1 AS sale_id, (a // 7 % 500 + 1)::INTEGER AS store_id, (b // 3 % 9000 + 1)::INTEGER AS customer_id,
                   TIMESTAMP '{FIRST_DAY} 07:00:00' + to_days((a % {days})::INTEGER) + to_seconds(b % 50400) AS sold_at,
                   ['cash', 'qris', 'card'][(b % 3 + 1)::INTEGER] AS payment, ((a // 11 % 220 + 18) * 1000)::BIGINT AS total_idr,
                   md5((a + i)::VARCHAR) || md5((b + i)::VARCHAR) AS receipt_text
            FROM r ORDER BY i
        ) TO '{path}' (FORMAT parquet)""")
    con.close()
    return FIRST_DAY + timedelta(days=days - 1)


def fill(sql, raw, out="", today=None, customer=4711):
    return sql.replace("{raw}", str(raw)).replace("{out}", str(out)).replace("{today}", str(today)).replace("{customer}", str(customer))


def shown(query, raw, today, customer):
    """The right answer of a query: the old query, without the columns that nobody sees."""
    import duckdb
    sql = fill(OLD[query], raw, today=today, customer=customer).rstrip().rstrip(";")
    if query in SHOWN:
        sql = f"SELECT {SHOWN[query]} FROM ({sql}) ORDER BY sold_at, sale_id"
    return duckdb.connect().execute(sql).fetchall()


def make_log(con, seed_bytes):
    """runs(query, ran_at, bytes_read): March, and views(query, viewed_by, viewed_at): the last six months. bytes_read is at KopiKu's scale."""
    con.execute("CREATE TABLE runs (query VARCHAR, ran_at TIMESTAMP, bytes_read BIGINT)")
    con.execute("CREATE TABLE views (query VARCHAR, viewed_by VARCHAR, viewed_at TIMESTAMP)")
    for q, per_day in RUNS.items():
        con.execute("INSERT INTO runs SELECT ?, TIMESTAMP '2026-03-01' + to_seconds(CAST(i * (86400 // ?) AS BIGINT)), ? FROM range(30 * ?) AS t(i)", [q, per_day, int(seed_bytes[q]) * SCALE, per_day])
    seen = {"dashboard": [(d, h) for d in range(0, 181) for h in (8, 13, 17)], "stores": [(d, 9) for d in range(0, 181)], "finance": [(d, 10) for d in (28, 59, 89, 120, 151)],
            "support": [(d, h) for d in range(0, 181) for h in range(8, 20)], "campaign": [(d, 11) for d in (140, 150, 171)]}      # days before 31 March
    for q, when in seen.items():
        con.executemany("INSERT INTO views VALUES (?, ?, ?)", [(q, "team " + q, datetime(2026, 3, 31, h) - timedelta(days=d)) for d, h in when])
