"""Tests for scripts/onboard.py: the read-only checklist, the inventory, the owner's questions and answers.

Run: python3 -m pytest scripts/test_onboard.py
"""
import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPTS = Path(__file__).resolve().parent
NOW = "2026-12-20T00:00:00Z"

SPEC = """\
openapi: 3.1.0
info: {title: x, version: "1"}
servers: [{url: /v1}]
paths:
  /orders:
    get: {responses: {"200": {description: ok}}}
  /orders/{order_id}:
    get: {responses: {"200": {description: ok}}}
"""
PROBLEM_SPEC = """\
openapi: 3.1.0
info: {title: x, version: "1"}
servers: [{url: /v1}]
paths:
  /auth/login:
    post: {responses: {"401": {description: no, content: {application/problem+json: {}}}}}
  /orders/{orderId}/publish:
    post: {responses: {"200": {description: ok}}}
"""
SQL = """\
CREATE TABLE shop.orders (id text, tenant_id text, created_at timestamptz, created_by text, updated_at timestamptz,
  updated_by text, deleted_at timestamptz, version int);
CREATE TABLE notes (id text, created_at timestamptz);
"""
ROUTES = [{"method": "GET", "path": "/v1/orders", "location": "a:1"},
          {"method": "GET", "path": "/v1/orders/:id", "location": "a:2"},
          {"method": "GET", "path": "/healthz", "location": "a:3"}]


def project(root: Path, files: dict[str, str] | None = None, git: bool = True) -> Path:
    files = {"api/openapi.yaml": SPEC, "migrations/001.sql": SQL, "routes.json": json.dumps(ROUTES),
             **(files or {})}
    for name, text in files.items():
        if text is None:
            continue
        f = root / name
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(text)
    if git:
        for cmd in (["init", "-q", "-b", "main"], ["add", "-A"],
                    ["-c", "user.name=t", "-c", "user.email=t@example.test", "commit", "-qm", "init"]):
            subprocess.run(["git", "-C", str(root), *cmd], check=True)
    return root


def onboard(root: Path, *args: str):
    p = subprocess.run([sys.executable, str(SCRIPTS / "onboard.py"), *args, "--root", str(root)],
                       capture_output=True, text=True, cwd=SCRIPTS)
    return p.returncode, p.stdout, p.stderr


def scan(root: Path, *args: str):
    code, out, err = onboard(root, "scan", "--now", NOW, *args)
    path = root / "api-standards" / "out" / "onboard" / "inventory.json"
    return code, json.loads(path.read_text()) if path.exists() else None, out + err


def snapshot(root: Path) -> dict:
    return {p.relative_to(root).as_posix(): (p.stat().st_mtime_ns, p.read_bytes())
            for p in root.rglob("*") if p.is_file()}


def steps(root: Path) -> dict:
    code, out, err = onboard(root, "status", "--json")
    assert code == 0, out + err
    return {s["id"]: s for s in json.loads(out)["steps"]}


# ---------- status ----------

def test_status_writes_nothing_and_runs_no_project_code(tmp_path):
    root = project(tmp_path, {"api-standards.config.yaml":
                              "version: 2\nstandards_version: v1.10.0\nstandards_repo: a/b\n"
                              "service: {routes_command: 'touch ran'}\n"})
    before = snapshot(root)
    steps(root)
    assert onboard(root)[0] == 0   # status is the default
    assert snapshot(root) == before


def test_status_says_what_is_missing_and_how_to_fix_it(tmp_path):
    root = project(tmp_path, {"Cargo.toml": '[dependencies]\naxum = "0.8"\n'})
    s = steps(root)
    assert s["config"]["state"] == "pending"
    assert s["routes_command"]["state"] == "pending" and "axum_routes.py" in s["routes_command"]["hint"]
    assert s["inventory"]["state"] == "pending" and "onboard.py scan" in s["inventory"]["hint"]
    assert s["spec"]["state"] == "done"


def test_status_of_an_empty_folder_still_exits_0(tmp_path):
    s = steps(tmp_path)
    assert s["git"]["state"] == "pending" and s["spec"]["state"] == "pending"


