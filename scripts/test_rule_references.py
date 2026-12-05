"""Every rule code the repo refers to must exist in docs/rules.md, and every link into it must resolve.

Run: python3 -m unittest scripts/test_rule_references.py
Keeps the tooling and the rule text from drifting apart (rules.md is the exported copy of the conventions).
"""
import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RULES = ROOT / "docs" / "rules.md"
CODE = re.compile(r"\b(GEN|URL|MTH|STS|RES|DAT|ERR|COL|HDR|VER|REL)-(\d{3})\b")
LINK = re.compile(r"rules\.md#([a-z0-9-]+)")
SKIP_DIRS = {".git", "target", "node_modules", ".pytest_cache", "__pycache__"}
TEXT_SUFFIXES = {".md", ".mjs", ".js", ".py", ".rs", ".yml", ".yaml", ".txt", ".toml", ".example"}


def anchors() -> set[str]:
    return set(re.findall(r'<a id="([a-z0-9-]+)"></a>', RULES.read_text(encoding="utf-8")))


def repo_files():
    for path in ROOT.rglob("*"):
        if path.is_file() and not (SKIP_DIRS & set(path.relative_to(ROOT).parts)) and path.suffix in TEXT_SUFFIXES:
            yield path


class RuleReferences(unittest.TestCase):
    def test_every_rule_heading_has_an_anchor(self):
        text = RULES.read_text(encoding="utf-8")
        headings = re.findall(r"^### ([A-Z]{3}-\d{3}) ", text, re.M)
        self.assertTrue(headings, "docs/rules.md has no rule headings")
        missing = [h for h in headings if h.lower() not in anchors()]
        self.assertEqual(missing, [], f"rule headings without an anchor: {missing}")

    def test_every_code_used_in_the_repo_exists(self):
        known = anchors()
        problems = []
        for path in repo_files():
            if path == RULES:
                continue
            for n, line in enumerate(path.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
                for prefix, num in CODE.findall(line):
                    code = f"{prefix}-{num}".lower()
                    if code not in known:
                        problems.append(f"{path.relative_to(ROOT)}:{n} refers to {code.upper()}, which is not in docs/rules.md")
        self.assertEqual(problems, [], "\n".join(problems))

    def test_every_link_into_rules_resolves(self):
        known = anchors() | {"code"}  # "#<code>" placeholder in messages
        problems = []
        for path in repo_files():
            for n, line in enumerate(path.read_text(encoding="utf-8", errors="replace").splitlines(), 1):
                for target in LINK.findall(line):
                    if target not in known:
                        problems.append(f"{path.relative_to(ROOT)}:{n} links to #{target}, which does not exist")
        self.assertEqual(problems, [], "\n".join(problems))

    def test_every_spectral_and_ast_grep_rule_maps_to_a_rule(self):
        known = anchors()
        spectral = re.findall(r'\["([a-z]{3}-\d{3})",', (ROOT / "spectral" / "rules.mjs").read_text(encoding="utf-8"))
        self.assertTrue(spectral)
        self.assertEqual([r for r in spectral if r not in known], [])
        for rule in (ROOT / "ast-grep" / "rules").glob("*.yml"):
            url = re.search(r"^url: .*rules\.md#([a-z0-9-]+)$", rule.read_text(encoding="utf-8"), re.M)
            self.assertIsNotNone(url, f"{rule.name} has no url to docs/rules.md")
            self.assertIn(url.group(1), known, f"{rule.name} links to a missing anchor")


if __name__ == "__main__":
    unittest.main()
