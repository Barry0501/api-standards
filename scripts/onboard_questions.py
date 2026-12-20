"""The owner's questions of onboard.py: what a machine must not decide, found in the inventory, answered by a person.

Every question comes from certain evidence, never from names that look alike (R-055). Its fingerprint covers its kind
and what it is about, so an answer stops counting when that changes. Answers are kept in api-standards/onboarding.yaml,
which a person commits; scripts/init.py refuses to write while a question is open (`gate`).
"""
import hashlib
import json
import re
from pathlib import Path

import yaml

import project_config

INFRA_WORDS = {"health", "healthz", "ready", "readyz", "live", "livez", "metrics", "ping", "version", "docs",
               "swagger", "openapi.json"}
CHOICES = {"tenancy": ("multi", "single"), "rule-conflict": ("migrate", "wait", "trial"),
           "own-standard": ("project-rules", "replace", "keep")}
LISTS = ("spec-files", "infra-routes", "resource-nouns")
HEADER = "# Written by api-standards `onboard.py answer`: decisions of the owner of this service. Commit this file.\n"


class Refused(Exception):
    """Nothing was written."""


def script(name: str) -> str:
    return str(Path(__file__).resolve().parent / name)


def fingerprint(kind: str, members: list[str]) -> str:
    return hashlib.sha256(json.dumps([kind, sorted(members)]).encode()).hexdigest()[:12]


def question(kind: str, text: str, members: list[str], options: list[tuple[str, str]], evidence: str = "",
             multi: bool = False) -> dict:
    return {"kind": kind, "fingerprint": fingerprint(kind, members), "question": text, "evidence": evidence,
            "multi": multi, "options": [{"id": i, "label": label} for i, label in options]}


def looks_like_infra(path: str) -> bool:
    """A health, metrics or docs path, or the MCP protocol endpoint itself (routes under it are an ordinary API)."""
    segments = [s for s in path.split("/") if s]
    return bool(set(segments) & INFRA_WORDS) or segments[-1:] == ["mcp"]


def portable(command: str) -> bool:
    """Whether a command names nothing outside the service: it goes into committed files and runs in CI."""
    return not re.search(r"""(^|[\s="'])(/|~)|(^|[\s="'/])\.\.(/|\s|$)""", command)


def some(found: list[str], n: int = 3) -> str:
    return ", ".join(found[:n]) + (f" (+{len(found) - n} more)" if len(found) > n else "")


def differences(inventory: dict) -> dict[str, str]:
    """kind -> what was seen, for the Group 1 differences that change what clients send or receive. Read from the specs
    and the route list only."""
    spec, routes = inventory["sources"]["spec"], inventory["sources"]["routes"]
    out = {}
    if spec.get("problem_json"):
        out["error-format"] = "error format: the spec declares application/problem+json"
    elif spec.get("error_responses_that_differ"):
        out["error-format"] = ("error format: not {\"error\": {..., \"trace_id\"}} in "
                               + some(spec["error_responses_that_differ"]))
    if spec.get("success_responses_that_differ"):
        out["response-shape"] = ("success responses without the data + pagination envelope: "
                                 + some(spec["success_responses_that_differ"]))
    if spec.get("fields_not_snake_case"):
        out["field-case"] = "fields not in snake_case: " + some(spec["fields_not_snake_case"], 8)
    lines = ([f"{r['method']} {r['path']}" for r in routes["items"]] if routes["status"] == "READ"
             else spec.get("served") or [])
    paths = sorted({path for path in (line.split(" ", 1)[1] for line in lines)
                    if not looks_like_infra(path)})
    params = set(spec.get("path_params_not_snake_case") or [])
    for path in paths:
        for segment in path.split("/"):
            name = segment[1:] if segment.startswith(":") else segment[1:-1] if segment.startswith("{") else ""
            if name and not re.fullmatch(r"[a-z][a-z0-9_]*", name):
                params.add(name)
    if params:
        out["path-param-case"] = "path parameters not in snake_case: " + some(sorted(params), 8)
    unversioned = [p for p in paths if not any(re.fullmatch(r"v\d+", s) for s in p.split("/"))]
    if unversioned:
        out["path-version"] = f"no /v<n> in {len(unversioned)} of {len(paths)} routes, e.g. {some(unversioned)}"
    return out


