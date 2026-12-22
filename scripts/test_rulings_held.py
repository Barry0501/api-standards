"""The rulings of rulings.json that a machine can hold to (their verified_by names a test here). A text test holds
the instruction an agent is given, not what the agent then does: such a ruling keeps `review` as well."""
import re
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import runtime_canary  # noqa: E402

# Group 1 rules graded by neither Spectral nor the runtime stage: the test that shows the check firing, and the line
# that makes CI run it
BY_SCRIPT = {
    "GEN-001": ("scripts/test_coverage.py::test_preflight_reports_openapi_3_0_but_keeps_the_spec",
                "scripts/check.py", r'run_stage\(ctx, "preflight", stage_preflight\)'),
    "ERR-003": ("scripts/test_scripts.py::test_error_codes_removed_from_catalog",
                "scripts/check.py", r"in check_error_codes\.check\("),
    "REL-002": ("scripts/test_scripts.py::test_migrations_missing_columns",
                ".github/workflows/api-checks.yml", r"python3 \S*check_migrations\.py"),
}


def read(rel):
    return (ROOT / rel).read_text(encoding="utf-8")


def says(rel, *sentences):
    text = " ".join(read(rel).split()).lower()
    for s in sentences:
        assert " ".join(s.split()).lower() in text, f"{rel} no longer says: {s}"


def test_every_group_1_rule_has_a_check_that_is_shown_to_fire():
    """Spectral rules are shown to fire by the planted violations of spectral/test, runtime rules by the canary."""
    registry = yaml.safe_load(read("rules/registry.yaml"))
    group1 = {c for c, r in registry["rules"].items() if r["group"] == 1 and r["policy"] == "conventions"}
    planted = re.search(r"const EXPECTED_IN_BAD = \[(.*?)\];", read("spectral/test/rules.test.mjs"), re.S).group(1)
    spectral = {registry["tool_ids"]["spectral"][name] for name in re.findall(r'"([a-z0-9-]+)"', planted)}
    unchecked = group1 - spectral - runtime_canary.CANARY_RULES - set(BY_SCRIPT)
    assert not unchecked, f"Group 1 with no check that is shown to fire: {sorted(unchecked)}"
    for code, (proof, wired_in, line) in BY_SCRIPT.items():
        path, name = proof.split("::")
        assert f"def {name}(" in read(path), f"{code}: {proof}"
        code_lines = "\n".join(x for x in read(wired_in).splitlines() if not x.lstrip().startswith("#"))
        assert re.search(line, code_lines), f"{code}: {wired_in} no longer runs its check"


def test_the_independent_review_has_three_steps_and_is_not_the_gate():
    skill = read("skills/review/SKILL.md")
    assert [h for h in re.findall(r"(?m)^## (\d\. \w+)", skill)] == ["1. List", "2. Grade", "3. Report"]
    for name in ("review.json", "load_review", "skills/review"):
        assert name not in read("scripts/gate.py"), f"the gate must not read a review ({name})"
    jobs = yaml.safe_load(read(".github/workflows/api-checks.yml"))["jobs"]
    steps = " ".join(f"{s.get('run', '')} {s.get('uses', '')}" for job in jobs.values() for s in job["steps"]).lower()
    for word in ("claude", "anthropic", "skills/review"):
        assert word not in steps, f"a CI step runs an agent ({word}): the review is an extra layer, not the gate"


def test_the_review_says_who_grades():
    says("skills/review/SKILL.md", "**The grader is not the writer.**", "do not grade it yourself: start a new agent")


def test_the_review_says_no_evidence_no_verdict():
    says("skills/review/SKILL.md", "**No evidence, no verdict**, neither pass nor violation.")


def test_the_review_counts_every_group():
    says("skills/review/SKILL.md", "Every group counts, Group 3 included, unless the waiver book")


def test_agents_are_told_not_to_lower_the_bar():
    says("CLAUDE.md", "do not add waivers yourself", "Do not edit the conventions, the shared schemas or the checking tools")
    says("AGENTS.md", "Do not add waivers yourself", "Do not edit that file and do not redefine them")


def test_agents_are_sent_to_the_ontology_before_a_hand_written_spec():
    says("CLAUDE.md", "An API generated from the ontology is changed in the ontology and regenerated")
    says("AGENTS.md", "change the ontology and run the framework's generator; never hand-edit what it generates",
         "For an API not generated from the ontology")


def test_the_owner_file_of_a_service_covers_the_waivers_and_the_approvals():
    lines = [line.split() for line in read("docs/CODEOWNERS.example").splitlines() if line.startswith("/")]
    owners = {parts[0]: parts[1:] for parts in lines}
    for path in ("/api-standards/waivers.yaml", "/api-standards/breaking-changes.yaml"):
        assert owners.get(path), f"docs/CODEOWNERS.example: no owner of {path}"


def test_both_tiers_live_in_this_repo_and_reach_a_service_through_check_py():
    for rel in ("ontology/meta-schema.yaml", "ontology/base/base.ontology.yaml", "generator/generate.py",
                "framework/check_breaking.py", "docs/framework.md"):
        assert (ROOT / rel).is_file(), rel
    says("scripts/check.py", "def stage_generate(")


def test_the_glossary_states_the_numbers_and_names_of_the_code():
    import gate
    registry = yaml.safe_load(read("rules/registry.yaml"))
    criteria = [c for c, r in registry["rules"].items() if r["policy"] == "framework"]
    says("CONTEXT.md", f"tier 2 owns {len(criteria)}")
    kinds = yaml.safe_load(read("rules/fixes.yaml"))["kinds"]
    for kind in kinds:
        says("CONTEXT.md", f"`{kind}`")
    days = re.search(r"(?m)^APPROVAL_MAX_DAYS = (\d+)", read("framework/check_breaking.py")).group(1)
    says("CONTEXT.md", f"for at most {days} days")
    assert gate.WAIVER_MAX_DAYS == 14
    says("AGENTS.md", f"at most {gate.WAIVER_MAX_DAYS} days")
