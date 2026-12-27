#!/usr/bin/env python3
"""Per-project configuration: api-standards.config.yaml in the service repo.

Version 2 holds every input of scripts/check.py: standards_version, specs, paths,
base_branch, required_stages, service commands. Version 1 (tenancy, plural_allowlist) is still read.

The config describes the project (its vocabulary, whether it is multi-tenant). It cannot turn rules
off or relax them: a Group 2 deviation still needs a waiver in standards/waivers.yaml. A missing file means the defaults,
so services that have no config keep working unchanged.

    # Validate and print the effective config
    python3 project_config.py --config api-standards.config.yaml
    # Also write a Spectral ruleset that applies the config
    python3 project_config.py --config api-standards.config.yaml --emit-ruleset <api-standards>/spectral/ruleset.project.mjs

The emitted ruleset imports ./rules.mjs, so write it into the same spectral/ directory.
"""
import argparse
import copy
import json
import re
import sys
from pathlib import Path

DEFAULT_PATH = "api-standards.config.yaml"   # a service set up before the api-standards/ folder
FOLDER = "api-standards"                      # where a service keeps the files of api-standards
FOLDER_CONFIG = f"{FOLDER}/config.yaml"
DEFAULTS = {
    "version": 1,
    # multi: every business table has tenant_id (REL-002); single: tenant_id is not required.
    "tenancy": "multi",
    # Extra nouns accepted as resource names by URL-003 and URL-007 (uncountable or singleton),
    # added to the shared default list in spectral/functions/index.mjs.
    "plural_allowlist": [],
    # HDR-003: the session cookie is __Host-<session_cookie_name> (<session_cookie_name>_dev on local HTTP).
    "session_cookie_name": "session",
}
TENANCY = ("multi", "single")
SEGMENT = re.compile(r"^[a-z][a-z0-9]*(-[a-z0-9]+)*$")
COOKIE_NAME = re.compile(r"^[a-z][a-z0-9_]*$")


class ConfigError(Exception):
    pass


# ---------- version 2: everything check.py needs ----------

V2_DEFAULT_SPECS = [{"name": "api", "path": "api/openapi.yaml"}]
V2_PATHS = {
    "common_schema": "api/common.yaml",
    "catalog": "errors/catalog.yaml",
    "waivers": "standards/waivers.yaml",
    # API-11: approvals of breaking changes (framework/check_breaking.py). CODEOWNERS protects it; an AI never writes it.
    "breaking_changes": "standards/breaking-changes.yaml",
    # The tier 1 register before v1.4.0: read only so that an entry left in it fails the gate (exit 2).
    "exceptions": "api/exceptions.yaml",
}
# The defaults when the config is api-standards/config.yaml: everything next to it.
FOLDER_PATHS = {**V2_PATHS, "common_schema": f"{FOLDER}/common.yaml", "catalog": f"{FOLDER}/errors.yaml",
                "waivers": f"{FOLDER}/waivers.yaml", "breaking_changes": f"{FOLDER}/breaking-changes.yaml"}
V2_SERVICE = {"routes_command": None, "error_codes_command": None, "infra_routes": []}
# Stage base.runtime (scripts/runtime_check.py): a running, disposable instance of the service.
V2_RUNTIME = {"base_url": None, "start_command": None, "start_timeout_seconds": 60, "origin": None,
              "cookie_env": "API_STANDARDS_SESSION_COOKIE", "path_params": {}, "allow_non_local": False,
              "timeout_seconds": 10, "probe_command": None, "probe_timeout_seconds": 600, "auth": "cookie",
              "bearer_env": "API_STANDARDS_BEARER_TOKEN", "login_command": None}
# A service's own rule book (docs/design.md, section 11). Additive only; engine.load_project_rules validates the files.
V2_PROJECT_RULES = {"prefix": None, "dir": None, "doc": None, "registry": None, "spectral_ruleset": None, "sample": None,
                    "bad_sample": None, "bad_expected": None, "checks": []}
