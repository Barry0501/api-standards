"""Project rules: a service's own rule book, added to the conventions (docs/design.md, section 11).

Run: python3 -m pytest scripts/test_project_rules.py -q
"""
import datetime as dt
import json
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

sys.path.insert(0, str(Path(__file__).resolve().parent))
import engine  # noqa: E402
import gate  # noqa: E402
import project_config  # noqa: E402
import report  # noqa: E402
import sync_copies  # noqa: E402
from test_engine import VERSION, check, service, sh  # noqa: E402,F401  (service is a fixture)

ROOT = Path(__file__).resolve().parent.parent
TODAY = dt.date(2026, 12, 11)
DIR = "standards/project"
DOC = f"{DIR}/rules.md"
PR = {"prefix": "ACM", "dir": DIR, "doc": f"{DIR}/rules.md", "registry": f"{DIR}/registry.yaml",
      "spectral_ruleset": f"{DIR}/spectral.yaml", "sample": f"{DIR}/sample.openapi.yaml",
      "bad_sample": f"{DIR}/bad.openapi.yaml", "bad_expected": f"{DIR}/bad.expected-rules.txt", "checks": []}
NO_SPECTRAL = {"spectral_ruleset": None, "sample": None, "bad_sample": None, "bad_expected": None}
CONFIG_BLOCK = (f"project_rules:\n  prefix: ACM\n  dir: {DIR}\n  doc: {DIR}/rules.md\n  registry: {DIR}/registry.yaml\n"
                f"  spectral_ruleset: {DIR}/spectral.yaml\n  sample: {DIR}/sample.openapi.yaml\n"
                f"  bad_sample: {DIR}/bad.openapi.yaml\n  bad_expected: {DIR}/bad.expected-rules.txt\n")


def template(name: str) -> str:
    return (ROOT / "docs" / name).read_text()


def write_book(root: Path, registry: str | None = None, doc: str | None = None, ruleset: str | None = None,
               expected: str | None = None):
    d = root / DIR
    d.mkdir(parents=True, exist_ok=True)
    (d / "rules.md").write_text(doc or template("project-rules.example.md"))
    (d / "registry.yaml").write_text(registry or template("project-registry.example.yaml"))
    (d / "spectral.yaml").write_text(ruleset or template("project.spectral.example.yaml"))
    (d / "bad.expected-rules.txt").write_text(expected if expected is not None else
                                               template("project-bad.expected-rules.example.txt"))
    for name in ("sample.openapi.yaml", "bad.openapi.yaml"):
        if not (d / name).exists():
            (d / name).write_text("openapi: 3.1.0\n")


def cfg_with(pr=None, **kw):
    c, _ = project_config.load_full(None)
    return {**c, "project_rules": {**PR, **(pr or {})} if pr is not False else None, **kw}


# ---------- config ----------

def load_cfg(tmp_path, extra: str):
    p = tmp_path / "cfg.yaml"
    p.write_text(f"version: 2\nstandards_version: {VERSION}\n" + extra)
    return project_config.load_full(p)[0]


def test_config_project_rules_adds_required_stages_and_protects_the_dir(tmp_path):
    c = load_cfg(tmp_path, CONFIG_BLOCK + "  checks: [{stage: project.lint, command: ./lint, rules: [ACM-003], "
                                          f"files: [{DIR}/lint]}}]\n")
    assert c["required_stages"] == ["project.lint", "project.spec"]
    assert project_config.project_files(c) == [f"{DIR}/"]


def test_config_paths_are_normalised(tmp_path):
    c = load_cfg(tmp_path, "project_rules: {prefix: ACM, dir: ./standards//project/, doc: standards/project/./r.md, "
                           "registry: standards/project/g.yaml}\n")
    assert c["project_rules"]["dir"] == DIR and c["project_rules"]["doc"] == f"{DIR}/r.md"


def test_config_without_project_rules_is_unchanged(tmp_path):
    c = load_cfg(tmp_path, "")
    assert c["project_rules"] is None and c["required_stages"] == [] and project_config.project_files(c) == []


B = f"prefix: ACM, dir: {DIR}, doc: {DIR}/d.md, registry: {DIR}/r.yaml"