# ---------- scan ----------

def test_scan_reconciles_routes_spec_and_tables(tmp_path):
    root = project(tmp_path)
    code, inv, said = scan(root, "--routes-command", "cat routes.json")
    assert code == 0, said
    src = inv["sources"]
    assert [src[k]["status"] for k in ("routes", "spec", "tables")] == ["READ", "READ", "READ"]
    assert inv["reconciliation"]["status"] == "READ"
    assert inv["reconciliation"]["in_both"] == ["GET /v1/orders", "GET /v1/orders/{}"]
    assert inv["reconciliation"]["code_only"] == ["GET /healthz"]
    assert inv["reconciliation"]["spec_only"] == [] and inv["reconciliation"]["routes_left_out"] == 0
    assert src["tables"]["count"] == 2 and src["tables"]["with_tenant_id"] == 1
    assert src["tables"]["missing_audit_columns"]["notes"] == ["created_by", "updated_at", "updated_by",
                                                              "deleted_at", "version"]
    assert inv["recorded_at"] == NOW and len(inv["commit"]) == 40 and inv["dirty"] is False


def test_scan_twice_gives_the_same_bytes_and_leaves_the_project_clean(tmp_path):
    root = project(tmp_path)
    inventory = root / "api-standards" / "out" / "onboard" / "inventory.json"
    scan(root, "--routes-command", "cat routes.json")
    first = inventory.read_bytes()
    scan(root, "--routes-command", "cat routes.json")
    assert inventory.read_bytes() == first
    status = subprocess.run(["git", "-C", str(root), "status", "--porcelain"], capture_output=True, text=True)
    assert status.stdout == ""


def test_scan_without_a_source_says_not_run_never_empty_success(tmp_path):
    root = project(tmp_path, {"api/openapi.yaml": None, "migrations/001.sql": None})
    code, inv, said = scan(root)
    assert code == 0, said
    for source in ("routes", "spec", "tables", "error_codes"):
        assert inv["sources"][source]["status"] == "NOT RUN", source
        assert inv["sources"][source]["reason"], source
    assert inv["reconciliation"]["status"] == "NOT RUN"
    assert "NOT RUN" in said


@pytest.mark.parametrize("command", ["exit 1", "echo '[]'", "echo nonsense", "true",
                                     "echo '[{\"method\": \"GET\"}]'"])
def test_a_broken_route_command_is_an_error_not_zero_routes(tmp_path, command):
    code, inv, said = scan(project(tmp_path), "--routes-command", command)
    assert code == 2, said
    assert inv["sources"]["routes"]["status"] == "ERROR" and inv["reconciliation"]["status"] == "NOT RUN"


def test_scan_never_picks_one_of_several_specs(tmp_path):
    root = project(tmp_path, {"fixtures/other.yaml": SPEC})
    code, inv, said = scan(root)
    assert code == 0, said
    spec = inv["sources"]["spec"]
    assert spec["status"] == "NOT RUN" and spec["candidates"] == ["api/openapi.yaml", "fixtures/other.yaml"]
    code, inv, said = scan(root, "--spec", "api/openapi.yaml")
    assert inv["sources"]["spec"]["status"] == "READ"


def test_scan_reports_evidence_that_breaks_the_conventions(tmp_path):
    root = project(tmp_path, {"api/openapi.yaml": PROBLEM_SPEC, ".api-check.json": "{}",
                              "standard/rules/errors.yaml": "rules: []\n"})
    code, inv, said = scan(root)
    assert code == 0, said
    spec = inv["sources"]["spec"]
    assert spec["problem_json"] is True
    assert spec["path_params_not_snake_case"] == ["orderId"]
    assert spec["segments_not_plural"] == ["auth"]   # login and publish end a POST-only path: actions
    assert inv["sources"]["standards"]["own_standard"] == [".api-check.json", "standard/rules/errors.yaml"]


@pytest.mark.parametrize("name", ["docs/api-design/rules.md", "docs/API_CONVENTIONS.md", "api-guidelines/errors.md",
                                  "docs/api-style-guide.md",
                                  "docs/api-design-rules.md", "docs/rest-api-guidelines.md",
                                  "docs/api-standards.mdx", "docs/api-standards/rules.md",
                                  "docs/api/conventions.md", "docs/API Design.md", "docs/http-api-guidelines.md",
                                  "docs/api-design-v2.md", "src/docs/api-design.md"])
