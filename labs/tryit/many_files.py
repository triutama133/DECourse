"""Module 4.4, lesson 8: one Airflow task per file, when nobody knows how many files will come.

    source ~/airflow-lab/venv/bin/activate
    python3 labs/tryit/many_files.py

It runs the DAG in many_files_dag.py for four days. The inbox and Airflow's own files are made in a temporary
folder and removed at the end. Read the DAG, predict the four days, then run.
"""
import contextlib
import json
import logging
import os
import shutil
import sqlite3
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(tempfile.mkdtemp(prefix="many-files-"))
INBOX, DAGS, HOME = ROOT / "inbox", ROOT / "dags", ROOT / "airflow"
os.environ.update(AIRFLOW_HOME=str(HOME), AIRFLOW__CORE__DAGS_FOLDER=str(DAGS), AIRFLOW__CORE__LOAD_EXAMPLES="False",
                  AIRFLOW__LOGGING__LOGGING_LEVEL="ERROR", PYTHONWARNINGS="ignore", MANY_FILES_INBOX=str(INBOX))

# what the shops send: 3 files, then 5, then none, then 4 of which one is broken
DELIVERIES = {"2026-03-01": 3, "2026-03-02": 5, "2026-03-03": 0, "2026-03-04": 4}


def make_inbox():
    for day, shops in DELIVERIES.items():
        (INBOX / day).mkdir(parents=True)
        for shop in range(1, shops + 1):
            rows = [{"shop": shop, "total_idr": 25000 * n} for n in range(1, shop + 2)]
            (INBOX / day / f"shop_{shop}.json").write_text(json.dumps(rows), encoding="utf-8")
    (INBOX / "2026-03-04" / "shop_2.json").write_text("[{broken", encoding="utf-8")


def show(day, run):
    with contextlib.closing(sqlite3.connect(HOME / "airflow.db")) as db:
        states = db.execute("SELECT task_id, map_index, state FROM task_instance WHERE run_id = ? ORDER BY map_index",
                            (run.run_id,)).fetchall()
    print(f"\n{day}: {DELIVERIES[day]} files, the run ends as {run.state.value}")
    for task_id in ("list_files", "load_file", "report"):
        print(f"  {task_id:<11}", ", ".join(f"[{i}] {s}" if i >= 0 else s for t, i, s in states if t == task_id))


def main():
    make_inbox()
    DAGS.mkdir()
    shutil.copy(Path(__file__).with_name("many_files_dag.py"), DAGS)
    subprocess.run([sys.executable, "-m", "airflow", "db", "migrate"], check=True, capture_output=True)
    from airflow.models.dagbag import DagBag
    import pendulum
    logging.disable(logging.CRITICAL)
    dag = DagBag(dag_folder=str(DAGS), include_examples=False).get_dag("many_files")
    quiet = open(os.devnull, "w")                        # Airflow writes a lot; stays open for its logger
    for day in DELIVERIES:
        with contextlib.redirect_stdout(quiet), contextlib.redirect_stderr(quiet):
            run = dag.test(logical_date=pendulum.parse(day))
        show(day, run)


if __name__ == "__main__":
    try:
        main()
    finally:
        shutil.rmtree(ROOT, ignore_errors=True)
