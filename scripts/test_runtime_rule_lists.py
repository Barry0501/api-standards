"""The texts that say which rules the runtime stage gates agree with the rules its canary proves it finds."""
import re
from pathlib import Path

import pytest

import runtime_canary

ROOT = Path(__file__).resolve().parent.parent
CODE = re.compile(r"\b[A-Z]{3}-\d{3}\b")
# (file, words that open the paragraph or list item that holds the list)
LISTS = [
    ("docs/rules.md", "> `Scan:`"),
    ("skills/review/SKILL.md", "- When the check ran its runtime stage"),
    ("skills/check/SKILL.md", "The `runtime` line covers"),
    ("docs/reference.md", "| `base.runtime` |"),
    ("AGENTS.md", "The runtime stage (`base.runtime`)"),
    ("CLAUDE.md", "With a running, disposable instance"),
]


@pytest.mark.parametrize("file, opening", LISTS)
def test_the_list_of_runtime_rules_is_complete(file, opening):
    lines = (ROOT / file).read_text(encoding="utf-8").splitlines()
    start = next(i for i, line in enumerate(lines) if line.strip().startswith(opening))
    block = [lines[start]]
    for line in lines[start + 1:]:
        if not (opening.startswith(">") and line.startswith(">")):
            break
        block.append(line)
    named = set(CODE.findall(" ".join(block)))
    assert runtime_canary.CANARY_RULES - named == set()


def test_the_probe_chapter_counts_the_runtime_rules():
    words = {9: "nine", 10: "ten", 11: "eleven", 12: "twelve", 13: "thirteen"}
    text = (ROOT / "docs" / "reference.md").read_text(encoding="utf-8")
    assert f"The runtime stage gates {words[len(runtime_canary.CANARY_RULES)]} rules" in text
