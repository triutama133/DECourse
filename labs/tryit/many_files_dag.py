"""The DAG of module 4.4, lesson 8. Run it with: python3 labs/tryit/many_files.py"""
import json
import os
from pathlib import Path

import pendulum
from airflow.sdk import dag, task

INBOX = Path(os.environ.get("MANY_FILES_INBOX", "inbox"))


@dag(dag_id="many_files", schedule="@daily", catchup=False,
     start_date=pendulum.datetime(2026, 3, 1, tz="UTC"))
def many_files():
    @task
    def list_files(ds=None):
        return sorted(str(p) for p in (INBOX / ds).glob("*.json"))      # paths only: small

    @task(max_active_tis_per_dagrun=4)                                  # at most 4 at the same time
    def load_file(path):
        return len(json.loads(Path(path).read_text(encoding="utf-8")))  # one task, one file

    @task(trigger_rule="none_failed")                                   # also runs when there was no file
    def report(counts):
        print("rows loaded:", sum(counts or []))

    report(load_file.expand(path=list_files()))


many_files()
