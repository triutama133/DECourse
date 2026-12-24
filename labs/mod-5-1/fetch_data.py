#!/usr/bin/env python3
"""Generate (and verify) the data of the KopiKu missions in labs/mod-5-1/data/.

    python3 labs/mod-5-1/fetch_data.py

The data is SYNTHETIC: a generator with a fixed random seed plays three days of sales in 500 stores. A SHA-256 of all files is checked, so
every learner and the automated tests work on identical bytes. Standard library only.
"""
import hashlib
import random
import sys
from datetime import date, datetime, timedelta
from pathlib import Path

DATA = Path(__file__).resolve().parent / "data"
EXPECTED_SHA256 = "460f92562a434ee3cf55bf1833fe31c766c5bf0094a193fb4e605153c29274d8"
FIRST_DAY = date(2026, 3, 1)
DAYS = 3
STORES = 500


def generate():
    """{file name: text}. One file per day; about one row in 250 has a total that nobody can use."""
    rng = random.Random(500)
    out = {}
    sale_id = 1
    for d in range(DAYS):
        day = FIRST_DAY + timedelta(days=d)
        lines = ["sale_id,store_id,sold_at,total_idr"]
        for store in range(1, STORES + 1):
            for _ in range(rng.randint(20, 60)):
                at = datetime(day.year, day.month, day.day, 7) + timedelta(seconds=rng.randrange(14 * 3600))
                total = str(rng.randrange(18, 240) * 1000)
                if rng.random() < 0.004:
                    total = rng.choice(["", "-15000", "n/a"])
                lines.append(f"{sale_id},{store},{at.isoformat()},{total}")
                sale_id += 1
        out[f"sales_{day}.csv"] = "\n".join(lines) + "\n"
    return out


def main():
    files = generate()
    sha = hashlib.sha256("".join(name + "\n" + files[name] for name in sorted(files)).encode()).hexdigest()
    if sha != EXPECTED_SHA256:
        print(f"The generated data differs from the expected data ({sha[:12]}...). Nothing was written.", file=sys.stderr)
        return 1
    DATA.mkdir(parents=True, exist_ok=True)
    for name, text in files.items():
        (DATA / name).write_text(text, encoding="utf-8", newline="\n")
        print(f"ok  {name}  {text.count(chr(10)) - 1} sales")
    print(f"wrote {len(files)} files into {DATA}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