def unread(inventory: dict) -> list[str]:
    """What the conflict check could not look at. Said out loud, so that finding nothing is not read as compliant."""
    spec, routes = inventory["sources"]["spec"], inventory["sources"]["routes"]
    if spec["status"] != "READ":
        return ["no spec was read: response bodies, field names and the error format are not checked"]
    out = []
    bodies = spec.get("bodies_read") or {}
    for kind, label, what in (("errors", "error format", "error"), ("successes", "success bodies", "success")):
        judged, total = bodies.get(kind) or [0, 0]
        if not total and kind == "errors":
            out.append(f"{label}: the specs declare no error response")
        elif judged < total:
            out.append(f"{label}: {judged} of {total} {what} responses in the specs describe a body that can be read")
    unwritten = len(inventory["reconciliation"].get("code_only") or [])
    if unwritten:
        out.append(f"{unwritten} route(s) in no spec: their bodies and field names are not read")
    if routes["status"] != "READ":
        out.append("no route list: paths are checked from the specs only")
    return out


def detect(inventory: dict) -> list[dict]:
    src = inventory["sources"]
    spec, tables, rec = src["spec"], src["tables"], inventory["reconciliation"]
    setup_done = inventory.get("configured")   # the config already answers what it holds
    out = []
    if not setup_done:
        seen = (f"{tables['with_tenant_id']} of {tables['count']} tables have tenant_id"
                if tables["status"] == "READ" else "the tables were not read")
        out.append(question("tenancy", "Does every business table belong to a tenant?", [],
                            [("multi", "Multi-tenant: every table has tenant_id, taken only from the session"),
                             ("single", "Single organisation: no tenant_id")], seen))
        candidates = spec.get("candidates") or []
        if len(candidates) != 1 and spec.get("chosen_by") != "config":
            options = [(c, c) for c in candidates] or [("none-yet", "There is no spec yet: it will be written")]
            out.append(question("spec-files", "Which files are the specs of this service?", candidates, options,
                                f"{len(candidates)} OpenAPI files with paths", multi=True))
    differs = differences(inventory)
    if differs:
        out.append(question(
            "rule-conflict",
            "The service differs on the wire from Group 1 rules, which a project can neither waive nor override; "
            "changing it changes what clients send or receive. What happens?", list(differs),
            [("migrate", "Change the service to the conventions (clients must change too)"),
             ("wait", "Stop onboarding until the owners of api-standards decide about rules.md"),
             ("trial", "Try it anyway: reports only, no CI gate")],
            "; ".join(differs.values()) + "".join(f". Not read: {line}" for line in unread(inventory))
            + ". Read from the specs and the route list: what only the handler code does is not seen"))
    standard = src["standards"]["own_standard"]
    if standard:
        out.append(question("own-standard", "This service has an API standard of its own. How does it relate to "
                            "api-standards?", standard,
                            [("project-rules", "Add its rules as project rules (they may only add or tighten)"),
                             ("replace", "api-standards replaces it"),
                             ("keep", "Keep it as it is for now; decide later")], ", ".join(standard)))
    infra = sorted(r for r in rec.get("code_only") or [] if looks_like_infra(r.split(" ", 1)[1]))
    if infra:
        out.append(question("infra-routes", "Which of these routes are not a client API (health, metrics, docs)?",
                            infra, [(r, r) for r in infra], "served by the code, in no spec", multi=True))
    words = spec.get("segments_not_plural") or []
    if words and not setup_done:
        unwritten = len(rec.get("code_only") or [])
        out.append(question("resource-nouns", "Which of these URL segments are resource names that do not end in "
                            "\"s\"? Leave out verbs and groupings.", words,
                            [(w, (spec.get("segment_examples") or {}).get(w, w)) for w in words],
                            "from the paths of the specs only"
                            + (f"; {unwritten} routes of the code are in no spec and are not looked at" if unwritten else ""),
                            multi=True))
    return out


# ---------- the files ----------

def plain(value) -> bool:
    return isinstance(value, str) and value.isprintable() and bool(value)


def well_formed(data) -> bool:
    """The committed file can be edited by hand, and what it holds reaches the config and commands that are run."""
    if not isinstance(data, dict) or data.get("version") != 1 or not isinstance(data.get("answers"), list):
        return False
    for a in data["answers"]:
        if not isinstance(a, dict) or not {"kind", "fingerprint", "choice"} <= set(a):
            return False
        kind, choice = a["kind"], a["choice"]
        if kind in CHOICES:
            if choice not in CHOICES[kind]:
                return False
        elif kind not in LISTS or not isinstance(choice, list) or not all(map(plain, choice)):
            return False
    commands, specs = data.get("commands") or {}, data.get("specs") or []
    return (isinstance(commands, dict) and set(commands) <= {"routes", "error_codes"}
            and all(map(plain, commands.values())) and isinstance(specs, list) and all(map(plain, specs)))


