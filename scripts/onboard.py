#!/usr/bin/env python3
"""Read an existing service before setting it up (docs/purpose.md, step 1).

    python3 <api-standards>/scripts/onboard.py [status] --root <service> [--json]
    python3 <api-standards>/scripts/onboard.py scan      --root <service> [--routes-command CMD] ...
    python3 <api-standards>/scripts/onboard.py questions --root <service>
    python3 <api-standards>/scripts/onboard.py answer    --root <service> --file answers.json

status     the checklist: what is there, what is missing and the command that fixes it. Reads only: it writes nothing
           and runs no code of the service. Always exits 0.
scan       the inventory: routes, specs, tables, error codes, the service's own standard. Writes
           api-standards/out/onboard/inventory.json. It runs only a command someone declared (--routes-command,
           --error-codes-command, or service.* in the config). Exit 2 when a declared command or a source it was
           pointed at cannot be read. A source nobody pointed it at is NOT RUN, never an empty success.
questions  what only the owner can decide, from the inventory (onboard_questions.py).
answer     records the owner's answers in api-standards/onboarding.yaml.

It never writes the service's setup: scripts/init.py does, and refuses while a question is open. A service set up
before the api-standards/ folder keeps its places (.api-standards/onboard/, standards/onboarding.yaml).
"""
import sys
from pathlib import Path
from typing import NamedTuple

sys.path.insert(0, str(Path(__file__).resolve().parent))
import toolchain  # noqa: E402

if __name__ == "__main__":
    toolchain.reexec_in_venv(__file__)

import argparse  # noqa: E402
import datetime as dt  # noqa: E402
import json  # noqa: E402
import os  # noqa: E402
import re  # noqa: E402
import shutil  # noqa: E402
import subprocess  # noqa: E402

import yaml  # noqa: E402

import check_error_codes  # noqa: E402
import check_migrations  # noqa: E402
import onboard_questions as oq  # noqa: E402
import project_config  # noqa: E402
import resolve_spec  # noqa: E402
import route_match  # noqa: E402
import route_recipes  # noqa: E402
import run_tool  # noqa: E402

STANDARDS = toolchain.STANDARDS
SKIP_DIRS = {"node_modules", "target", "vendor", "dist", "build", ".git", ".api-standards"}
OUTPUT = f"{project_config.FOLDER}/out/"
SPEC_HEAD = re.compile(r'^(openapi:\s*["\']?3|\s*\{?\s*"openapi"\s*:\s*"3)', re.M)


class Unusable(Exception):
    """The command cannot run as asked: exit 2."""


def git(root: Path, *args: str) -> str | None:
    """Output of a read-only git command, or None. --no-optional-locks: status must not rewrite the index."""
    try:
        p = subprocess.run(["git", "--no-optional-locks", "-C", str(root), *args], capture_output=True, text=True,
                           timeout=60)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return p.stdout.strip() if p.returncode == 0 else None


def repo_files(root: Path) -> list[str]:
    """The service's files, repo-relative and sorted: what git would see, else a walk. Never build output."""
    listed = git(root, "ls-files", "-co", "--exclude-standard", "-z")
    if listed is None:
        listed = "\0".join(str(Path(d, f).relative_to(root)) for d, dirs, names in os.walk(root)
                           if not dirs.__setitem__(slice(None), [x for x in dirs if x not in SKIP_DIRS])
                           for f in names)
    out = []
    for name in listed.split("\0"):
        parts = Path(name).parts
        if (name and not SKIP_DIRS & set(parts[:-1]) and not Path(name).as_posix().startswith(OUTPUT)
                and (root / name).is_file()):
            out.append(Path(name).as_posix())
    return sorted(out)


def load_config(root: Path) -> tuple[dict | None, str | None]:
    """(config, None), (None, None) without a config file, or (None, why it cannot be read)."""
    try:
        path = project_config.config_path(root)
        if not path.exists():
            return None, None
        return project_config.load_full(path)[0], None
    except project_config.ConfigError as e:
        return None, str(e)


def read_yaml(path: Path):
    try:
        return yaml.safe_load(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, yaml.YAMLError):
        return None