def test_a_rule_book_in_the_docs_is_an_api_standard_of_its_own(tmp_path, name):
    code, inv, said = scan(project(tmp_path, {name: "# rules\n"}))
    assert code == 0, said
    assert inv["sources"]["standards"]["own_standard"] == [name]
    assert "own-standard" in ask(tmp_path)


def test_other_docs_and_the_kits_own_files_are_not_a_standard_of_the_service(tmp_path):
    root = project(tmp_path, {"docs/specs/orders.md": "# orders\n", "docs/api-design-review-notes.md": "x\n",
                              "docs/rules.md": "# business rules\n", "api-standards/api-conventions.md": "x\n",
                              "api-design/logo.svg": "<svg/>",
                              "src/api_rules/README.md": "x\n", "tools/api-standards/VERSION": "v1\n",
                              "tools/api-standards/docs/rules.md": "x\n",
                              "tools/api-design-standard/VERSION": "v1\n",
                              "tools/api-design-standard/rules/registry.yaml": "version: 1\n",
                              "tools/api-design-standard/docs/rules.md": "x\n",
                              "tools/api-design-standard/AGENTS.md": "x\n"})
    code, inv, said = scan(root)
    assert code == 0, said
    assert inv["sources"]["standards"]["own_standard"] == []


# ---------- the owner's questions and answers ----------

CONFLICT = {"api/openapi.yaml": PROBLEM_SPEC, ".api-check.json": "{}"}


def ask(root: Path) -> dict:
    code, out, err = onboard(root, "questions")
    assert code == 0, out + err
    return {q["kind"]: q for q in json.loads(out)["questions"]}


def reply(root: Path, choices: dict, questions: dict):
    f = root.parent / f"{root.name}-answers.json"
    f.write_text(json.dumps({"answers": [{"fingerprint": questions[k]["fingerprint"], "choice": v}
                                         for k, v in choices.items()]}))
    return onboard(root, "answer", "--file", str(f), "--now", NOW)


def init(root: Path, *args: str):
    p = subprocess.run([sys.executable, str(SCRIPTS / "init.py"), "--root", str(root), "--repo", "acme/api-standards",
                        *args], capture_output=True, text=True)
    return p.returncode, p.stdout + p.stderr


ANSWERS = {"tenancy": "multi", "rule-conflict": "migrate", "own-standard": "keep", "resource-nouns": ["auth"],
           "infra-routes": ["GET /healthz"]}


def onboarded(tmp_path, **changes) -> tuple[Path, dict]:
    root = project(tmp_path / "svc", CONFLICT)
    scan(root, "--routes-command", "cat routes.json")
    questions = ask(root)
    code, out, err = reply(root, {**ANSWERS, **changes}, questions)
    assert code == 0, out + err
    return root, questions


def test_questions_come_from_evidence_and_keep_their_fingerprints(tmp_path):
    root = project(tmp_path, CONFLICT)
    scan(root, "--routes-command", "cat routes.json")
    q = ask(root)
    assert sorted(q) == ["infra-routes", "own-standard", "resource-nouns", "rule-conflict", "tenancy"]
    assert q["resource-nouns"]["options"] == [{"id": "auth", "label": "POST /auth/login"}]
    assert "1 of 2 tables" in q["tenancy"]["evidence"] and "orderId" in q["rule-conflict"]["evidence"]
    assert ask(root) == q
    assert not (root / "standards").exists()


def test_answers_are_recorded_and_what_was_answered_is_not_asked_again(tmp_path):
    root, _ = onboarded(tmp_path)
    assert ask(root) == {}
    text = (root / "api-standards" / "onboarding.yaml").read_text()
    assert "kind: tenancy" in text and "routes: cat routes.json" in text and NOW in text
    assert steps(root)["questions"]["state"] == "done"


