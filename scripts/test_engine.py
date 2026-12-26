"""Tests for the tier 1 engine: registry, findings, gate, run_tool, config v2, and check.py end to end.

Run with the toolchain venv plus pytest:
    python3 scripts/toolchain.py install
    <cache>/venv/bin/python -m pip install pytest      # or any venv with pytest and PyYAML
    <cache>/venv/bin/python -m pytest scripts/ -q
The end-to-end tests at the bottom install the pinned tools on first use (network) and need git.
"""
import datetime as dt
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
import engine  # noqa: E402
import gate  # noqa: E402
import project_config  # noqa: E402
import run_tool  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
REG = engine.load_registry()
TODAY = dt.date(2026, 12, 5)


# ---------- registry consistency (design §6.2 self-test) ----------

def rules_md_codes() -> set:
    text = (ROOT / "docs" / "rules.md").read_text(encoding="utf-8")
    return set(re.findall(r"^### ([A-Z]{3}-\d{3}) .+\nScan: (?:CI \+ AI|CI|AI)$", text, re.M))


def test_every_rule_in_rules_md_is_a_conventions_rule_in_the_registry():
    md = rules_md_codes()
    assert md, "no rule headings found in docs/rules.md"
    assert len(md) == len(re.findall(r"^### [A-Z]{3}-\d{3} ", (ROOT / "docs" / "rules.md").read_text(encoding="utf-8"), re.M)), \
        "every rule heading in docs/rules.md must be followed by a 'Scan: CI | AI | CI + AI' line"
    wrong = sorted(c for c in md if c not in REG.rules or REG.rules[c].policy != "conventions")
    assert wrong == [], f"in docs/rules.md but not a conventions rule in rules/registry.yaml: {wrong}"


def test_every_conventions_code_in_the_registry_has_a_rules_md_heading():
    md = rules_md_codes()
    extra = [c for c, r in REG.rules.items() if r.policy == "conventions" and c not in md]
    assert extra == []


def test_rules_md_carries_no_groups():
    text = (ROOT / "docs" / "rules.md").read_text(encoding="utf-8")
    assert not re.search(r"\bGroup [123]\b", text), "groups live only in rules/registry.yaml"


def test_engine_codes_are_group_1():
    assert all(r.group == 1 for r in REG.rules.values() if r.policy == "engine")
    assert "ENG-001" in REG.rules


def spectral_rule_table() -> list:
    out = subprocess.run(["node", "-e", "import('./spectral/rules.mjs').then(m => console.log(JSON.stringify(m.RULE_TABLE)))"],
                         cwd=ROOT, capture_output=True, text=True, check=True).stdout
    return json.loads(out)


@pytest.mark.skipif(shutil.which("node") is None, reason="needs node")
def test_spectral_rules_map_to_registry_with_matching_severity():
    severity = {1: "error", 2: "warn", 3: "info"}
    problems = []
    for r in spectral_rule_table():
        code = REG.map_tool_id("spectral", r["id"])
        if code is None:
            problems.append(f"{r['id']} missing from tool_ids.spectral")
        elif severity[REG.rules[code].group] != r["severity"]:
            problems.append(f"{r['id']}: Spectral severity {r['severity']}, registry Group {REG.rules[code].group}")
    assert problems == []


def test_structure_ruleset_results_are_all_gen_001():
    cfg = yaml.safe_load((ROOT / "spectral" / "oas-structure.yaml").read_text())
    on = [name for name, level in cfg["rules"].items() if level not in ("off", False)]  # PyYAML reads off as False
    assert {name: REG.map_tool_id("spectral", name) for name in on} == {name: "GEN-001" for name in on}


def test_canary_expected_codes_are_registered():
    codes = {l.split("#")[0].strip() for l in (ROOT / "examples" / "bad.expected-rules.txt").read_text().splitlines()} - {""}
    assert codes and codes <= set(REG.rules)


# ---------- target grammar ----------

@pytest.mark.parametrize("target,prefix,ok", [
    ("api:paths./v1/orders.get", "api:paths./v1/orders", True),
    ("api:paths./v1/orders/{order_id}.get", "api:paths./v1/orders", True),
    ("api:paths./v1/orders-archive.get", "api:paths./v1/orders", False),
    ("admin:paths./v1/orders.get", "api:paths./v1/orders", False),
    ("api:paths./v1/orders.get", "api:", True),
    ("src:services/orders/handler.ts", "src:services/orders/", True),
    ("QIZ-ACT-012", "QIZ-ACT-012", True),
    ("api:paths./v1/orders.get", "", False),
])
def test_target_matches(target, prefix, ok):
    assert engine.target_matches(target, prefix) is ok