def spec_candidates(root: Path, files: list[str]) -> tuple[list[str], list[str]]:
    """(files that are an OpenAPI 3 document with at least one path, files that start like one and do not parse).
    The shared schema copy has no path."""
    found, broken = [], []
    for name in files:
        if not name.endswith((".yaml", ".yml", ".json")):
            continue
        try:
            text = (root / name).read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            continue
        if SPEC_HEAD.search(text):
            doc = read_yaml(root / name)
            if isinstance(doc, dict) and doc.get("paths"):
                found.append(name)
            elif doc is None:
                broken.append(name)
    return found, broken


# A rule book by its name: a folder or a Markdown file called api-design, API_CONVENTIONS, api-guidelines, ...
RULE_BOOK = re.compile(r"((rest|http)[-_ ]?)?api([-_ ]?(design|standards?|conventions?|guidelines?|rules|style|guide))+"
                       r"([-_ ]?v\d+)?", re.I)
IN_API_FOLDER = {"design", "conventions", "standards", "guidelines"}   # docs/api/<one of these>.md


def own_standard(files: list[str]) -> list[str]:
    listed = set(files)
    # a copy or checkout of api-standards itself, wherever it sits
    kit = [d for f in files for d in Path(f).parents if d.name == project_config.FOLDER
           and {(d / "VERSION").as_posix(), (d / "config.yaml").as_posix()} & listed]
    kit += [Path(f).parents[1] for f in files if f.endswith("/rules/registry.yaml")
            and (Path(f).parents[1] / "VERSION").as_posix() in listed]

    def rule_book(f: str) -> bool:
        path = Path(f)
        return (path.suffix.lower() in (".md", ".mdx") and path.parts[0] != project_config.FOLDER
                and ("src" not in path.parts or "docs" in path.parts) and not set(kit) & set(path.parents)
                and (any(RULE_BOOK.fullmatch(part) for part in (*path.parts[:-1], path.stem))
                     or (path.parent.name.lower() == "api" and path.stem.lower() in IN_API_FOLDER)))

    return [f for f in files if f == ".api-check.json" or re.fullmatch(r"\.spectral\.(ya?ml|json|js|mjs)", f)
            or f.startswith("standard/rules/") or rule_book(f)]


def ontology_files(files: list[str]) -> list[str]:
    return [f for f in files if f.endswith(".ontology.yaml") or re.match(r"ontology/modules/[^/]+\.ya?ml$", f)]


class Choice(NamedTuple):
    specs: list[str]        # to read
    why: str                # why none, or why what there is cannot be trusted
    candidates: list[str]
    chosen_by: str
    error: bool = False     # something that looks like a spec could not be read


def chosen_specs(root: Path, given: list[str], cfg: dict | None, files: list[str]) -> Choice:
    """Named by a person (flag, config, answer), else the only candidate: never a guess. A spec a person named is read
    even when it is missing, so that it is an error and not left out."""
    candidates, broken = spec_candidates(root, files)
    if given:
        return Choice(given, "", candidates, "flag")
    if cfg:
        declared_specs = [s["path"] for s in cfg["specs"]]
        if candidates or broken or any((root / p).is_file() for p in declared_specs):
            return Choice(declared_specs, "", candidates, "config")
        return Choice([], f"the config declares {', '.join(declared_specs)}, not written yet", candidates, "config")
    answered = [p for p in oq.answered(root, "spec-files") or [] if p != "none-yet"]
    if answered:
        return Choice(answered, "", candidates, "answer")
    if broken:
        return Choice([], f"{', '.join(broken)} looks like a spec and does not parse: repair it, or name the specs "
                          "with --spec", candidates, "", True)
    if len(candidates) == 1:
        return Choice(candidates, "", candidates, "only-candidate")
    why = ("no OpenAPI 3 file with paths was found" if not candidates else
           f"{len(candidates)} OpenAPI files: answer the spec-files question, or pass --spec")
    return Choice([], why, candidates, "")


# ---------- the sources of the inventory ----------

def declared(flag: str | None, cfg: dict | None, key: str) -> str | None:
    return flag or ((cfg or {}).get("service") or {}).get(key)


