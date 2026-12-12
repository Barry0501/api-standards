"""The Claude Code plugin manifest, marketplace entry and skills stay consistent with the rest of the repo."""
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
VERSION = (ROOT / "VERSION").read_text().strip()
SKILLS = ("api-workflow", "setup", "check", "review", "runtime-report", "draft-spec")


def load(rel):
    return json.loads((ROOT / rel).read_text(encoding="utf-8"))


def test_plugin_version_follows_the_version_file():
    # plugin.json "version" is what Claude Code compares to offer updates: it must move with VERSION.
    assert load(".claude-plugin/plugin.json")["version"] == VERSION.lstrip("v")


def test_marketplace_lists_this_plugin_from_the_repo_root():
    plugin = load(".claude-plugin/plugin.json")
    market = load(".claude-plugin/marketplace.json")
    assert [(p["name"], p["source"]) for p in market["plugins"]] == [(plugin["name"], "./")]


def test_repository_in_manifest_is_a_github_url():
    assert re.fullmatch(r"https://github\.com/[\w.-]+/[\w.-]+", load(".claude-plugin/plugin.json")["repository"])


def test_every_skill_folder_is_listed_here():
    assert sorted(p.name for p in (ROOT / "skills").iterdir() if (p / "SKILL.md").exists()) == sorted(SKILLS)


def test_every_skill_has_a_name_matching_its_folder_and_a_description():
    for name in SKILLS:
        text = (ROOT / "skills" / name / "SKILL.md").read_text(encoding="utf-8")
        front = text.split("---")[1]
        assert re.search(rf"^name: {name}$", front, re.M), name
        assert re.search(r"^description: .{40,}", front, re.M), name


def test_skills_reach_scripts_through_the_plugin_root_variable_and_those_files_exist():
    # The variable is substituted in skill text only; it is not exported to the Bash tool (Claude Code docs).
    for name in SKILLS:
        text = (ROOT / "skills" / name / "SKILL.md").read_text(encoding="utf-8")
        for rel in re.findall(r"\$\{CLAUDE_PLUGIN_ROOT\}/([\w./-]+)", text):
            assert (ROOT / rel).exists(), f"{name}: ${{CLAUDE_PLUGIN_ROOT}}/{rel} does not exist"
        assert "$CLAUDE_PLUGIN_ROOT" not in text.replace("${CLAUDE_PLUGIN_ROOT}", "")


# ---------- CI: the reusable workflow gives the same verdict as a local run ----------

def workflow():
    import yaml
    return yaml.safe_load((ROOT / ".github/workflows/api-checks.yml").read_text(encoding="utf-8"))


def workflow_inputs():
    # PyYAML reads the key `on` as True
    return workflow()[True]["workflow_call"]["inputs"]


def test_ci_runs_check_py_and_not_a_second_gate():
    text = (ROOT / ".github/workflows/api-checks.yml").read_text(encoding="utf-8")
    assert "scripts/check.py" in text
    # check_exceptions.py was a second, different gate (its targets had no '<spec>:' prefix); it must not come back
    assert "check_exceptions" not in text and not (ROOT / "scripts/check_exceptions.py").exists()


def test_ci_reads_its_inputs_from_the_config_not_from_the_workflow():
    text = (ROOT / ".github/workflows/api-checks.yml").read_text(encoding="utf-8")
    for removed in ("spec_path", "common_schema_path", "exceptions_path", "catalog_path"):
        assert removed not in workflow_inputs() and removed not in text, removed


def test_every_input_the_workflow_uses_is_declared():
    text = (ROOT / ".github/workflows/api-checks.yml").read_text(encoding="utf-8")
    used = set(re.findall(r"\$\{\{\s*inputs\.(\w+)\s*\}\}", text))
    assert used <= set(workflow_inputs()), sorted(used - set(workflow_inputs()))


def test_service_example_passes_only_inputs_the_workflow_declares():
    import yaml
    example = yaml.safe_load((ROOT / "docs/service-ci.example.yml").read_text(encoding="utf-8"))
    job = next(iter(example["jobs"].values()))
    assert set(job["with"]) <= set(workflow_inputs()), sorted(set(job["with"]) - set(workflow_inputs()))
    assert job["with"]["standards_ref"] == VERSION
    assert job["uses"].endswith(f"/api-checks.yml@{VERSION}")
