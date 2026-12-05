#!/usr/bin/env python3
"""ERR-002 and ERR-003: error code checks.

ERR-002: every code used in the spec (x-error-codes) and in the service's code must be UPPER_SNAKE_CASE
         and present in the catalog.
ERR-003: compared with the catalog on the main branch, no code may be removed or change its HTTP status,
         and a service may not redefine a shared code with another HTTP status.

The shared codes (INVALID_REQUEST, NOT_FOUND, ...) are read from api-standards itself (--shared-catalog), so
services do not copy them; the service catalog holds only its business codes.

scripts/check.py (stage base.catalog) imports the functions below and reads the codes used in the service's code
from its error_codes_command. The command line below is the older entry point, kept until the CI workflows move to
check.py; its --src option scans Rust code with regular expressions.

    python3 check_error_codes.py --shared-catalog <api-standards>/errors/catalog.yaml --catalog errors/catalog.yaml \
        --spec api/openapi.yaml --src src --base-catalog /tmp/base-catalog.yaml
"""
import argparse
import re
import sys
from pathlib import Path
from typing import NamedTuple

import yaml

UPPER_SNAKE = re.compile(r"^[A-Z][A-Z0-9_]*$")
# Codes passed to ApiError constructors: ApiError::new(409, "ORDER_...", ...), not_found("..."), conflict("...", ...)
RUST_CODE = re.compile(r'ApiError::(?:new\(\s*\d{3}\s*,\s*|not_found\(\s*|conflict\(\s*)"([^"]+)"')
# Error code constants declared in a `codes` / `error_codes` module (the `issues` module is not counted).
RUST_CODES_MOD = re.compile(r"mod\s+(?:codes|error_codes)\s*\{(.*?)\n\s*\}", re.S)
RUST_CONST = re.compile(r'const\s+[A-Za-z0-9_]+\s*:\s*&(?:\'static\s+)?str\s*=\s*"([^"]+)"\s*;')


class Usage(NamedTuple):
    code: str
    where: str   # human-readable location, e.g. src/x.rs:42 or #/paths/...
    target: str  # target grammar, e.g. public:paths./v1/orders.get...


class Problem(NamedTuple):
    rule: str
    target: str
    location: str
    message: str


def load_catalog(path: Path) -> dict:
    if not path.exists():
        return {}
    data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
    return data.get("codes") or {}


def walk_codes(doc, prefix: str = "") -> list[tuple[str, list]]:
    """(code, path) for every x-error-codes entry; path is the list of keys from the document root."""
    found = []

    def walk(node, path):
        if isinstance(node, dict):
            for code in node.get("x-error-codes") or []:
                found.append((str(code), path + ["x-error-codes"]))
            for k, v in node.items():
                walk(v, path + [str(k)])
        elif isinstance(node, list):
            for i, v in enumerate(node):
                walk(v, path + [str(i)])

    walk(doc, [])
    return found


def spec_codes(spec_path: Path) -> list[tuple[str, str]]:
    doc = yaml.safe_load(spec_path.read_text(encoding="utf-8"))
    return [(code, "#/" + "/".join(path)) for code, path in walk_codes(doc)]


def rust_codes(src: Path) -> list[tuple[str, str]]:
    found = []
    for file in sorted(src.rglob("*.rs")):
        text = file.read_text(encoding="utf-8", errors="replace")
        for m in RUST_CODE.finditer(text):
            line = text.count("\n", 0, m.start()) + 1
            found.append((m.group(1), f"{file}:{line}"))
        for block in RUST_CODES_MOD.finditer(text):
            for m in RUST_CONST.finditer(block.group(1)):
                line = text.count("\n", 0, block.start(1) + m.start()) + 1
                found.append((m.group(1), f"{file}:{line}"))
    return found


def check(shared: dict, own: dict, own_name: str, used: list[Usage], base: dict | None,
          notes: list[str]) -> list[Problem]:
    """All ERR-002 / ERR-003 problems. base is the catalog on the base branch (None: not compared)."""
    problems: list[Problem] = []

    def catalog_problem(rule, code, message):
        problems.append(Problem(rule, f"catalog:codes.{code}", own_name, message))

    for code, entry in own.items():
        if not UPPER_SNAKE.match(code):
            catalog_problem("ERR-002", code, f"catalog code '{code}' must be UPPER_SNAKE_CASE")
        if not isinstance(entry, dict) or not isinstance(entry.get("http"), int):
            catalog_problem("ERR-002", code, f"code '{code}' must declare http (a number)")
        elif code in shared:
            if entry.get("http") != shared[code].get("http"):
                catalog_problem("ERR-003", code,
                                f"shared code '{code}' is redefined in {own_name} with HTTP {entry.get('http')} "
                                f"(shared: {shared[code].get('http')}); remove it from {own_name}")
            else:
                notes.append(f"shared code '{code}' is also listed in {own_name}; remove it there, it comes from the shared catalog")

    catalog = {**own, **shared}

    for u in used:
        if not UPPER_SNAKE.match(u.code):
            problems.append(Problem("ERR-002", u.target, u.where, f"code '{u.code}' at {u.where} must be UPPER_SNAKE_CASE"))
        elif u.code not in catalog:
            problems.append(Problem("ERR-002", u.target, u.where,
                                    f"code '{u.code}' at {u.where} is in neither the shared catalog nor {own_name}"))
        elif isinstance(catalog[u.code], dict) and catalog[u.code].get("deprecated"):
            notes.append(f"code '{u.code}' at {u.where} is deprecated")

    if base is not None:
        for code, entry in base.items():
            if code not in catalog:
                catalog_problem("ERR-003", code,
                                f"code '{code}' was released but has been removed or renamed; keep it and set deprecated: true")
            elif isinstance(entry, dict) and isinstance(catalog[code], dict) and entry.get("http") != catalog[code].get("http"):
                catalog_problem("ERR-003", code, f"code '{code}' changed HTTP status {entry.get('http')} → {catalog[code].get('http')}")
    return problems


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--catalog", required=True, type=Path, help="the service's catalog of business codes (may be absent)")
    ap.add_argument("--shared-catalog", type=Path, help="api-standards errors/catalog.yaml at the version CI uses")
    ap.add_argument("--spec", type=Path, action="append", default=[])
    ap.add_argument("--src", type=Path, action="append", default=[])
    ap.add_argument("--base-catalog", type=Path, help="catalog on the main branch, for the ERR-003 check")
    args = ap.parse_args()

    shared = load_catalog(args.shared_catalog) if args.shared_catalog else {}
    own = load_catalog(args.catalog)
    used = []
    for spec in args.spec:
        used += [Usage(c, w, w) for c, w in spec_codes(spec)]
    for src in args.src:
        used += [Usage(c, w, w) for c, w in rust_codes(src)]
    base = load_catalog(args.base_catalog) if args.base_catalog and args.base_catalog.exists() else None

    notes: list[str] = []
    problems = check(shared, own, str(args.catalog), used, base, notes)
    for n in notes:
        print(f"note: {n}", file=sys.stderr)
    for p in problems:
        print(f"{p.rule}: {p.message}")
    if problems:
        print("Rule text: api-standards/docs/rules.md#err-002, api-standards/docs/rules.md#err-003; catalog: api-standards/docs/rules.md#error-catalog")
    print(f"check_error_codes: {len(used)} code usages, {len(problems)} errors")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
