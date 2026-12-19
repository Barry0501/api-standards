"""The repo's knowledge files (docs/roadmap.md, phase 1): every decision in rulings.json has an id and it is clear which
ones still hold; every term of CONTEXT.md says which words not to use for it."""
import datetime as dt
import json
import re
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parent.parent
REQUIRED = ("id", "category", "text", "scope", "status", "since", "source", "verified_by")
STATUS = ("draft", "active", "superseded", "retired")
ID = re.compile(r"\bR-\d{3}\b")


@pytest.fixture(scope="module")
def book():
    return json.loads((ROOT / "rulings.json").read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def rulings(book):
    return {r["id"]: r for r in book["rulings"]}


def registry():
    return yaml.safe_load((ROOT / "rules" / "registry.yaml").read_text(encoding="utf-8"))["rules"]


def test_every_ruling_is_complete_and_has_its_own_id(book, rulings):
    assert book["schema"] == "rulings/1"
    assert len(rulings) == len(book["rulings"]), "an id is used twice"
    for i, r in rulings.items():
        assert ID.fullmatch(i), i
        assert not [k for k in REQUIRED if not r.get(k)], i
        assert r["status"] in STATUS, i
        dt.date.fromisoformat(r["since"])


def test_what_was_superseded_says_by_what_and_the_other_way_round(rulings):
    for i, r in rulings.items():
        assert (r["status"] == "superseded") == bool(r.get("superseded_by")), i
        if r.get("superseded_by"):
            assert i in rulings[r["superseded_by"]].get("supersedes", []), i
        for old in r.get("supersedes", []):
            assert rulings[old].get("superseded_by") == i, f"{i} supersedes {old}"


def anchors(path: Path) -> set[str]:
    """The fragments a link into this Markdown file can use: GitHub's heading slugs and explicit <a id> tags."""
    text = path.read_text(encoding="utf-8")
    slugs = {re.sub(r"[^\w\- ]", "", h.lower()).replace(" ", "-") for h in re.findall(r"(?m)^#{1,6} +(.+?) *$", text)}
    return slugs | set(re.findall(r'<a id="([^"]+)">', text))


def test_every_source_is_a_file_of_the_repo_and_its_anchor_exists(rulings):
    for i, r in rulings.items():
        for s in r["source"]:
            path, _, fragment = s.partition("#")
            assert (ROOT / path).is_file(), f"{i}: {s}"
            assert not fragment or fragment in anchors(ROOT / path), f"{i}: {s}"


def test_what_holds_a_ruling_exists(rulings):
    """verified_by, parts joined by "; ": `review` (a person has to judge, the whole ruling or what is left of it),
    `rule CODE` (the gate grades the rule the ruling is about), or `path::test`."""
    codes = registry()
    for i, r in rulings.items():
        for part in r["verified_by"].split("; "):
            if part == "review":
                continue
            if part.startswith("rule "):
                assert part[5:] in codes, f"{i}: {part}"
                continue
            path, _, name = part.partition("::")
            assert name and f"def {name}(" in (ROOT / path).read_text(encoding="utf-8"), f"{i}: {part}"


def test_an_active_ruling_about_a_group_agrees_with_the_registry(rulings):
    codes = registry()
    seen = {}
    for i, r in rulings.items():
        if r["status"] != "active":
            continue
        for code, group in r.get("groups", {}).items():
            assert codes[code]["group"] == group, f"{i} says {code} is Group {group}"
            assert code not in seen, f"{code}: {seen.get(code)} and {i} both say which group it is"
            seen[code] = i


def ids_named(rel: str) -> set[str]:
    return set(ID.findall((ROOT / rel).read_text(encoding="utf-8")))


@pytest.mark.parametrize("doc", ["docs/purpose.md", "docs/design.md", "docs/roadmap.md"])
def test_a_design_document_points_at_every_ruling_taken_from_it_and_at_no_unknown_one(rulings, doc):
    named = ids_named(doc)
    taken = {i for i, r in rulings.items() if any(s.split("#")[0] == doc for s in r["source"])}
    assert not named - set(rulings), f"{doc} names unknown rulings: {sorted(named - set(rulings))}"
    assert not taken - named, f"{doc} does not point at: {sorted(taken - named)}"


def test_the_glossary_names_no_unknown_ruling(rulings):
    assert ids_named("CONTEXT.md") <= set(rulings)


@pytest.mark.parametrize("section", ["Principles taken from design-os", "Not doing"])
def test_every_standing_decision_of_the_roadmap_has_an_id(section):
    text = (ROOT / "docs" / "roadmap.md").read_text(encoding="utf-8")
    body = text.split(f"\n## {section}\n", 1)[1].split("\n## ", 1)[0]
    items = [line for line in body.splitlines() if re.match(r"(\d+\.|-) ", line)]
    assert items
    assert not [line for line in items if not ID.search(line)]


def test_an_approval_is_dated_and_names_an_owner_of_the_file(rulings):
    lines = (ROOT / ".github" / "CODEOWNERS").read_text(encoding="utf-8").splitlines()
    owners = next(line.split()[1:] for line in lines if line.startswith("/rulings.json "))
    for i, r in rulings.items():
        for a in r.get("approved_by", []):
            assert set(a) == {"role", "person", "at"} and a["role"] == "owner", i
            assert a["person"] in owners, f"{i}: {a['person']} does not own rulings.json"
            assert dt.date.fromisoformat(a["at"]) >= dt.date.fromisoformat(r["since"]), i


def test_every_term_says_which_words_to_avoid():
    text = (ROOT / "CONTEXT.md").read_text(encoding="utf-8")
    entries = [b.strip() for b in re.split(r"\n\s*\n", text) if re.match(r"\*\*[^*]+\*\*:", b.strip())]
    assert len(entries) >= 20
    terms = [re.match(r"\*\*([^*]+)\*\*:", e).group(1) for e in entries]
    assert len(set(terms)) == len(terms), "a term is defined twice"
    assert not [t for t, e in zip(terms, entries) if "\n_Avoid_: " not in e]


def test_the_owner_approves_a_change_to_the_rulings():
    owners = (ROOT / ".github" / "CODEOWNERS").read_text(encoding="utf-8")
    assert re.search(r"(?m)^/rulings\.json\s+@\S+", owners) and re.search(r"(?m)^/CONTEXT\.md\s+@\S+", owners)
