#!/usr/bin/env python3
"""End-to-end test of the lab proof codes: scripts/prove.py (Python) -> app/js/proof.js (what the browser runs).

    python3 scripts/test_proof.py        (needs Node 18+ and network access once, to pip-install pytest into a temp venv)
    python3 scripts/test_proof.py 4.1    # one part: core, 4.1, 4.2, 4.3, 4.4 or 5.1 (each part uses its own temporary copy, so parts can run at the same time)

Runs real labs in a temporary copy of the repository, inside a real virtual environment, and checks that the app accepts honest
work and rejects: a copied reference solution, an untouched starter, edited tests, a damaged code, the wrong module,
and a missing venv for Lab 0.2.
"""
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
failures = 0
PARTS = ("core", "4.1", "4.2", "4.3", "4.4", "5.1")
wanted = sys.argv[1:] or list(PARTS)
if set(wanted) - set(PARTS):
    sys.exit(f"unknown part: {sorted(set(wanted) - set(PARTS))}; choose from {PARTS}")


def want(part):
    return part in wanted


def check(cond, msg):
    global failures
    print(("PASS " if cond else "FAIL ") + msg)
    failures += not cond


def sh(cmd, cwd=None, env=None):
    p = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, env=env)
    return p.returncode, p.stdout + p.stderr


def app_check(mod, code):
    _, out = sh(["node", str(ROOT / "scripts" / "proof_check.js"), mod, code])
    return json.loads(out.strip().splitlines()[-1])


def code_of(out):
    for line in out.splitlines():
        if line.strip().startswith("DF1:"):
            return line.strip()
    return None


def resign(code, index, value):
    """Change one field and recompute the checksum (simulates an honest run in another situation)."""
    f = code.split(":")[:8]
    f[index] = value
    return ":".join(f + [hashlib.sha256("|".join(f).encode()).hexdigest()[:6]])