# Everything that can turn a project rule off lives in project_rules.dir, one directory CODEOWNERS protects.
PROJECT_FILE_KEYS = ("doc", "registry", "spectral_ruleset", "sample", "bad_sample", "bad_expected")
SPECTRAL_KEYS = ("spectral_ruleset", "sample", "bad_sample", "bad_expected")
RULESET_SUFFIXES = (".yaml", ".yml", ".json")
RESERVED_PREFIXES = ("GEN", "URL", "MTH", "STS", "RES", "DAT", "ERR", "COL", "HDR", "REL", "VER", "API", "ENG")
PREFIX = re.compile(r"^[A-Z]{3}$")
PROJECT_STAGE = re.compile(r"^project\.[a-z][a-z0-9-]*$")
PROJECT_SPEC_STAGE = "project.spec"
# Stage base.generate: the specs generated from an ontology (tier 2). Without the key the stage does not exist.
V2_ONTOLOGY = {"dir": None, "out": "api"}
GENERATE_STAGE = "base.generate"
V2_DEFAULTS = {
    "version": 2,
    "standards_version": None,
    "standards_repo": "my-org/api-standards",
    "tenancy": "multi",
    "plural_allowlist": [],
    # URL-003: first path segments that group resources and name none themselves (/admin/orders).
    "path_prefixes": [],
    "session_cookie_name": "session",
    "specs": V2_DEFAULT_SPECS,
    "paths": V2_PATHS,
    "base_branch": "main",
    "required_stages": [],
    "service": V2_SERVICE,
    "runtime": V2_RUNTIME,
    "project_rules": None,
    "ontology": None,
}
SPEC_NAME = re.compile(r"^[a-z][a-z0-9_-]*$")
STAGE_ID = re.compile(r"^[a-z][a-z0-9-]*\.[a-z][a-z0-9-]*$")
VERSION_TAG = re.compile(r"^v\d+\.\d+\.\d+$")
REPO = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$")


def _str_list(value, key) -> list:
    if not isinstance(value, list) or not all(isinstance(v, str) for v in value):
        raise ConfigError(f"{key} must be a list of strings")
    return value


def _fresh(defaults: dict) -> dict:
    """A deep copy of a defaults table: callers may change the config they get (lists, nested mappings) without
    changing the defaults that every later load starts from."""
    return copy.deepcopy(defaults)


def _mapping(value, key, allowed) -> dict:
    if value is None:
        value = {}
    if not isinstance(value, dict):
        raise ConfigError(f"{key} must be a mapping")
    unknown = sorted(set(value) - set(allowed))
    if unknown:
        raise ConfigError(f"unknown key(s) in {key}: {', '.join(unknown)}; allowed: {', '.join(allowed)}")
    return {**_fresh(allowed), **value}


def validate_specs(specs) -> list:
    if not isinstance(specs, list) or not specs:
        raise ConfigError("specs must be a non-empty list of {name, path}")
    out, names = [], set()
    for i, s in enumerate(specs):
        s = _mapping(s, f"specs[{i}]", {"name": None, "path": None})
        if not isinstance(s["name"], str) or not SPEC_NAME.match(s["name"]):
            raise ConfigError(f"specs[{i}].name must be a short lowercase name ([a-z][a-z0-9_-]*), got {s['name']!r}")
        if s["name"] in names:
            raise ConfigError(f"specs: name {s['name']!r} is used twice")
        if s["name"] in ("src", "catalog"):
            raise ConfigError(f"specs: {s['name']!r} is reserved for targets (src:, catalog:)")
        names.add(s["name"])
        if s["path"] is not None and (not isinstance(s["path"], str) or not s["path"]):
            raise ConfigError(f"specs[{i}].path must be a file path")
        if s["path"] is None:
            raise ConfigError(f"specs[{i}].path is required")
        out.append(s)
    return out