# ---------- gate verdicts (§6.3) ----------

def f(rule, target="api:paths./v1/orders.get"):
    return engine.finding(rule, "t", rule.lower(), "api", target, "api/openapi.yaml:1:1", "m")


def book(tmp_path, entries, registry=None):
    p = tmp_path / "waivers.yaml"
    p.write_text(yaml.safe_dump({"waivers": entries}))
    return gate.load_waivers(p, registry or REG, TODAY)


WVR = {"id": "WVR-1", "rule": "url-007", "target": "api:paths./v1/orders", "reason": "r",
       "compensating": "manual review of each call", "approved_by": "lead", "created": "2026-12-01",
       "expires": "2026-12-10"}


def test_group1_fails_group3_is_info():
    v = gate.judge([f("DAT-005"), f("URL-008")], REG, [], TODAY)
    assert [x["status"] for x in v] == ["fail", "info"]


def test_group2_needs_matching_waiver(tmp_path):
    entries, problems = book(tmp_path, [WVR])
    assert problems == []
    v = gate.judge([f("URL-007"), f("URL-007", "admin:paths./v1/orders.get"), f("COL-005")], REG, entries, TODAY)
    assert [x["status"] for x in v] == ["exempted", "fail", "fail"]


def test_expired_waiver_fails(tmp_path):
    entries, _ = book(tmp_path, [{**WVR, "created": "2026-11-01", "expires": "2026-11-10"}])
    v = gate.judge([f("URL-007")], REG, entries, TODAY)
    assert v[0]["status"] == "fail" and "expired" in v[0]["note"]


@pytest.mark.parametrize("entry,msg", [
    ({**WVR, "rule": "DAT-005"}, "only Group 2"),
    ({**WVR, "target": "paths./v1/orders"}, "prefix"),
    ({**WVR, "rule": "ENG-001"}, "never be waived"),
    ({k: v for k, v in WVR.items() if k != "compensating"}, "missing field"),
    ({**WVR, "expires": "2026-12-20"}, "at most 14 days"),
    ({**WVR, "expires": "2026-11-25"}, "before created"),
])
def test_bad_waivers_are_config_errors(tmp_path, entry, msg):
    entries, problems = book(tmp_path, [entry])
    assert entries == [] and msg in problems[0]


def test_one_waiver_book_serves_both_tiers(tmp_path):
    reg = engine.Registry({**REG.rules, "API-16": engine.Rule("API-16", 2, "framework", "x")}, REG.tool_ids)
    w = {**WVR, "id": "WVR-2", "rule": "API-16", "target": "src:services/orders/"}
    entries, problems = book(tmp_path, [WVR, w], reg)
    assert problems == []
    v = gate.judge([f("API-16", "src:services/orders/client.ts"), f("URL-007")], reg, entries, TODAY)
    assert [x["status"] for x in v] == ["exempted", "exempted"]


def test_old_exception_register_is_refused(tmp_path):
    p = tmp_path / "exceptions.yaml"
    assert gate.legacy_exceptions(p) == []
    p.write_text(yaml.safe_dump({"exceptions": []}))
    assert gate.legacy_exceptions(p) == []
    p.write_text(yaml.safe_dump({"exceptions": [{"id": "EXC-1"}]}))
    assert "no longer read" in gate.legacy_exceptions(p)[0]


def test_engine_and_unknown_codes_are_engine_errors():
    v = gate.judge([f("ENG-001"), f("ZZZ-999")], REG, {}, TODAY)
    assert all(x["status"] == "fail" and x["engine_error"] for x in v)


def write_run(d: Path, stages, partial=False):
    d.mkdir(parents=True, exist_ok=True)
    (d / "_run.json").write_text(json.dumps({"standards_version": (ROOT / "VERSION").read_text().strip(),
                                             "stages": stages, "partial": partial}))
    for s in stages:
        (d / f"{s}.jsonl").write_text("")


def cfg(**kw):
    c, _ = project_config.load_full(None)
    return {**c, **kw}


