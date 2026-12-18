# api-standards: purpose, role, next steps

Updated 2026-12-17. This is the repo's only design document; the other design documents were dropped (see section 10).

## 1. Purpose

**Every API follows our REST conventions** ([rules.md](rules.md)), whether a generator, an AI or a person wrote it.

What is graded is the API a client really calls, not the documents or the steps that led to it.

Since 2026-12-11, APIs are built the ontology way set out in the "API criteria control framework" document ([framework.md](framework.md), from here on the **framework**, 32 criteria `API-01` to `API-32`). This repo is **tier 1** of that model; the framework is **tier 2** (section 2).

The question for judging a new feature of the repo:

> Does it lower the number of convention violations in running APIs?

Writing the spec by hand first is not a goal. In the ontology approach, the spec is generated from the ontology.

## 2. Two tiers

| | Tier 1: this repo | Tier 2: the framework |
|---|---|---|
| Answers | What the API looks like on the wire | What the API does, who may call it, which data it may expose |
| Needs the ontology | No | Yes |
| Depends on the backend language | No (checks the spec and HTTP) | Yes (Semgrep, router guard, `RequestContext`) |
| Contains | `rules.md`, `schemas/v1/common.yaml`, `errors/catalog.yaml`, Spectral rules, the probe that checks responses | Generator, policy engine, RLS, PII by purpose, audit, NFR, Schemathesis, k6, runtime guards |
| Shared | `rules/registry.yaml` + `scripts/gate.py` are the standards evaluator for both tiers | Writes results to `findings/framework.*.jsonl` in the same format |

**Dependencies go one way.** Tier 2 uses tier 1: the generator `$ref`s `common.yaml`, generates errors from `errors/catalog.yaml`, and generates URLs, fields and pagination according to `rules.md`. Tier 1 knows nothing of the ontology.

**Why two tiers rather than one:**

1. **They change at different speeds.** Shape conventions change rarely and are pinned by version tag (`standards_version`). The ontology and the security criteria change with the business.
2. **Tier 1 works where there is no ontology yet:** modules moving to the framework, old code, external integration APIs.
3. **Tier 1 is the test of the generator.** Under the framework an AI does not hand-write the OpenAPI skeleton, the DTOs or the error responses, so shape violations now come from the generator. A generated spec that fails Spectral means the generator is wrong.
4. **The gate infrastructure already exists.** `registry.yaml` has `policy: framework`; `gate.py` already has a framework column, waivers of at most 14 days with a compensating control, action-id targets (`QIZ-ACT-012`), and fails closed (`ENG-001`).

**So the repo's role is:**

- the standard for the API shape that the generator must produce;
- the shape checker (Spectral, error codes, migrations) for generated specs and for old code;
- the shared gate (`gate.py`) for both tiers;
- AI review in three steps (section 7, skill `review`), used in the framework's "independent review" step and for code not generated from the ontology.

## 3. What the repo holds

| Part | Contents |
|---|---|
| Conventions | [rules.md](rules.md): 58 rules. [AGENTS.md](../AGENTS.md) is the summary for AI, [CLAUDE.md](../CLAUDE.md) the required workflow when Claude Code writes an API |
| Rule groups | `rules/registry.yaml`: 46 Group 1 rules (always block, each with a machine check), 8 Group 2 (block unless an approved waiver exists), 4 Group 3 (recommendations); plus the framework's 22 criteria that tier 1 does not own (`API-xx`, `policy: framework`). The decisions in section 5 are applied |
| Who scans a rule | The `Scan:` line in `rules.md`: 27 `CI`, 26 `CI + AI`, 5 `AI` (none of the 5 is Group 1) |
| Machine check | `scripts/check.py` (the gate) and `scripts/local_check.py` (one command on a developer machine). Checks the **OpenAPI spec**: 44 rules with Spectral rules, plus error codes, migrations, waivers, managed copies, and an HTML/JSON report with fix hints (`rules/fixes.yaml`). With a running, disposable instance, stage `base.runtime` (`scripts/runtime_check.py`) also gates `RES-006`, `RES-007`, `STS-003`, `ERR-004`, `ERR-005`, `HDR-003` (both credentials at once), `HDR-005`, `HDR-006`, `MTH-005`, `ERR-006` with requests generated from the spec, guarded by a canary (`scripts/runtime_canary.py`) |
| Gate | `scripts/gate.py`: reads every `findings/<tier>.<stage>.jsonl`, takes the group from `registry.yaml`, applies one waiver book (`standards/waivers.yaml`) to Group 2 of both tiers. `check.py --emit-only` + `gate.py` are tier 1's part of `make verify` |
| Use in a service repo | Claude Code plugin with 6 skills (`setup`, `api-workflow`, `check`, `review`, `runtime-report`, `draft-spec`), a reusable CI workflow (`api-checks.yml`: job `contract` runs `check.py`, job `migrations` runs `check_migrations.py`; every input comes from the config file), templates in `docs/` |
| Probe and runtime report | `scripts/probe_lib.py` (records requests and responses, checks what every response must have), `examples/probe_example.py` (an example for one service, to be adapted for another), `scripts/runtime_report.py` (the module pages, shared with the check report, which shows the probe result as one of its layers; on its own, English by default or `--lang vi` for Vietnamese), skill `runtime-report`. A view for people, with scenarios written per service; `runtime.probe_command` has `local_check.py` run them while the runtime stage has the instance up. The gate for runtime behaviour is stage `base.runtime` |
| Samples | `examples/orders.openapi.yaml` and `examples/auth.openapi.yaml` (correct), `examples/bad.openapi.yaml` (deliberately wrong, used as the self-test fixture), `schemas/v1/common.yaml`, `errors/catalog.yaml` |
| Measurement | `eval/`: samples with planted violations and AI grading results (section 9) |
| Project rules | A service's own rules as a third rule book (`policy: project`), through the same gate, waiver book, report and review (section 11) |