def run_command(root: Path, command: str, what: str, keys: tuple[str, ...]) -> list[dict]:
    env = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}
    _, data = run_tool.run(what, command, valid_exits={0}, cwd=root, shell=True, empty_ok=False, env=env)
    if not isinstance(data, list) or not data or not all(
            isinstance(d, dict) and all(isinstance(d.get(k), str) for k in keys) for d in data):
        raise run_tool.ToolFailure(f"{what} must print a non-empty JSON list of objects with {', '.join(keys)}")
    return data


def read_routes(root: Path, command: str | None) -> dict:
    if not command:
        return {"status": "NOT RUN", "reason": "no route command declared: pass --routes-command or set "
                                               "service.routes_command (onboard status names the recipe)"}
    try:
        data = run_command(root, command, "routes command", ("method", "path"))
    except run_tool.ToolFailure as e:
        return {"status": "ERROR", "reason": str(e), "command": command}
    items = sorted({(d["method"].upper(), d["path"], str(d.get("location") or "")) for d in data})
    return {"status": "READ", "command": command, "count": len(items),
            "items": [{"method": m, "path": p, "location": loc} for m, p, loc in items]}


def walk_keys(node):
    if isinstance(node, dict):
        for k, v in node.items():
            yield str(k)
            yield from walk_keys(v)
    elif isinstance(node, list):
        for v in node:
            yield from walk_keys(v)


def refs_of(node):
    if isinstance(node, dict):
        if isinstance(node.get("$ref"), str):
            yield node["$ref"]
        for v in node.values():
            yield from refs_of(v)
    elif isinstance(node, list):
        for v in node:
            yield from refs_of(v)


def follow(node, at: Path) -> tuple[dict, Path]:
    """A node with its references followed, and the file it is then in."""
    for _ in range(10):
        if not isinstance(node, dict) or "$ref" not in node:
            break
        file_part, _, fragment = node["$ref"].partition("#")
        at = (at.parent / file_part).resolve() if file_part else at
        node = resolve_spec.pointer(resolve_spec.load(at), fragment)
    return node if isinstance(node, dict) else {}, at


def properties_of(schema, at: Path) -> tuple[dict | None, Path]:
    """The properties a schema declares itself, or None when that is not all of them (composition)."""
    schema, at = follow(schema, at)
    props = schema.get("properties")
    composed = any(k in schema for k in ("allOf", "oneOf", "anyOf"))
    return (props if isinstance(props, dict) and not composed else None), at


def response_differences(items: dict, files: dict) -> tuple[list[str], list[str], dict]:
    """(error responses that are not {"error": {..., "trace_id"}}, success responses without the data envelope,
    {"errors" | "successes": [how many a schema could be judged for, how many there are]}). Only what a schema says
    for certain: nothing is read from a missing or composed one, and the counts say how much that is."""
    errors, successes, counts = [], [], {"errors": [0, 0], "successes": [0, 0]}
    for path, item in items.items():
        for method, operation in item.items():
            if method not in route_match.HTTP_METHODS or not isinstance(operation, dict):
                continue
            for status, response in (operation.get("responses") or {}).items():
                status = str(status)
                kind = "errors" if status[:1] in ("4", "5") else "successes" if status[:1] == "2" else None
                if kind is None or status in ("204", "205") or method == "head":
                    continue
                response, at = follow(response, files[path])
                judged, differs = False, False
                for media, content in (response.get("content") or {}).items():
                    if not str(media).split(";")[0].strip().endswith("json"):
                        continue
                    props, inside = properties_of((content or {}).get("schema"), at)
                    if props is None:
                        continue
                    if kind == "errors":
                        error = properties_of(props["error"], inside)[0] if "error" in props else {}
                        judged, differs = judged or error is not None, differs or (
                            error is not None and "trace_id" not in error)
                    else:
                        data = properties_of(props["data"], inside)[0] if "data" in props else None
                        paged = data and "items" in data and {"total", "page", "page_size", "limit"} & set(data)
                        judged, differs = True, differs or bool("data" not in props or paged)
                counts[kind][0] += judged
                counts[kind][1] += 1
                if differs:
                    (errors if kind == "errors" else successes).append(f"{method.upper()} {path} {status}")
    return errors, successes, counts