def test_gate_exit_codes(tmp_path):
    d = tmp_path / "findings"
    write_run(d, ["base.preflight", "base.spec"])
    assert gate.evaluate(tmp_path, cfg(), d, TODAY)["exit_code"] == 0
    (d / "framework.tests.jsonl").write_text(json.dumps(f("STS-003")) + "\n")
    assert gate.evaluate(tmp_path, cfg(), d, TODAY)["exit_code"] == 1
    (d / "framework.tests.jsonl").write_text("not json\n")
    assert gate.evaluate(tmp_path, cfg(), d, TODAY)["exit_code"] == 2


def test_gate_required_stage_missing(tmp_path):
    d = tmp_path / "findings"
    write_run(d, ["base.preflight"])
    res = gate.evaluate(tmp_path, cfg(required_stages=["base.coverage"]), d, TODAY)
    assert res["exit_code"] == 2 and any("--coverage" in p for p in res["problems"])
    write_run(d, ["base.preflight"], partial=True)
    assert gate.evaluate(tmp_path, cfg(required_stages=["base.coverage"]), d, TODAY)["exit_code"] == 0


def test_gate_without_run_file_is_an_error(tmp_path):
    (tmp_path / "findings").mkdir()
    assert gate.evaluate(tmp_path, cfg(), tmp_path / "findings", TODAY)["exit_code"] == 2


# ---------- run_tool (§7) ----------

def py(code):
    return [sys.executable, "-c", code]


def test_run_tool_fail_closed(tmp_path):
    assert run_tool.run("t", py("print('[1]')"), valid_exits={0}) == (0, [1])
    assert run_tool.run("t", py("pass"), valid_exits={0}) == (0, [])
    with pytest.raises(run_tool.ToolFailure, match="exited 3"):
        run_tool.run("t", py("import sys; sys.exit(3)"), valid_exits={0, 1})
    with pytest.raises(run_tool.ToolFailure, match="empty output"):
        run_tool.run("t", py("import sys; sys.exit(1)"), valid_exits={0, 1})
    with pytest.raises(run_tool.ToolFailure, match="not JSON"):
        run_tool.run("t", py("print('oops')"), valid_exits={0})
    with pytest.raises(run_tool.ToolFailure, match="no output file"):
        run_tool.run("t", py("pass"), valid_exits={0}, output=tmp_path / "out.json")
    with pytest.raises(run_tool.ToolFailure, match="cannot start"):
        run_tool.run("t", ["/nonexistent/tool"], valid_exits={0})


# ---------- config version 2 ----------

def load_cfg(tmp_path, text):
    p = tmp_path / "cfg.yaml"
    p.write_text(text)
    return project_config.load_full(p)[0]


def test_config_v2_defaults_and_specs(tmp_path):
    c = load_cfg(tmp_path, "version: 2\nstandards_version: v1.1.0\nspecs:\n  - {name: public, path: api/p.yaml}\n")
    assert c["specs"][0]["name"] == "public" and c["paths"]["exceptions"] == "api/exceptions.yaml"
    assert c["base_branch"] == "main" and c["required_stages"] == []


@pytest.mark.parametrize("text,msg", [
    ("version: 2\n", "standards_version"),
    ("version: 2\nstandards_version: v1.1.0\nspecz: []\n", "unknown key"),
    ("version: 2\nstandards_version: v1.1.0\nspecs: [{name: a, path: x}, {name: a, path: y}]\n", "used twice"),
    ("version: 2\nstandards_version: v1.1.0\nrequired_stages: [coverage]\n", "required_stages"),
    ("version: 2\nstandards_version: v1.1.0\npaths: {catalogue: x}\n", "unknown key(s) in paths"),
    ("version: 2\nstandards_version: v1.1.0\nservice: {routes: x}\n", "unknown key(s) in service"),
])
def test_config_v2_rejects(tmp_path, text, msg):
    with pytest.raises(project_config.ConfigError, match=re.escape(msg)):
        load_cfg(tmp_path, text)


def test_config_v1_still_loads(tmp_path):
    c = load_cfg(tmp_path, "version: 1\ntenancy: single\n")
    assert c["version"] == 1 and c["standards_version"] is None and c["tenancy"] == "single"


# ---------- check.py end to end (design §12, phase 1 verification) ----------

VERSION = (ROOT / "VERSION").read_text().strip()


def sh(cwd, *cmd):
    subprocess.run(cmd, cwd=cwd, check=True, capture_output=True)


