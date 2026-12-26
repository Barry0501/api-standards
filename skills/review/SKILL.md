---
name: review
description: Independent review of a REST API's code against the api-standards conventions, in three steps (list the endpoints, grade every endpoint against every chapter, report). Use after an API is written or generated, before opening a PR, and to grade code that was not generated from the ontology. The grader must not be the agent that wrote the code.
argument-hint: "[paths or endpoints to review; default: every endpoint changed on this branch]"
---

# Independent review (api-standards)

Paths here are those of a service with `api-standards/`. In a service set up before that folder (it has `api-standards.config.yaml` at its root, or its files at the old places), use `.api-standards/` for `api-standards/out/`, `standards/` for the waiver book, and `api/common.yaml`, `errors/catalog.yaml` and `api-standards.config.yaml` for the other files; do not create `api-standards/` there.

This is the framework's independent review step. It does not replace the machine check (`check` skill): it grades what no command here can see, in the code itself. It is also the way to grade code that was not generated from the ontology (old code, external integration APIs, modules not moved to the framework yet).

**The grader is not the writer.** If you wrote or changed the code under review in this conversation, do not grade it yourself: start a new agent (the Agent tool) that has not seen the writing, give it this file's steps, the scope and the paths below, and relay its report. When you are that new agent, do the steps yourself.

