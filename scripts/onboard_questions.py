"""The owner's questions of onboard.py: what a machine must not decide, found in the inventory, answered by a person.

Every question comes from certain evidence, never from names that look alike (R-055). Its fingerprint covers its kind
and what it is about, so an answer stops counting when that changes. Answers are kept in standards/onboarding.yaml,
which a person commits; scripts/init.py refuses to write while a question is open (`gate`).
"""
import hashlib
import json
from pathlib import Path

import yaml

import project_config

ANSWERS = Path("standards") / "onboarding.yaml"
WORK = Path(".api-standards") / "onboard"
INVENTORY = WORK / "inventory.json"
PENDING = WORK / "pending.json"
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
    if spec.get("problem_json"):
        params = spec.get("path_params_not_snake_case") or []
        out.append(question(
            "rule-conflict",
            "The spec declares application/problem+json errors. ERR-001 requires {\"error\": {...}}, is Group 1 and "
            "cannot be waived or overridden by a project. What happens?", ["error-format"],
            [("migrate", "Change the service to ERR-001 (clients must change too)"),
             ("wait", "Stop onboarding until the owners of api-standards decide about rules.md"),
             ("trial", "Try it anyway: reports only, no CI gate")],
            "other things that differ: path parameters not in snake_case: " + (", ".join(params) or "none")))
    standard = src["standards"]["own_standard"]
    if standard:
        out.append(question("own-standard", "This service has an API standard of its own. How does it relate to "
                            "api-standards?", standard,
                            [("project-rules", "Add its rules as project rules (they may only add or tighten)"),
                             ("replace", "api-standards replaces it"),
                             ("keep", "Keep it as it is for now; decide later")], ", ".join(standard)))
    infra = sorted(r for r in rec.get("code_only") or [] if set(r.split(" ", 1)[1].split("/")) & INFRA_WORDS)
    if infra:
        out.append(question("infra-routes", "Which of these routes are not a client API (health, metrics, docs)?",
                            infra, [(r, r) for r in infra], "served by the code, in no spec", multi=True))
    words = spec.get("segments_not_plural") or []
    if words and not setup_done:
        out.append(question("resource-nouns", "Which of these URL segments are resource names that do not end in "
                            "\"s\"? Leave out verbs and groupings.", words,
                            [(w, (spec.get("segment_examples") or {}).get(w, w)) for w in words],
                            "from the paths of the spec", multi=True))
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
    path = root / ANSWERS
    if not path.exists():
        return {"version": 1, "answers": []}
    try:
        data = yaml.safe_load(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, yaml.YAMLError) as e:
        raise Refused(f"{ANSWERS} cannot be read ({type(e).__name__}): repair it or restore it from git") from e
    if not well_formed(data):
        raise Refused(f"{ANSWERS} cannot be read: it holds something onboard.py never writes; repair it or restore it")
    return data


def answered(root: Path, kind: str):
    """The recorded choice for a kind, or None (also when the file cannot be read: open_questions says so)."""
    try:
        return next((a["choice"] for a in load_answers(root)["answers"] if a["kind"] == kind), None)
    except Refused:
        return None


def load_inventory(root: Path) -> dict | None:
    path = root / INVENTORY
    if not path.exists():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as e:
        raise Refused(f"{INVENTORY} cannot be read: run onboard.py scan again") from e


def current_choices(data: dict, inventory: dict | None) -> dict:
    """kind -> choice, without a rule conflict that the spec read now no longer has."""
    choices = {a["kind"]: a["choice"] for a in data["answers"]}
    if inventory and inventory["sources"]["spec"]["status"] == "READ" and not inventory["sources"]["spec"]["problem_json"]:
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
        if (root / ANSWERS).exists() and not (root / "api-standards.config.yaml").exists():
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
    (root / PENDING).write_text(json.dumps({"questions": questions}, indent=2) + "\n", encoding="utf-8")
    if fmt == "markdown":
        if questions:
            print(to_markdown(questions))
        else:
            print(f"No question is open. Next: {next_step(root, blocked)}")
        return 0
    out = {"questions": questions, "blocked": blocked}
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
                if src[source].get("status") == "READ" and src[source].get("command")}
    data["commands"] = {**(data.get("commands") or {}), **commands}
    if src["spec"].get("status") == "READ":
        data["specs"] = [f["path"] for f in src["spec"]["files"]]
    path = root / ANSWERS
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(HEADER + yaml.safe_dump(data, sort_keys=False), encoding="utf-8")

    questions, blocked = open_questions(root)
    print(f"recorded {len(records)} answer(s) in {ANSWERS}; {len(questions)} question(s) open")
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