def field_names(node):
    if isinstance(node, dict):
        if isinstance(node.get("properties"), dict):
            yield from (str(k) for k in node["properties"])
        for v in node.values():
            yield from field_names(v)
    elif isinstance(node, list):
        for v in node:
            yield from field_names(v)


def read_spec(root: Path, name: str) -> tuple[list, dict, dict]:
    """(the spec and every file it refers to, path -> path item with references followed, path -> the file the item is
    in). Raises when a part of it cannot be read."""
    start = (root / name).resolve()
    docs, todo = {}, [start]
    while todo:
        path = todo.pop()
        if path in docs:
            continue
        docs[path] = resolve_spec.load(path)
        for ref in refs_of(docs[path]):
            file_part = ref.partition("#")[0]
            if "://" in file_part:
                raise ValueError(f"the remote reference {ref} is not read")
            if file_part:
                todo.append((path.parent / file_part).resolve())
    doc = docs[start]
    if not isinstance(doc, dict) or not isinstance(doc.get("paths"), dict) or not doc["paths"]:
        raise ValueError("not an OpenAPI document with paths")
    items, files = {}, {}
    for key, item in doc["paths"].items():
        at, hops = start, 0
        while isinstance(item, dict) and "$ref" in item and hops < 10:
            file_part, _, fragment = item["$ref"].partition("#")
            at = (at.parent / file_part).resolve() if file_part else at
            item, hops = resolve_spec.pointer(docs[at], fragment), hops + 1
        if not isinstance(item, dict) or "$ref" in item:
            raise ValueError(f"the path item of {key} cannot be read")
        items[str(key)], files[str(key)] = item, at
    return list(docs.values()), items, files


def spec_evidence(items: dict) -> tuple[set[str], dict[str, str]]:
    """(path parameters that are not snake_case, URL segments that do not end in "s", each with a path that has it).
    The last segment of a POST-only path is an action (/orders/{order_id}/publish, /auth/login), not a resource."""
    params, segments = set(), {}
    for path, item in items.items():
        parts = [s for s in path.split("/") if s]
        methods = {m for m in item if m in route_match.HTTP_METHODS}
        for i, seg in enumerate(parts):
            if seg.startswith("{"):
                if not re.fullmatch(r"\{[a-z][a-z0-9_]*\}", seg):
                    params.add(seg.strip("{}"))
                continue
            action = i == len(parts) - 1 and methods == {"post"}
            if not action and not re.fullmatch(r"v\d+", seg) and seg != "api" and not seg.endswith("s"):
                segments.setdefault(seg, f"{min(methods).upper()} {path}" if methods else path)
    return params, segments


def read_specs(root: Path, choice: Choice) -> dict:
    out = {"candidates": choice.candidates, "chosen_by": choice.chosen_by}
    if not choice.specs:
        return {**out, "status": "ERROR" if choice.error else "NOT RUN", "reason": choice.why}
    files, params, segments, codes, served, problem = [], set(), {}, set(), set(), False
    errors, successes, fields = [], [], set()
    judged = {"errors": [0, 0], "successes": [0, 0]}
    for name in choice.specs:
        try:
            docs, items, where = read_spec(root, name)
            bad_errors, bad_successes, counts = response_differences(items, where)
            codes |= {code for code, _ in check_error_codes.spec_codes(root / name)}
        except (OSError, UnicodeDecodeError, yaml.YAMLError, ValueError, KeyError, IndexError, TypeError) as e:
            return {**out, "status": "ERROR", "reason": f"{name} cannot be read: {e}"}
        doc = resolve_spec.load((root / name).resolve())
        prefix = route_match.server_prefix(doc)
        operations = [(m.upper(), route_match.norm_route(prefix + path)) for path, item in items.items()
                      for m in item if m in route_match.HTTP_METHODS]
        files.append({"path": name, "openapi": str(doc.get("openapi")), "operations": len(operations)})
        served |= set(operations)
        more_params, more_segments = spec_evidence(items)
        params |= more_params
        errors += bad_errors
        successes += bad_successes
        judged = {kind: [a + b for a, b in zip(judged[kind], counts[kind])] for kind in judged}
        fields |= {f for d in docs for f in field_names(d) if re.search(r"[a-z0-9][A-Z]|^[A-Z]", f)}
        segments = {**more_segments, **segments}
        problem = problem or any(key.split(";")[0].strip().lower() == "application/problem+json"
                                 for d in docs for key in walk_keys(d))
    return {**out, "status": "READ", "files": files, "operations": sum(f["operations"] for f in files),
            "served": sorted(f"{m} {p}" for m, p in served), "problem_json": problem,
            "error_responses_that_differ": errors, "success_responses_that_differ": successes,
            "fields_not_snake_case": sorted(fields), "bodies_read": judged,
            "path_params_not_snake_case": sorted(params), "segments_not_plural": sorted(segments),
            "segment_examples": segments, "error_codes": sorted(codes)}