def test_a_stale_or_wrong_answer_is_refused_and_nothing_is_written(tmp_path):
    root = project(tmp_path / "svc", CONFLICT)
    scan(root, "--routes-command", "cat routes.json")
    q = ask(root)
    for bad in ({"tenancy": "both"}, {"tenancy": "multi", "resource-nouns": "auth"}):
        code, out, err = reply(root, bad, q)
        assert code == 2 and not (root / "standards").exists(), out + err
    (root / ".api-check.json").unlink()   # what the question is about is gone
    scan(root, "--routes-command", "cat routes.json")
    code, out, err = reply(root, {"own-standard": "keep"}, q)
    assert code == 2 and "stale" in err


def test_init_refuses_while_a_question_is_open_even_if_it_was_never_asked(tmp_path):
    root = project(tmp_path, CONFLICT)
    scan(root, "--routes-command", "cat routes.json")
    code, out = init(root, "--tenancy", "multi")
    assert code == 2 and "onboarding is not finished" in out and "tenancy" in out
    assert not (root / "api-standards" / "config.yaml").exists() and not (root / "AGENTS.md").exists()


def test_init_writes_a_config_from_the_answers(tmp_path):
    root, _ = onboarded(tmp_path)
    code, out = init(root)
    assert code == 0, out
    sys.path.insert(0, str(SCRIPTS))
    import yaml

    cfg = yaml.safe_load((root / "api-standards" / "config.yaml").read_text())
    assert cfg["tenancy"] == "multi" and cfg["specs"] == [{"name": "api", "path": "api/openapi.yaml"}]
    assert cfg["plural_allowlist"] == ["auth"]
    assert cfg["service"] == {"routes_command": "cat routes.json", "infra_routes": ["GET /healthz"]}
    scan(root)   # with the config in place the declared command is read from it, and nothing is asked again
    assert ask(root) == {}


@pytest.mark.parametrize("changes,args,said", [
    ({}, ["--tenancy", "single"], "contradicts"),
    ({"rule-conflict": "wait"}, [], "wait"),
    ({"rule-conflict": "trial"}, ["--ci"], "trial"),
])
def test_init_follows_the_answers(tmp_path, changes, args, said):
    root, _ = onboarded(tmp_path, **changes)
    code, out = init(root, *args)
    assert code == 2 and said in out, out
    assert not (root / "api-standards" / "config.yaml").exists()


def test_chosen_specs_must_be_read_before_init(tmp_path):
    root = project(tmp_path / "svc", {"docs/lms.yaml": SPEC})
    scan(root)
    q = ask(root)
    assert [o["id"] for o in q["spec-files"]["options"]] == ["api/openapi.yaml", "docs/lms.yaml"]
    code, out, err = reply(root, {"tenancy": "single", "spec-files": ["docs/lms.yaml"]}, q)
    assert code == 0, out + err
    code, out = init(root)
    assert code == 2 and "scan again" in out, out
    scan(root)
    assert ask(root) == {}
    code, out = init(root)
    assert code == 0 and "path: docs/lms.yaml" in (root / "api-standards" / "config.yaml").read_text(), out


def test_a_broken_answers_file_stops_init_and_status_still_answers(tmp_path):
    root = project(tmp_path, {"api-standards/onboarding.yaml": "answers: [oops\n"})
    assert steps(root)["questions"]["state"] == "pending"
    code, out = init(root, "--tenancy", "multi")
    assert code == 2 and "cannot be read" in out, out


# ---------- gaps an independent review found ----------

def inventory(root: Path) -> dict:
    return json.loads((root / "api-standards" / "out" / "onboard" / "inventory.json").read_text())


def test_a_spec_that_does_not_parse_is_an_error_not_left_out(tmp_path):
    root = project(tmp_path, {"api/broken.yaml": "openapi: 3.1.0\npaths: [oops\n"})
    code, out, err = onboard(root, "scan", "--now", NOW)
    assert code == 2 and "api/broken.yaml" in out, out + err
    assert inventory(root)["sources"]["spec"]["status"] == "ERROR"
    code, out = init(root, "--tenancy", "multi")
    assert code == 2 and "could not read" in out, out