def validate_v2(raw: dict, paths: dict = V2_PATHS) -> dict:
    unknown = sorted(set(raw) - set(V2_DEFAULTS))
    if unknown:
        raise ConfigError(f"unknown key(s): {', '.join(unknown)}; allowed: {', '.join(V2_DEFAULTS)}")
    cfg = {**_fresh(V2_DEFAULTS), **raw}
    sv = cfg["standards_version"]
    if not isinstance(sv, str) or not VERSION_TAG.match(sv):
        raise ConfigError(f"standards_version is required and must look like v1.2.0, got {sv!r}")
    if not isinstance(cfg["standards_repo"], str) or not REPO.match(cfg["standards_repo"]):
        raise ConfigError(f"standards_repo must be owner/name, got {cfg['standards_repo']!r}")
    if cfg["tenancy"] not in TENANCY:
        raise ConfigError(f"tenancy must be one of {', '.join(TENANCY)}, got {cfg['tenancy']!r}")
    v1_part = validate({"version": 1, "tenancy": cfg["tenancy"], "plural_allowlist": cfg["plural_allowlist"],
                        "session_cookie_name": cfg["session_cookie_name"]})
    cfg["plural_allowlist"] = v1_part["plural_allowlist"]
    prefixes = _str_list(cfg["path_prefixes"], "path_prefixes")
    bad = [w for w in prefixes if not SEGMENT.match(w)]
    if bad:
        raise ConfigError(f"path_prefixes entries must be lowercase kebab-case URL segments, without /: {', '.join(bad)}")
    cfg["path_prefixes"] = sorted(set(prefixes))
    cfg["specs"] = validate_specs(cfg["specs"])
    cfg["paths"] = _mapping(raw.get("paths"), "paths", paths)
    for k, v in cfg["paths"].items():
        if not isinstance(v, str) or not v:
            raise ConfigError(f"paths.{k} must be a file path")
    if not isinstance(cfg["base_branch"], str) or not cfg["base_branch"] or cfg["base_branch"].startswith("-"):
        raise ConfigError(f"base_branch must be a branch name (it cannot start with -), got {cfg['base_branch']!r}")
    stages = _str_list(cfg["required_stages"], "required_stages")
    bad = [s for s in stages if not STAGE_ID.match(s)]
    if bad:
        raise ConfigError(f"required_stages entries look like base.coverage or framework.tests: {', '.join(bad)}")
    cfg["required_stages"] = sorted(set(stages))
    svc = _mapping(cfg["service"], "service", V2_SERVICE)
    for k in ("routes_command", "error_codes_command"):
        if svc[k] is not None and (not isinstance(svc[k], str) or not svc[k].strip()):
            raise ConfigError(f"service.{k} must be a shell command")
    svc["infra_routes"] = _str_list(svc["infra_routes"], "service.infra_routes")
    cfg["service"] = svc
    rt = _mapping(cfg["runtime"], "runtime", V2_RUNTIME)
    for k in ("base_url", "origin"):
        if rt[k] is not None and (not isinstance(rt[k], str) or not re.match(r"^https?://[^/\s]+", rt[k])):
            raise ConfigError(f"runtime.{k} must be an http(s) URL, got {rt[k]!r}")
    if not isinstance(rt["cookie_env"], str) or not re.match(r"^[A-Z_][A-Z0-9_]*$", rt["cookie_env"]):
        raise ConfigError("runtime.cookie_env must be the name of an environment variable, e.g. API_STANDARDS_SESSION_COOKIE")
    if not isinstance(rt["bearer_env"], str) or not re.match(r"^[A-Z_][A-Z0-9_]*$", rt["bearer_env"]):
        raise ConfigError("runtime.bearer_env must be the name of an environment variable, e.g. API_STANDARDS_BEARER_TOKEN")
    if rt["auth"] not in ("cookie", "bearer"):
        raise ConfigError(f"runtime.auth must be cookie or bearer, got {rt['auth']!r}")
    if not isinstance(rt["path_params"], dict) or not all(isinstance(k, str) and isinstance(v, (str, int))
                                                          for k, v in rt["path_params"].items()):
        raise ConfigError("runtime.path_params must map a path parameter name to an ID that exists, e.g. order_id: ord_1")
    if not isinstance(rt["allow_non_local"], bool):
        raise ConfigError("runtime.allow_non_local must be true or false")
    for k in ("timeout_seconds", "start_timeout_seconds", "probe_timeout_seconds"):
        if not isinstance(rt[k], (int, float)) or isinstance(rt[k], bool) or rt[k] <= 0:
            raise ConfigError(f"runtime.{k} must be a positive number")
    if rt["start_command"] is not None and (not isinstance(rt["start_command"], str) or not rt["start_command"].strip()):
        raise ConfigError("runtime.start_command must be a shell command")
    for k in ("probe_command", "login_command"):
        if rt[k] is not None and (not isinstance(rt[k], str) or not rt[k].strip()):
            raise ConfigError(f"runtime.{k} must be a shell command")
    if rt["start_command"] and not rt["base_url"]:
        raise ConfigError("runtime.start_command needs runtime.base_url: the URL the started service listens on")
    cfg["runtime"] = rt
    if cfg["ontology"] is not None:
        o = _mapping(cfg["ontology"], "ontology", V2_ONTOLOGY)
        cfg["ontology"] = {k: _norm_rel(o[k], f"ontology.{k}") for k in V2_ONTOLOGY}
        cfg["required_stages"] = sorted(set(cfg["required_stages"]) | {GENERATE_STAGE})
    cfg["project_rules"] = validate_project_rules(cfg["project_rules"])
    if cfg["project_rules"]:
        cfg["required_stages"] = sorted(set(cfg["required_stages"]) | set(project_stages(cfg)))
    return cfg