def table_name(raw: str) -> str:
    return raw.replace('"', "").lower()


def read_migrations(root: Path, directory: str) -> dict:
    folder = root / directory
    if not folder.is_dir():
        return {"status": "NOT RUN", "reason": f"no folder {directory}: pass --migrations if the SQL is elsewhere"}
    try:
        tables, _, unread = check_migrations.read_tables(folder)
        schemas: dict[str, set[str]] = {}
        for file in folder.rglob("*.sql"):
            for m in check_migrations.ANY_CREATE.finditer(check_migrations.strip_comments(file.read_text("utf-8"))):
                full = table_name(m.group(1))
                schemas.setdefault(full.split(".")[-1], set()).add(full)
    except (OSError, UnicodeDecodeError) as e:
        return {"status": "ERROR", "reason": f"cannot read {directory}: {e}"}
    if unread:
        return {"status": "ERROR", "reason": "CREATE TABLE statements that could not be read: "
                + "; ".join(str(u).replace(f"{root}/", "") for u in unread)}
    if not tables:
        return {"status": "NOT RUN", "reason": f"no CREATE TABLE under {directory}: the schema may live elsewhere"}
    missing = {t: [c for c in check_migrations.AUDIT_COLUMNS if c not in cols] for t, cols in sorted(tables.items())}
    return {"status": "READ", "folder": directory, "count": len(tables),
            "with_tenant_id": sum("tenant_id" in cols for cols in tables.values()),
            "missing_audit_columns": {t: m for t, m in missing.items() if m},
            # the check names a table without its schema, so two of these would be read as one
            "same_name_in_two_schemas": sorted(n for n, full in schemas.items() if len(full) > 1)}


def read_error_codes(root: Path, command: str | None, spec: dict, cfg: dict | None) -> dict:
    catalog = ((cfg or {}).get("paths") or project_config.V2_PATHS)["catalog"]
    out = {"catalog": catalog if (root / catalog).is_file() else None}
    in_spec = spec.get("error_codes") or []
    if command:
        try:
            data = run_command(root, command, "error codes command", ("code",))
        except run_tool.ToolFailure as e:
            return {**out, "status": "ERROR", "reason": str(e), "command": command}
        return {**out, "status": "READ", "command": command, "in_code": sorted({d["code"] for d in data}),
                "in_spec": in_spec}
    if in_spec:
        return {**out, "status": "READ", "in_spec": in_spec}
    return {**out, "status": "NOT RUN", "reason": "no x-error-codes in a spec and no error codes command declared"}


def reconcile(routes: dict, spec: dict, infra: list[str]) -> dict:
    if routes["status"] != "READ" or spec["status"] != "READ":
        return {"status": "NOT RUN", "reason": "needs both the routes and a spec"}
    operations = {tuple(line.split(" ", 1)) for line in spec["served"]}
    served, left_out = set(), 0
    for r in routes["items"]:
        if r["method"] in ("HEAD", "OPTIONS") or route_match.is_infra(r["method"], r["path"], infra):
            left_out += 1
            continue
        served.add((r["method"], route_match.norm_route(r["path"])))
    operations = {(m, p) for m, p in operations
                  if m not in ("HEAD", "OPTIONS") and not route_match.is_infra(m, p, infra)}
    lines = lambda pairs: sorted(f"{m} {p}" for m, p in pairs)  # noqa: E731
    return {"status": "READ", "in_both": lines(served & operations), "code_only": lines(served - operations),
            "spec_only": lines(operations - served), "routes_left_out": left_out}