@pytest.mark.parametrize("extra,msg", [
    (f"project_rules: {{prefix: URL, dir: {DIR}, doc: {DIR}/d, registry: {DIR}/r}}\n", "used by api-standards"),
    (f"project_rules: {{prefix: acme, dir: {DIR}, doc: {DIR}/d, registry: {DIR}/r}}\n", "three capital letters"),
    (f"project_rules: {{prefix: ACM, dir: {DIR}, registry: {DIR}/r}}\n", "project_rules.doc is required"),
    (f"project_rules: {{prefix: ACM, doc: {DIR}/d, registry: {DIR}/r}}\n", "project_rules.dir is required"),
    (f"project_rules: {{prefix: ACM, dir: {DIR}, doc: standards/d.md, registry: {DIR}/r}}\n", "must be inside project_rules.dir"),
    (f"project_rules: {{prefix: ACM, dir: {DIR}, doc: {DIR}/../d.md, registry: {DIR}/r}}\n", "must not use .."),
    (f"project_rules: {{prefix: ACM, dir: /etc, doc: /etc/d, registry: /etc/r}}\n", "relative to the service root"),
    (f"project_rules: {{{B}, spectral_ruleset: {DIR}/s.yaml}}\n", "go together"),
    (f"project_rules: {{{B}, spectral_ruleset: {DIR}/s.yaml, sample: {DIR}/x, bad_sample: {DIR}/y}}\n",
     "missing: bad_expected"),
    (f"project_rules: {{{B}, spectral_ruleset: {DIR}/s.mjs, sample: {DIR}/x, bad_sample: {DIR}/y, bad_expected: {DIR}/z}}\n",
     "must be YAML or JSON"),
    (f"project_rules: {{{B}, overrides: x}}\n", "unknown key(s) in project_rules"),
    (f"project_rules: {{{B}, checks: [{{stage: project.spec, command: x, rules: [ACM-001]}}]}}\n", "not project.spec"),
    (f"project_rules: {{{B}, checks: [{{stage: base.lint, command: x, rules: [ACM-001]}}]}}\n", "project.<name>"),
    (f"project_rules: {{{B}, checks: [{{stage: project.lint, command: x, rules: []}}]}}\n", "must list the project codes"),
    (f"project_rules: {{{B}, checks: [{{stage: project.lint, command: x, rules: [ACM-1], files: [scripts/lint]}}]}}\n",
     "files must be inside project_rules.dir"),
])
def test_config_project_rules_rejects(tmp_path, extra, msg):
    with pytest.raises(project_config.ConfigError, match=re.escape(msg)):
        load_cfg(tmp_path, extra)


# ---------- the project registry ----------

def test_templates_form_a_valid_book(tmp_path):
    write_book(tmp_path)
    reg = engine.load_registry_for(cfg_with(), tmp_path)
    assert reg.rules["ACM-001"] == engine.Rule("ACM-001", 1, "project", "Every operation has a summary", "CI")
    assert reg.rules["ACM-002"].group == 2 and reg.rules["ACM-002"].scan == "AI"
    assert reg.map_tool_id("project-spectral", "acm-001") == "ACM-001"
    assert reg.map_tool_id("spectral", "acm-001") is None          # never mixed with the conventions' ids
    assert reg.rules["URL-003"].policy == "conventions"             # additive: the base registry is intact


REG_OK = "rules:\n  ACM-001: { group: 1, scan: CI, title: t }\ntool_ids:\n  spectral:\n    acm-001: ACM-001\n"
DOC_OK = "### ACM-001 t\n"


