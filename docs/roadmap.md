# Roadmap: an ontology-driven API standard, built like design-os

Written 2026-12-16, at `v1.9.0`. The design of the repo is in [design.md](design.md); this file only says what is built next, in which order, and when each phase counts as done. The method is taken from [jangtrinh/design-os](https://github.com/jangtrinh/design-os).

## Conclusion

Keep tier 1 as it is, keep the ontology YAML as the source, and build the three missing parts: the **generator**, the **graph** and the **query**.

"Ontology" means two different things here and in design-os. Our `*.ontology.yaml` is a **source written by people**. The `ontology.json` of design-os is a **graph built by a machine**. We need both.

## Target architecture

```text
SOURCES (written by people, approved by people)
  *.ontology.yaml       what the API does, who may call it, which data
  rules.md + registry   what the API must look like
  CONTEXT.md            terms
  rulings.json          who decided what, what was superseded
        │
        ├──> generator ──> OpenAPI ──> tier 1 gate               (generator missing)
        │
        └──> build ──> graph.json ──> lint ──> query             (missing)
                                                  │
                                                  └──> agents that write and review APIs
```

## Phases

The numbers are names, not the order of work. The order is in [Work, by priority](#work-by-priority).

| Phase | Work | Done when | Blocked by | Status |
| --- | --- | --- | --- | --- |
| **0. Secure the base** | Fix `check_ontology.py` skipping misnamed files, fix the stale numbers in `design.md`, turn on branch protection for `main` | A misnamed module file is reported; a PR with red CI cannot be merged | Nothing | Done 2026-12-17. `main` has the ruleset [main: PR with green CI](https://github.com/Barry0501/api-standards/rules/29718395) |
| **1. Knowledge** | Write `CONTEXT.md` with an `_Avoid_` line per term; move the decisions in `design.md` to `rulings.json` | Every decision has an id, and it is clear which ones still hold | Nothing | Written 2026-12-19: [CONTEXT.md](../CONTEXT.md), [rulings.json](../rulings.json), checked by `scripts/test_rulings.py`. The terms and all 56 rulings in force approved by the owner on 2026-12-19; merged ([#24](https://github.com/Barry0501/api-standards/pull/24)) |
| **2. Generator** | Generate OpenAPI from the orders module; wire the ontology check into `check.py` and CI | The generated spec **matches the ontology** (the test of B1) **and** passes tier 1 with 0 findings; two runs give byte-identical files; a hand edit turns CI red | B1, B2 | Done, merged 2026-12-16 ([#16](https://github.com/Barry0501/api-standards/pull/16)). [Result](#phase-2-result-go--no-go) |
| **3. Graph + query** | `build`, `lint` and `query` over the sources above | "Add a field to Order" returns the right rules, terms and actions; a stale graph is refused | Phase 2, Phase 1 (terms), B3 (rules) | Built 2026-12-22 ([graph/README.md](../graph/README.md)); merged ([#28](https://github.com/Barry0501/api-standards/pull/28)) |
| **4. Agents + measurement** | A skill makes the agent run the query before it writes; try it on a real service | On the same tasks, an agent with the query makes **fewer violations** than one without | Phase 3, B4; the trial needs B5 | Skill `query-first` written 2026-12-23; effect not settled (B4), no trial on a real service |
| **5. Several projects** | Organisation-level index, graduation of repeated findings into shared rules | Starts only when at least 2 services use this for real | Phase 4, B5 | Not started |

**Phase 2 is the decision point.** If the orders module goes from ontology to a spec that matches it and passes tier 1, the model holds and the rest is building on it. If it does not, we learn that the meta-schema needs to change before spending work on the graph and the query.

## Bottlenecks

Found on 2026-12-16. Each one has to be solved before the work it blocks can start or be trusted.

| # | Bottleneck | Blocks | Evidence | Solved when |
| --- | --- | --- | --- | --- |
| **B1** | **No definition of a correct generated spec** | Phase 2 | The sample orders spec, cut down to `GET /orders/{order_id}` with 2 fields left on `Order`, passes tier 1 (`check.py --stage spec`: `PASS`, 0 findings). Tier 1 grades the shape, not whether anything is missing | A test compares the spec with the ontology: every REST action gives exactly one operation, a response has exactly the fields in `output`, `security` matches `auth`, declared errors match `errors`. It fails on the cut-down spec |
| **B2** | **The meta-schema does not hold all a spec needs** | Phase 2 | See [the open points](#b2-open-points) | Each open point has a decision approved by a person: add to the meta-schema, read from the service config, or derive by a fixed rule in the generator |
| **B3** | **No link from a rule to what it applies to** | Phase 3 | `rules/registry.yaml` gives a rule its `group`, `policy` and `title` only. A query cannot know that `DAT-005` concerns a money field, and principle 2 forbids linking by similar names | Every tier 1 rule has an `applies_to` (money field, list action, write, ...), proposed by AI and approved by a person. **Solved 2026-12-19**: approved by the repo owner; merged |
| **B4** | **The eval cannot tell good from bad, and does not measure writing** | Phase 4 | [design.md](design.md) section 9: both set-ups caught 100% of the planted violations, and how well an API is written has never been measured | A set of API writing tasks on which an agent without the query makes real violations, with that baseline recorded **before** the skill is written. **Tried 2026-12-23**: 4 tasks, then 4 harder ones with two models: 2 violations in 12 runs without the query. With a rule book of about 200 rules, Haiku breaks rules (9 violations in 6 runs of 2 tasks without the query, 3 in 5 with it) and Sonnet 5.6 does not: a baseline for Haiku only, and too few runs to call the effect of the skill ([eval/writing](../eval/writing/README.md)) |
| **B5** | **No real service uses this** | The trial in phase 4, all of phase 5 | Phase 5 needs at least 2 services. Code cannot solve this | A service and its team agree to try it. Longest wait, so start asking early. **Solved 2026-12-17** for the trial in phase 4: one team agreed to try tier 1 on one module of its service, report only, no merge gate. Phase 5 still needs a second service |

### B2 open points

All four decided on 2026-12-16 by the repo owner (R-043 to R-046 in [rulings.json](../rulings.json), one per row). The rules that follow from them are in [ontology/README.md](../ontology/README.md#from-a-module-to-a-spec).

| Open point | Decision |
| --- | --- |
| A field has `nullable` but no `required` | New field key `required: true`; a field without it may be left out of a create, command or job body (R-043) |
| No place for the server URL or the session cookie name | The generator always writes the relative URL `/v1`. The cookie name already is in the service config (`session_cookie_name`) (R-044) |
| How the declared status codes follow from an action | Derived by a fixed table; nobody lists them by hand (R-045) |
| Whether `export_sales_report` and `GET /jobs/{job_id}` are in phase 2 | Yes. The orders ontology has the job action, and a module with a job action gets the shared endpoint (R-046) |

## Phase 2 result: go / no-go

Measured on 2026-12-16, locally, on the orders module. **Recommendation: go.** The decision is the repo owner's.

| Done when | Result |
| --- | --- |
| The generated spec matches the ontology | `check_conformance.py`: MATCH. It is also the same API as the hand-written [examples/orders.openapi.yaml](../examples/orders.openapi.yaml), compared with every `$ref` followed and only prose left out |
| It passes tier 1 with 0 findings | 0 findings in `base.spec`. The runtime stage passes on it too, against the demo instance |
| Two runs give byte-identical files | Identical, also across three hash seeds. A test compares [the committed output](../generator/examples/orders.openapi.yaml) byte by byte |
| A hand edit turns CI red | On a new service set up with `init.py`: full `check.py` passes; after a hand edit, after one added comment, and after an ontology change without regenerating, it fails with `GEN-001` |

The meta-schema needed no change beyond the decisions of B2.

What a go does not say yet:

- It is proven on one module that fits the supported subset. Public actions, search, derived and date filters, summaries, `decimal`, `time`, `money` that may be null, and input entries with `field` or `of` were refused then; they are generated now ([ontology/README.md](../ontology/README.md#from-a-module-to-a-spec)), tried on test modules only. Still refused: a filter on an id, integer or boolean field, a list of scalars, a public job.
- ~~A name in the ontology that breaks a convention (an output field called `token`, a command verb ending in "s") is found only after generating.~~ Fixed 2026-12-23: `check_ontology.py` says it first.

## Onboard, stage 1

Step 1 of [purpose.md](purpose.md), "read what the project already has", following the onboarding of design-os: diagnose without writing, inventory by machine, ask the owner, and let the existing setup command write. Commands: [reference.md](reference.md#onboarding). What it writes, and what `init.py` writes after it, is in one folder, `api-standards/` ([reference.md](reference.md#where-a-service-keeps-the-files)).

| Done when | How it is checked |
| --- | --- |
| The checklist writes nothing and runs no code of the service | `scripts/test_onboard.py` |
| A source that could not be read is `NOT RUN` or `ERROR`, never an empty success (R-065) | `scripts/test_onboard.py` |
| Setup is refused while an owner question is open (R-064) | `scripts/test_onboard.py` |
| An agent asks the owner's questions and answers none itself (R-066) | Review of `skills/onboard` |
| The inventory of one module of a real service is read and its owner answers the questions | Not done |

Not in stage 1: compiling what was read into the ontology, converting a service's own ontology, and reading routes with a model.

## Work, by priority

| Priority | Work | Why here | Can run in parallel |
| --- | --- | --- | --- |
| **P0** | Merge `ontology-ont-008` into `main`; commit this file | Everything below branches from `main` | No |
| **P1** | **B1**: write the ontology-to-spec comparison test | Without it phase 2 can go green with a wrong generator, and the go / no-go would rest on a false result | With P2, P4, P5 |
| **P2** | **B2**: propose a decision per open point, get it approved, update the meta-schema | The generator cannot be written against missing information | With P1, P4, P5 |
| **P3** | **Phase 2**: generator, then wire it into `check.py` and CI. Ends with the **go / no-go** | The decision point of the roadmap | With P5 |
| **P4** | **Phase 0** | Small, blocks nothing above | With P1, P2 |
| **P5** | **B5**: pick a service and ask its team | No code, but the longest wait | With everything |
| **P6** | **Phase 1** and **B3**: `CONTEXT.md`, `rulings.json`, `applies_to` on the rules | Needed by the query, not by the generator. Only worth it after a go | With each other |
| **P7** | **Phase 3**: graph + query | Needs P3 and P6 | No |
| **P8** | **B4**: harder writing tasks, record the baseline | Must exist before the skill, or the eval gets shaped by the skill | With P7 |
| **P9** | **Phase 4**: skill, measure again, trial on the service from P5 | Needs P7, P8, P5 | No |
| **P10** | **Phase 5** | Needs 2 services in real use | No |

How each item is done: branch from `main`, write the test for its "done when" and see it fail, make it pass, have another agent review it, open a PR, merge on green CI, then update the status in this file.

## State on 2026-12-16

Facts behind phase 0, as they were before it was done:

- [`ontology/check_ontology.py`](../ontology/check_ontology.py) reads only `*.ontology.yaml`. A broken module file named `payments.yaml` or `payments.ontology.yml`, next to a correct one, gives `PASS` and exit 0.
- [design.md](design.md) section 3 says 57 rules (there are 58) and 45 rules with Spectral rules (the registry maps 44).
- `main` on GitHub has no branch protection and no ruleset. The repo is public, so branch protection needs no paid plan. Require status checks only: with one person holding every CODEOWNERS role, "Require review from Code Owners" would block every merge.
- `check.py` and the reusable service workflow `api-checks.yml` do not run `check_ontology.py`. Only this repo's `self-test.yml` runs the ontology tests. Tier 1 may not import code from `ontology/` ([design.md](design.md) section 12), so `check.py` has to run the ontology check as a subprocess.

## Principles taken from design-os

1. **One source.** Nobody hand-edits a file a machine generates. (R-054)
2. **Exact match or ask a person.** No linking by similar names. (R-055)
3. **No silent skip.** What cannot be read or linked is reported. (R-056)
4. **Same input, same output.** This is what lets CI detect stale and hand-edited files. (R-057)
5. **AI proposes, a person approves.** An AI does not add rules or write rulings by itself. (R-058)

## Not doing

- No graph built backwards from OpenAPI for a module that already has an ontology. It would be a detour and would lose information (permissions, purposes of personal data). (R-059)
- No project override that relaxes a shared rule. Exceptions stay in the existing waiver mechanism. (R-032, R-014)
- No "Grammar" measurement for now. The rules are already decided; measuring is useful when an old codebase is taken in. (R-060)
- No generic kernel for other domains (Kafka, database naming) before the API case has run one full loop. (R-061)