tmp = Path(tempfile.mkdtemp(prefix="proof_test_"))
try:
    work = tmp / "repo"
    (work / "scripts").mkdir(parents=True)
    big = shutil.ignore_patterns("__pycache__", ".terraform", "*.tfstate*")
    shutil.copytree(ROOT / "labs", work / "labs",
                    ignore=lambda d, names: set(big(d, names)) | ({"data"} if Path(d).name == "mod-4-1" else set()))
    for name in ("prove.py", "check_writing.py"):      # check_writing.py: mission 5 of Module 5.1 uses it
        shutil.copy(ROOT / "scripts" / name, work / "scripts" / name)
    print("creating a virtual environment with pytest ...")
    sh([sys.executable, "-m", "venv", "--system-site-packages", str(tmp / "venv")])
    py = str(tmp / "venv" / ("Scripts" if os.name == "nt" else "bin") / "python")
    for sp in (tmp / "venv").glob("lib/python*/site-packages"):
        for parent_sp in Path(sys.prefix).glob("lib/python*/site-packages"):
            (sp / "parent_venv.pth").write_text(str(parent_sp) + "\n")
    rc, out = sh([py, "-m", "pip", "install", "-q", "pytest"])
    check(rc == 0 or sh([py, "-c", "import pytest"])[0] == 0, "pytest installed in the temporary venv")
    env = {k: v for k, v in os.environ.items() if k not in ("LAB_DIR", "VIRTUAL_ENV")}
    prove = lambda *a, e=env: sh([py, str(work / "scripts" / "prove.py"), *a], cwd=str(work), env=e)  # noqa: E731
    if want("core"):
        lab = work / "labs" / "mod-0-2"
        ref = (lab / "reference" / "pipeline.py").read_text(encoding="utf-8")

        rc, out = prove("mod-0-2")
        check(rc == 1 and code_of(out) is None, "Lab 0.2 starter: tests fail, no code is printed")
        rc, out = prove("mod-0-2", e={**env, "LAB_DIR": "reference"})
        check(rc == 2 and code_of(out) is None, "LAB_DIR (reference mode) is refused")

        (lab / "pipeline.py").write_text(ref, encoding="utf-8")
        rc, out = prove("mod-0-2")
        code = code_of(out)
        check(rc == 0 and code, "copied reference solution: tests pass and a code is printed")
        r = app_check("mod-0-2", code)
        check(not r["ok"] and r["reason"] == "copied", f"app rejects the copied reference solution ({r})")

        (lab / "pipeline.py").write_text(ref + "\n# my own notes\n", encoding="utf-8")
        rc, out = prove("mod-0-2")
        code = code_of(out)
        r = app_check("mod-0-2", code)
        check(rc == 0 and r["ok"] and r["info"]["venv"] == "v" and r["info"]["passed"] == 8, f"app accepts honest work run in a venv ({r})")
        check(not app_check("mod-0-2", code[:-1] + ("0" if code[-1] != "0" else "1"))["ok"], "app rejects a damaged code (checksum)")
        check(app_check("mod-0-2", code.replace("mod-0-2", "mod-1-2"))["reason"] in ("checksum", "module"), "app rejects a code edited to another module")
        check(app_check("mod-1-2", code)["reason"] == "module", "app rejects a code pasted into another module's page")
        check(app_check("mod-0-2", resign(code, 3, "n"))["reason"] == "venv", "Lab 0.2 rejects a run outside a venv")
        check(app_check("mod-0-2", resign(code, 3, "c"))["ok"], "a conda environment is accepted")

        # Lab 0.0 (the Python-from-zero lab): honest work accepted, copied reference rejected
        l0 = work / "labs" / "mod-0-0"
        ref0 = (l0 / "reference" / "basics.py").read_text(encoding="utf-8")
        ref0a = (l0 / "reference" / "practice.py").read_text(encoding="utf-8")  # Part A (plain code) and Part B (functions) are one lab
        (l0 / "basics.py").write_text(ref0, encoding="utf-8")
        (l0 / "practice.py").write_text(ref0a, encoding="utf-8")
        rc, out = prove("mod-0-0")
        check(rc == 0 and app_check("mod-0-0", code_of(out))["reason"] == "copied", "Lab 0.0: copied reference is rejected")
        (l0 / "basics.py").write_text(ref0 + "\n# my version\n", encoding="utf-8")
        (l0 / "practice.py").write_text(ref0a + "\n# my version\n", encoding="utf-8")
        rc, out = prove("mod-0-0")
        r = app_check("mod-0-0", code_of(out))
        check(rc == 0 and r["ok"] and r["info"]["passed"] == 46, f"Lab 0.0: honest work accepted ({r})")

        (lab / "test_lab.py").write_text((lab / "test_lab.py").read_text(encoding="utf-8") + "\n# weakened\n", encoding="utf-8")
        rc, out = prove("mod-0-2")
        r = app_check("mod-0-2", code_of(out))
        check(not r["ok"] and r["reason"] == "stale", f"app rejects a code from edited tests ({r})")

        # a check-style lab (SQL answers)
        sql = work / "labs" / "mod-0-3"
        refsql = (sql / "reference" / "answers.sql").read_text(encoding="utf-8")
        (sql / "answers.sql").write_text(refsql, encoding="utf-8")
        rc, out = prove("mod-0-3")
        check(rc == 0 and app_check("mod-0-3", code_of(out))["reason"] == "copied", "SQL lab: copied answers are rejected")
        (sql / "answers.sql").write_text(refsql + "\n-- own notes\n", encoding="utf-8")
        rc, out = prove("mod-0-3")
        check(rc == 0 and app_check("mod-0-3", code_of(out))["ok"], "SQL lab: honest answers are accepted")
        rc, out = prove("mod-0-1")
        check(rc != 0 and "workspace" in out, "Lab 0.1 asks for the workspace path")
        if shutil.which("bash") and shutil.which("git"):
            ws = tmp / "ws"
            sh(["bash", str(work / "labs" / "mod-0-1" / "reference" / "make_workspace.sh"), str(ws)])
            rc, out = prove("mod-0-1", str(ws))
            check(rc == 0 and app_check("mod-0-1", code_of(out))["reason"] == "copied", "Lab 0.1: the reference workspace is recognised as copied")
            (ws / "summarize.py").write_text((ws / "summarize.py").read_text(encoding="utf-8") + "\n# mine\n", encoding="utf-8")
            sh(["git", "-C", str(ws), "add", "-A"])
            sh(["git", "-C", str(ws), "-c", "user.email=t@t", "-c", "user.name=t", "commit", "-qm", "my notes on the summarize script"])
            rc, out = prove("mod-0-1", str(ws))
            check(rc == 0 and app_check("mod-0-1", code_of(out))["ok"], "Lab 0.1: an own workspace is accepted")

    # the capstone checkers need DuckDB and PyArrow in the temporary venv (installed once here, whichever capstone data is present)
    rc, out = sh([py, "-m", "pip", "install", "-q", "duckdb", "pyarrow"])
    has_duckdb = (rc == 0 or sh([py, "-c", "import duckdb, pyarrow"])[0] == 0)
    check(has_duckdb, "duckdb and pyarrow installed in the temporary venv (needed for the capstone checks)")

    # Capstone 4.1: a workspace-based lab whose checker runs the learner's pipeline (needs the 50 MB input data; skipped when it was not downloaded)
    data4 = ROOT / "labs" / "mod-4-1" / "data"
    if want("4.1") and has_duckdb and (data4 / "yellow_tripdata_2024-01.parquet").is_file() and (data4 / "taxi_zone_lookup.csv").is_file():
        (work / "labs" / "mod-4-1" / "data").symlink_to(data4, target_is_directory=True)
        cap = work / "labs" / "mod-4-1"
        ws4 = tmp / "taxi"
        ws4.mkdir()
        rc, out = sh([py, "-c", "import json, sys; sys.path.insert(0, 'labs/mod-4-1'); import check; print(json.dumps(check.truth()['profile']))"], cwd=str(work), env=env)
        (ws4 / "profile.json").write_text(out.strip().splitlines()[-1], encoding="utf-8")
        shutil.copy(cap / "starter" / "pipeline.py", ws4 / "pipeline.py")
        rc, out = prove("mod-4-1", str(ws4))
        check(rc == 1 and code_of(out) is None, "Capstone 4.1 starter: the checker fails, no code is printed")
        ref4 = (cap / "reference" / "pipeline.py").read_text(encoding="utf-8")
        (ws4 / "pipeline.py").write_text(ref4, encoding="utf-8")
        rc, out = prove("mod-4-1", str(ws4))
        check(rc == 0 and code_of(out) and app_check("mod-4-1", code_of(out))["reason"] == "copied", "Capstone 4.1: the copied reference pipeline is rejected")
        (ws4 / "pipeline.py").write_text(ref4 + "\n# my own pipeline notes\n", encoding="utf-8")
        rc, out = prove("mod-4-1", str(ws4))
        r = app_check("mod-4-1", code_of(out) or "")
        check(rc == 0 and r["ok"] and r["info"]["venv"] == "v", f"Capstone 4.1: honest work run in a venv is accepted ({r})")
    elif want("4.1"):
        print("SKIP Capstone 4.1 proof test: run  python3 labs/mod-4-1/fetch_data.py  first")

    # Capstone 4.2: Fault-tolerant incremental API ingestion & checkpointing
    data42 = ROOT / "labs" / "mod-4-2" / "data"
    if want("4.2") and has_duckdb and (data42 / "earthquakes_seed.json").is_file():
        cap2 = work / "labs" / "mod-4-2"
        ws42 = tmp / "seismic"
        ws42.mkdir()
        rc, out = sh([py, "-c", "import json, sys; sys.path.insert(0, 'labs/mod-4-2'); import check; print(json.dumps(check.truth()['profile']))"], cwd=str(work), env=env)
        (ws42 / "profile.json").write_text(out.strip().splitlines()[-1], encoding="utf-8")
        shutil.copy(cap2 / "starter" / "pipeline.py", ws42 / "pipeline.py")
        rc, out = prove("mod-4-2", str(ws42))
        check(rc == 1 and code_of(out) is None, "Capstone 4.2 starter: the checker fails, no code is printed")
        ref42 = (cap2 / "reference" / "pipeline.py").read_text(encoding="utf-8")
        (ws42 / "pipeline.py").write_text(ref42, encoding="utf-8")
        rc, out = prove("mod-4-2", str(ws42))
        check(rc == 0 and code_of(out) and app_check("mod-4-2", code_of(out))["reason"] == "copied", "Capstone 4.2: the copied reference pipeline is rejected")
        (ws42 / "pipeline.py").write_text(ref42 + "\n# my own pipeline notes\n", encoding="utf-8")
        rc, out = prove("mod-4-2", str(ws42))
        r = app_check("mod-4-2", code_of(out) or "")
        check(rc == 0 and r["ok"] and r["info"]["venv"] == "v", f"Capstone 4.2: honest work run in a venv is accepted ({r})")
    elif want("4.2"):
        print("SKIP Capstone 4.2 proof test: run  python3 labs/mod-4-2/fetch_data.py  first")

    # Capstone 4.3: Real-Time Event Streaming, Watermarks & Late Data Handling
    data43 = ROOT / "labs" / "mod-4-3" / "data"
    if want("4.3") and has_duckdb and (data43 / "events_seed.jsonl").is_file():
        cap3 = work / "labs" / "mod-4-3"
        ws43 = tmp / "fleet"
        ws43.mkdir()
        rc, out = sh([py, "-c", "import json, sys; sys.path.insert(0, 'labs/mod-4-3'); import check; print(json.dumps(check.truth()['profile']))"], cwd=str(work), env=env)
        (ws43 / "profile.json").write_text(out.strip().splitlines()[-1], encoding="utf-8")
        shutil.copy(cap3 / "starter" / "stream_processor.py", ws43 / "stream_processor.py")
        rc, out = prove("mod-4-3", str(ws43))
        check(rc == 1 and code_of(out) is None, "Capstone 4.3 starter: the checker fails, no code is printed")
        ref43 = (cap3 / "reference" / "stream_processor.py").read_text(encoding="utf-8")
        (ws43 / "stream_processor.py").write_text(ref43, encoding="utf-8")
        rc, out = prove("mod-4-3", str(ws43))
        check(rc == 0 and code_of(out) and app_check("mod-4-3", code_of(out))["reason"] == "copied", "Capstone 4.3: the copied reference stream processor is rejected")
        (ws43 / "stream_processor.py").write_text(ref43 + "\n# my own streaming processor notes\n", encoding="utf-8")
        rc, out = prove("mod-4-3", str(ws43))
        r = app_check("mod-4-3", code_of(out) or "")
        check(rc == 0 and r["ok"] and r["info"]["venv"] == "v", f"Capstone 4.3: honest work run in a venv is accepted ({r})")
    elif want("4.3"):
        print("SKIP Capstone 4.3 proof test: run  python3 labs/mod-4-3/fetch_data.py  first")

    # Optional missions 5.1: several files per mission in one workspace
    data51 = ROOT / "labs" / "mod-5-1" / "data"
    if want("5.1") and has_duckdb and data51.is_dir() and any(data51.glob("*.csv")):
        lab51 = work / "labs" / "mod-5-1"
        ws51 = tmp / "bigco"
        shutil.copytree(lab51 / "starter", ws51)
        rc, out = prove("mod-5-1", str(ws51))
        check(rc == 1 and code_of(out) is None, "Missions 5.1 starter: the checker fails, no code is printed")
        shutil.rmtree(ws51)
        shutil.copytree(lab51 / "reference", ws51)
        rc, out = prove("mod-5-1", str(ws51))
        check(rc == 0 and code_of(out) and app_check("mod-5-1", code_of(out))["reason"] == "copied", "Missions 5.1: the copied reference is rejected")
        for f in sorted(ws51.rglob("*.py")):
            f.write_text(f.read_text(encoding="utf-8") + "\n# my own notes\n", encoding="utf-8")
        rc, out = prove("mod-5-1", str(ws51))
        r = app_check("mod-5-1", code_of(out) or "")
        check(rc == 0 and r["ok"], f"Missions 5.1: honest work run in a venv is accepted ({r})")
    elif want("5.1"):
        print("SKIP Missions 5.1 proof test: run  python3 labs/mod-5-1/fetch_data.py  first")

    # Capstone 4.4: Apache Airflow (needs Airflow in the Python that runs this test; skipped otherwise because the install is large)
    import importlib.util
    data44 = ROOT / "labs" / "mod-4-4" / "data" / "inbox"
    in_venv = sys.prefix != getattr(sys, "base_prefix", sys.prefix)
    if want("4.4") and list(data44.glob("jobs_*.jsonl")) and importlib.util.find_spec("airflow") is not None and in_venv:
        prove = lambda *a, e=env: sh([sys.executable, str(work / "scripts" / "prove.py"), *a], cwd=str(work), env=e)  # noqa: E731 (Airflow lives in THIS venv)
        cap4 = work / "labs" / "mod-4-4"
        ws44 = tmp / "airflow-lab"
        ws44.mkdir()
        rc, out = sh([sys.executable, "-c", "import json, sys; sys.path.insert(0, 'labs/mod-4-4'); import check; print(json.dumps(check.profile_truth()))"], cwd=str(work), env=env)
        (ws44 / "profile.json").write_text(out.strip().splitlines()[-1], encoding="utf-8")
        shutil.copy(cap4 / "starter" / "jobs_pipeline.py", ws44 / "jobs_pipeline.py")
        rc, out = prove("mod-4-4", str(ws44))
        check(rc == 1 and code_of(out) is None, "Capstone 4.4 starter: the checker fails, no code is printed")
        ref44 = (cap4 / "reference" / "jobs_pipeline.py").read_text(encoding="utf-8")
        (ws44 / "jobs_pipeline.py").write_text(ref44, encoding="utf-8")
        rc, out = prove("mod-4-4", str(ws44))
        check(rc == 0 and code_of(out) and app_check("mod-4-4", code_of(out))["reason"] == "copied", "Capstone 4.4: the copied reference DAG is rejected")
        (ws44 / "jobs_pipeline.py").write_text(ref44 + "\n# my own DAG notes\n", encoding="utf-8")
        rc, out = prove("mod-4-4", str(ws44))
        r = app_check("mod-4-4", code_of(out) or "")
        check(rc == 0 and r["ok"] and r["info"]["venv"] == "v", f"Capstone 4.4: honest work run in a venv is accepted ({r})")
    elif want("4.4"):
        print("SKIP Capstone 4.4 proof test: run this test from a virtual environment that has Apache Airflow (see labs/mod-4-4/requirements.txt)")
finally:
    shutil.rmtree(tmp, ignore_errors=True)

print("\n" + ("all proof tests passed" if not failures else f"{failures} proof test(s) FAILED"))
sys.exit(1 if failures else 0)