def load_answers(root: Path) -> dict:
    name = project_config.answers_path(root)
    path = root / name
    if not path.exists():
        return {"version": 1, "answers": []}
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, yaml.YAMLError) as e:
        raise Refused(f"{name} cannot be read ({type(e).__name__}): repair it or restore it from git") from e
    if not well_formed(data):
        raise Refused(f"{name} cannot be read: it holds something onboard.py never writes; repair it or restore it")
    return data


def answered(root: Path, kind: str):
    """The recorded choice for a kind, or None (also when the file cannot be read: open_questions says so)."""
    try:
        return next((a["choice"] for a in load_answers(root)["answers"] if a["kind"] == kind), None)
    except Refused:
        return None


def load_inventory(root: Path) -> dict | None:
    path = root / project_config.onboard_dir(root) / "inventory.json"
    if not path.exists():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as e:
        raise Refused(f"the inventory cannot be read: run onboard.py scan again") from e


def current_choices(data: dict, inventory: dict | None) -> dict:
    """kind -> choice, without a rule conflict that the spec read now no longer has."""
    choices = {a["kind"]: a["choice"] for a in data["answers"]}
    if inventory and inventory["sources"]["spec"]["status"] == "READ" and not differences(inventory):
        choices.pop("rule-conflict", None)
    return choices


def open_questions(root: Path) -> tuple[list[dict], list[str]]:
    """(questions without an answer, other reasons nothing should be written yet)."""
    try:
        data, inventory = load_answers(root), load_inventory(root)
    except Refused as e:
        return [], [str(e)]
    blocked = []
    choices = current_choices(data, inventory)
    if choices.get("rule-conflict") == "wait":
        blocked.append("rule-conflict is answered `wait`: onboarding stops until rules.md is decided")
    if inventory is None:
        # a clone holds the answers but not the inventory, so what is still open is not known
        configured = project_config.is_legacy(root) or (root / project_config.FOLDER_CONFIG).is_file()
        if (root / project_config.answers_path(root)).exists() and not configured:
            blocked.append("no inventory in this checkout: run onboard.py scan")
        return [], blocked
    blocked += [f"the scan could not read {name}: {source['reason']}"
                for name, source in inventory["sources"].items() if source["status"] == "ERROR"]
    specs = [s for s in choices.get("spec-files") or [] if s != "none-yet"]
    read = [f["path"] for f in inventory["sources"]["spec"].get("files") or []]
    if specs and not inventory.get("configured") and sorted(specs) != sorted(read):
        blocked.append("the answers name specs the inventory has not read: run onboard.py scan again")
    given = {a["fingerprint"] for a in data["answers"]}
    return [q for q in detect(inventory) if q["fingerprint"] not in given], blocked


def next_step(root: Path, blocked: list[str]) -> str:
    if blocked:
        return "; ".join(blocked)
    trial = answered(root, "rule-conflict") == "trial"
    return f"python3 {script('init.py')} --root {root}" + ("" if trial else "  (add --ci for the CI workflow)")


def to_markdown(questions: list[dict]) -> str:
    out = []
    for q in questions:
        out.append(f"## {q['kind']} ({q['fingerprint']})\n\n{q['question']}\n")
        if q["evidence"]:
            out.append(f"Evidence: {q['evidence']}\n")
        out.append("Choose " + ("any number" if q["multi"] else "one") + ":")
        out += [f"- `{o['id']}`: {o['label']}" for o in q["options"]]
        out.append("")
    return "\n".join(out)


def ask(root: Path, fmt: str, everything: bool = False) -> int:
    inventory = load_inventory(root)
    if inventory is None:
        raise Refused(f"no inventory yet: run python3 {script('onboard.py')} scan --root {root}")
    given = {a["fingerprint"]: a["choice"] for a in load_answers(root)["answers"]}
    questions, blocked = open_questions(root)
    if everything:
        questions = [{**q, "answer": given.get(q["fingerprint"])} for q in detect(inventory)]
    (root / project_config.onboard_dir(root) / "pending.json").write_text(json.dumps({"questions": questions}, indent=2) + "\n", encoding="utf-8")
    if fmt == "markdown":
        for line in unread(inventory):
            print(f"> Not read by the conflict check: {line}")
        if questions:
            print(to_markdown(questions))
        else:
            print(f"No question is open. Next: {next_step(root, blocked)}")
        return 0
    out = {"questions": questions, "blocked": blocked, "not_read": unread(inventory)}
    if questions:
        out["answers_file"] = {"answers": [{"fingerprint": "<fingerprint>", "choice": "<id, or a list of ids>"}]}
    else:
        out["next"] = next_step(root, blocked)
    print(json.dumps(out, indent=2))
    return 0