def test_a_declared_spec_that_is_missing_is_an_error(tmp_path):
    root = project(tmp_path, {"api-standards.config.yaml":
                              "version: 2\nstandards_version: v1.10.0\ntenancy: single\nspecs:\n"
                              "  - {name: api, path: api/openapi.yaml}\n  - {name: b, path: api/b.yaml}\n"})
    code, out, err = onboard(root, "scan", "--now", NOW)
    assert code == 2 and "api/b.yaml" in out, out + err


def test_referenced_path_items_and_media_types_are_read(tmp_path):
    spec = ("openapi: 3.1.0\ninfo: {title: t, version: '1'}\npaths:\n"
            "  /v1/orders: {$ref: './paths.yaml#/orders'}\n")
    paths = ("orders:\n  get:\n    responses:\n      '400':\n        content:\n"
             "          'application/problem+json; charset=utf-8': {schema: {type: object}}\n")
    root = project(tmp_path, {"api/openapi.yaml": spec, "api/paths.yaml": paths})
    scan(root, "--routes-command", "cat routes.json")
    inv = inventory(root)
    assert inv["sources"]["spec"]["operations"] == 1 and inv["sources"]["spec"]["problem_json"] is True
    assert inv["reconciliation"]["in_both"] == ["GET /v1/orders"]


def test_a_reference_that_cannot_be_followed_is_an_error(tmp_path):
    spec = "openapi: 3.1.0\ninfo: {title: t, version: '1'}\npaths:\n  /v1/orders: {$ref: './gone.yaml#/x'}\n"
    root = project(tmp_path, {"api/openapi.yaml": spec})
    code, out, err = onboard(root, "scan", "--now", NOW)
    assert code == 2 and "gone.yaml" in out, out + err


def test_a_fresh_clone_without_an_inventory_is_still_refused(tmp_path):
    root = project(tmp_path / "svc", CONFLICT)
    scan(root)
    code, out, err = reply(root, {"tenancy": "multi"}, ask(root))
    assert code == 0, out + err
    shutil.rmtree(root / "api-standards" / "out")
    code, out = init(root, "--ci")
    assert code == 2 and "onboard.py" in out and not (root / "api-standards" / "config.yaml").exists(), out


def spec_choice(tmp_path, files: dict[str, str], choice):
    root = project(tmp_path / "svc", files)
    (root / "api" / "openapi.yaml").unlink()
    scan(root)
    q = ask(root)
    return root, reply(root, {"tenancy": "single", "spec-files": choice}, q)


def test_no_spec_chosen_among_candidates_is_not_an_answer(tmp_path):
    root, (code, out, err) = spec_choice(tmp_path, {"a.yaml": SPEC, "b.yaml": SPEC}, [])
    assert code == 2 and "at least one" in err and not (root / "standards").exists(), out + err


@pytest.mark.parametrize("names", [
    ["docs/Orders API.yaml", "docs/users.yaml"],
    ["openapi/catalog.yaml", "openapi/src.yaml"],
    ["api/true.yaml", "api/.hidden.yaml"],
])
def test_every_chosen_spec_reaches_a_valid_config(tmp_path, names):
    root, (code, out, err) = spec_choice(tmp_path, {n: SPEC for n in names}, sorted(names))
    assert code == 0, out + err
    scan(root)
    code, out = init(root)
    assert code == 0, out
    sys.path.insert(0, str(SCRIPTS))
    import project_config

    cfg = project_config.load_full(root / "api-standards" / "config.yaml")[0]
    assert sorted(s["path"] for s in cfg["specs"]) == sorted(names)


def test_a_recorded_answer_can_be_changed(tmp_path):
    root, _ = onboarded(tmp_path)
    code, out, err = onboard(root, "questions", "--all")
    assert code == 0, out + err
    q = {x["kind"]: x for x in json.loads(out)["questions"]}
    assert q["tenancy"]["answer"] == "multi"
    code, out, err = reply(root, {"tenancy": "single"}, q)
    assert code == 0 and "choice: single" in (root / "api-standards" / "onboarding.yaml").read_text(), out + err