The repo's own tests: 12 Node tests for the Spectral rules and, on 2026-12-16, 737 Python tests passing and 1 skipped (the release check, which runs only when HEAD has a `v*` tag). `self-test.yml` runs them on GitHub on every PR; the reusable `api-checks.yml` has not run on GitHub yet, as no service calls it. The machine has no system pytest: run them in a separate venv with `pytest` and `pyyaml`.

## 4. What the machine check does and does not do

| Tier 1's machine does | Tier 1's machine does not |
|---|---|
| Read the spec and grade 44 rules | Read the service's code |
| Check error codes in the spec against the catalog | Call the running API without a configured instance (the runtime stage then says `NOT RUN`) |
| Check audit columns in migrations | Run the project's tests |
| Probe a running instance for `RES-006`, `STS-003`, `ERR-004`, `ERR-005` (stage `base.runtime`, 2026-12-11), `HDR-005`, `HDR-006`, `MTH-005` (2026-12-12), `ERR-006` (2026-12-13), `RES-007` (2026-12-14), and both credentials at once, `HDR-003` (2026-12-16) | Reach code paths its generated requests do not trigger |
| Check waivers and managed copies | Compare the code with the spec |

**Evidence (2026-12-08):** a server that accepts an array instead of an object (`[[...],"a1",null]` instead of `{...}`, at the top level and in nested objects) was checked against the correct sample spec. Result `PASS`, exit 0. The same server returning `200` as text where the spec requires `201` JSON still got `PASS`. Since 2026-12-11 the runtime stage catches the first fault (its canary plants it); the second is outside its four rules.

**Runtime probe (2026-12-09):** tried on a real backend (40 APIs, 10 modules, 1421 checks, a throwaway database). The probe found no array-instead-of-object fault in that server, and found things the spec does not say: money returned as a bare number (DAT-005), upper-case keys in `by_status` (DAT-001), an `_at` field holding `"23:59"` (DAT-002). Tried on one project only.

**In the ontology approach, tier 2 fills what tier 1 does not do:**

| Tier 1 gap | Tier 2 fills it with |
|---|---|
| Does the code match the spec | API-01: compare routes with the ontology at startup; validate responses before sending |
| What the server does with the wrong data type (STS-003, RES-006) | Done in tier 1 (stage `base.runtime`, 2026-12-11); API-24 Schemathesis can add depth |
| DTOs, never entities (GEN-003, Group 2 since 2026-12-11) | API-06: generated DTOs + Semgrep |
| Technical details leaking in errors (ERR-004) | Tier 1 scans every error response of the runtime stage; API-10 covers the paths it does not reach |
| Tenant, authorization, sensitive data ("Rules without a code") | API-03, 05, 07, 08 |

The old reason for not trusting the spec checker was "the spec is not tied to the code". That reason no longer holds when the spec is generated from the ontology and tier 2 makes sure the code matches it.

## 5. Decisions from comparing with the framework (2026-12-11)