Inputs:
- the rules: all of `${CLAUDE_PLUGIN_ROOT}/docs/rules.md` (read it; the repo's `AGENTS.md` is only a summary);
- the project's own rules, when the service's config has `project_rules`: all of its `doc`, and its `registry` for each rule's group and scan. When a project rule and `rules.md` contradict each other, `rules.md` wins: report the contradiction instead of grading against the project rule;
- the code: `$ARGUMENTS`, or by default every endpoint added or changed against the base branch (`git diff <base_branch>...HEAD`, base branch from the service's config);
- the machine check report `api-standards/out/report.json` if it exists (run the `check` skill first if it does not); its `review` section lists the rules no command checks.

## 1. List

Find every route in scope, including indirect declarations (routers mounted under a prefix, decorators, generated route tables), and the shared parts every route goes through: middleware, error handling, authentication and session, transactions, audit, outbound clients.

Output: a table of endpoints (`METHOD /path`, handler `file:line`) and of shared parts (`file:line`). An endpoint that is not listed is never graded, so list before grading.

## 2. Grade

For each endpoint, give a verdict for each chapter `GEN, URL, MTH, STS, RES, DAT, ERR, COL, HDR, REL` and for the "Rules without a code" section (tenant, acting user, per-object authorization, sensitive data). With project rules, add one more chapter: the project's prefix (for example `ACM`), graded against every project rule. Every cell gets one of four verdicts:

| Verdict | When |
|---|---|
| Pass | You read the relevant code and it is correct |
| Violation | Name the rule code and `file:line` |
| Not applicable | The rule has nothing to do with this endpoint |
| Cannot be determined | The code is not enough to decide; say what is missing. Missing information never counts as a pass |

Rules:
- **No evidence, no verdict**, neither pass nor violation. Evidence is `file:line`, or a finding in `report.json`.
- A rule marked `Scan: CI` that the machine check passed on the spec may cite the check as evidence for the spec; still check that the code does what the spec says.
- When the check ran its runtime stage (`base.runtime` in `report.json`), a pass there is evidence for `RES-006`, `ERR-005`, `ERR-006`, `HDR-003` (both credentials at once), `HDR-005`, `HDR-006`, `MTH-005`, the JSON operations it sent an oversized body (`RES-007`) and the requests it sent for `STS-003` and `ERR-004`; still grade the parts it does not reach (body IDs of another tenant, error paths it did not trigger). When it did not run, grade those rules from the code.
- Every group counts, Group 3 included, unless the waiver book (`api-standards/waivers.yaml`) has an approved, unexpired waiver for that finding.
- Project rules: the machine proves only that the witness sample (`project_rules.sample`) passes both rule books. When a project rule can only be met by breaking a tier 1 rule on something the sample does not use (money, dates, cursor lists), report it as a contradiction under "Cannot be determined", naming both codes.
- A shared part is graded once and cited from every endpoint that uses it.

## 3. Report

Write `api-standards/out/review.md` and summarise it to the user in a few lines:

1. **Overall verdict:** `FAIL` if any violation remains; `UNCLEAR` if none remains but some cell cannot be determined; `PASS` when neither remains.
2. **Violations**, in three sections by where the fix lands, then grouped by rule inside each: code, `file:line`, what is wrong, and how to fix it (the fix hints in `${CLAUDE_PLUGIN_ROOT}/rules/fixes.yaml` where one exists). The sections, in this order, are the `kinds` of `fixes.yaml`, the same ones the check report uses:
   - **Fix once, in a shared place** (`central`): one change in shared code (middleware, error handler, request binder, client or pool config) fixes every endpoint, with no breaking change for clients. Name the shared place.
   - **Fix where it is** (`local`): each endpoint, module or table is fixed on its own, with no breaking change. Real bugs (a `500` on bad input, a missing transaction) belong here.
   - **Changes the API contract: decide first** (`contract`): the fix changes what existing clients send or receive. Say which clients are affected if the code shows it, and that this is the team's decision (a new major version or a planned migration).
   Start from the rule's kind in `fixes.yaml`, but grade the actual fix: when the service's code makes it land elsewhere, move it and say why in one line (for example ERR-001 is `central` when fields are only added to an envelope the clients already parse, and `contract` when the envelope itself must change; a fix that the service's own house rules also require is still graded the same way). Rows of "Rules without a code" and project rules get a section too.
3. **Cannot be determined:** each cell, with what would settle it (a table schema, a config file, running the service).
4. **Scope:** the endpoint list from step 1 and the commit it graded.

Write the same result as `api-standards/out/review.json` too: the check report (`local_check.py`) reads it and shows the review next to the check and the probe, on each API of each module. It never changes the check's exit code.

```json
{
  "version": 1,
  "verdict": "FAIL",
  "commit": "3eac20e",
  "endpoints": [
    {"method": "GET", "path": "/v1/orders", "cells": {"GEN": "pass", "STS": "fail", "ERR": "unknown", "COL": "na", "NO-CODE": "pass"}}
  ],
  "violations": [
    {"rule": "STS-003", "title": "Bad input never causes a 500", "kind": "local",
     "what": "`(page-1)*limit` overflows and the handler returns 500", "fix": "Bound `page` before the multiplication.",
     "where": ["internal/order/handler.go:95"], "endpoints": ["GET /v1/orders"], "kind_note": ""}
  ],
  "unknown": [{"cell": "DAT-002 on GET /v1/orders", "why": "the column type is not in the repo", "settle": "the table schema"}]
}
```

- `commit`: the short hash you graded (`git rev-parse --short HEAD`); the report marks the review stale when the code moved on.
- `cells`: one per chapter graded in step 2 (`GEN` … `REL`, `NO-CODE` for "Rules without a code", the project's prefix), each `pass`, `fail`, `unknown` or `na`. Paths as the spec writes them, with or without the server prefix.
- `violations`: one per rule and cause, as in `review.md`. `kind` is `central`, `local` or `contract`; `kind_note` says why when it differs from `fixes.yaml`. `endpoints` uses `METHOD path`; leave it empty for a fault of a shared part that is not tied to one endpoint.

On the generated path (the API comes from the ontology through the framework's generator), a violation in generated code is a generator bug: report it as such, do not suggest hand-editing the generated file.

## Principles

- Do not lower the bar: never change the conventions, the shared schema or the checking tools, and never add a waiver, to reach `PASS`. Waivers are the user's decision.
- After a fix, run the three steps again on what changed. When a shared part changes, grade again every endpoint that uses it.
- Do not edit the code under review: the review reports, the writer fixes.

A worked example (an Express handler graded cell by cell) is in `${CLAUDE_PLUGIN_ROOT}/docs/design.md`, section 7.