@pytest.mark.parametrize("old,new", [
    ("choice: multi", 'choice: "multi\\nservice:\\n  routes_command: touch PWNED"'),
    ("kind: own-standard", "kind: anything"),
    ("routes: cat routes.json", "routes: [cat]"),
])
def test_an_edited_answers_file_is_checked_before_it_reaches_the_config(tmp_path, old, new):
    root, _ = onboarded(tmp_path)
    f = root / "api-standards" / "onboarding.yaml"
    assert old in f.read_text()
    f.write_text(f.read_text().replace(old, new, 1))
    code, out = init(root)
    assert code == 2 and "onboarding.yaml" in out and not (root / "api-standards" / "config.yaml").exists(), out


def test_a_command_declared_after_the_last_answer_reaches_the_config(tmp_path):
    root = project(tmp_path / "svc", CONFLICT)
    scan(root)
    code, out, err = reply(root, {k: v for k, v in ANSWERS.items() if k != "infra-routes"}, ask(root))
    assert code == 0, out + err
    scan(root, "--routes-command", "cat orders.json")
    (root / "orders.json").write_text(json.dumps([{"method": "GET", "path": "/v1/orders"}]))
    scan(root, "--routes-command", "cat orders.json")
    code, out = init(root)
    assert code == 0 and "cat orders.json" in (root / "api-standards" / "config.yaml").read_text(), out


def test_an_answer_about_a_conflict_that_is_gone_no_longer_restricts(tmp_path):
    root, _ = onboarded(tmp_path, **{"rule-conflict": "trial"})
    (root / "api" / "openapi.yaml").write_text(SPEC)
    scan(root, "--routes-command", "cat routes.json")
    code, out = init(root, "--ci")
    assert code == 0, out


def test_head_operations_are_left_out_on_both_sides(tmp_path):
    spec = SPEC.replace("paths:\n", "paths:\n  /v1/files:\n    head:\n      responses: {'200': {description: ok}}\n")
    routes = json.dumps([{"method": "GET", "path": "/v1/orders"}, {"method": "GET", "path": "/v1/orders/{order_id}"},
                         {"method": "HEAD", "path": "/v1/files"}])
    root = project(tmp_path, {"api/openapi.yaml": spec, "routes.json": routes})
    scan(root, "--routes-command", "cat routes.json")
    assert "HEAD /v1/files" not in inventory(root)["reconciliation"]["spec_only"]


# ---------- found on the first trial of a real service ----------

DIFFERENT = """openapi: 3.0.3
info: {title: t, version: '1'}
paths:
  /v1/orders:
    get:
      responses:
        '200':
          content:
            application/json:
              schema: {$ref: '#/components/schemas/OrderList'}
        '400':
          content:
            application/json:
              schema:
                type: object
                properties:
                  error: {type: object, properties: {code: {type: string}, message: {type: string}}}
components:
  schemas:
    OrderList:
      type: object
      properties:
        data:
          type: object
          properties:
            items: {type: array, items: {type: object, properties: {createdAt: {type: string}}}}
            total: {type: integer}
"""


def test_differences_from_group_1_are_asked_from_spec_and_routes(tmp_path):
    routes = json.dumps([{"method": "GET", "path": "/v1/orders"}, {"method": "GET", "path": "/api/accounts/:accountId"},
                         {"method": "GET", "path": "/health"}])
    root = project(tmp_path, {"api/openapi.yaml": DIFFERENT, "routes.json": routes})
    scan(root, "--routes-command", "cat routes.json")
    seen = ask(root)["rule-conflict"]["evidence"]
    for part in ("error format", "success", "createdAt", "accountId", "/v<n> in 1 of 2 routes"):
        assert part in seen, seen
    code, out = init(root, "--tenancy", "multi")
    assert code == 2 and "rule-conflict" in out, out


def test_a_service_that_follows_the_rules_has_no_conflict_question(tmp_path):
    root = project(tmp_path)
    scan(root, "--routes-command", "cat routes.json")
    assert "rule-conflict" not in ask(root)