def _norm_rel(value: str, key: str) -> str:
    """A repo-relative POSIX path without . or .. segments, so 'under dir' is a plain prefix test."""
    if not isinstance(value, str) or not value.strip():
        raise ConfigError(f"{key} must be a path in the service repo")
    if value.startswith("/") or "\\" in value:
        raise ConfigError(f"{key} must be relative to the service root, with / separators: {value!r}")
    parts = [s for s in value.split("/") if s not in ("", ".")]
    if not parts or ".." in parts:
        raise ConfigError(f"{key} must not use ..: {value!r}")
    return "/".join(parts)


def under(path: str, directory: str) -> bool:
    return path.startswith(directory + "/")


def validate_project_rules(value) -> dict | None:
    """The shape of project_rules; the files it names are checked by engine.load_project_rules."""
    if value is None:
        return None
    pr = _mapping(value, "project_rules", V2_PROJECT_RULES)
    if pr["dir"] is None:
        raise ConfigError("project_rules.dir is required: the one directory (e.g. standards/project) that holds every "
                          "project rule file, protected as a whole by CODEOWNERS")
    pr["dir"] = _norm_rel(pr["dir"], "project_rules.dir")
    if not isinstance(pr["prefix"], str) or not PREFIX.match(pr["prefix"]):
        raise ConfigError(f"project_rules.prefix must be three capital letters, e.g. ACM, got {pr['prefix']!r}")
    if pr["prefix"] in RESERVED_PREFIXES:
        raise ConfigError(f"project_rules.prefix {pr['prefix']} is used by api-standards; reserved: {', '.join(RESERVED_PREFIXES)}")
    for k in ("doc", "registry"):
        if pr[k] is None:
            raise ConfigError(f"project_rules.{k} is required: a file path in the service repo")
    for k in PROJECT_FILE_KEYS:
        if pr[k] is not None:
            pr[k] = _norm_rel(pr[k], f"project_rules.{k}")
            if not under(pr[k], pr["dir"]):
                raise ConfigError(f"project_rules.{k} {pr[k]} must be inside project_rules.dir ({pr['dir']}/)")
    given = [k for k in SPECTRAL_KEYS if pr[k]]
    if given and len(given) != len(SPECTRAL_KEYS):
        raise ConfigError("project_rules.spectral_ruleset, sample, bad_sample and bad_expected go together: the sample "
                          "passes both tier 1 and the project ruleset (the witness), the bad sample must make the project "
                          f"ruleset report exactly the codes in bad_expected (the canary); missing: "
                          f"{', '.join(k for k in SPECTRAL_KEYS if not pr[k])}")
    if pr["spectral_ruleset"] and not pr["spectral_ruleset"].endswith(RULESET_SUFFIXES):
        raise ConfigError("project_rules.spectral_ruleset must be YAML or JSON: a JavaScript ruleset can import files "
                          "outside project_rules.dir, which nothing here can see")
    checks = pr["checks"] if pr["checks"] is not None else []
    if not isinstance(checks, list):
        raise ConfigError("project_rules.checks must be a list of {stage, command, rules}")
    out, stages = [], set()
    for i, c in enumerate(checks):
        c = _mapping(c, f"project_rules.checks[{i}]",
                     {"stage": None, "command": None, "rules": None, "files": [], "canary": None})
        if not isinstance(c["stage"], str) or not PROJECT_STAGE.match(c["stage"]) or c["stage"] == PROJECT_SPEC_STAGE:
            raise ConfigError(f"project_rules.checks[{i}].stage must be project.<name> (not {PROJECT_SPEC_STAGE}), "
                              f"got {c['stage']!r}")
        if c["stage"] in stages:
            raise ConfigError(f"project_rules.checks: stage {c['stage']} is used twice")
        stages.add(c["stage"])
        if not isinstance(c["command"], str) or not c["command"].strip():
            raise ConfigError(f"project_rules.checks[{i}].command must be a shell command")
        c["rules"] = _str_list(c["rules"], f"project_rules.checks[{i}].rules")
        if not c["rules"]:
            raise ConfigError(f"project_rules.checks[{i}].rules must list the project codes the command may report")
        c["files"] = [_norm_rel(f, f"project_rules.checks[{i}].files") for f in
                      _str_list(c["files"] or [], f"project_rules.checks[{i}].files")]
        outside = [f for f in c["files"] if not under(f, pr["dir"])]
        if outside:
            raise ConfigError(f"project_rules.checks[{i}].files must be inside project_rules.dir ({pr['dir']}/): "
                              f"{', '.join(outside)}")
        if c["canary"] is not None and (not isinstance(c["canary"], str) or not c["canary"].strip()):
            raise ConfigError(f"project_rules.checks[{i}].canary must be a shell command: the check run on a known-bad "
                              "fixture, which must report every Group 1 rule of the check")
        out.append(c)
    pr["checks"] = out
    return pr


