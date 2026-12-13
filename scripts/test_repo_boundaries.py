"""The repo's own ownership and boundaries (docs/purpose.md, section 12).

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


TIER2_DIRS = {"ontology", "generator"}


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
        bad += [f"{path.name}:{node.lineno} imports {n}" for n in names if n.split(".")[0] in TIER2_DIRS]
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