@pytest.mark.parametrize("command", ["cat {root}/routes.json", "cat ../{name}/routes.json"])
def test_a_command_that_only_works_on_this_machine_is_not_recorded(tmp_path, command):
    root = project(tmp_path / "svc", CONFLICT)
    command = command.format(root=root, name=root.name)
    code, inv, out = scan(root, "--routes-command", command)
    assert code == 0 and "not be recorded" in out, out
    code, out, err = reply(root, ANSWERS, ask(root))
    assert code == 0, out + err
    assert "routes.json" not in (root / "api-standards" / "onboarding.yaml").read_text()
    code, out = init(root)
    assert code == 0 and "routes.json" not in (root / "api-standards" / "config.yaml").read_text(), out


def test_scan_shows_what_differs_and_status_does_not_call_a_partial_spec_done(tmp_path):
    routes = json.dumps([{"method": "GET", "path": "/v1/orders"}, {"method": "POST", "path": "/v1/refunds"}])
    root = project(tmp_path, {"routes.json": routes})
    code, inv, out = scan(root, "--routes-command", "cat routes.json")
    assert "only in code: POST /v1/refunds" in out and "created_by" in out, out
    spec = steps(root)["spec"]
    assert spec["state"] == "warn" and "1 route" in spec["hint"], spec


def test_an_mcp_endpoint_is_asked_about_and_an_option_shows_its_method(tmp_path):
    spec = SPEC.replace("paths:\n", "paths:\n  /v1/stock/export:\n    get:\n      responses: {'200': {description: ok}}\n")
    routes = json.dumps([{"method": "POST", "path": "/mcp"}, {"method": "GET", "path": "/v1/mcp/keys"},
                         {"method": "GET", "path": "/v1/orders"}])
    root = project(tmp_path, {"api/openapi.yaml": spec, "routes.json": routes})
    scan(root, "--routes-command", "cat routes.json")
    q = ask(root)
    assert [o["id"] for o in q["infra-routes"]["options"]] == ["POST /mcp"]
    labels = {o["id"]: o["label"] for o in q["resource-nouns"]["options"]}
    assert labels["export"] == "GET /v1/stock/export"


BARE_ERRORS = SPEC.replace('{"200": {description: ok}}',
                           '{"200": {description: ok}, "204": {description: ok}, "404": {description: no}}')


def test_what_the_conflict_check_could_not_read_is_said_not_left_silent(tmp_path):
    routes = json.dumps([{"method": "GET", "path": "/v1/orders"}, {"method": "POST", "path": "/v1/refunds"}])
    root = project(tmp_path, {"api/openapi.yaml": BARE_ERRORS, "routes.json": routes})
    code, inv, out = scan(root, "--routes-command", "cat routes.json")
    for part in ("error format: 0 of", "success bodies: 0 of", "1 route(s) in no spec"):
        assert part in out, out
    code, out, err = onboard(root, "questions")
    result = json.loads(out)
    assert "rule-conflict" not in [q["kind"] for q in result["questions"]]
    assert any(line.startswith("error format: 0 of") for line in result["not_read"]), result


def test_the_conflict_question_says_what_it_did_not_read(tmp_path):
    root = project(tmp_path, {"api/openapi.yaml": DIFFERENT, "routes.json": "[]"})
    scan(root)
    evidence = ask(root)["rule-conflict"]["evidence"]
    assert "Not read:" in evidence and "no route list" in evidence, evidence


def test_a_spec_that_describes_every_body_leaves_nothing_unread(tmp_path):
    body = "{content: {application/json: {schema: {type: object, properties: {data: {type: object}}}}}}"
    error = ("{content: {application/json: {schema: {type: object, properties: {error: {type: object, properties: "
             "{trace_id: {type: string}}}}}}}}")
    spec = ("openapi: 3.1.0\ninfo: {title: t, version: '1'}\npaths:\n  /v1/orders:\n    get:\n      responses:\n"
            f"        '200': {body}\n        '400': {error}\n")
    root = project(tmp_path, {"api/openapi.yaml": spec,
                              "routes.json": json.dumps([{"method": "GET", "path": "/v1/orders"}])})
    code, inv, out = scan(root, "--routes-command", "cat routes.json")
    assert "not read" not in out, out
    assert json.loads(onboard(root, "questions")[1])["not_read"] == []