def scan(args, root: Path) -> int:
    cfg, broken = load_config(root)
    if broken:
        raise Unusable(broken)
    for name in args.spec:
        if not (root / name).is_file():
            raise Unusable(f"no spec file {name} under {root}")
    files = repo_files(root)
    spec = read_specs(root, chosen_specs(root, args.spec, cfg, files))
    routes = read_routes(root, declared(args.routes_command, cfg, "routes_command"))
    status = git(root, "status", "--porcelain")
    inventory = {
        "schema": "inventory/1",
        "configured": cfg is not None,
        "recorded_at": args.now,
        "commit": git(root, "rev-parse", "HEAD"),
        "dirty": None if status is None else bool(status),
        "standards_version": (STANDARDS / "VERSION").read_text(encoding="utf-8").strip(),
        "sources": {
            "routes": routes,
            "spec": spec,
            "tables": read_migrations(root, args.migrations),
            "error_codes": read_error_codes(root, declared(args.error_codes_command, cfg, "error_codes_command"),
                                            spec, cfg),
            "standards": {"status": "READ", "own_standard": own_standard(files), "ontology": ontology_files(files),
                          "agent_instructions": [f for f in ("AGENTS.md", "CLAUDE.md") if f in files]},
        },
        "reconciliation": reconcile(routes, spec, ((cfg or {}).get("service") or {}).get("infra_routes") or []),
    }
    work = root / project_config.onboard_dir(root)
    inventory_file = work / "inventory.json"
    work.mkdir(parents=True, exist_ok=True)
    (work / ".gitignore").write_text("*\n", encoding="utf-8")   # also before init.py has touched .gitignore
    inventory_file.write_text(json.dumps(inventory, indent=2, sort_keys=True) + "\n", encoding="utf-8")

    for name, source in inventory["sources"].items():
        print(f"{source['status']:8} {name:12} {source.get('reason') or summary(name, source)}")
    rec = inventory["reconciliation"]
    print(f"{rec['status']:8} {'compare':12} " + (rec.get("reason") or
          f"{len(rec['in_both'])} in code and spec, {len(rec['code_only'])} only in code, "
          f"{len(rec['spec_only'])} only in the spec"
          + (f"; {rec['routes_left_out']} left out as HEAD, OPTIONS or infra" if rec["routes_left_out"] else "")))
    print_details(inventory)
    print(f"\nInventory: {inventory_file}\nThis is what could be read, not proof that it is everything.\n"
          f"Next: python3 {Path(__file__).resolve()} questions --root {root}")
    broke = [s for s in inventory["sources"].values() if s["status"] == "ERROR"]
    return 2 if broke else 0


def print_details(inventory: dict) -> None:
    """What differs, not only how much, so that nobody has to open the inventory to act on it."""
    rec, tables = inventory["reconciliation"], inventory["sources"]["tables"]
    for label, key in (("only in code", "code_only"), ("only in the spec", "spec_only")):
        found = rec.get(key) or []
        if found:
            print(f"         {label}: " + ", ".join(found[:10])
                  + (f" (+{len(found) - 10} more in the inventory)" if len(found) > 10 else ""))
    for line in oq.unread(inventory):
        print(f"         not read by the conflict check: {line}")
    missing = [column for columns in (tables.get("missing_audit_columns") or {}).values() for column in columns]
    if missing:
        print("         missing audit columns: "
              + ", ".join(f"{c} in {missing.count(c)} table(s)" for c in sorted(set(missing))))
    for name in ("routes", "error_codes"):
        command = inventory["sources"][name].get("command")
        if command and not oq.portable(command):
            print(f"note: the {name} command names a path outside the service, so it will not be recorded in the "
                  "service: copy the recipe into it and scan with that command")