| # | Difference | Decision |
|---|---|---|
| 1 | Error format: ERR-001 or RFC 9457 (API-27) | Keep ERR-001: `{ "error": { code, message, details, trace_id } }` |
| 2 | Version prefix (API-28) | Use `/v1`. The repo has no rule for it yet |
| 3 | Cursor pagination (API-30) | Follow the repo: `page`/`page_size` by default, cursors only for infinite-scroll lists (COL-004) |
| 4 | `ETag` caching for GET (API-31) | Use `Cache-Control: no-store` for user data (HDR-006) |
| 5 | Group of timeouts and idempotency | `Idempotency-Key` for critical writes (HDR-004) is Group 1. Timeouts (REL-007) were made Group 1, then moved back to Group 2 the same day: no machine check here can see them (condition 3, section 6). They move to Group 1 when a Semgrep rule for them runs in a gated stage with a canary; the full condition is next to `REL-007` in `rules/registry.yaml` |
| 6 | "Token" in the framework | Means the session of HDR-003: the session cookie, or since 2026-12-14 the bearer token of a client that is not a browser |

**Owner of each overlap.** Each rule belongs to one tier only, so that one violation does not give two findings with two groups and two exemption books:

| Framework criterion | Belongs to |
|---|---|
| API-27 | ERR-001 (tier 1) |
| API-28 | New URL rule `URL-001` (tier 1); `Deprecation`/`Sunset` headers: `HDR-007` (tier 1, Group 3, 2026-12-13) |
| API-30 | COL-001, COL-004 (tier 1) |
| API-31 | HDR-006 (tier 1); response compression is left to the gateway |
| API-13 | HDR-004 (tier 1, Group 1) |
| API-15 | Timeouts: REL-007 (tier 1, Group 2). Rate limiting: tier 2 |
| API-19, API-25, API-29 | HDR-005, STS-002 + HDR-007, REL-006 (tier 1) |
| API-14 | Pagination: COL-001, request body size limit: RES-007 (tier 1). `maxLength`, `maxItems`: tier 2 |
| API-11 | Error codes: ERR-003 (tier 1). Breaking changes in the spec (oasdiff): tier 2, `framework/check_breaking.py`, stage `framework.breaking` |

After the split, the framework keeps 22 criteria on the ontology, security and operations. The framework document was updated to match on 2026-12-13, when it moved into the repo as [framework.md](framework.md) (section 12): its catalogue has an Owner column, and `scripts/test_repo_boundaries.py` keeps its owners and groups equal to `registry.yaml`.

Not confirmed: API-18 (idempotency for ordinary creates) stays in Group 2.

**Applied on 2026-12-11**, released in `v1.4.0`: decision 2 is the new Group 1 rule `URL-001` (the major version is set once, at the end of every server URL or at the start of every path), with a Spectral rule, the correct sample (`servers` ends in `/v1`) and the wrong sample (a path without it). Decision 5 moved `HDR-004` to Group 1 (`SHOULD` → `MUST`). Decisions 1, 3, 4 and 6 needed no change: the repo already said so.

**Group 1 = machine-checked (2026-12-11).** To meet condition 3 (section 6), the four Group 1 rules a running instance can show (`RES-006`, `STS-003`, `ERR-004`, `ERR-005`) got the runtime stage, and the three that only a reader of the code can judge (`GEN-003`, `REL-001`, `REL-007`) moved to Group 2 (`MUST` → `SHOULD`): a violation now needs an approved exception instead of blocking without a machine to find it.

**Four Group 2 rules moved to Group 1 (2026-12-12, `v1.6.0`).** They have a machine check now, so `SHOULD` became `MUST`: `HDR-008` (Spectral already checked every declared header), `HDR-005` (Spectral now also wants `If-Match` `required: true`, a `412` response and `ETag` on the `200` of `PATCH`/`PUT`; the runtime stage sends each `If-Match` operation without the header and with a stale one), `HDR-006` (the runtime stage checks `Cache-Control: no-store` on every response of an operation that needs a session; `x-shared-data: true` marks the exception) and `MTH-005` (Spectral: every field of a `PUT` body is required; runtime: a body missing one gets `422`). The runtime canary plants one fault for each. Without the runtime stage, `HDR-006` and the runtime half of `HDR-005` and `MTH-005` are left to the review, as for `RES-006`. Not moved: `MTH-004`, `REL-003`, `URL-007`, `COL-005`, `REL-006` need a judgment or state a probe cannot see; `GEN-003`, `REL-001`, `REL-007` stay as decided on 2026-12-11.