def check(root, *args):
    env = {**os.environ}
    env.pop("API_STANDARDS_VENV", None)
    p = subprocess.run([sys.executable, str(ROOT / "scripts" / "check.py"), "--format", "json", *args], cwd=root,
                       capture_output=True, text=True, env=env)
    try:
        return p.returncode, json.loads(p.stdout) if p.stdout.strip() else None, p.stderr
    except json.JSONDecodeError:
        return p.returncode, None, p.stdout + p.stderr


@pytest.fixture
def service(tmp_path):
    """A git repo with a correct spec, committed on main."""
    if shutil.which("git") is None or shutil.which("node") is None:
        pytest.skip("needs git and node")
    root = tmp_path / "svc"
    (root / "api").mkdir(parents=True)
    (root / "errors").mkdir()
    spec = (ROOT / "examples" / "orders.openapi.yaml").read_text().replace("../schemas/v1/common.yaml", "./common.yaml")
    (root / "api" / "openapi.yaml").write_text(spec)
    shutil.copy(ROOT / "docs" / "catalog.example.yaml", root / "errors" / "catalog.yaml")
    (root / "api-standards.config.yaml").write_text(f"version: 2\nstandards_version: {VERSION}\nstandards_repo: acme/api-standards\n")
    subprocess.run([sys.executable, str(ROOT / "scripts" / "sync_copies.py"), "--write", "--repo", "acme/api-standards",
                    "--ref", VERSION, "--root", str(root)], check=True, capture_output=True)
    (root / ".gitignore").write_text("findings/\n")
    sh(root, "git", "init", "-q", "-b", "main")
    sh(root, "git", "add", "-A")
    sh(root, "git", "-c", "user.email=t@t", "-c", "user.name=t", "commit", "-qm", "init")
    return root


def test_check_correct_spec_passes(service):
    code, res, err = check(service)
    assert code == 0, (res, err)
    assert set(res["stages"]) == {"base.preflight", "base.spec", "base.copies", "base.catalog", "framework.breaking"}


def change_a_breaking_field(service):
    """`note` was always in the order that clients read; now it may be missing: a response property became optional."""
    spec = service / "api" / "openapi.yaml"
    text = spec.read_text()
    old = "total_amount, note, created_at"
    assert old in text
    spec.write_text(text.replace(old, "total_amount, created_at"))


def test_check_a_breaking_change_fails_with_api_11(service):
    change_a_breaking_field(service)
    code, res, err = check(service, "--stage", "breaking")
    assert code == 1, (res, err)
    api11 = [x for x in res["findings"] if x["rule"] == "API-11"]
    assert api11 and all(x["group"] == 1 and x["status"] == "fail" for x in api11)
    assert res["stages"] == ["base.preflight", "framework.breaking"]


def test_check_no_merge_base_is_not_run_and_exit_2_when_the_stage_is_required(service):
    shutil.rmtree(service / ".git")
    code, res, err = check(service, "--stage", "breaking")
    assert code == 0 and "framework.breaking" not in res["stages"], (res, err)
    assert any("NOT RUN" in n and "merge base" in n for n in res["notes"])
    cfg = service / "api-standards.config.yaml"
    cfg.write_text(cfg.read_text() + "required_stages: [framework.breaking]\n")
    code, res, err = check(service)
    assert code == 2, (res, err)
    assert any("framework.breaking" in p and "NOT RUN" in p for p in res["problems"])


