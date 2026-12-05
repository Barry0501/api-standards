#!/usr/bin/env python3
"""Resolve $ref (internal and relative-file) in an OpenAPI spec and output JSON.

Used by the rule tests and by scripts that do not run through Spectral.
    python3 scripts/resolve_spec.py api/openapi.yaml > resolved.json
    python3 scripts/resolve_spec.py --raw api/openapi.yaml > raw.json
"""
import json
import sys
from pathlib import Path

import yaml

_cache: dict[Path, object] = {}


def load(path: Path):
    path = path.resolve()
    if path not in _cache:
        with open(path, encoding="utf-8") as fh:
            _cache[path] = yaml.safe_load(fh)
    return _cache[path]


def pointer(doc, frag: str):
    node = doc
    if not frag or frag == "/":
        return node
    for part in frag.lstrip("/").split("/"):
        part = part.replace("~1", "/").replace("~0", "~")
        node = node[int(part)] if isinstance(node, list) else node[part]
    return node


def resolve(node, base: Path, stack=()):
    if isinstance(node, dict):
        ref = node.get("$ref")
        if isinstance(ref, str):
            file_part, _, frag = ref.partition("#")
            target_file = (base.parent / file_part).resolve() if file_part else base.resolve()
            key = (target_file, frag)
            if key in stack:
                return {"$ref": ref}  # cycle: leave as is
            target = pointer(load(target_file), frag)
            resolved = resolve(target, target_file, stack + (key,))
            siblings = {k: v for k, v in node.items() if k != "$ref"}
            if siblings and isinstance(resolved, dict):
                return {**resolved, **{k: resolve(v, base, stack) for k, v in siblings.items()}}
            return resolved
        return {k: resolve(v, base, stack) for k, v in node.items()}
    if isinstance(node, list):
        return [resolve(v, base, stack) for v in node]
    return node


def main(argv):
    raw = "--raw" in argv
    files = [a for a in argv if not a.startswith("--")]
    if len(files) != 1:
        print(__doc__, file=sys.stderr)
        return 2
    path = Path(files[0])
    doc = load(path)
    out = doc if raw else resolve(doc, path)
    json.dump(out, sys.stdout, ensure_ascii=False, indent=2, default=str)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