def validated(current: list[dict], raw) -> list[dict]:
    """The answers of the file as records, or Refused: all of them count or none does."""
    given = raw.get("answers") if isinstance(raw, dict) else None
    if not isinstance(given, list) or not given:
        raise Refused('the answers file is {"answers": [{"fingerprint": "...", "choice": ...}]}')
    by_print = {q["fingerprint"]: q for q in current}
    out, seen = [], set()
    for a in given:
        fp = a.get("fingerprint") if isinstance(a, dict) else None
        q = by_print.get(fp)
        if q is None:
            raise Refused(f"{fp!r} is not a question (stale or unknown): run onboard.py questions again")
        if fp in seen:
            raise Refused(f"{q['kind']} is answered twice")
        seen.add(fp)
        choice, ids = a.get("choice"), [o["id"] for o in q["options"]]
        if q["multi"]:
            if not isinstance(choice, list) or not all(c in ids for c in choice):
                raise Refused(f"{q['kind']}: choice is a list of ids from {ids}")
        if q["kind"] == "spec-files" and not choice:
            raise Refused("spec-files: choose at least one")
        if not q["multi"] and choice not in ids:
            raise Refused(f"{q['kind']}: choice is one of {ids}")
        out.append({"kind": q["kind"], "fingerprint": fp, "choice": choice})
    return out


def answer(root: Path, file: Path | None, now: str) -> int:
    if file is None:
        raise Refused("answer needs --file answers.json")
    inventory = load_inventory(root)
    if inventory is None:
        raise Refused("no inventory: run onboard.py scan, then questions")
    try:
        raw = json.loads(file.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError) as e:
        raise Refused(f"cannot read {file}: {e}") from e
    records = validated(detect(inventory), raw)

    data = load_answers(root)
    kinds = {r["kind"] for r in records}
    data["answers"] = sorted([a for a in data["answers"] if a["kind"] not in kinds]
                             + [{**r, "at": now} for r in records], key=lambda a: a["kind"])
    # what was declared for the scan, so that init.py can put it in the config
    src = inventory["sources"]
    commands = {name: src[source]["command"] for name, source in (("routes", "routes"), ("error_codes", "error_codes"))
                if src[source].get("status") == "READ" and portable(src[source].get("command") or "/")}
    data["commands"] = {**(data.get("commands") or {}), **commands}
    if src["spec"].get("status") == "READ":
        data["specs"] = [f["path"] for f in src["spec"]["files"]]
    name = project_config.answers_path(root)
    path = root / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(HEADER + yaml.safe_dump(data, sort_keys=False), encoding="utf-8")

    questions, blocked = open_questions(root)
    print(f"recorded {len(records)} answer(s) in {name}; {len(questions)} question(s) open")
    print(f"Next: python3 {script('onboard.py')} questions --root {root}" if questions
          else f"Next: {next_step(root, blocked)}")
    return 0


def gate(root: Path) -> dict:
    """For init.py: why it must not write, and what a new config takes from the answers."""
    questions, blocked = open_questions(root)
    blocked = [f"open question `{q['kind']}`: {q['question']}" for q in questions] + blocked
    out = {"blocked": blocked, "ci_allowed": True}
    try:
        data, inventory = load_answers(root), load_inventory(root)
    except Refused:
        return out   # open_questions has said why
    choices = current_choices(data, inventory)
    sources = (inventory or {}).get("sources") or {}
    commands = dict(data.get("commands") or {})   # what the last scan ran is newer than what an answer recorded
    for name in ("routes", "error_codes"):
        if (sources.get(name) or {}).get("status") == "READ" and sources[name].get("command"):
            commands[name] = sources[name]["command"]
    commands = {name: command for name, command in commands.items() if portable(command)}
    infra = choices.get("infra-routes") or []
    specs = ([s for s in choices.get("spec-files") or [] if s != "none-yet"]
             or [f["path"] for f in (sources.get("spec") or {}).get("files") or []] or data.get("specs") or [])
    out.update(
        ci_allowed=choices.get("rule-conflict") != "trial",
        tenancy=choices.get("tenancy"),
        specs=specs,
        plural_allowlist=[w for w in choices.get("resource-nouns") or [] if project_config.SEGMENT.match(w)],
        infra_routes=infra,
        routes_command=commands.get("routes"),
        error_codes_command=commands.get("error_codes"),
    )
    return out
