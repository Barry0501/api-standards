# api-standards

The REST conventions every API follows, the ontology that says what an API does, and the tools that check them. This file is the glossary: one term per concept, and the words not to use for it. It holds no rule and no decision; rules are in [docs/rules.md](docs/rules.md), decisions in [rulings.json](rulings.json), the purpose in [docs/purpose.md](docs/purpose.md), the design in [docs/design.md](docs/design.md).

## Who and what

**Convention**:
What the shape of an API on the wire must be, written as rules in `docs/rules.md`.
_Avoid_: guideline, best practice, style guide (that is a service's own rules)

**Rule**:
One requirement of the conventions, with its own code such as `URL-003`.
_Avoid_: check (a check is the machine that looks for violations), criterion (that is the framework's)

**Target**:
What a rule is about, from the fixed list in `rules/registry.yaml`: an action kind, a field type, a part of a response and so on. A rule lists its targets under `applies_to`.
_Avoid_: tag, category, scope

**Criterion**:
One requirement of the framework, `API-01` to `API-32`.
_Avoid_: rule, control

**Tier 1**:
This repo's conventions and their checks: what an API looks like on the wire. It needs no ontology.
_Avoid_: level

**Tier 2**:
The framework: what an API does, who may call it and which data it may expose. It uses tier 1.
_Avoid_: advanced tier

**Framework**:
The "API criteria control framework" document, `docs/framework.md`: 32 criteria, of which tier 2 owns 22 and tier 1 rules own the other 10.
_Avoid_: library, web framework (say "web framework" in full for Express, Axum and the like)

**Project rules**:
A service's own rules, added to the conventions through the same gate.
_Avoid_: overrides, custom conventions, profile

**Service**:
A repo that serves an API and pins a version of api-standards.
_Avoid_: consumer, client (a client calls the API)

**Client**:
Whatever calls a service's API: a browser, a mobile app, an MCP server, another service.
_Avoid_: user (a user is a person), consumer

## Sources and the spec

**Onboarding**:
Reading an existing service and asking its owner what a machine must not decide, before its setup is written.
_Avoid_: setup (that is what `init.py` writes), migration (that changes the service)

**Inventory**:
What onboarding could read of a service: routes, specs, tables, error codes, its own standard. Not proof that it is everything.
_Avoid_: snapshot, baseline (nothing is compared against it), audit

**Ontology**:
The `*.ontology.yaml` files written by people: what an API does, who may call it, which data.
_Avoid_: graph (a graph is built by a machine from the sources), schema, model

**Module**:
One area of an API with its own ontology file.
_Avoid_: domain, package, feature

**Action**:
One thing a module lets a caller do. One exposed over REST becomes an operation of the spec.
_Avoid_: endpoint (that is the running route), method (that is the HTTP verb)

**Spec**:
The OpenAPI 3.1 file that describes an API. In this repo "spec" never means a requirements document.
_Avoid_: contract (kept for the fix kind), schema (a schema is one type inside a spec), swagger

**Generator**:
The program that writes the spec from the ontology.
_Avoid_: compiler, scaffolder

**Breaking change**:
A change to a spec after which a client of the same major version no longer works.
_Avoid_: incompatibility, regression

## Checking

**Check**:
One run that looks for violations and ends in a verdict.
_Avoid_: scan, lint (lint is only the Spectral part), audit

**Stage**:
One step of the check, which writes its own findings file.
_Avoid_: phase (a phase belongs to the roadmap), job (a job is a long-running API task)

**Gate**:
What turns the findings into pass, fail or incomplete; a change that fails it cannot be merged.
_Avoid_: validator, CI (CI only runs the gate)

**Finding**:
One violation of one rule at one place, as one tool reports it.
_Avoid_: error (an error is what an API answers), issue (an issue is a code in the `details` of a `422`), bug

**Group**:
How strictly a rule binds: 1 always blocks, 2 blocks without a waiver, 3 recommends.
_Avoid_: severity, priority, tier

**Canary**:
A deliberately wrong input a check must catch; if it does not, the check is broken.
_Avoid_: fixture (a fixture is any test input), smoke test

**NOT RUN**:
The state of a step that did not look. It is never a pass.
_Avoid_: skipped, passed with warnings

**Runtime stage**:
The part of the gate that sends requests to a running instance.
_Avoid_: the probe (the noun names the report's scenarios), integration test

**Probe**:
Scenarios a service writes that call its own API, shown in the report; they do not decide the verdict.
_Avoid_: runtime stage, test suite

**Independent review**:
The grading of the code by an agent that did not write it.
_Avoid_: self-review, code review (that looks for bugs, not conventions)

## Exceptions and fixing

**Waiver**:
An approved, expiring permission to leave one Group 2 finding.
_Avoid_: exception, ignore, suppression, baseline

**Approval**:
An owner's permission, for at most 30 days, for one kind of breaking change on the operations it names.
_Avoid_: waiver (Group 1 is never waived)

**Fix kind**:
Where the fix of a finding lands: `central` (one shared place), `local` (where it is) or `contract` (changes what clients send or receive). The report also has `tool` (the check itself is broken) and `other` (framework and project rules).
_Avoid_: category, severity

**Fix loop**:
The agent's bounded rounds of fixing and checking again.
_Avoid_: auto-fix, retry until green

**Managed copy**:
A file api-standards writes into a service and keeps in step with the version the service uses.
_Avoid_: template (a template is copied once and then belongs to the service), vendored file

## Measuring and deciding

**Reading**:
The finding counts of one run, recorded to be compared with other runs.
_Avoid_: snapshot, baseline, score

**Trend**:
Whether a reading is better or worse than the one before it, under the same rules.
_Avoid_: progress score, baseline

**Ruling**:
One decision about this repo, with an id, a date and whether it still holds. An AI may draft one; a person approves it.
_Avoid_: ADR, note, rule (a rule is about an API, a ruling about the conventions and the repo)