def project_stages(cfg: dict) -> list[str]:
    """The stages a service's project rules add; each is required, so a project check that did not run fails."""
    pr = cfg.get("project_rules")
    if not pr:
        return []
    return ([PROJECT_SPEC_STAGE] if pr["spectral_ruleset"] else []) + [c["stage"] for c in pr["checks"]]


def project_files(cfg: dict) -> list[str]:
    """What CODEOWNERS must protect like the waiver book: project_rules.dir, which holds every file that can turn a
    project rule off (rule text, registry, ruleset and its functions, samples, the scripts checks run)."""
    pr = cfg.get("project_rules")
    return [pr["dir"] + "/"] if pr else []


# What a service on the defaults of before the folder has, with or without a config file: the file, and what shows it
# is ours rather than a file of the service's own with the same name.
LEGACY_MARKS = (("paths", "catalog", r"^codes\s*:"), ("paths", "waivers", r"^waivers\s*:"),
                ("paths", "breaking_changes", r"^approvals\s*:"),
                ("paths", "common_schema", r"^\s*title: API Standards — shared schemas\s*$"))


def is_legacy(root) -> bool:
    """A service set up before the api-standards/ folder: its files stay where they were."""
    root = Path(root)
    if (root / DEFAULT_PATH).is_file():
        return True
    if (root / FOLDER_CONFIG).is_file():
        return False
    for _, key, mark in LEGACY_MARKS:
        path = root / V2_PATHS[key]
        if path.is_file() and re.search(mark, path.read_text(encoding="utf-8", errors="replace"), re.M):
            return True
    return False


def onboard_dir(root) -> Path:
    """Where onboard.py writes its inventory, relative to the service."""
    return (Path(".api-standards") if is_legacy(root) else Path(FOLDER) / "out") / "onboard"


def answers_path(root) -> Path:
    """The owner's onboarding answers, committed; relative to the service."""
    return Path("standards" if is_legacy(root) else FOLDER) / "onboarding.yaml"


def config_path(root) -> Path:
    """The config of a service: api-standards/config.yaml, else api-standards.config.yaml (which may not exist)."""
    new, old = Path(root) / FOLDER_CONFIG, Path(root) / DEFAULT_PATH
    if new.is_file() and old.is_file():
        raise ConfigError(f"both {FOLDER_CONFIG} and {DEFAULT_PATH} exist: keep one")
    return new if new.is_file() else old


def default_paths(path) -> dict:
    p = Path(path)
    return FOLDER_PATHS if (p.parent.name, p.name) == (FOLDER, "config.yaml") else V2_PATHS


def output_dir(root) -> Path:
    """Where the report and the other machine output go, relative to the service root. Never committed."""
    return Path(FOLDER) / "out" if (Path(root) / FOLDER_CONFIG).is_file() else Path(".api-standards")


