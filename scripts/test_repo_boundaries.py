"""The repo's own ownership and boundaries (docs/design.md, section 12).

Run: python3 -m pytest scripts/test_repo_boundaries.py
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def owners() -> dict[str, list[str]]:
    out = {}
    for line in (ROOT / ".github" / "CODEOWNERS").read_text(encoding="utf-8").splitlines():
        line = line.split("#", 1)[0].strip()
        if line:
            pattern, *who = line.split()
            out[pattern] = who
    return out


def test_every_role_file_has_an_owner():
    """Framework owner, G4 signer and waiver approver each own their files by an explicit line."""
    table = owners()
    for path in ("/docs/framework.md", "/rules/registry.yaml", "/scripts/gate.py", "/docs/waivers.example.yaml"):
        assert table.get(path), f".github/CODEOWNERS has no owner line for {path}"
        assert all(o.startswith("@") for o in table[path]), f"{path}: owners must be @handles, got {table[path]}"
    assert table.get("*"), ".github/CODEOWNERS has no default owner"


TIER2_DIRS = {"ontology", "generator", "framework", "graph"}


def _tier2_modules() -> set[str]:
    own = {p.stem for p in (ROOT / "scripts").glob("*.py")}
    return {p.stem for d in TIER2_DIRS for p in (ROOT / d).glob("*.py")} - own


def _py_imports_tier2(path: Path) -> list[str]:
    import ast
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    bad = []
    for node in ast.walk(tree):
        names = []
        if isinstance(node, ast.Import):
            names = [a.name for a in node.names]
        elif isinstance(node, ast.ImportFrom) and node.module and node.level == 0:
            names = [node.module]
        bad += [f"{path.name}:{node.lineno} imports {n}" for n in names if n.split(".")[0] in TIER2_DIRS | _tier2_modules()]
        # sys.path.insert/append(".../ontology") would let a plain import reach tier 2 code
        if (isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute) and node.func.attr in ("insert", "append")
                and "sys.path" in ast.unparse(node.func.value)):
            text = ast.unparse(node)
            bad += [f"{path.name}:{node.lineno} puts {d}/ on sys.path" for d in TIER2_DIRS if d in text]
    return bad


def test_tier1_never_imports_the_ontology_or_the_generator():
    """Dependencies go one way: ontology/ and generator/ may use tier 1, tier 1 never imports them. gate.py may read
    ontology data files (critical flags, sensitive fields) but imports no code from them."""
    import re
    bad = []
    for path in sorted((ROOT / "scripts").glob("*.py")):
        if path.name != Path(__file__).name:
            bad += _py_imports_tier2(path)
    spec = re.compile(r"""(?:\bfrom\s+|\bimport\s*\(\s*|\brequire\s*\(\s*)['"]([^'"]+)['"]""")
    for path in sorted((ROOT / "spectral").rglob("*")):
        if path.suffix in (".mjs", ".js") and "node_modules" not in path.parts:
            for target in spec.findall(path.read_text(encoding="utf-8")):
                if TIER2_DIRS & set(Path(target).parts):
                    bad.append(f"spectral/{path.relative_to(ROOT / 'spectral')} imports {target}")
    assert bad == [], "tier 1 must not depend on tier 2 code:\n" + "\n".join(bad)


def test_framework_catalogue_matches_the_registry():
    """docs/framework.md and rules/registry.yaml give every API-xx the same owner and group (docs/design.md, section 6,
    condition 1): a criterion owned by the framework is in the registry with its group; one owned by tier 1 is not,
    and its group is that of its tier 1 rules."""
    import re
    import yaml
    rules = yaml.safe_load((ROOT / "rules" / "registry.yaml").read_text(encoding="utf-8"))["rules"]
    rows = {}
    for line in (ROOT / "docs" / "framework.md").read_text(encoding="utf-8").splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) == 7 and re.fullmatch(r"API-\d\d", cells[0]):
            assert cells[0] not in rows, f"{cells[0]} appears twice in the catalogue"
            rows[cells[0]] = cells
    assert sorted(rows) == [f"API-{n:02d}" for n in range(1, 33)], "the catalogue must list API-01 to API-32 once each"
    problems = []
    for code, (_, _, group, owner, *_rest) in rows.items():
        groups = {int(g) for g in group.split(",")}
        if owner == "framework":
            r = rules.get(code)
            if not r or r["policy"] != "framework":
                problems.append(f"{code}: owner framework, but not in the registry as policy: framework")
            elif groups != {r["group"]}:
                problems.append(f"{code}: Group {group} in framework.md, {r['group']} in the registry")
        else:
            owners = [o.strip() for o in owner.split(",")]
            if code in rules:
                problems.append(f"{code}: owned by {owner}, so it must not be in the registry")
            missing = [o for o in owners if rules.get(o, {}).get("policy") != "conventions"]
            if missing:
                problems.append(f"{code}: owner {missing} is not a tier 1 rule")
            elif groups != {rules[o]["group"] for o in owners}:
                problems.append(f"{code}: Group {group} in framework.md, {[rules[o]['group'] for o in owners]} "
                                f"for {owner} in the registry")
    assert problems == [], "\n".join(problems)