def summary(name: str, source: dict) -> str:
    if name == "routes":
        return f"{source['count']} routes"
    if name == "spec":
        return f"{source['operations']} operations in " + ", ".join(f["path"] for f in source["files"])
    if name == "tables":
        return f"{source['count']} tables, {len(source['missing_audit_columns'])} without every audit column"
    if name == "error_codes":
        return f"{len(source.get('in_code') or [])} in code, {len(source['in_spec'])} in specs"
    return f"own standard: {len(source['own_standard'])} file(s), ontology: {len(source['ontology'])} file(s)"


# ---------- status ----------

def steps_of(root: Path) -> list[dict]:
    me = f"python3 {Path(__file__).resolve()}"
    steps: list[dict] = []

    def step(key: str, label: str, state: str, hint: str = "", optional: bool = False):
        steps.append({"id": key, "label": label, "state": state, "hint": "" if state == "done" else hint,
                      "optional": optional})

    cfg, broken = load_config(root)
    files = repo_files(root)
    base = (cfg or {}).get("base_branch") or "main"
    step("git", f"git repo with a commit on {base}",
         "done" if git(root, "rev-parse", "--verify", "--quiet", base) else "pending",
         f"commit on {base}: the full check compares released error codes and specs with it")
    absent = [t for t in ("git", "node", "npm") if not shutil.which(t)]
    step("tools", "git, node and npm", "pending" if absent else "done", f"install {', '.join(absent)}")
    version = (STANDARDS / "VERSION").read_text(encoding="utf-8").strip()
    tags = (git(STANDARDS, "tag", "--points-at", "HEAD") or "").split()
    in_git = (STANDARDS / ".git").exists()
    step("standards", f"api-standards at its release tag {version}", "done" if version in tags or not in_git else "warn",
         f"this checkout is not at tag {version}: CI runs the tag, so a local result can differ")

    found = route_recipes.detect(root)
    step("framework", "framework: " + (", ".join(found) or "not recognised"), "done" if found else "warn",
         f"no route recipe will be suggested; see {route_recipes.RECIPES_DIR / 'README.md'}", optional=True)
    config = project_config.DEFAULT_PATH if project_config.is_legacy(root) else project_config.FOLDER_CONFIG
    if not project_config.is_legacy(root) and (root / project_config.FOLDER / "VERSION").is_file():
        step("config", config, "warn", f"{project_config.FOLDER}/ holds a checkout of the conventions: move it, the "
             "service keeps its own files there")
    elif broken:
        step("config", config, "warn", broken)
    else:
        step("config", config, "done" if cfg else "pending",
             f"run {me} scan, then questions and answer, then python3 {STANDARDS / 'scripts' / 'init.py'}")

    choice = chosen_specs(root, [], cfg, files)
    missing = [p for p in choice.specs if not (root / p).is_file()]
    found_specs = bool(choice.specs) and not missing
    why = f"missing: {', '.join(missing)}" if missing else choice.why
    state = "done" if found_specs else "pending"
    try:
        unwritten = ((oq.load_inventory(root) or {}).get("reconciliation") or {}).get("code_only") or []
    except oq.Refused:
        unwritten = []   # the questions step says why
    if found_specs and unwritten:
        state, why = "warn", f"the last scan found {len(unwritten)} route(s) of the code in no spec"
    step("spec", "OpenAPI spec" + (f": {', '.join(choice.specs)}" if found_specs else ""), state,
         why + "; a module without a spec gets one with the draft-spec skill")

    command = declared(None, cfg, "routes_command")
    recipes = [route_recipes.placed(k, root) for k in found if k in route_recipes.RECIPES]
    how = "; ".join(f"copy {route_recipes.RECIPES_DIR / src} to {dest}, {change}, then pass "
                    f"--routes-command '{cmd}'" for _, src, dest, cmd, change in recipes)
    if command and str(STANDARDS) in command:
        step("routes_command", "route command", "warn", "it points into the api-standards checkout: copy the recipe "
             "into the service so CI can run it")
    else:
        step("routes_command", "route command", "done" if command else "pending",
             how or f"write a command that prints the routes ({route_recipes.RECIPES_DIR / 'README.md'})")
    step("error_codes_command", "error codes command",
         "done" if declared(None, cfg, "error_codes_command") else "pending",
         "set service.error_codes_command to compare the codes the code returns with the catalog", optional=True)
    migrations = any(f.startswith("migrations/") and f.endswith(".sql") for f in files)
    step("migrations", "SQL migrations in migrations/", "done" if migrations else "warn",
         "pass --migrations to scan if they are elsewhere", optional=True)
    standard = own_standard(files)
    step("own_standard", "no API standard of its own" if not standard else "has an API standard of its own",
         "warn" if standard else "done",
         f"{', '.join(standard[:3])}: decide how it relates to the conventions (onboard questions)", optional=True)

    asked = (root / project_config.onboard_dir(root) / "inventory.json").is_file()
    step("inventory", "inventory", "done" if asked else "pending", f"run {me} scan --root {root}")
    open_now, blocked = oq.open_questions(root)
    step("questions", f"owner questions: {len(open_now)} open" if asked else "owner questions: not asked yet",
         "pending" if open_now or blocked or not (asked or (root / project_config.answers_path(root)).is_file()) else "done",
         "; ".join(blocked) or f"run {me} {'questions' if asked else 'scan'} --root {root}")

    step("ci", "CI workflow", "done" if ".github/workflows/api-standards.yml" in files else "pending",
         "init.py --ci writes it; make its jobs required checks once the first run is clean", optional=True)
    owners = next((root / p for p in (".github/CODEOWNERS", "CODEOWNERS") if (root / p).is_file()), None)
    placeholder = owners is not None and "@my-org/" in owners.read_text(encoding="utf-8")
    step("codeowners", "CODEOWNERS", "warn" if placeholder else ("done" if owners else "pending"),
         "replace the placeholder owners with real people or teams" if placeholder else "init.py writes it",
         optional=owners is None)
    return steps


