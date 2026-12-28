"""Module 2.6, lesson 15: a materialized view is a saved answer. How fast, how old, and who has to wait?

    export DATABASE_URL=postgresql://postgres:dev@localhost:5432/postgres
    python3 labs/tryit/saved_answers.py

It makes one table with 2 million sales in a schema of its own (saved_answers) and removes it at the end.
"""
import os
import threading
import time

import psycopg

URL = os.environ["DATABASE_URL"]
QUESTION = "SELECT sum(revenue_idr) FROM {} WHERE day = '2026-03-10'"


def connect():
    c = psycopg.connect(URL, autocommit=True)
    c.execute("SET search_path = saved_answers")
    return c


def ms(conn, sql):
    times = []
    for _ in range(5):
        start = time.perf_counter()
        answer = conn.execute(sql).fetchone()[0]
        times.append((time.perf_counter() - start) * 1000)
    return int(answer), sorted(times)[2]


db = connect()
db.execute("DROP SCHEMA IF EXISTS saved_answers CASCADE")
db.execute("CREATE SCHEMA saved_answers")
db.execute("""CREATE TABLE sales AS
    SELECT n AS sale_id, date '2026-01-01' + n % 100 AS day, n % 50 AS shop, 20000 + n % 7 * 5000 AS total_idr
    FROM generate_series(1, 2000000) AS n""")
db.execute("ANALYZE sales")

PER_DAY = "SELECT day, shop, count(*) AS sales, sum(total_idr) AS revenue_idr FROM sales GROUP BY day, shop"
db.execute(f"CREATE VIEW v_daily AS {PER_DAY}")
db.execute(f"CREATE MATERIALIZED VIEW mv_daily AS {PER_DAY}")

# 1. the same question to the view and to the saved answer
for name in ("v_daily", "mv_daily"):
    answer, took = ms(db, QUESTION.format(name))
    print(f"1. {name:<9} {answer:>12,}  {took:8.2f} ms")

# 2. a new sale arrives
db.execute("INSERT INTO sales VALUES (2000001, '2026-03-10', 7, 1000000)")
for name in ("v_daily", "mv_daily"):
    print(f"2. {name:<9} {ms(db, QUESTION.format(name))[0]:>12,}  after one new sale")

# 3. refresh: PostgreSQL calculates everything again
start = time.perf_counter()
db.execute("REFRESH MATERIALIZED VIEW mv_daily")
print(f"3. refresh   {ms(db, QUESTION.format('mv_daily'))[0]:>12,}  took {time.perf_counter() - start:.2f} s")


# 4. somebody opens the dashboard while the refresh is running
def reader_waits(refresh):
    other = connect()
    other.autocommit = False
    other.execute(refresh)                           # done, but not committed yet: the lock is still held
    threading.Timer(1.0, other.commit).start()
    start = time.perf_counter()
    db.execute(QUESTION.format("mv_daily")).fetchone()
    waited = time.perf_counter() - start
    time.sleep(1.1)
    other.close()
    return waited


print(f"4. REFRESH                reader waited {reader_waits('REFRESH MATERIALIZED VIEW mv_daily'):.1f} s")
try:
    db.execute("REFRESH MATERIALIZED VIEW CONCURRENTLY mv_daily")
except psycopg.Error as e:
    print("4. CONCURRENTLY says:    ", str(e).splitlines()[0])
db.execute("CREATE UNIQUE INDEX ON mv_daily (day, shop)")
print(f"4. REFRESH CONCURRENTLY   reader waited {reader_waits('REFRESH MATERIALIZED VIEW CONCURRENTLY mv_daily'):.1f} s")

# 5. your own small table: replace only the day that changed
db.execute("CREATE INDEX ON sales (day)")
db.execute("CREATE TABLE daily AS SELECT * FROM mv_daily")
db.execute("INSERT INTO sales VALUES (2000002, '2026-03-10', 7, 1000000)")
start = time.perf_counter()
with db.transaction():
    db.execute("DELETE FROM daily WHERE day = '2026-03-10'")
    db.execute(f"INSERT INTO daily {PER_DAY.replace('GROUP BY', chr(32) + 'WHERE day = %s GROUP BY')}", ("2026-03-10",))
took = time.perf_counter() - start
print(f"5. only one day {ms(db, QUESTION.format('daily'))[0]:>9,}  took {took:.3f} s")

db.execute("SET client_min_messages = warning")
db.execute("DROP SCHEMA saved_answers CASCADE")
db.close()
