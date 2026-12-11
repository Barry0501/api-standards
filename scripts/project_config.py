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
import json
import re
import sys
from pathlib import Path

DEFAULT_PATH = "api-standards.config.yaml"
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
    # The tier 1 register before v1.4.0: read only so that an entry left in it fails the gate (exit 2).
    "exceptions": "api/exceptions.yaml",
}
V2_SERVICE = {"routes_command": None, "error_codes_command": None, "infra_routes": []}
# Stage base.runtime (scripts/runtime_check.py): a running, disposable instance of the service.
V2_RUNTIME = {"base_url": None, "start_command": None, "start_timeout_seconds": 60, "origin": None,
              "cookie_env": "API_STANDARDS_SESSION_COOKIE", "path_params": {}, "allow_non_local": False,
              "timeout_seconds": 10}
V2_DEFAULTS = {
    "version": 2,
    "standards_version": None,
    "standards_repo": "my-org/api-standards",
    "tenancy": "multi",
    "plural_allowlist": [],
    "session_cookie_name": "session",
    "specs": V2_DEFAULT_SPECS,
    "paths": V2_PATHS,
    "base_branch": "main",
    "required_stages": [],
    "service": V2_SERVICE,
    "runtime": V2_RUNTIME,
}
SPEC_NAME = re.compile(r"^[a-z][a-z0-9_-]*$")
STAGE_ID = re.compile(r"^[a-z][a-z0-9-]*\.[a-z][a-z0-9-]*$")
VERSION_TAG = re.compile(r"^v\d+\.\d+\.\d+$")
REPO = re.compile(r"^[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+$")


def _str_list(value, key) -> list:
    if not isinstance(value, list) or not all(isinstance(v, str) for v in value):
        raise ConfigError(f"{key} must be a list of strings")
    return value


def _mapping(value, key, allowed) -> dict:
    if value is None:
        value = {}
    if not isinstance(value, dict):
        raise ConfigError(f"{key} must be a mapping")
    unknown = sorted(set(value) - set(allowed))
    if unknown:
        raise ConfigError(f"unknown key(s) in {key}: {', '.join(unknown)}; allowed: {', '.join(allowed)}")
    return {**allowed, **value}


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


def validate_v2(raw: dict) -> dict:
    unknown = sorted(set(raw) - set(V2_DEFAULTS))
    if unknown:
        raise ConfigError(f"unknown key(s): {', '.join(unknown)}; allowed: {', '.join(V2_DEFAULTS)}")
    cfg = {**V2_DEFAULTS, **raw}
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
    cfg["specs"] = validate_specs(cfg["specs"])
    cfg["paths"] = _mapping(cfg["paths"], "paths", V2_PATHS)
    for k, v in cfg["paths"].items():
        if not isinstance(v, str) or not v:
            raise ConfigError(f"paths.{k} must be a file path")
    if not isinstance(cfg["base_branch"], str) or not cfg["base_branch"]:
        raise ConfigError("base_branch must be a branch name")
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
    if not isinstance(rt["path_params"], dict) or not all(isinstance(k, str) and isinstance(v, (str, int))
                                                          for k, v in rt["path_params"].items()):
        raise ConfigError("runtime.path_params must map a path parameter name to an ID that exists, e.g. order_id: ord_1")
    if not isinstance(rt["allow_non_local"], bool):
        raise ConfigError("runtime.allow_non_local must be true or false")
    for k in ("timeout_seconds", "start_timeout_seconds"):
        if not isinstance(rt[k], (int, float)) or isinstance(rt[k], bool) or rt[k] <= 0:
            raise ConfigError(f"runtime.{k} must be a positive number")
    if rt["start_command"] is not None and (not isinstance(rt["start_command"], str) or not rt["start_command"].strip()):
        raise ConfigError("runtime.start_command must be a shell command")
    if rt["start_command"] and not rt["base_url"]:
        raise ConfigError("runtime.start_command needs runtime.base_url: the URL the started service listens on")
    cfg["runtime"] = rt
    return cfg


def load_full(path) -> tuple[dict, str]:
    """The config in the version 2 shape, for check.py and gate.py, and where it came from.

    No file: version 2 defaults without standards_version. A version 1 file is accepted and filled with the
    version 2 defaults (no standards_version); check.py prints a note asking to move to version 2.
    """
    if path is None or not Path(path).exists():
        return {**V2_DEFAULTS}, "defaults"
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
            return validate_v2(raw), str(path)
        v1 = validate(raw)
    except ConfigError as e:
        raise ConfigError(f"{path}: {e}") from e
    return {**V2_DEFAULTS, "version": 1, "tenancy": v1["tenancy"], "plural_allowlist": v1["plural_allowlist"],
            "session_cookie_name": v1["session_cookie_name"]}, str(path)


def validate(raw) -> dict:
    if raw is None:
        raw = {}
    if not isinstance(raw, dict):
        raise ConfigError("the config must be a YAML mapping")
    unknown = sorted(set(raw) - set(DEFAULTS))
    if unknown:
        raise ConfigError(f"unknown key(s): {', '.join(unknown)}; allowed: {', '.join(DEFAULTS)}")
    cfg = {**DEFAULTS, **raw}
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
        return dict(DEFAULTS)
    import yaml  # only needed when a config file exists

    try:
        raw = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    except yaml.YAMLError as e:
        raise ConfigError(f"{path} is not valid YAML: {e}") from e
    try:
        if isinstance(raw, dict) and raw.get("version") == 2:
            return validate_v2(raw)
        return validate(raw)
    except ConfigError as e:
        raise ConfigError(f"{path}: {e}") from e


def ruleset_module(cfg: dict, rules_module: str = "./rules.mjs") -> str:
    spectral = {"plural_allowlist": cfg["plural_allowlist"]}
    if cfg["session_cookie_name"] != DEFAULTS["session_cookie_name"]:
        spectral["session_cookie_name"] = cfg["session_cookie_name"]
    return (
        "// Generated by scripts/project_config.py from the project's api-standards.config.yaml. Do not edit.\n"
        f"import {{ makeRuleset }} from {json.dumps(rules_module)};\n\n"
        f"export default makeRuleset({json.dumps(spectral)});\n"
    )


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default=DEFAULT_PATH, help=f"project config file (default {DEFAULT_PATH}; missing = defaults)")
    ap.add_argument("--emit-ruleset", type=Path, help="write a Spectral ruleset applying the config to this path")
    args = ap.parse_args()

    try:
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