def test_check_bad_spec_fails_with_codes_and_groups(service):
    spec = service / "api" / "openapi.yaml"
    text = spec.read_text()
    idem = '        - $ref: "./common.yaml#/components/parameters/IdempotencyKey"\n'
    if_match = '        - $ref: "./common.yaml#/components/parameters/IfMatch"\n'
    assert idem in text and if_match in text
    text = text.replace(idem, "", 1)  # a critical write without Idempotency-Key: HDR-004, Group 1
    text = text.replace(if_match, "", 1)  # a versioned resource whose PATCH takes no If-Match: HDR-005, Group 1
    assert "name: created_at_from" in text
    text = text.replace("name: created_at_from", "name: created_at_start", 1)  # a range without _from: COL-005, Group 2
    text = text.replace("x-error-codes: [ORDER_ALREADY_SHIPPED]", "x-error-codes: [ORDER_ALREADY_SHIPPED, ORDER_LOCKED]")
    spec.write_text(text)
    code, res, err = check(service)
    assert code == 1, (res, err)
    by_rule = {(x["rule"], x["group"]) for x in res["findings"]}
    assert {("HDR-004", 1), ("HDR-005", 1), ("COL-005", 2), ("ERR-002", 1)} <= by_rule
    # an approved waiver lets the Group 2 finding through; Group 1 still fails
    today = dt.date.today()
    (service / "standards").mkdir()
    (service / "standards" / "waivers.yaml").write_text(yaml.safe_dump({"waivers": [{
        "id": "WVR-1", "rule": "COL-005", "target": "api:paths.", "reason": "the old range name stays one sprint for the mobile app",
        "compensating": "the new created_at_from is served too and the app release is tracked", "approved_by": "lead",
        "created": today.isoformat(), "expires": (today + dt.timedelta(days=14)).isoformat()}]}))
    code, res, _ = check(service)
    assert code == 1 and res["counts"]["2"]["fail"] == 0 and res["counts"]["2"]["exempted"] > 0
    # an entry left in the old exception register is a configuration error
    (service / "api" / "exceptions.yaml").write_text(yaml.safe_dump({"exceptions": [{"id": "EXC-1"}]}))
    code, res, _ = check(service)
    assert code == 2 and any("no longer read" in p for p in res["problems"])


def fake_service(faults=()):
    import resolve_spec
    import runtime_canary

    spec = ROOT / "examples" / "orders.openapi.yaml"
    resolve_spec._cache.clear()
    return runtime_canary.FakeService(resolve_spec.resolve(resolve_spec.load(spec), spec), faults)


def test_check_runtime_stage_passes_a_correct_service(service):
    with fake_service() as url:
        code, res, err = check(service, "--runtime-url", url)
    assert code == 0, (res, err)
    assert "base.runtime" in res["stages"]
    assert any("base.runtime (api):" in n for n in res["notes"])


def test_check_runtime_stage_fails_a_faulty_service_with_group_1(service):
    with fake_service(["positional", "trace-id"]) as url:
        code, res, err = check(service, "--runtime-url", url)
    assert code == 1, (res, err)
    by_rule = {(x["rule"], x["group"], x["status"]) for x in res["findings"]}
    assert {("RES-006", 1, "fail"), ("ERR-005", 1, "fail")} <= by_rule
    assert not any(x["rule"] == "ENG-001" for x in res["findings"])


def test_check_starts_and_stops_the_service_with_start_command(service):
    import socket

    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    cmd = f"{sys.executable} {ROOT / 'scripts' / 'runtime_canary.py'} {ROOT / 'examples' / 'orders.openapi.yaml'} {port} leak"
    cfg = service / "api-standards.config.yaml"
    cfg.write_text(cfg.read_text() + f"runtime:\n  base_url: http://127.0.0.1:{port}\n  start_command: {json.dumps(cmd)}\n")
    code, res, err = check(service)
    assert code == 1, (res, err)
    assert {x["rule"] for x in res["findings"]} == {"ERR-004"}
    with pytest.raises(OSError):   # stopped after the stage
        socket.create_connection(("127.0.0.1", port), timeout=1).close()