@pytest.mark.parametrize("registry,doc,pr,msg", [
    ("rules:\n  ACM-001: { group: 1, scan: CI, title: t, policy: conventions }\n", DOC_OK, {}, "always project"),
    ("rules:\n  URL-003: { group: 3, scan: CI, title: t }\n", "### URL-003 t\n", {}, "ACM-NNN"),
    ("rules:\n  ACM-1: { group: 2, scan: AI, title: t }\n", DOC_OK, {}, "ACM-NNN"),
    ("rules:\n  ACM-001: { group: 4, scan: AI, title: t }\n", DOC_OK, {}, "group must be"),
    ("rules:\n  ACM-001: { group: 2, scan: human, title: t }\n", DOC_OK, {}, "scan must be"),
    ("rules:\n  ACM-001: { group: 1, scan: AI, title: t }\n", DOC_OK, NO_SPECTRAL, "needs a machine check"),
    ("rules:\n  ACM-001: { group: 1, scan: CI, title: t }\n", DOC_OK, NO_SPECTRAL, "needs a machine check"),
    (REG_OK, "### ACM-001 t\n### ACM-002 u\n", {}, "headings without a registry entry ['ACM-002']"),
    (REG_OK, "nothing here\n", {}, "codes without a heading ['ACM-001']"),
    ("rules:\n  ACM-001: { group: 2, scan: CI, title: t }\ntool_ids:\n  spectral:\n    x: URL-003\n", DOC_OK, {},
     "not project rules"),
    ("rules:\n  ACM-001: { group: 2, scan: CI, title: t }\ntool_ids:\n  semgrep: {}\n", DOC_OK, {}, "only have spectral"),
    (REG_OK, DOC_OK, {"checks": [{"stage": "project.lint", "command": "x", "rules": ["ACM-009"], "files": [],
                                  "canary": None}]}, "ACM-009"),
    (REG_OK, DOC_OK, {"prefix": "ENG"}, "used by api-standards"),
])
def test_bad_project_books_are_config_errors(tmp_path, registry, doc, pr, msg):
    write_book(tmp_path, registry, doc)
    with pytest.raises(engine.ProjectRulesError, match=re.escape(msg)):
        engine.load_registry_for(cfg_with(pr), tmp_path)


CHECK = {"stage": "project.lint", "command": "x", "rules": ["ACM-001"], "files": [], "canary": None}


def test_group_1_covered_by_a_check_needs_its_canary(tmp_path):
    write_book(tmp_path, "rules:\n  ACM-001: { group: 1, scan: CI + AI, title: t }\n", DOC_OK)
    with pytest.raises(engine.ProjectRulesError, match="needs a machine check shown to fire"):
        engine.load_registry_for(cfg_with({**NO_SPECTRAL, "checks": [CHECK]}), tmp_path)
    pr = {**NO_SPECTRAL, "checks": [{**CHECK, "canary": "x --bad"}]}
    assert engine.load_registry_for(cfg_with(pr), tmp_path).rules["ACM-001"].scan == "CI + AI"


@pytest.mark.parametrize("expected,msg", [
    ("", "must list every Group 1 rule"),                       # the Group 1 Spectral rule is not proved to fire
    ("ACM-001\nACM-002\n", "not codes of the project ruleset"),  # ACM-002 has no Spectral id
])
def test_bad_expected_must_prove_every_group_1_spectral_rule(tmp_path, expected, msg):
    write_book(tmp_path, expected=expected)
    with pytest.raises(engine.ProjectRulesError, match=re.escape(msg)):
        engine.load_registry_for(cfg_with(), tmp_path)


@pytest.mark.parametrize("head,msg", [
    ("functionsDir: ../../lib\nfunctions: [f]\n", "outside project_rules.dir"),
    ("functions: [f]\n", None),                                    # default functions/ next to the ruleset: inside
    ("extends: ../../other.yaml\n", "outside project_rules.dir"),
    ("extends: [[spectral:oas, all]]\n", "only adds its own rules"),
    ("extends: https://example.com/r.yaml\n", "remote ruleset"),
    ("extends: [./base.yaml]\n", None),
])
def test_ruleset_functions_and_extends_stay_inside_the_dir(tmp_path, head, msg):
    write_book(tmp_path, ruleset=head + template("project.spectral.example.yaml"))
    if msg is None:
        engine.load_registry_for(cfg_with(), tmp_path)
    else:
        with pytest.raises(engine.ProjectRulesError, match=re.escape(msg)):
            engine.load_registry_for(cfg_with(), tmp_path)


def test_a_symlink_out_of_the_dir_is_refused(tmp_path):
    write_book(tmp_path)
    outside = tmp_path / "elsewhere.md"
    outside.write_text(template("project-rules.example.md"))
    (tmp_path / DIR / "rules.md").unlink()
    os.symlink(outside, tmp_path / DIR / "rules.md")
    with pytest.raises(engine.ProjectRulesError, match="resolves outside project_rules.dir"):
        engine.load_registry_for(cfg_with(), tmp_path)


