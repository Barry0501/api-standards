# Measuring how well an agent writes an API (roadmap B4)

Four writing tasks on the orders module (`tasks/`). An agent gets the conventions, the framework, the ontology format and one task, edits the ontology, and runs no checker: what is counted is what it writes first. `grade.py` counts the findings of `check_ontology.py` plus a rubric of what the rules demand and the checker cannot see.

```bash
python3 eval/writing/grade.py T1 eval/writing/runs/base-T1.ontology.yaml
```

## Baseline without the query, 2026-12-23

One run per task, one model (Claude Sonnet 5.6), sources of `origin/main`.

| Task | Checker findings | Rubric items failed |
| --- | --- | --- |
| T1 add a field with personal data | 0 | 0 |
| T2 refund (money, critical, MCP) | 0 | 0 |
| T3 public rating link | 0 | 1 (see below) |
| T4 new entity with list and search | 0 | 0 |

The one item, `API-06` on T3, is doubtful: the public action returns the comment the customer has just sent, which the rubric counts as personal data of the order.

**Result: B4 is not met.** These tasks do not make an agent without the query break rules, so they cannot show that the query helps. The skill of phase 4 is not written.

Limits: one run per task; a small module; the agent was given only the relevant documents; the rubric was written by the same AI that runs the measurement. The rubric was fixed before the runs, then changed once before grading: fields are looked up on every entity, not only `Order`, and a refund may be a `create` of a refund entity, because two agents chose those designs.

## Harder tasks, 2026-12-23

The service of `make_service.py`: a module of 24 entities and 72 actions (2,199 lines) and 20 rules of its own, most of them unrelated to any task. Tasks T5 to T8, one run per task and model, no query, no checker.

| Task | Sonnet 5.6 | Haiku |
| --- | --- | --- |
| T5 `void_invoice` command | 0 | 0 |
| T6 money field on `Order` | 0 | 1: `discount` does not end in `_amount` (ACM-003) |
| T7 new entity `Coupon` | 0 | 0 |
| T8 personal data field on `Customer` | 0 | 0 |

**B4 is still not met**: 1 violation in 8 runs. The one miss is a rule `query add-field Order --type money` would list, which is not evidence that the query prevents it. The skill is not written.

Why the tasks stay easy: the rule book is short enough to read whole, the existing module shows most patterns to copy, and each change is small. A rule book and a module too large to read, or real tasks from a real service, would be the next thing to try.

## The `query-first` skill, 2026-12-23

The skill was written although B4 is not met, on the maintainer's request. One trial run of T5 and T6 with Haiku, the query available:

| Task | Without | With the skill |
| --- | --- | --- |
| T5 | 0 | 0 |
| T6 | 1 (`discount`) | 0 (`discount_amount`) |

**This does not show that the skill helps**: one run per cell, and a difference of one finding. Both agents ran the query commands. The T6 agent skipped step 3 (it did not read the rule texts the answer listed), so the skill is not followed in full by this model.

## Next

Ask a service that has agreed to try (B5) for changes its agents got wrong, and use those as tasks. Invented tasks have not produced a baseline in two rounds.
