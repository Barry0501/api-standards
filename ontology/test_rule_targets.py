"""The `action:` and `field:` targets of the rules (rules/registry.yaml) are the ontology's own names, so that the
graph and query of docs/roadmap.md phase 3 join a rule to an action or a field by exact match."""
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent


def load(rel):
    return yaml.safe_load((ROOT / rel).read_text(encoding="utf-8"))


def named(prefix):
    return {t.removeprefix(prefix) for t in load("rules/registry.yaml")["targets"] if t.startswith(prefix)}


def test_there_is_one_target_for_every_action_kind():
    assert named("action:") == set(load("ontology/base/base.ontology.yaml")["action_kinds"])


def test_a_field_target_names_a_type_of_the_base_layer():
    assert named("field:") and named("field:") <= set(load("ontology/base/base.ontology.yaml")["types"])