def test_missing_files(tmp_path):
    with pytest.raises(engine.ProjectRulesError, match="does not exist"):
        engine.load_registry_for(cfg_with(), tmp_path)
    write_book(tmp_path)
    (tmp_path / DIR / "bad.openapi.yaml").unlink()
    with pytest.raises(engine.ProjectRulesError, match="bad_sample.*does not exist"):
        engine.load_registry_for(cfg_with(), tmp_path)


@pytest.mark.parametrize("registry,msg", [
    ("rules:\n  ACM-001: { group: 2, scan: CI, title: t }\ntool_ids:\n  spectral: [acm-001]\n", "must map Spectral rule names"),
    ("rules:\n  ACM-001: { group: 2, scan: CI, title: t }\ntool_ids:\n  spectral:\n    acm-001: {a: b}\n",
     "must map Spectral rule names"),
    ("rules:\n  ACM-001: { group: 1, scan: CI, title: t }\ntool_ids:\n  spectral:\n    acm-099: ACM-001\n",
     "does not define"),
])
def test_malformed_books_are_config_errors_not_crashes(tmp_path, registry, msg):
    write_book(tmp_path, registry, DOC_OK)
    with pytest.raises(engine.ProjectRulesError, match=re.escape(msg)):
        engine.load_registry_for(cfg_with(), tmp_path)


def test_unreadable_doc_is_a_config_error(tmp_path):
    write_book(tmp_path)
    (tmp_path / DIR / "rules.md").write_bytes(b"\xff\xfe\x00bad")
    with pytest.raises(engine.ProjectRulesError, match="cannot read"):
        engine.load_registry_for(cfg_with(), tmp_path)


# ---------- the gate ----------

def finding(rule, target="api:paths./v1/orders.get", tool="project-spectral"):
    return engine.finding(rule, tool, rule.lower(), "api", target, "api/openapi.yaml:1:1", "m")


def write_run(d: Path, stages, findings_by_stage=None):
    d.mkdir(parents=True, exist_ok=True)
    (d / "_run.json").write_text(json.dumps({"standards_version": VERSION, "stages": stages, "partial": False}))
    for s in stages:
        engine.write_findings(d / f"{s}.jsonl", (findings_by_stage or {}).get(s, []))


def waiver(rule):
    return yaml.safe_dump({"waivers": [{"id": "W-1", "rule": rule, "target": "api:paths./v1/orders", "reason": "r",
                                        "compensating": "c", "approved_by": "lead", "created": "2026-12-10",
                                        "expires": "2026-12-20"}]})


def test_gate_treats_project_codes_by_their_group_and_waivers(tmp_path):
    write_book(tmp_path)
    c = cfg_with(required_stages=["project.spec"])
    d = tmp_path / "findings"
    write_run(d, ["base.preflight", "project.spec"], {"project.spec": [finding("ACM-002")]})
    res = gate.evaluate(tmp_path, c, d, TODAY)
    item = res["findings"][0]
    assert res["exit_code"] == 1 and item["policy"] == "project" and item["group"] == 2
    assert item["link"] == f"{DOC}#acm-002"
    (tmp_path / "standards" / "waivers.yaml").write_text(waiver("ACM-002"))
    res = gate.evaluate(tmp_path, c, d, TODAY)
    assert res["exit_code"] == 0 and res["findings"][0]["status"] == "exempted"
    write_run(d, ["base.preflight", "project.spec"], {"project.spec": [finding("ACM-001")]})
    (tmp_path / "standards" / "waivers.yaml").write_text(waiver("ACM-001"))
    res = gate.evaluate(tmp_path, c, d, TODAY)
    assert res["exit_code"] == 2 and any("only Group 2 can be waived" in p for p in res["problems"])


def test_gate_without_the_book_treats_project_codes_as_unknown(tmp_path):
    d = tmp_path / "findings"
    write_run(d, ["base.preflight"], {"base.preflight": [finding("ACM-001")]})
    res = gate.evaluate(tmp_path, cfg_with(False), d, TODAY)
    assert res["exit_code"] == 2 and res["findings"][0]["engine_error"]


