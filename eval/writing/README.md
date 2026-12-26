# Measuring how well an agent writes an API (roadmap B4)

Four writing tasks on the orders module (`tasks/`). An agent gets the conventions, the framework, the ontology format and one task, edits the ontology, and runs no checker: what is counted is what it writes first. `grade.py` counts the findings of `check_ontology.py` plus a rubric of what the rules demand and the checker cannot see. A run that leaves part of its task undone is failed (`completed: false`, exit 1) and its count is not compared with the others: an untouched module would otherwise score better than a finished one with a mistake. Every saved run is completed.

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

## A longer rule book, 2026-12-23

The service of `make_big_service.py`: the same module, about 200 rules of its own, with 5 amendments placed far from the rules they change. Tasks T9 to T12 are compound changes. The rubric was fixed before the runs.

```bash
python3 eval/writing/make_big_service.py /tmp/svc
python3 eval/writing/grade.py T9 eval/writing/runs/haiku-T9.ontology.yaml
```

First round, one run per task and model, no query, no checker (checker findings + rubric items failed):

| Task | Sonnet 5.6 | Haiku |
| --- | --- | --- |
| T9 `void_invoice` with the amount written off | 0 | 3: ACM-005, ACM-011, ACM-088 |
| T10 discount and delivery note on `Order` | 0 | 2: ACM-047, ACM-121 |
| T11 new entity `Coupon` | 0 | 0 |
| T12 two personal data fields on `Customer` | 0 | 0 |

Then T9 and T10 again with Haiku, two more runs without the query and three with the `query-first` skill (violations per run):

| Task | Without the query (3 runs) | With the query |
| --- | --- | --- |
| T9 | 3, 2, 0 | 1, 2 (2 runs) |
| T10 | 2, 2, 0 | 0, 0, 0 |
| Total | 9 in 6 runs | 3 in 5 runs |

One "with the query" run of T9 (`q2-T9`) is left out: it never built the graph (4 violations). It was left out after it ran, and the result depends on that:

| Runs with the query | T9 without / with | Both tasks without / with |
| --- | --- | --- |
| `q2-T9` left out | 5 in 3 runs / 3 in 2 runs | 9 in 6 runs / 3 in 5 runs |
| `q2-T9` counted | 5 in 3 runs / 7 in 3 runs | 9 in 6 runs / 7 in 6 runs |

Counted, the difference nearly disappears, and on T9 the runs with the query are worse. The graph refused ACM-121's `applies_to` in the first version of the rule book; the registry entry was fixed after the first round, the rule text is unchanged.

**What this shows.** B4 has a baseline for Haiku: an agent without the query makes real violations, most of them against the amendments. Sonnet 5.6 still makes none, so these tasks cannot measure the query for it. For Haiku the difference points the expected way, clearly only on T10; ACM-088 was still missed with the query on T9.

Limits: few runs and a wide spread (0 to 3 on the same task); invented rules and amendments, written by the AI that ran the measurement; only the tasks that failed were repeated, which favours a drop on repetition; agents were told to stay in their folder, which was not enforced.

## Next

Ask a service that has agreed to try (B5) for changes its agents got wrong, and use those as tasks. Invented tasks have not produced a baseline in two rounds.