def test_check_runs_an_api_with_login_refresh_and_logout_with_both_credentials(service, monkeypatch):
    """HDR-003 from end to end: the real command, a started service that answers 401 to a wrong credential, and a spec
    with cookie-only, bearer-only and token-issuing operations."""
    import socket

    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    sample = ROOT / "examples" / "auth.openapi.yaml"
    (service / "api" / "openapi.yaml").write_text(sample.read_text().replace("../schemas/v1/common.yaml", "./common.yaml"))
    # this test is about HDR-003, not API-11: the auth sample is the base the working tree is compared with
    sh(service, "git", "add", "-A")
    sh(service, "git", "-c", "user.email=t@t", "-c", "user.name=t", "commit", "-qm", "the auth sample")
    cfg = service / "api-standards.config.yaml"
    base = cfg.read_text()

    def run(*faults):
        cmd = " ".join([sys.executable, str(ROOT / "scripts" / "runtime_canary.py"), str(sample), str(port), *faults])
        cfg.write_text(base + f"runtime:\n  base_url: http://127.0.0.1:{port}\n  start_command: {json.dumps(cmd)}\n")
        return check(service)
    monkeypatch.setenv("API_STANDARDS_SESSION_COOKIE", "__Host-session=secret-cookie")
    monkeypatch.setenv("API_STANDARDS_BEARER_TOKEN", "secret-token")
    code, res, err = run()
    assert code == 0, (res, err)
    assert "secret-" not in json.dumps(res)
    code, res, err = run("both-credentials", "cache")
    assert code == 1, (res, err)
    assert {x["rule"] for x in res["findings"] if x["status"] == "fail"} == {"HDR-003", "HDR-006"}
    # without the bearer token half of the API is out of reach: exit 2, never a pass
    start = f"API_STANDARDS_BEARER_TOKEN=secret-token {sys.executable} " \
            f"{ROOT / 'scripts' / 'runtime_canary.py'} {sample} {port}"
    monkeypatch.delenv("API_STANDARDS_BEARER_TOKEN")
    cfg.write_text(base + f"runtime:\n  base_url: http://127.0.0.1:{port}\n  start_command: {json.dumps(start)}\n")
    code, res, err = check(service)
    assert code == 2, (res, err)
    assert any("accept only the bearer scheme" in n for n in res["notes"])


def test_probe_command_runs_while_the_started_service_is_up_and_leaves_the_gate_alone(service, tmp_path):
    import socket

    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    cmd = f"{sys.executable} {ROOT / 'scripts' / 'runtime_canary.py'} {ROOT / 'examples' / 'orders.openapi.yaml'} {port} leak"
    probe = tmp_path / "probe.py"
    probe.write_text(
        "import json, os, urllib.request, urllib.error\n"
        "base = os.environ['API_STANDARDS_BASE_URL']\n"
        "try:\n    st = urllib.request.urlopen(base + '/v1/orders', timeout=5).status\n"
        "except urllib.error.HTTPError as e:\n    st = e.code\n"
        "res = [{'rule': 'STS-002', 'kind': 'fail', 'where': 'GET /v1/orders', 'detail': str(st), 'xid': 0}]\n"
        "json.dump({'version': 1, 'meta': {'title': 't', 'origin': os.environ['API_STANDARDS_ORIGIN']}, 'log': [], "
        "'results': res}, open(os.environ['API_STANDARDS_PROBE_OUT'], 'w'))\n"
        "raise SystemExit(3)\n")
    cfg = service / "api-standards.config.yaml"
    cfg.write_text(cfg.read_text() + f"runtime:\n  base_url: http://127.0.0.1:{port}\n  start_command: {json.dumps(cmd)}\n"
                   f"  probe_command: {json.dumps(f'{sys.executable} {probe}')}\n")
    out = tmp_path / "out" / "probe-result.json"
    code, res, err = check(service, "--probe-out", str(out))
    assert code == 1, (res, err)
    assert {x["rule"] for x in res["findings"]} == {"ERR-004"}      # the probe's failure is not a finding
    got = json.loads(out.read_text())
    assert got["results"][0]["detail"].isdigit()                     # it reached the service before it was stopped
    status = json.loads((out.parent / "probe-run.json").read_text())
    assert status["exit"] == 3 and status["written"] is True
    code, res, _ = check(service)                                    # without --probe-out (CI) the probes do not run
    assert code == 1 and not (service / "probe-run.json").exists()


def test_check_required_runtime_stage_without_an_instance_is_exit_2(service):
    cfg = service / "api-standards.config.yaml"
    cfg.write_text(cfg.read_text() + "required_stages: [base.runtime]\n")
    code, res, _ = check(service)
    assert code == 2 and any("base.runtime" in p for p in res["problems"])
    code, res, _ = check(service, "--runtime-url", "http://127.0.0.1:9")
    assert code == 2 and any(x["rule"] == "ENG-001" and "cannot connect" in x["message"] for x in res["findings"])