def test_gate_reports_a_broken_book_and_a_missing_project_stage(tmp_path):
    d = tmp_path / "findings"
    write_run(d, ["base.preflight"])
    res = gate.evaluate(tmp_path, cfg_with(required_stages=["project.spec"]), d, TODAY)
    assert res["exit_code"] == 2
    assert any(p.startswith("project rules:") for p in res["problems"])
    assert any("project.spec must run" in p for p in res["problems"])


def test_eng_004_is_an_engine_error():
    reg = engine.load_registry()
    v = gate.judge([finding("ENG-004", "src:standards/s.yaml", "project-witness")], reg, [], TODAY)
    assert v[0]["status"] == "fail" and v[0]["engine_error"] and reg.rules["ENG-004"].group == 1


# ---------- copies, report ----------

def test_codeowners_must_own_the_project_dir(tmp_path):
    target = tmp_path / "CODEOWNERS"
    src = ROOT / "docs" / "CODEOWNERS.example"
    assert sync_copies.protected_paths("g", src, target, "acme/api-standards", VERSION, True, [], [f"{DIR}/"])
    text = target.read_text()
    line = [l for l in text.splitlines() if l.startswith(f"/{DIR}/")]
    assert len(line) == 1 and line[0].split()[1:] == ["@my-org/backend-leads"]
    assert sync_copies.protected_paths("g", src, target, "acme/api-standards", VERSION, False, [], [f"{DIR}/"]) == []
    missing = sync_copies.protected_paths("g", src, target, "acme/api-standards", VERSION, False, [], ["standards/other/"])
    assert missing and "/standards/other/" in missing[0]


def test_report_lists_project_rules_for_review(tmp_path):
    write_book(tmp_path)
    rows = report.review_project(tmp_path, cfg_with())
    assert [r["code"] for r in rows] == ["ACM-002"]
    assert rows[0]["link"] == f"{DOC}#acm-002"
    assert report.review_project(tmp_path, cfg_with(False)) == []


# ---------- check.py end to end ----------

def add_project_rules(root: Path, ruleset: str | None = None, checks: str = "", expected: str | None = None,
                      bad_sample: str | None = None):
    """Adds the template book to the service fixture, with both samples, owners, and commits it."""
    write_book(root, ruleset=ruleset, expected=expected)
    sample = (root / "api" / "openapi.yaml").read_text().replace("./common.yaml", "../../api/common.yaml")
    (root / DIR / "sample.openapi.yaml").write_text(sample)
    (root / DIR / "bad.openapi.yaml").write_text(
        bad_sample if bad_sample is not None else sample.replace("      summary: List orders\n", "", 1))
    with open(root / "api-standards.config.yaml", "a") as f:
        f.write(CONFIG_BLOCK + checks)
    subprocess.run([sys.executable, str(ROOT / "scripts" / "sync_copies.py"), "--write", "--repo", "acme/api-standards",
                    "--ref", VERSION, "--root", str(root)], check=True, capture_output=True)
    sh(root, "git", "add", "-A")
    sh(root, "git", "-c", "user.email=t@t", "-c", "user.name=t", "commit", "-qm", "project rules")


def rules_of(res, status="fail"):
    return sorted({f["rule"] for f in res["findings"] if f["status"] == status})


def test_check_runs_the_project_stage_and_passes(service):
    add_project_rules(service)
    code, res, err = check(service)
    assert code == 0, (res, err)
    assert "project.spec" in res["stages"] and "project.spec" in res["required_stages"]
    assert f"/{DIR}/" in (service / ".github" / "CODEOWNERS").read_text()


def test_check_fails_a_project_group_1_rule(service):
    add_project_rules(service)
    spec = service / "api" / "openapi.yaml"
    spec.write_text(spec.read_text().replace("      summary: List orders\n", "", 1))
    code, res, err = check(service)
    assert code == 1, (res, err)
    assert rules_of(res) == ["ACM-001"]
    f = next(f for f in res["findings"] if f["rule"] == "ACM-001")
    assert f["policy"] == "project" and f["tool"] == "project-spectral" and f["target"].startswith("api:paths./orders")