**`ERR-006` moved from Group 3 to Group 1 (2026-12-13, `v1.7.0`).** The runtime stage checks every `422` of its run: `details` is not empty, each entry has a `field` and an `issue` from the issue list (now machine-readable as `issues` in `errors/catalog.yaml`), and when a probe broke known body fields (a required field left out, a value out of range or outside an enum), each one is named. The runtime canary plants a `422` with empty `details`. Without the runtime stage `ERR-006` is left to the review, as for `RES-006`; with it, the review still covers `422` answers the probes do not reach (business rules, nested fields).

**`RES-007` added as a Group 1 rule (2026-12-14, `v1.8.0`).** A service read `POST /auth/login` with a "read all" call capped at `usize::MAX`; the framework's default body limit did not apply to that call and the gateway set none, so anyone could exhaust the server's memory without a session. Nothing caught it: the body size limit was part of `API-14` (tier 2), whose only check was Spectral, and a spec cannot state a body limit. The limit is now tier 1: at most 1 MiB for a JSON body, enforced while reading, on every route and before authentication, answered `413` `PAYLOAD_TOO_LARGE` (a new status in the table and a new shared code). The runtime stage sends every operation with a JSON body one body just over 1 MiB; the canary plants a service without a limit. `API-14` keeps `maxLength` and `maxItems`. The review covers what the probe cannot: bodies read by hand, chunked bodies, uploads, routes that document no body.

**`HDR-003` allows a bearer token (2026-12-14, `v1.9.0`).** The API serves MCP servers, mobile apps and other services, which have no cookie jar. A browser still sends only the session cookie; a client that is not a browser may send `Authorization: Bearer`. A spec declares one of the two schemes or both and no other; each security requirement names exactly one. Only a `POST` marked `x-token-issuer: true` returns `access_token` or `refresh_token`, and it never accepts the cookie, so a browser session cannot be turned into a token. The `Origin` check stays on every write, login included; only a request with a bearer token and no cookie is exempt. In the ontology every action that is not public declares `auth`, the schemes it accepts (`ONT-008`; part of `ONT-004` in `v1.9.0`); an action on `mcp` accepts `bearer`. A runtime run may hold both credentials and sends each operation the one its `security` accepts. Decided on 2026-12-16: an API with both schemes answers `400` to a request that carries both credentials, so a bad token never falls back to the cookie; a refresh token works once, its reuse revokes every token of that login, and the issuer declares its total lifetime (`x-refresh-token-max-age`); a service acting for a user sends a token issued for that user, and with its own token the service is the acting user; no config key turns bearer on, the spec's `securitySchemes` is the one source.

## 6. Conditions for the two tiers not to overlap

| # | Condition | State |
|---|---|---|
| 1 | Each rule belongs to one tier only (owner table in section 5) | Done 2026-12-11. `registry.yaml` holds the 22 framework criteria tier 1 does not own, as `policy: framework`. API-10, 13, 19, 24, 25, 27, 28, 29, 30 and 31 are left out: a tier 1 rule owns each, and a tier 2 tool that finds one writes the tier 1 code (Schemathesis: a 500 is `STS-003`, a leak is `ERR-004`). API-06, 11, 14 and 15 are narrowed to the part tier 1 does not cover (allowlist and response validation; oasdiff; `maxLength` and `maxItems`, body size moved to tier 1 as `RES-007` on 2026-12-14; rate limiting). `test_engine.py` keeps the two sets apart |
| 2 | One exemption book for Group 2 | Decided and done 2026-12-11: Group 2 of both tiers uses one waiver book, `standards/waivers.yaml` (`paths.waivers`), each waiver at most 14 days with a compensating control (`gate.py`, template `docs/waivers.example.yaml`). The old tier 1 register `api/exceptions.yaml` is no longer read: an entry left in it fails the gate (exit 2) with a message to move it. Not yet machine-checked from the framework's waiver rules: one renewal at most, owner ≠ approver, a ticket, the list of accepted compensating controls per criterion, 2 open waivers per module, Group 2 treated as Group 1 for `critical` or sensitive actions |
| 3 | Group 1 must have a machine check (framework principle 3) | Done 2026-12-11: `RES-006`, `STS-003`, `ERR-004`, `ERR-005` are gated by stage `base.runtime`; `GEN-003`, `REL-001`, `REL-007` moved to Group 2. The runtime stage runs only where a service has `runtime` in its config (or `--runtime-url`); add `base.runtime` to `required_stages` to make the condition hold in CI |

