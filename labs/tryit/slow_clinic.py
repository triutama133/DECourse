"""Module 1.3, lesson 15: the clinic for slow queries. Five patients, real PostgreSQL plans.

    export DATABASE_URL=postgresql://postgres:dev@localhost:5432/postgres
    python3 labs/tryit/slow_clinic.py                 # who is in the waiting room?
    python3 labs/tryit/slow_clinic.py 1               # the query of patient 1 and its plan
    python3 labs/tryit/slow_clinic.py 1 "ANALYZE"     # try a cure: any SQL command, or a rewritten SELECT
    python3 labs/tryit/slow_clinic.py --clean         # remove everything

A cure is tried and then rolled back, so you can never break a patient. Everything lives in the schema "clinic".
"""
import os
import re
import sys

import psycopg

PATIENTS = {
    1: ("The search box: find one customer by e-mail.",
        "SELECT customer_id, email FROM customers WHERE lower(email) = 'user777@example.com'"),
    2: ("The morning report: revenue of yesterday's import, per city.",
        "SELECT c.city, sum(i.total_idr) AS revenue_idr FROM imported i JOIN customers c ON c.customer_id = i.customer_id "
        "WHERE i.batch = 2 GROUP BY c.city ORDER BY c.city"),
    3: ("The export: all orders, the biggest first.",
        "SELECT order_id, note, total_idr FROM orders ORDER BY total_idr DESC, order_id"),
    4: ("The customer list with the date of the last order.",
        "SELECT c.customer_id, (SELECT max(o.ordered_at) FROM orders o WHERE o.customer_id = c.customer_id) AS last_order "
        "FROM customers c WHERE c.customer_id <= 60 ORDER BY c.customer_id"),
    5: ("The web shop: page 15,001 of the order list, 20 per page.",
        "SELECT order_id, total_idr FROM orders ORDER BY order_id LIMIT 20 OFFSET 300000"),
}

SETUP = """
CREATE SCHEMA clinic;
SET search_path = clinic;
CREATE TABLE customers AS
    SELECT n AS customer_id, 'User' || n || '@Example.com' AS email,
           (ARRAY['Bandung','Jakarta','Medan','Surabaya'])[1 + n % 4] AS city
    FROM generate_series(1, 200000) AS n;
ALTER TABLE customers ADD PRIMARY KEY (customer_id);
CREATE INDEX ON customers (email);
CREATE TABLE orders AS
    SELECT n AS order_id, 1 + n::bigint * 7919 % 200000 AS customer_id, timestamp '2026-01-01' + n * interval '20 seconds' AS ordered_at,
           10000 + n::bigint * 7919 % 990 * 1000 AS total_idr, repeat('x', 60) AS note
    FROM generate_series(1, 400000) AS n;
ALTER TABLE orders ADD PRIMARY KEY (order_id);
CREATE TABLE imported (batch int, customer_id int, total_idr int) WITH (autovacuum_enabled = false);
INSERT INTO imported SELECT 1, n, 50000 FROM generate_series(1, 100000) AS n;
CREATE INDEX ON imported (batch);
ANALYZE customers; ANALYZE orders; ANALYZE imported;
INSERT INTO imported SELECT 2, 1 + n % 200000, 50000 FROM generate_series(1, 300000) AS n;
"""


def plan(db, sql):
    return [r[0] for r in db.execute("EXPLAIN (ANALYZE, BUFFERS) " + sql)]


def seconds(lines):
    return next(float(l.split()[2]) for l in lines if l.startswith("Execution Time"))


def main(args):
    db = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
    db.execute("SET client_min_messages = warning")
    if args == ["--clean"]:
        db.execute("DROP SCHEMA IF EXISTS clinic CASCADE")
        return print("The clinic is empty again.")
    if not db.execute("SELECT to_regclass('clinic.imported')").fetchone()[0]:
        print("Building the clinic (a few seconds, only the first time) ...")
        with db.transaction():
            db.execute(SETUP)
        db.execute("VACUUM clinic.customers, clinic.orders")
    db.execute("SET search_path = clinic")
    db.execute("SET max_parallel_workers_per_gather = 0")      # one worker: the plans are easier to read
    db.execute("SET jit = off")
    if not args:
        for n, (story, _) in PATIENTS.items():
            print(f"{n}. {story}")
        return print("\nLook at one: python3 labs/tryit/slow_clinic.py 1")

    story, sql = PATIENTS[int(args[0])]
    before = plan(db, sql)
    if len(args) == 1:
        return print(f"{story}\n\n{sql}\n\n" + "\n".join(before))

    cure = args[1].strip().rstrip(";")
    rewritten = re.match(r"(?i)(select|with)\b", cure)
    with db.transaction() as tx:
        try:
            if not rewritten:
                db.execute(cure)
            after = plan(db, cure if rewritten else sql)
            same = not rewritten or db.execute(cure).fetchall() == db.execute(sql).fetchall()
        except psycopg.Error as e:
            sys.exit(f"PostgreSQL says: {str(e).splitlines()[0]}")
        raise psycopg.Rollback(tx)
    print("\n".join(after))
    print(f"\nbefore {seconds(before):.1f} ms, after {seconds(after):.1f} ms. Same answer: {'yes' if same else 'NO'}")


if __name__ == "__main__":
    main(sys.argv[1:])