CAMEL_CASE = """rules:
  acm-001:
    description: Property names are camelCase (contradicts DAT-001)
    severity: error
    given: "$..properties[*]~"
    then:
      function: pattern
      functionOptions:
        match: "^[a-z]+([A-Z][a-z0-9]+)*$"
"""


def test_check_witness_catches_a_contradiction_with_tier_1(service):
    add_project_rules(service, ruleset=CAMEL_CASE)
    code, res, err = check(service)
    assert code == 2, (res, err)
    eng = [f for f in res["findings"] if f["rule"] == "ENG-004"]
    assert len(eng) == 1 and "ACM-001" in eng[0]["message"] and eng[0]["engine_error"]


NEVER_FIRES = template("project.spectral.example.yaml").replace("function: truthy", "function: defined").replace(
    "field: summary", "field: responses")


@pytest.mark.parametrize("kwargs", [
    {"ruleset": NEVER_FIRES},                                         # a rule edited so it no longer fires
    {"bad_sample": None, "expected": "ACM-001\n", "ruleset": None},  # placeholder, replaced below
])
def test_check_project_canary_catches_a_rule_that_no_longer_fires(service, kwargs):
    if "bad_sample" in kwargs:   # the bad sample is not bad any more: nothing fires on it
        kwargs = {"bad_sample": (service / "api" / "openapi.yaml").read_text().replace("./common.yaml", "../../api/common.yaml")}
    add_project_rules(service, **kwargs)
    code, res, err = check(service)
    assert code == 2, (res, err)
    eng = [f for f in res["findings"] if f["rule"] == "ENG-001" and f["tool"] == "project-canary"]
    assert len(eng) == 1 and "missing ['ACM-001']" in eng[0]["message"]


def checks_cfg(command: str, rules="[ACM-002]", canary: str | None = None) -> str:
    out = f"  checks:\n    - stage: project.lint\n      command: {json.dumps(command)}\n      rules: {rules}\n"
    return out + (f"      canary: {json.dumps(canary)}\n" if canary else "")


def py_cmd(code: str) -> str:
    return f"{sys.executable} -c {json.dumps(code)}"


def emit(*items) -> str:
    return py_cmd(f"import json,sys; print(json.dumps({list(items)!r})); sys.exit(1 if {bool(items)} else 0)")


ITEM2 = {"rule": "ACM-002", "target": "api:paths./v1/orders.get", "location": "api/openapi.yaml:16", "message": "m"}
ITEM3 = {**ITEM2, "rule": "ACM-003"}
REG_3 = template("project-registry.example.yaml").replace(
    "  ACM-002:", "  ACM-003: { group: 1, scan: CI, title: \"Lint\" }\n  ACM-002:")
DOC_3 = template("project-rules.example.md") + "\n### ACM-003 Lint\n\n**Scan:** CI\n"


def test_check_runs_project_check_commands(service):
    add_project_rules(service, checks=checks_cfg(emit(ITEM2)))
    code, res, err = check(service)
    assert code == 1, (res, err)
    assert "project.lint" in res["stages"] and rules_of(res) == ["ACM-002"]
    assert next(f for f in res["findings"] if f["rule"] == "ACM-002")["tool"] == "project.lint"


def add_group_1_check(service, canary: str):
    add_project_rules(service, checks=checks_cfg(emit(), rules="[ACM-003]", canary=canary))
    (service / DIR / "registry.yaml").write_text(REG_3)
    (service / DIR / "rules.md").write_text(DOC_3)
    sh(service, "git", "-c", "user.email=t@t", "-c", "user.name=t", "commit", "-qam", "ACM-003")


def test_check_canary_proves_a_group_1_check_fires(service):
    add_group_1_check(service, canary=emit(ITEM3))
    code, res, err = check(service)
    assert code == 0, (res, err)


@pytest.mark.parametrize("canary", [emit(), py_cmd("print('oops')")])
def test_check_canary_that_does_not_fire_is_eng_001(service, canary):
    add_group_1_check(service, canary=canary)
    code, res, err = check(service)
    assert code == 2, (res, err)
    assert any(f["rule"] == "ENG-001" and f["tool"] == "project.lint" for f in res["findings"])


