"""Module 1.3, lesson 13: two people sell the same coffee at the same time.

    export DATABASE_URL=postgresql://postgres:dev@localhost:5432/postgres
    python3 labs/tryit/two_people.py

It makes one small table (demo_stock) and removes it at the end. Read each part, predict its line, then run.
"""
import os
import threading
import time

import psycopg

URL = os.environ["DATABASE_URL"]


def reset():
    with psycopg.connect(URL, autocommit=True) as c:
        c.execute("DROP TABLE IF EXISTS demo_stock")
        c.execute("CREATE TABLE demo_stock (product text PRIMARY KEY, qty int NOT NULL)")
        c.execute("INSERT INTO demo_stock VALUES ('Gayo', 10), ('Toraja', 10)")


def qty(conn, product="Gayo", lock=""):
    return conn.execute(f"SELECT qty FROM demo_stock WHERE product = %s {lock}", (product,)).fetchone()[0]


def now(product="Gayo"):
    with psycopg.connect(URL) as c:
        return qty(c, product)


ani, budi = psycopg.connect(URL), psycopg.connect(URL)   # two people = two connections

# 1. both read, both calculate in Python, both write
reset()
a, b = qty(ani), qty(budi)
ani.execute("UPDATE demo_stock SET qty = %s WHERE product = 'Gayo'", (a - 1,))
ani.commit()
budi.execute("UPDATE demo_stock SET qty = %s WHERE product = 'Gayo'", (b - 1,))
budi.commit()
print("1. read, then write:   stock", now())

# 2. the database does the calculation
reset()
for person in (ani, budi):
    person.execute("UPDATE demo_stock SET qty = qty - 1 WHERE product = 'Gayo'")
    person.commit()
print("2. qty = qty - 1:      stock", now())

# 3. Ani locks the row while she thinks; Budi has to wait
reset()
qty(ani, lock="FOR UPDATE")
result = {}


def budi_sells():
    start = time.perf_counter()
    seen = qty(budi, lock="FOR UPDATE")          # waits here until Ani commits
    result["waited"], result["seen"] = time.perf_counter() - start, seen
    budi.execute("UPDATE demo_stock SET qty = %s WHERE product = 'Gayo'", (seen - 1,))
    budi.commit()


thread = threading.Thread(target=budi_sells)
thread.start()
time.sleep(1)                                    # Ani thinks for one second
ani.execute("UPDATE demo_stock SET qty = 9 WHERE product = 'Gayo'")
ani.commit()
thread.join()
print(f"3. FOR UPDATE:         Budi waited {result['waited']:.1f} s and saw {result['seen']}, stock {now()}")

# 4. each holds one row and wants the other one: a deadlock
reset()
ani.execute("UPDATE demo_stock SET qty = qty - 1 WHERE product = 'Gayo'")
budi.execute("UPDATE demo_stock SET qty = qty - 1 WHERE product = 'Toraja'")


def second_row(name, person, product):
    try:
        person.execute("UPDATE demo_stock SET qty = qty - 1 WHERE product = %s", (product,))
        person.commit()
        result[name] = "ok"
    except psycopg.errors.DeadlockDetected:
        person.rollback()
        result[name] = "deadlock detected"


thread = threading.Thread(target=second_row, args=("budi", budi, "Gayo"))
thread.start()
time.sleep(0.2)
second_row("ani", ani, "Toraja")
thread.join()
print("4. crossed locks:     ", sorted([result["ani"], result["budi"]]), "stock", now("Gayo"), "and", now("Toraja"))

# 5. two reads inside one transaction
for level in ("READ COMMITTED", "REPEATABLE READ"):
    reset()
    ani.execute(f"SET TRANSACTION ISOLATION LEVEL {level}")
    first = ani.execute("SELECT sum(qty) FROM demo_stock").fetchone()[0]
    budi.execute("UPDATE demo_stock SET qty = 0 WHERE product = 'Gayo'")
    budi.commit()
    second = ani.execute("SELECT sum(qty) FROM demo_stock").fetchone()[0]
    ani.commit()
    print(f"5. {level + ':':<20}first read {first}, second read {second}")

ani.close()
budi.close()
with psycopg.connect(URL, autocommit=True) as c:
    c.execute("DROP TABLE demo_stock")
