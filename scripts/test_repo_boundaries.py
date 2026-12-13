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
