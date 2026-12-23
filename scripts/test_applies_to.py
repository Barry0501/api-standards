"""B3 (docs/roadmap.md): every tier 1 rule says what it applies to, in a fixed vocabulary (`targets` of
rules/registry.yaml), so that a query links a rule by an exact name and never by a similar one."""
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parent.parent


@pytest.fixture(scope="module")
def registry():
    return yaml.safe_load((ROOT / "rules" / "registry.yaml").read_text(encoding="utf-8"))


def test_every_tier_1_rule_says_what_it_applies_to(registry):
    missing = [c for c, r in registry["rules"].items() if r["policy"] == "conventions" and not r.get("applies_to")]
    assert not missing, f"no applies_to: {missing}"


def test_every_framework_criterion_says_what_it_applies_to(registry):
    missing = [c for c, r in registry["rules"].items() if r["policy"] == "framework" and not r.get("applies_to")]
    assert not missing, f"no applies_to: {missing}"


def test_a_rule_applies_only_to_declared_targets(registry):
    for code, rule in registry["rules"].items():
        values = rule.get("applies_to") or []
        assert len(values) == len(set(values)), f"{code}: a target twice"
        assert not set(values) - set(registry["targets"]), f"{code}: unknown {set(values) - set(registry['targets'])}"


def test_every_declared_target_is_described_and_used(registry):
    used = {t for r in registry["rules"].values() for t in r.get("applies_to") or []}
    assert all(isinstance(d, str) and d for d in registry["targets"].values())
    assert set(registry["targets"]) == used, f"never used: {set(registry['targets']) - used}"