def status(args, root: Path) -> int:
    steps = steps_of(root)
    ready = all(s["state"] != "pending" for s in steps if not s["optional"])
    if args.json:
        print(json.dumps({"ready": ready, "steps": steps}, indent=2))
        return 0
    for s in steps:
        mark = {"done": "✓", "pending": "✗", "warn": "!"}[s["state"]]
        print(f"{mark} {s['label']}" + (" (optional)" if s["optional"] else ""))
        if s["hint"]:
            print(f"    {s['hint']}")
    print(f"\n{'Ready' if ready else 'Not ready'}: this list says what is set up, not whether the API follows the rules.")
    return 0


def questions(args, root: Path) -> int:
    return oq.ask(root, args.format, args.all)


def answer(args, root: Path) -> int:
    return oq.answer(root, args.file, args.now)


def gate(args, root: Path) -> int:
    """For init.py: what stops it from writing, and what the answers put in a new config."""
    print(json.dumps(oq.gate(root)))
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", nargs="?", default="status",
                    choices=("status", "scan", "questions", "answer", "gate"))
    ap.add_argument("--root", type=Path, default=Path("."), help="service repo root (default: current directory)")
    ap.add_argument("--json", action="store_true", help="status: machine-readable output")
    ap.add_argument("--routes-command", help="scan: prints the routes the code serves as JSON (run in --root)")
    ap.add_argument("--error-codes-command", help="scan: prints the error codes the code returns as JSON")
    ap.add_argument("--spec", action="append", default=[], help="scan: a spec to read, repo-relative (repeatable)")
    ap.add_argument("--migrations", default="migrations", help="scan: folder of the SQL migrations")
    ap.add_argument("--format", choices=("json", "markdown"), default="json", help="questions: output format")
    ap.add_argument("--file", type=Path, help="answer: the answers file")
    ap.add_argument("--all", action="store_true", help="questions: also those already answered, to change one")
    ap.add_argument("--now", help="scan, answer: the time recorded (default: now, UTC)")
    args = ap.parse_args(argv)

    root = args.root.resolve()
    if not root.is_dir():
        print(f"onboard: {root} is not a directory", file=sys.stderr)
        return 2
    args.now = args.now or dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    command = {"status": status, "scan": scan, "questions": questions, "answer": answer, "gate": gate}[args.command]
    try:
        return command(args, root)
    except (Unusable, oq.Refused) as e:
        print(f"onboard: {e}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