def load_full(path) -> tuple[dict, str]:
    """The config in the version 2 shape, for check.py and gate.py, and where it came from.

    No file: version 2 defaults without standards_version. A version 1 file is accepted and filled with the
    version 2 defaults (no standards_version); check.py prints a note asking to move to version 2.
    """
    if path is None or not Path(path).exists():
        return _fresh(V2_DEFAULTS), "defaults"
    import yaml

    try:
        raw = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    except yaml.YAMLError as e:
        raise ConfigError(f"{path} is not valid YAML: {e}") from e
    if raw is None:
        raw = {}
    if not isinstance(raw, dict):
        raise ConfigError(f"{path}: the config must be a YAML mapping")
    try:
        if raw.get("version", 1) == 2:
            return validate_v2(raw, default_paths(path)), str(path)
        v1 = validate(raw)
    except ConfigError as e:
        raise ConfigError(f"{path}: {e}") from e
    return {**_fresh(V2_DEFAULTS), "version": 1, "tenancy": v1["tenancy"], "plural_allowlist": v1["plural_allowlist"],
            "session_cookie_name": v1["session_cookie_name"], "paths": dict(default_paths(path))}, str(path)


def validate(raw) -> dict:
    if raw is None:
        raw = {}
    if not isinstance(raw, dict):
        raise ConfigError("the config must be a YAML mapping")
    unknown = sorted(set(raw) - set(DEFAULTS))
    if unknown:
        raise ConfigError(f"unknown key(s): {', '.join(unknown)}; allowed: {', '.join(DEFAULTS)}")
    cfg = {**_fresh(DEFAULTS), **raw}
    if cfg["version"] != 1:
        raise ConfigError(f"version must be 1, got {cfg['version']!r}")
    if cfg["tenancy"] not in TENANCY:
        raise ConfigError(f"tenancy must be one of {', '.join(TENANCY)}, got {cfg['tenancy']!r}")
    words = cfg["plural_allowlist"]
    if not isinstance(words, list) or not all(isinstance(w, str) for w in words):
        raise ConfigError("plural_allowlist must be a list of strings")
    bad = [w for w in words if not SEGMENT.match(w)]
    if bad:
        raise ConfigError(f"plural_allowlist entries must be lowercase kebab-case URL segments: {', '.join(bad)}")
    cfg["plural_allowlist"] = sorted(set(words))
    cookie = cfg["session_cookie_name"]
    if not isinstance(cookie, str) or not COOKIE_NAME.match(cookie):
        raise ConfigError(f"session_cookie_name must be lowercase snake_case without the __Host- prefix, got {cookie!r}")
    return cfg


def load(path) -> dict:
    """Effective config; defaults when path is None or the file does not exist."""
    if path is None or not Path(path).exists():
        return _fresh(DEFAULTS)
    import yaml  # only needed when a config file exists

    try:
        raw = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    except yaml.YAMLError as e:
        raise ConfigError(f"{path} is not valid YAML: {e}") from e
    try:
        if isinstance(raw, dict) and raw.get("version") == 2:
            return validate_v2(raw, default_paths(path))
        return validate(raw)
    except ConfigError as e:
        raise ConfigError(f"{path}: {e}") from e


def ruleset_module(cfg: dict, rules_module: str = "./rules.mjs") -> str:
    spectral = {"plural_allowlist": cfg["plural_allowlist"]}
    if cfg.get("path_prefixes"):
        spectral["path_prefixes"] = cfg["path_prefixes"]
    if cfg["session_cookie_name"] != DEFAULTS["session_cookie_name"]:
        spectral["session_cookie_name"] = cfg["session_cookie_name"]
    return (
        "// Generated by scripts/project_config.py from the project's api-standards.config.yaml. Do not edit.\n"
        f"import {{ makeRuleset }} from {json.dumps(rules_module)};\n\n"
        f"export default makeRuleset({json.dumps(spectral)});\n"
    )


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", help=f"project config file (default: {FOLDER_CONFIG}, else {DEFAULT_PATH}; missing = defaults)")
    ap.add_argument("--emit-ruleset", type=Path, help="write a Spectral ruleset applying the config to this path")
    args = ap.parse_args()

    try:
        args.config = args.config or str(config_path("."))
        cfg = load(args.config)
    except ConfigError as e:
        print(f"api-standards config error: {e}")
        return 1

    source = args.config if Path(args.config).exists() else f"defaults ({args.config} not found)"
    print(f"api-standards config from {source}: {json.dumps(cfg)}")
    if args.emit_ruleset:
        args.emit_ruleset.write_text(ruleset_module(cfg), encoding="utf-8")
        print(f"wrote {args.emit_ruleset}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
