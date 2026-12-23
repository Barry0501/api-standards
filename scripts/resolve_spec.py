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


def follow(node, base: Path):
    """What a chain of $ref leads to, with the keys written beside each $ref; nothing inside it is resolved.
    A chain that cannot be followed to its end gives the node back as written."""
    start, at, seen = node, base.resolve(), set()
    try:
        while isinstance(node, dict) and isinstance(node.get("$ref"), str):
            file_part, _, frag = node["$ref"].partition("#")
            if file_part:
                at = (at.parent / file_part).resolve()
            if (at, frag) in seen:
                return start
            seen.add((at, frag))
            node = {**pointer(load(at), frag), **{k: v for k, v in node.items() if k != "$ref"}}
    except (OSError, ValueError, TypeError, KeyError, IndexError, yaml.YAMLError):
        return start
    return node


def path_items(doc, base: Path) -> dict:
    """The paths of a spec with each path item given by $ref followed, so that its operations can be listed.
    A broken reference leaves the item without operations; base.spec reports the reference itself."""
    paths = doc.get("paths") if isinstance(doc, dict) else None
    if not isinstance(paths, dict):
        return {}
    _cache.clear()   # a referred file may have been generated again since it was last read
    return {key: follow(item, base) for key, item in paths.items()}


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