def test_check_broken_tool_is_exit_2(service, tmp_path):
    """A Spectral that crashes (exit 7, outside {0, 1}) must give ENG-001 and exit 2, never a pass."""
    import toolchain

    toolchain.ensure_all()
    real = toolchain.cache_dir()
    fake_base = tmp_path / "cache"
    fake = fake_base / real.name
    fake.mkdir(parents=True)
    for name in ("venv",):
        (fake / name).symlink_to(real / name)
    pkg = fake / "spectral" / "node_modules" / "@stoplight" / "spectral-cli"
    pkg.mkdir(parents=True)
    shutil.copy(real / "spectral" / "node_modules" / "@stoplight" / "spectral-cli" / "package.json", pkg / "package.json")
    (fake / "spectral" / ".ok").write_text("ok\n")
    bin_ = fake / "spectral" / "node_modules" / ".bin" / "spectral"
    bin_.parent.mkdir(parents=True)
    bin_.write_text("#!/bin/sh\necho 'panic: boom' >&2\nexit 7\n")
    bin_.chmod(0o755)
    env = {**os.environ, "API_STANDARDS_CACHE": str(fake_base)}
    env.pop("API_STANDARDS_VENV", None)
    p = subprocess.run([sys.executable, str(ROOT / "scripts" / "check.py"), "--format", "json", "--stage", "spec"],
                       cwd=service, capture_output=True, text=True, env=env)
    assert p.returncode == 2, p.stdout + p.stderr
    res = json.loads(p.stdout)
    assert any(x["rule"] == "ENG-001" and "exited 7" in x["message"] for x in res["findings"])


def test_check_unresolvable_base_branch_is_exit_2(service):
    cfg = service / "api-standards.config.yaml"
    cfg.write_text(cfg.read_text() + "base_branch: develop\n")
    code, res, err = check(service)
    assert code == 2, (res, err)
    assert [x for x in res["findings"] if x["rule"] == "ENG-001" and "develop" in x["message"]]


def test_check_version_mismatch_is_exit_2(service):
    cfg = service / "api-standards.config.yaml"
    cfg.write_text(cfg.read_text().replace(VERSION, "v0.0.1"))
    code, _, err = check(service)
    assert code == 2 and "version mismatch" in err


def test_check_any_spec_without_config(tmp_path):
    if shutil.which("node") is None:
        pytest.skip("needs node")
    draft = tmp_path / "draft.yaml"
    shutil.copy(ROOT / "examples" / "bad.openapi.yaml", draft)
    code, res, err = check(tmp_path, "--spec", str(draft), "--stage", "spec")
    assert code == 1, (res, err)
    assert res["partial"] and {"GEN-001", "DAT-005"} <= {x["rule"] for x in res["findings"]}
    assert all(x["target"].startswith("draft:") for x in res["findings"] if x["rule"] != "ENG-001")


# ---------- VERSION matches the release tag (design §8.1) ----------

def test_version_file_format_and_example_config():
    version = (ROOT / "VERSION").read_text().strip()
    assert re.fullmatch(r"v\d+\.\d+\.\d+", version), f"VERSION must look like v1.2.0, got {version!r}"
    example = yaml.safe_load((ROOT / "docs" / "api-standards.config.example.yaml").read_text())
    assert example["standards_version"] == version, "docs/api-standards.config.example.yaml must use the current VERSION"


def release_tags() -> list[str]:
    """Tags this checkout is being released as: RELEASE_TAG (set by the release job), else the v* tags on HEAD."""
    if os.environ.get("RELEASE_TAG"):
        return [os.environ["RELEASE_TAG"]]
    if shutil.which("git") is None:
        return []
    p = subprocess.run(["git", "-C", str(ROOT), "tag", "--points-at", "HEAD", "--list", "v*"], capture_output=True, text=True)
    return p.stdout.split() if p.returncode == 0 else []


def test_version_matches_release_tag():
    tags = release_tags()
    if not tags:
        pytest.skip("not a release: no RELEASE_TAG and no v* tag on HEAD")
    version = (ROOT / "VERSION").read_text().strip()
    assert tags == [version], f"releasing as {tags}, but VERSION says {version}: bump VERSION in the same commit"


def test_waiver_template_is_a_valid_book():
    entries, problems = gate.load_waivers(ROOT / "docs" / "waivers.example.yaml", REG, TODAY)
    assert problems == [] and len(entries) == 1


def test_framework_codes_are_only_the_criteria_tier_1_does_not_own():
    framework = {c for c, r in REG.rules.items() if r.policy == "framework"}
    assert all(re.fullmatch(r"API-\d{2}", c) for c in framework)
    # owned by a tier 1 rule (docs/design.md, section 5): one violation must not give two findings with two groups
    owned_by_tier_1 = {"API-10", "API-13", "API-19", "API-24", "API-25", "API-27", "API-28", "API-29", "API-30", "API-31"}
    assert framework.isdisjoint(owned_by_tier_1)
    assert len(framework | owned_by_tier_1) == 32