@pytest.mark.parametrize("program", [
    "print('[{\"rule\": \"ACM-001\", \"target\": \"t\", \"message\": \"m\"}]')",   # a code the check does not list
    "print('[{\"rule\": \"ACM-002\", \"message\": \"m\"}]')",                     # no target
    "print('not json')",
    "import sys; sys.exit(3)",
    "pass",                                   # exit 0, nothing printed: a crashed pipeline looks like this
    "import sys; print('[]'); sys.exit(1)",   # exit 1 means violations, but none reported
])
def test_check_project_commands_fail_closed(service, program):
    add_project_rules(service, checks=checks_cfg(py_cmd(program)))
    code, res, err = check(service)
    assert code == 2, (res, err)
    assert any(f["rule"] == "ENG-001" and f["tool"] == "project.lint" for f in res["findings"])


def test_check_project_command_printing_an_empty_list_passes(service):
    add_project_rules(service, checks=checks_cfg(py_cmd("print('[]')")))
    code, res, err = check(service)
    assert code == 0, (res, err)


def test_check_broken_book_is_exit_2_before_any_stage(service):
    add_project_rules(service)
    (service / DIR / "rules.md").write_text("# nothing\n")
    code, res, err = check(service)
    assert code == 2 and res is None and "project rules error" in err


def test_check_project_dir_needs_an_owner(service):
    add_project_rules(service)
    co = service / ".github" / "CODEOWNERS"
    co.write_text("\n".join(l for l in co.read_text().splitlines() if not l.startswith(f"/{DIR}/")) + "\n")
    code, res, _ = check(service)
    assert code == 1 and any(f["rule"] == "ENG-003" and f"/{DIR}/" in f["message"] for f in res["findings"])


def test_local_check_prints_a_project_rules_line(service):
    add_project_rules(service)
    p = subprocess.run([sys.executable, str(ROOT / "scripts" / "local_check.py"), "--root", str(service)],
                       capture_output=True, text=True)
    assert p.returncode == 0, p.stdout + p.stderr
    assert re.search(r"^PASS\s+project rules", p.stdout, re.M)
    data = json.loads((service / ".api-standards" / "report.json").read_text())
    assert [r["code"] for r in data["review"]["project"]] == ["ACM-002"]


def test_local_check_never_hides_a_gate_problem_without_project_rules(tmp_path):
    """A gate problem whose text merely contains 'project' (a path) must not be filed under project rules and lost."""
    import local_check
    root = tmp_path / "acme-project"
    write_run(root / "findings", ["base.preflight", "base.spec"])
    (root / "standards").mkdir()
    (root / "standards" / "waivers.yaml").write_text("waivers:\n  - {id: W-1}\n")
    spec, rt, prj, _ = local_check.split_by_stage(root, 2)
    assert spec[0] == local_check.ERROR and prj[0] != local_check.ERROR


def test_check_witness_must_pass_tier_1_too(service):
    add_project_rules(service)
    sample = service / DIR / "sample.openapi.yaml"
    text = sample.read_text()
    assert "name: created_at_from" in text
    sample.write_text(text.replace("name: created_at_from", "name: createdAtFrom", 1))   # URL-005, tier 1 only
    sh(service, "git", "add", "-A")
    sh(service, "git", "-c", "user.email=t@t", "-c", "user.name=t", "commit", "-qm", "a sample only tier 1 refuses")
    code, res, err = check(service)
    assert code == 2, (res, err)
    eng = [f for f in res["findings"] if f["rule"] == "ENG-004"]
    assert len(eng) == 1 and "URL-005" in eng[0]["message"]


# ---------- one report ----------

def test_a_project_finding_is_in_the_same_report(tmp_path):
    import report
    write_book(tmp_path)
    d = tmp_path / "findings"
    write_run(d, ["base.preflight", "project.spec"], {"project.spec": [finding("ACM-002")]})
    model = report.build(tmp_path, cfg_with(required_stages=["project.spec"]), [("spec", "PASS", "exit 0")], 1, d)
    assert "ACM-002" in [f["rule"] for f in model["gate"]["findings"]]
    assert "ACM-002" in [g["rule"] for g in model["fix_list"]]
