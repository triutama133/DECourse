"""Runs the old and the new world of mission 4 through the meter and writes the bill. Used by check_m4.py and cost.py."""
import csv

from m4_data import OLD, QUERIES, RUNS, SCALE, USD_PER_TB_MONTH, fill, usd
from m4_meter import measured

KEPT = ["dashboard", "stores", "finance", "support"]


def read_schedule(path):
    """{query: runs per day} from schedule.csv, or a text that says what is wrong."""
    try:
        with open(path, newline="", encoding="utf-8") as f:
            plan = {r["query"].strip(): float(r["runs_per_day"]) for r in csv.DictReader(f)}
    except (KeyError, ValueError, TypeError, AttributeError) as e:
        return f"schedule.csv cannot be read ({type(e).__name__}: {e}); it needs the columns query,runs_per_day and a number in each line"
    if sorted(plan) != sorted(QUERIES) or min(plan.values()) < 0:
        return f"schedule.csv needs one line for each of {', '.join(QUERIES)}, with a number of 0 or more"
    return plan


def old_bytes(raw, today, customer=4711):
    return {q: measured(fill(OLD[q], f"meter://{raw}", today=today, customer=customer))[1] for q in QUERIES}


def run_layout(sql, raw, out):
    """The nightly job. Returns the bytes that it read. Paths inside {out} are written directly."""
    return measured(fill(sql, f"meter://{raw}", out))[1]


def folder_bytes(out):
    return sum(p.stat().st_size for p in out.rglob("*") if p.is_file())


def month(per_run, plan):
    """{query: dollars in 30 days}"""
    return {q: usd(per_run.get(q, 0)) * plan[q] * 30 for q in plan}


def storage(bytes_here):
    return bytes_here * SCALE / 1e12 * USD_PER_TB_MONTH


def table(old, new, layout_usd, storage_old, storage_new):
    """The bill as text, and both totals."""
    lines = [f"{'':18}{'today':>12}{'new':>12}   (dollars in 30 days)"]
    for q in QUERIES:
        lines.append(f"{q:18}{old[q]:>12,.2f}{new.get(q, 0):>12,.2f}")
    lines.append(f"{'nightly layout':18}{0:>12,.2f}{layout_usd:>12,.2f}")
    lines.append(f"{'storage':18}{storage_old:>12,.2f}{storage_new:>12,.2f}")
    a, b = sum(old.values()) + storage_old, sum(new.values()) + layout_usd + storage_new
    lines.append(f"{'TOTAL':18}{a:>12,.2f}{b:>12,.2f}   = {b / a:.1%} of today")
    return "\n".join(lines), a, b


def full_bill(old_per_run, new_per_run, plan, layout_bytes, raw, out):
    kept = raw.stat().st_size
    return table(month(old_per_run, RUNS), month(new_per_run, plan), usd(layout_bytes) * 30, storage(kept), storage(kept + folder_bytes(out)))
