"""score.py must not reward a report that names everything, and must say when it could not read one."""
import json
import subprocess
import sys
from pathlib import Path

import yaml

import score

HERE = Path(__file__).resolve().parent
KEY = yaml.safe_load((HERE / "keys" / "billing-fastapi.yaml").read_text(encoding="utf-8"))
CODES = sorted({r for bug in KEY["bugs"] for r in bug["rules"]})
ENDPOINTS = sorted({e for bug in KEY["bugs"] for e in bug["endpoints"] if score.EP_RE.match(e)} | set(KEY["clean_endpoints"]))
HEAD = "## Violations\n\n| rule | file:line | endpoint | finding |\n|---|---|---|---|\n"


def scored(tmp_path, rows):
    report = tmp_path / "billing-fastapi-A-1.md"
    report.write_text(HEAD + "".join(f"| {a} | {b} | {c} | x |\n" for a, b, c in rows), encoding="utf-8")
    return score.score(report, KEY)


def test_a_row_that_names_every_code_scores_nothing(tmp_path):
    r = scored(tmp_path, [(", ".join(CODES), "", e) for e in ENDPOINTS])
    assert r["hits"] == [] and r["precision"] == 0 and r["too_many_codes"] == len(ENDPOINTS)


def test_one_code_a_row_over_every_endpoint_shows_as_imprecise(tmp_path):
    r = scored(tmp_path, [(code, "", e) for code in CODES for e in ENDPOINTS])
    assert r["precision"] < 0.5 and r["on_clean_endpoints"] > 0


def test_a_correct_finding_is_precise(tmp_path):
    r = scored(tmp_path, [("URL-006", "app/routers/invoices.py:47", "GET /invoices/")])
    assert r["hits"] == ["B10"] and r["precision"] == 1 and r["on_clean_endpoints"] == 0 and r["too_many_codes"] == 0


def run(runs):
    return subprocess.run([sys.executable, str(HERE / "score.py"), str(runs)], capture_output=True, text=True)


def test_a_report_without_the_table_is_an_error(tmp_path):
    (tmp_path / "billing-fastapi-A-1.md").write_text("# Review\n\nRES-006 everywhere.\n", encoding="utf-8")
    p = run(tmp_path)
    assert p.returncode == 2 and "no \"## Violations\" table" in p.stdout + p.stderr


def test_a_report_that_found_nothing_is_not_an_error(tmp_path):
    (tmp_path / "billing-fastapi-A-1.md").write_text(HEAD, encoding="utf-8")
    p = run(tmp_path)
    assert p.returncode == 0 and "hits 0/" in p.stdout, p.stdout + p.stderr


def test_no_report_at_all_is_an_error(tmp_path):
    assert run(tmp_path).returncode == 2


def test_the_saved_reports_still_score_as_published(tmp_path):
    out = tmp_path / "out.json"
    p = subprocess.run([sys.executable, str(HERE / "score.py"), "--json", str(out)], capture_output=True, text=True)
    assert p.returncode == 0, p.stdout + p.stderr
    results = json.loads(out.read_text())
    assert len(results) == 12 and all(not r["missed"] and not r["too_many_codes"] for r in results.values())