@pytest.mark.parametrize("days, accepted", [(0, True), (1, True), (2, False)])
def test_a_waiver_dated_at_most_one_day_ahead_is_accepted(tmp_path, days, accepted):
    """A waiver is dated where the approver lives, so a date ahead of UTC by one day is accepted. Its 14 days count
    from `created`, because a later date would be in force now and for as long as it is away."""
    day = dt.timedelta(days=1)
    created = TODAY + days * day
    entries, problems = book(tmp_path, [{**WVR, "created": created.isoformat(), "expires": (created + 14 * day).isoformat()}])
    if accepted:
        assert problems == [] and len(entries) == 1
    else:
        assert entries == [] and "more than one day after today" in problems[0]


def not_run_notes(res):
    return sorted(n.split(":")[0] + (" ERR-002" if "ERR-002" in n else "") for n in res["notes"] if "NOT RUN" in n)


def test_a_pass_says_what_it_did_not_run(service):
    code, res, err = check(service)
    assert code == 0, err
    assert not_run_notes(res) == ["base.catalog ERR-002", "base.coverage", "base.runtime"]
    spec = service / "api" / "openapi.yaml"
    spec.write_text("".join(line for line in spec.read_text().splitlines(True) if "x-error-codes" not in line))
    code, res, err = check(service)
    assert code == 0, err
    assert any("ERR-002 checked no error code" in n for n in res["notes"])


def test_nothing_is_called_not_run_when_it_ran(service):
    (service / "routes.py").write_text("import json\nprint(json.dumps([{'method': 'GET', 'path': '/v1/orders'}]))\n")
    (service / "codes.py").write_text("import json\nprint(json.dumps([{'code': 'NOT_FOUND', 'location': 'a.py:1'}]))\n")
    cfg = service / "api-standards.config.yaml"
    cfg.write_text(cfg.read_text() + "service:\n  routes_command: python3 routes.py\n  error_codes_command: python3 codes.py\n")
    code, res, err = check(service)
    assert res is not None, err
    assert not_run_notes(res) == ["base.runtime"]


def test_a_partial_run_announces_itself_once(service):
    code, res, err = check(service, "--stage", "spec")
    assert code == 0 and res["partial"], err
    assert not_run_notes(res) == []


# ---------- the limits of a waiver, one day on each side ----------

DAY = dt.timedelta(days=1)


def dated(created, expires):
    return {**WVR, "created": created.isoformat(), "expires": expires.isoformat()}


@pytest.mark.parametrize("expires, status", [(TODAY - DAY, "fail"), (TODAY, "exempted"), (TODAY + DAY, "exempted")])
def test_a_waiver_holds_through_the_day_it_expires(tmp_path, expires, status):
    entries, problems = book(tmp_path, [dated(TODAY - 5 * DAY, expires)])
    assert problems == []
    assert gate.judge([f("URL-007")], REG, entries, TODAY)[0]["status"] == status


@pytest.mark.parametrize("days, accepted", [(14, True), (15, False)])
def test_a_waiver_lasts_fourteen_days_and_not_fifteen(tmp_path, days, accepted):
    entries, problems = book(tmp_path, [dated(TODAY, TODAY + days * DAY)])
    assert (len(entries), len(problems)) == ((1, 0) if accepted else (0, 1))


@pytest.mark.parametrize("field", ["id", "rule", "target", "reason", "compensating", "approved_by", "created", "expires"])
@pytest.mark.parametrize("empty", ["absent", "empty"])
def test_every_field_of_a_waiver_is_required(tmp_path, field, empty):
    entry = dict(WVR)
    if empty == "absent":
        del entry[field]
    else:
        entry[field] = ""
    entries, problems = book(tmp_path, [entry])
    assert entries == [] and f"missing field(s) {field}" in problems[0]


def test_findings_of_an_earlier_run_are_not_judged_again(service):
    (service / "findings").mkdir()
    old = engine.finding("DAT-005", "t", "dat-005", "api", "api:paths", "api/openapi.yaml:1:1", "left over")
    engine.write_findings(service / "findings" / "base.old.jsonl", [old])
    code, res, err = check(service, "--stage", "spec")
    assert code == 0, (res, err)
    assert not (service / "findings" / "base.old.jsonl").exists()
