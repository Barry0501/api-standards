"""Comparing the routes code serves with the operations of OpenAPI specs: used by check.py (stage base.coverage) and
onboard.py (the reconciliation of the inventory), so that both count a route the same way."""
import fnmatch
import re

import yaml

import engine
import resolve_spec

HTTP_METHODS = ("get", "post", "put", "patch", "delete", "head", "options", "trace")
PARAM_SEGMENT = re.compile(r"^(\{[^}]*\}|:[^/]+|\*.*)$")


def norm_route(path: str) -> str:
    """'/api/v1/orders/:id/' and '/api/v1/orders/{order_id}' both become '/api/v1/orders/{}'."""
    segs = [("{}" if PARAM_SEGMENT.match(seg) else seg) for seg in path.strip().split("/") if seg]
    return "/" + "/".join(segs)


def server_prefix(doc: dict) -> str:
    """The path of the first server URL ('/api/v1' for 'https://x.io/api/v1'), the prefix of every spec path."""
    servers = doc.get("servers") if isinstance(doc, dict) else None
    if not isinstance(servers, list) or not servers or not isinstance(servers[0], dict):
        return ""
    url = str(servers[0].get("url") or "")
    path = re.sub(r"^[a-z][a-z0-9+.-]*://[^/]*", "", url, flags=re.I)
    return path.rstrip("/")


def spec_operations(specs: list[dict]) -> dict[tuple[str, str], tuple[str, str]]:
    """(METHOD, normalized full path) -> (spec name, target) for every operation of every spec."""
    ops = {}
    for s in specs:
        doc = yaml.safe_load(s["path"].read_text(encoding="utf-8")) or {}
        prefix = server_prefix(doc)
        for path, item in resolve_spec.path_items(doc, s["path"]).items():
            if not isinstance(item, dict):
                continue
            for method in item:
                if method in HTTP_METHODS:
                    key = (method.upper(), norm_route(prefix + str(path)))
                    ops.setdefault(key, (s["name"], engine.spec_target(s["name"], ["paths", path, method])))
    return ops


def is_infra(method: str, path: str, patterns: list[str]) -> bool:
    """service.infra_routes: 'METHOD /path' or '/path', '*' matches any characters (e.g. /internal/*)."""
    for p in patterns:
        parts = p.split()
        m, pat = (parts[0].upper(), parts[1]) if len(parts) == 2 else ("", p.strip())
        if (not m or m == method) and (fnmatch.fnmatchcase(path, pat) or fnmatch.fnmatchcase(norm_route(path), norm_route(pat))):
            return True
    return False