## 7. AI review in three steps

Before 2026-12-11 this was the main check. It is now an extra layer: the framework's "independent review" step, and the way to grade code not generated from the ontology. The cost is unchanged: an AI can miss things, and two runs can give different results.

It runs as the plugin skill `review` ([skills/review/SKILL.md](../skills/review/SKILL.md)): step 4 of the `api-workflow` skill, after the machine check passes. If the agent that wrote the code is asked to review it, it starts a new agent for the grading. The report goes to `.api-standards/review.md`, and as `review.json` into the check report, next to the check and the probe.

```text
code ──> [1. List] ──> [2. Grade] ──> [3. Report] ──> fix ──> run again
```

| Step | What | Why | Output |
|---|---|---|---|
| 1. List | Find every route (including indirect declarations) and the shared parts: middleware, error handling, authentication | An endpoint that is not listed is never graded | List of endpoints with `file:line` |
| 2. Grade | For each endpoint, go through each chapter `GEN, URL, MTH, STS, RES, DAT, ERR, COL, HDR, REL` and the "no code" part | A verdict is required for every cell, so the AI cannot quietly skip a chapter | A verdict per cell, with evidence |
| 3. Report | Gather the violations, say how to fix them, state what could not be checked | The fixer needs to know what to fix, the reviewer what was not checked | An overall verdict |

Four verdicts per cell:

| Verdict | When |
|---|---|
| Pass | The relevant code was read and is correct |
| Violation | Names the rule code and `file:line` |
| Not applicable | The rule has nothing to do with this endpoint |
| Cannot be determined | The code is not enough to decide (missing information never counts as a pass) |

Overall verdict: **Fail** if any violation remains; **Unclear** if no violation remains but some cell cannot be determined; **Pass** when neither remains. Every group counts (Group 3 included), unless an approved waiver exists.

### Example

```js
// src/routes/orders.js
1  router.get("/orders/:id/delete", requireSession, async (req, res) => {
2    try {
3      await db.query("DELETE FROM orders WHERE id = $1", [req.params.id]);
4      res.json({ success: true });
5    } catch (err) {
6      res.json({ success: false, message: err.message });
7    }
8  });
```

Assumption: `src/app.js` only mounts `express.json()` and the router; `requireSession` reads the `__Host-session` cookie and does not check `Origin`.

| Chapter | Verdict | Evidence |
|---|---|---|
| `URL` | Violation `URL-004`, `URL-005` | `orders.js:1`: the path has `delete`; the parameter is named `id` |
| `MTH` | Violation `MTH-002`, `MTH-006` | `orders.js:1,3`: `GET` deletes data; `orders.js:4`: returns `200` with a body |
| `STS` | Violation `STS-001` | `orders.js:6`: an error returns `200` |
| `ERR` | Violation `ERR-001`, `ERR-004` | `orders.js:6`: wrong error format; leaks `err.message` |
| `HDR` | Violation `HDR-001`, `HDR-003` | `app.js`, `auth.js`: no `X-Request-Id`, no `Origin` check |
| `HDR` | Cannot be determined: `HDR-005` | Cannot see whether the `orders` table has a `version` column |
| `REL` | Violation `REL-002`, `REL-003` | `orders.js:3`: no audit record; hard delete |
| `DAT`, `COL` | Not applicable | No data fields, not a list |

Report: `FAIL`; each violation with its fix (for example change it to `DELETE /orders/{order_id}` returning `204`); last, "Not determined: `HDR-005` (needs the schema of the orders table)".

### Principles

- **The grader is not the writer:** use a new agent that has not seen the code being written.
- **No evidence, no verdict**, neither pass nor violation.
- **No lowering of the bar:** an AI does not change the conventions or add waivers to get through.

After a fix: run all three steps again on what changed. When a shared part changes, grade every endpoint that uses it again.

## 8. Known problems

| # | Problem | Certainty |
|---|---|---|
| 1 | **Fixed (2026-12-11): the decisions in section 5 were not in the repo.** `URL-001` added; `HDR-004` is Group 1 (`REL-007` went back to Group 2, section 5). Released in `v1.4.0`; services pinned to `v1.3.0` get the new rules when they move to it | Tests and the self-check pass |
| 2 | **Partly fixed (2026-12-11): the workflow was "write the spec by hand first".** `CLAUDE.md`, `AGENTS.md`, the `api-workflow` skill, the plugin description and `scripts/init.py` now give two paths (edit the ontology → generator → check → independent review; or, for an API not generated from it, spec first → code → check → independent review). Still written around a hand-made spec: `scripts/check.py` and 12 rules (`GEN-001`, `GEN-002`, `MTH-001`, `STS-002`, `DAT-003`, `DAT-008`, `COL-001`, `COL-003`, `HDR-002`, `HDR-003`, `HDR-004`, `HDR-006`); they still hold for a generated spec, so they were left as they are. The generated path was tried on 2026-12-16 with the orders module, not yet on a real service ([roadmap.md](roadmap.md#phase-2-result-go--no-go)) | Cross-checked |
| 3 | **Fixed (2026-12-11): the body-shape rule (`RES-006`) was checked only by AI review.** Stage `base.runtime` sends an array of an object's values (and the other container swaps) for every JSON body and requires `400 INVALID_REQUEST`. Not tried on a real service yet: tested against the fake service of `scripts/runtime_canary.py` | Tests pass |
| 4 | **Fixed (2026-12-09): CI graded differently from a developer machine.** The workflow runs `check.py` itself with the config file; `check_exceptions.py` was removed; `test_plugin.py` keeps the workflow and the templates in step. `self-test.yml` runs on GitHub on every PR; the reusable `api-checks.yml` has not run on GitHub yet, as no service calls it | Checked on a machine |

## 9. Unknowns and next steps

**Measured (2026-12-10, [eval/README.md](../eval/README.md#results-2026-12-10)):** 12 AI gradings following section 7 on 2 samples (Express with 30 violations, FastAPI with 26), compared with an AI reading only `rules.md`. Both set-ups caught 100% of the planted violations, `RES-006` included; the samples were too easy to measure misses. How well an API is **written** has not been measured.

**Unknown:** how many tier 1 rules become "correct by default" thanks to the generator. (That a generated spec can pass tier 1's Spectral rules is known since 2026-12-16, for the orders module.)

Proposed order:

1. ~~**Put the decisions of section 5 into the repo.**~~ Done 2026-12-11 (section 5), released as `v1.4.0`.
2. ~~**Decide the exemption book**~~ Done 2026-12-11: one waiver book for both tiers (condition 2, section 6). Next, with the framework's owner: machine checks for the waiver rules the gate does not check yet.
3. ~~**Add tier 2's API-xx codes to `registry.yaml`**~~ Done 2026-12-11: 22 criteria (condition 1, section 6). The framework document was updated to match on 2026-12-13 ([framework.md](framework.md)): API-10 and API-24 report as `ERR-004` and `STS-003`, and the waiver format is the one in `docs/waivers.example.yaml`.
4. ~~**Replace the "write the spec by hand first" workflow.**~~ Done 2026-12-11 for the guidance and the skills (problem 2, section 8); to try on the first generated module.
5. ~~**Machine checks for the Group 1 rules that only AI checked.**~~ Done 2026-12-11 (condition 3, section 6). Next: run the runtime stage on a real service, with `runtime.start_command` in its CI, and compare with the 2026-12-09 probe of the same backend.
6. ~~**Run tier 1 on the specs the generator produces** for the golden path module; each violation is a generator bug.~~ Done 2026-12-16 for the orders module ([roadmap.md](roadmap.md#phase-2-result-go--no-go)). Next: a module of a real service.
7. ~~**Let a service add its own rules.**~~ Done 2026-12-11 (section 11), released as `v1.5.0`. Next: try it on a service that already has a standard.

## 10. Dropped

On 2026-12-09 two extension designs were removed from the repo:

- a baseline for projects that already have APIs (recording old debt to switch CI on);
- sharing across several organisations (convention profiles, overrides).

Since 2026-12-11 the baseline comes back as **tier 2's Group 3 ratchet** (the framework), run in the shared `gate.py`, not as a part of tier 1. Sharing across organisations stays dropped; it will be reconsidered when there are real users.

## 11. Project rules (2026-12-11)

A service may already have its own API standard (a team style guide, an integration partner's rules). Before this section, tier 1 helped only through the guidance layer: text outside the managed block of `AGENTS.md`. The gate refused any rule code outside `rules/registry.yaml` (`ENG-001`), the config could not add rules, and the review graded `rules.md` only. Section 11 lets a service register its own rules as a third rule book that runs through the same gate.

### Principles

1. **Additive only.** A project rule adds a requirement or tightens one. It cannot replace, relax, regroup or turn off a tier 1 or tier 2 rule; the config still only describes the project.
2. **One path.** Project rules use the same `findings/<stage>.jsonl` files, the same `gate.py`, the same waiver book and the same report as the two tiers. No second mechanism.
3. **A contradiction is fixed in `rules.md`, not in the project.** If a project rule cannot hold together with a tier 1 rule, either the project drops it or `rules.md` changes for every service.
4. **Group 1 has a machine check** (condition 3, section 6), for project rules too.

### Parts

| Part | Where | What |
|---|---|---|
| Config | `project_rules` in `api-standards.config.yaml` (optional, config version 2) | `prefix` (3 capital letters, e.g. `ACM`), `dir`, `doc`, `registry`, optional `spectral_ruleset` with `sample`, `bad_sample` and `bad_expected`, optional `checks` |
| One protected directory | `dir`, e.g. `standards/project/` | Every file that can turn a project rule off lives inside it: rule text, registry, ruleset, its custom functions and the local rulesets it extends, both samples, the expected codes, every check's `files`. CODEOWNERS protects the directory as a whole |
| Rule text | `doc`, e.g. `standards/project/rules.md` | One heading per code (`### ACM-001 ...`), like `rules.md` |
| Registry | `registry`, e.g. `standards/project/registry.yaml` | `rules: {ACM-001: {group, scan, title}}` and `tool_ids: {spectral: {<rule name>: ACM-001}}`. The policy is always `project`; a `policy` key is refused |
| Spec rules | `spectral_ruleset` | A YAML or JSON Spectral ruleset run on every spec in stage `project.spec`. Each result id must be in the project's `tool_ids.spectral`, else `ENG-001`. JavaScript is refused: it can import files outside `dir`. `extends` may name only local rulesets inside `dir` |
| Other checks | `checks: [{stage: project.<name>, command, canary, rules: [...], files: [...]}]` | `check.py` runs each command in the service root. It prints a JSON list of `{rule, target, location, message}` (`[]` when it finds nothing) and exits 0 or 1. Empty output, exit 1 with no finding, a rule outside the entry's `rules`, or any other output is `ENG-001`. `files` lists what the command runs (its script, its config), inside `dir`. Findings go to `findings/project.<name>.jsonl` |
| Canaries | `bad_sample` + `bad_expected`; each check's `canary` | Like tier 1's `bad.openapi.yaml`: the project ruleset run on `bad_sample` must report exactly the codes in `bad_expected`, and that list must hold every Group 1 rule of the ruleset. A check's `canary` command (the same check on a known-bad fixture) must report every Group 1 rule of the check, and is required when the check is what covers one. Otherwise `ENG-001`: a rule that no longer fires is as bad as a broken tool |
| Consistency witness | `sample`, required with `spectral_ruleset` | An OpenAPI spec that must pass tier 1 (structure and conventions, with this config) **and** the project ruleset with no finding. If none can be written, the two rule books contradict each other: `ENG-004`, exit 2 |
| Gate | `gate.py` | `policy: project`: Group 1 fails, Group 2 needs a waiver in the one waiver book, Group 3 is printed. Links point to the project's `doc` |
| Guidance and review | `AGENTS.md` managed block, skills `api-workflow`, `review`, `check`, the report | The AI reads `doc` as well as `rules.md` (`rules.md` wins); the review grades one more chapter per endpoint, the project prefix; the report lists the project rules marked `AI` or `CI + AI` |
| Protection | CODEOWNERS | `dir` needs a backend lead's approval; an AI never edits anything in it to pass |

### Validation (configuration error, exit 2)

- The prefix is 3 capital letters and is not a prefix of tier 1, tier 2 or the engine (`GEN`, `URL`, `MTH`, `STS`, `RES`, `DAT`, `ERR`, `COL`, `HDR`, `REL`, `VER`, `API`, `ENG`).
- Every code is `<prefix>-NNN`, has a heading in `doc`, and every code heading in `doc` is in the registry.
- Every path is relative, has no `..`, and resolves (symlinks included) inside `dir`. The ruleset's `functionsDir` and local `extends` too.
- `scan` is `CI`, `AI` or `CI + AI`. A Group 1 rule has `CI` in its scan and is shown to fire: listed in `bad_expected`, or in the `rules` of a check that has a `canary`.
- Every id in `tool_ids.spectral` is a rule of the ruleset; every code in `bad_expected` is a code of the ruleset.
- A check's stage is `project.<name>`, not `project.spec`; its `rules` are project codes.
- Every project stage is added to `required_stages`: a project check that did not run fails the gate.

### Why a witness, not a run on the tier 1 sample

The first proposal ran the project ruleset on `examples/orders.openapi.yaml` and failed on any finding. That flags every **additive** rule too (a rule such as "every operation has `x-team`" fails on a sample that never heard of it), so it cannot tell an addition from a contradiction. A witness the project writes itself shows that both rule books can hold at once. Its limit: it proves consistency only for what the sample uses; a contradiction about a field the sample does not have (money, dates) is not found. The review is told to look for such rules.

### Not covered

- Project rules about code and runtime behaviour, unless a project check command finds them; otherwise they are `AI` rules for the review.
- A project rule that contradicts tier 1 only in prose: the witness cannot see it; the review and the CODEOWNERS approval are the controls.
- Code outside `dir` that a check script imports or calls (a shared library, a tool on the `PATH`), or a check `command` that runs a script outside `dir`: the config cannot see inside a shell command. The canaries limit the damage, since a rule that stops firing on its known-bad fixture fails, but a change that skips only real code is not caught.
- Group 2 and 3 rules of a check need no canary: one that stops firing is not caught.

## 12. One repo for both tiers (2026-12-13)

**Decision.** `api-standards` will hold tier 2's ontology parts as well as tier 1: the ontology meta-schema, the `base` ontology shared by every organisation, and the generator, in their own directories `ontology/` and `generator/`. Services receive all of it the same way they receive tier 1 today: the Claude Code plugin, the reusable CI workflow and the project template, pinned by `standards_version`. Two repos (one per tier) is postponed, not rejected. Organisation-specific content stays in that organisation's repos.

**What it costs.**

| Cost | How it is limited |
|---|---|
| `VERSION` moves for ontology and generator changes too, so a service that uses only tier 1 sees releases that do not concern it | Release notes say which parts each release touches: tier 1 rules, checking tools, ontology, generator, gate |
| The two tiers change at different speeds (section 2), now in one history | The boundary below keeps them apart in the code, so a later split is a move of two directories |
| One set of owners for two kinds of change | CODEOWNERS can give `ontology/` and `generator/` their own owners when there are people for them |

**Boundary: tier 1 never imports tier 2.** Dependencies go one way (section 2). `generator/` may read tier 1 files (`schemas/v1/common.yaml`, `errors/catalog.yaml`, `rules.md`); tier 1 code (`scripts/`, `spectral/`) never imports code from `ontology/` or `generator/`, and never puts them on its import path. `gate.py` is the shared evaluator: it may read ontology **data** (the `critical` flag, sensitive DataFields, to raise Group 2 and 3 to Group 1), but imports no code from either directory. Machine check: `scripts/test_repo_boundaries.py`. The rule holds from the first file in `ontology/`, so the boundary exists before anything can cross it.

**First content (2026-12-13, draft, phase 1).** [ontology/](../ontology/README.md) holds the meta-schema (version 1), the `base` layer, a sample module (`orders`) and `ontology/check_ontology.py` with rules `ONT-001` to `ONT-008` ([ontology/rules.md](../ontology/rules.md)). The ONT codes are in `rules/registry.yaml` under a fourth policy, `ontology`: Group 1, never waived. Since 2026-12-16 [generator/](../generator) writes the OpenAPI spec of a module, and a service with `ontology` in its config gets stage `base.generate` in `check.py`, and so in `api-checks.yml`: the ontology check, and the generated specs compared with what it gives (`GEN-001`). Merged after `v1.9.0`, not released yet; `init.py` does not set up the `ontology` key yet.

**Owners.** The framework document is in the repo since 2026-12-13, as [framework.md](framework.md) (English translation of the 2026-12-02 original), so that CODEOWNERS can protect it. `.github/CODEOWNERS` names three roles: the framework owner (`docs/framework.md`), the G4 signer (`rules/registry.yaml`: lowering a group) and the waiver approver (`scripts/gate.py`, `docs/waivers.example.yaml`). Until the roles are staffed one person holds all three, so the framework's "owner differs from approver" cannot hold yet and "Require review from Code Owners" stays off. In a service repo the waiver approver is the owner of `standards/waivers.yaml` in that service's CODEOWNERS (`docs/CODEOWNERS.example`).
