# API criteria control framework

2026-12-02 · Tung Duong

Reference document (locked). Translated from the Vietnamese original into English on 2026-12-13, when it moved into this repo.

## Goal and principles

This framework makes sure every API made by an AI or a person meets the 32 API criteria, with the priority of **cutting errors and risk as far as possible**. A fault may pass only along two controlled roads: a waiver with an approver, an expiry and a compensating control (Group 2), or old debt held in a baseline that may only go down (Group 3). Everything else is blocked.

Scope: REST APIs and MCP servers. Both are adapters of the same application layer, so they share the criteria, the gates and the runtime guards. Web and mobile consume the API through generated SDKs.

Six principles:

1. **Prevent first, catch later.** Make a fault impossible first (templates, types, runtime guards), and only then detect it with a gate.
2. **Correct by default.** Everything that can be generated from the ontology is generated. An AI writes only business logic, inside a frame that is already correct.
3. **Every criterion has a machine check.** A criterion that only a review can check is not placed in Group 1.
4. **Defence in depth.** A Group 1 criterion has at least two layers of protection: a CI gate and a runtime guard.
5. **People focus where the machine cannot check.** That is the quality of the ontology (S0, G1, G4) and waiver approval. The gate checks code against the ontology, not the ontology against reality.
6. **When in doubt, block.** A criterion whose group is unclear goes in the higher group. A group is lowered only with a G4 signature.

Compared with the earlier classification, this framework **moves 3 criteria from Group 2 to Group 1** to match the priority of cutting risk: resource limits (API-14), rate limits and timeouts (API-15), and fuzzing produces no 500 (API-24). All three can be checked automatically and cost little to add from the start.

## Layered control model

No layer is strong enough on its own. The generator makes the right way the default, rules and skills guide the agent, hard gates block the merge, people review where the machine cannot check, and runtime guards block at run time. The layer that protects the control system keeps the other layers from being loosened.

[Diagram in the original document: control model · the layers along the life of one change]

The earlier (further left) a fault is caught, the cheaper it is. Every fault that slips to the right is a signal to add a layer on the left (see Measurement and improvement).

## API criteria catalogue

The 32 criteria fall into 16 Group 1 criteria (invariants), 8 Group 2 (blocked unless waived) and 8 Group 3 (ratchet). Check level: **A** is a complete static check; **B** is a check by tests generated from the ontology, whose coverage equals the ontology's completeness; **C** is a partial check that also relies on runtime guards. Criterion codes are used the same way in `standards/api-standards.yaml`, waivers, baselines and reports.

| Code | Criterion | Group | Level | CI gate | Runtime guard |
| --- | --- | --- | --- | --- | --- |
| API-01 | Every operation has `x-ontology-id`; no route outside the Exposure | 1 | A | Spectral; compare routes (introspection at startup) with the ontology | The router refuses to register a route that is not in the ontology |
| API-02 | Every operation has `security` and `x-permission` | 1 | A | Spectral | The app does not start if a route lacks permission metadata |
| API-03 | Tenant and subject come only from the token; RequestContext is built once and is immutable | 1 | A (through types) | Semgrep; a test sends a fake tenant in the body | Only the authentication middleware can create a `RequestContext` |
| API-04 | Authorization through the policy engine in the use case; MCP calls the same use case | 1 | B | Import lint; permission matrix test | The use case throws if no policy decision was made |
| API-05 | Object-level authorization (BOLA), tenant isolation | 1 | B | Tests generated from the ontology: another user's or tenant's ID → 404 | Row-Level Security |
| API-06 | DTOs in and out follow an allowlist | 1 | A | Semgrep; `additionalProperties: false`; response validation | Validate the response before sending |
| API-07 | A response holds only the PII its purpose allows | 1 | B | Test comparing the response with the DataFields per action and purpose | Mapper filters by purpose |
| API-08 | No PII in URL or query; no PII or secrets in logs | 1 | A (URL), B (logs) | Spectral compares parameters with DataFields; canary test scans logs | Log redaction middleware |
| API-09 | Reading or writing sensitive data emits an audit event | 1 | B | Tests generated from sensitive DataFields | The repository writes the audit record itself when a sensitive field is accessed |
| API-10 | Errors leak no stack trace, SQL or internal path | 1 | C | Schemathesis + leak pattern scan; Semgrep forbids returning raw errors | One global error handler |
| API-11 | No unapproved breaking change | 1 | A (once API-01 holds) | oasdiff | — |
| API-12 | Authorization, tenant and G3 tests exist and pass | 1 | A | `check-ontology.py` + CI | — |
| API-13 | `Idempotency-Key` for irreversible operations | 1 | A | Spectral by NFR flag; a test sends twice | Middleware refuses a request without a key |
| API-14 | Pagination required; `maxLength`, `maxItems`, body limit | 1 | A | Spectral | Body limit at the gateway; upper bound on page size |
| API-15 | Rate limit per tenant + subject; timeout on every downstream call | 1 | B | Test over the limit → 429; Semgrep forbids HTTP/DB clients without a timeout | Rate limiter at the gateway |
| API-16 | Validate third-party responses; host allowlist | 2 | B | Semgrep: outside clients go through the wrapper; tests | Egress allowlist in the network policy |
| API-17 | Controllers hold no business logic | 2 | C | Lint: a controller does not import domain/repository; complexity limit | — |
| API-18 | `Idempotency-Key` for ordinary creates | 2 | A | Spectral | Idempotency middleware |
| API-19 | `ETag`/`If-Match` for updates of shared data | 2 | A | Spectral by NFR flag; conflict test → 412 | Version column in the database |
| API-20 | Events are published through an outbox | 2 | A | Semgrep forbids publishing directly in a use case | — |
| API-21 | Export and erasure endpoints for the data subject | 2 | B | `check-ontology.py`: every entity with PII has a DSR handler | — |
| API-22 | No N+1; main-path queries have an index | 2 | B | Count queries per request in tests; EXPLAIN | Slow query alert |
| API-23 | k6 thresholds from each action's NFR are met | 2 | B | k6 (release gate) | SLO alert |
| API-24 | Fuzzing produces no 500 | 1 | C | Schemathesis | Global error handler |
| API-25 | 429 and 5xx responses are declared | 3 | A | Spectral | — |
| API-26 | SDKs for web and mobile are generated | 3 | A | CI generates the SDK when the OpenAPI changes | — |
| API-27 | Errors follow RFC 9457, `type` points to the ontology error code, with `traceId` | 3 | A | Contract test | Global error handler |
| API-28 | `/v1` prefix; `Deprecation`/`Sunset` headers | 3 | A | Spectral | Router |
| API-29 | Heavy operations return `202` + job status | 3 | B | Test by NFR flag `async` | — |
| API-30 | Cursor pagination | 3 | A | Spectral | — |
| API-31 | `ETag` caching for GET, response compression | 3 | A | Spectral; header test | Gateway |
| API-32 | OTel spans carry `ontology.action_id` | 3 | B | Trace test | Tracing middleware |

Raising the group by context: when an action has the `critical` flag in its NFR, or touches a sensitive DataField, every Group 2 and Group 3 criterion of that action counts as Group 1. The ontology decides the raise, not the reviewer.

## Handling by group

All three groups share one set of check scripts. The only difference is what `make verify` does when it finds a violation.

| Situation | Group 1 | Group 2 | Group 3 |
| --- | --- | --- | --- |
| New violation in a PR | Fail | Fail, unless a valid waiver exists | Fail if on a new or changed line |
| Existing violation in old code | Fail (fix before working further on the module) | Fail, unless waived | Pass if in the baseline |
| A module's violation count goes up | Fail | Fail | Fail (ratchet) |
| Waiver expired | Not applicable | Fail | Not applicable |
| Action with the `critical` flag or sensitive data | Fail | Handled as Group 1 | Handled as Group 1 |
| Release gate | Fail | Fail if a waiver remains on a module with sensitive data | Report |
| Who may loosen | No one; lowering a group needs a G4 signature | An approver in CODEOWNERS, not the author | No one; the baseline only goes down |

**Group 3 ratchet:** each module has a file `standards/baseline/<module>.json` holding the violation count per criterion code. When the count goes down, CI lowers the baseline itself. A change that raises a number in the baseline is blocked by CODEOWNERS.

**Clean as you code:** for all three groups, new or changed lines in a PR must be free of violations. The agent is asked to clean up Group 3 violations in any file it touched.

**Raising the group after an incident:** a Group 3 violation that causes a real incident is raised to Group 2 by the postmortem. A Group 2 violation that causes a serious incident (data leak, wrong data, outage) is raised to Group 1. Raising needs no approval; lowering needs a G4 signature.

## Waivers for Group 2

A waiver is the only way for a Group 2 violation to pass CI. Waivers are stored as code, with an approver, an expiry and a compensating control checked by machine.

```yaml
# standards/waivers.yaml  (CODEOWNERS: tech-lead, security)
- id: WVR-2026-014
  criterion: API-22
  scope: QIZ-ACT-012          # one action, not a whole module
  reason: "End-of-term report, low load; refactor in LMS-1832"
  compensating: [ALERT-SLOWQ-QIZ-012]
  ticket: LMS-1832
  owner: dev-a
  approver: tech-lead
  created: 2026-12-02
  expires: 2026-12-16         # at most 14 days
  renewals: 0                 # at most 1
```

**Conditions for a valid waiver (a script checks all of them):**

1. `criterion` is in Group 2, and the action in `scope` has no `critical` flag and touches no sensitive DataField.
2. `scope` is one specific action, not a whole module.
3. Every code in `compensating` really exists (alert, rule, job) and is on the list of accepted compensating controls for that criterion.
4. `owner` differs from `approver`; `approver` is in CODEOWNERS.
5. `expires` is at most 14 days after `created`; `renewals` ≤ 1.
6. `ticket` exists and is open.

**Accepted compensating controls:**

| Waived criterion | Required compensating control |
| --- | --- |
| API-16 Validate third-party responses | Egress allowlist + a dedicated timeout for that host |
| API-17 Logic in the controller | The action is not exposed through MCP until fixed |
| API-18 Ordinary idempotency | A unique constraint in the database |
| API-19 ETag / If-Match | The audit log records the before and after values |
| API-20 Outbox | A periodic reconciliation job + an alert on mismatch |
| API-21 Export/erasure endpoints | A manual runbook procedure + a handling SLA approved by the DPO |
| API-22 N+1 / missing index | A slow query alert for exactly that action |
| API-23 k6 thresholds | An SLO alert + a tighter rate limit for that action |

**Waiver budget:**

- At most **2 open waivers per module**. Above that, no new waiver can be created.
- **No waivers** on a module with sensitive DataFields at the release gate.
- A waiver renewed once and still not fixed: fix it now, or write an ADR and ask for a G4 signature to lower the group.

**Role of the AI:** an agent may not edit `waivers.yaml`. Faced with a Group 2 violation, the agent fixes it first. Only when it cannot does it propose a waiver in the PR description, with the reason and the compensating control.

## Prevention: rules, skills, templates and the generator

The prevention layer lowers how often the gate has to block. Rules and skills only **guide** and guarantee nothing. The generator and templates **remove** the chance of a mistake, so they come first.

**Generated from the ontology (an AI does not hand-write these):**

| Generated part | Removes violations of |
| --- | --- |
| OpenAPI skeleton: operations, `x-ontology-id`, `security`, `x-permission`, error responses, pagination, string/array limits, idempotency/ETag headers by NFR flag | API-01, 02, 13, 14, 18, 19, 25, 28, 30 |
| DTOs in and out by field list, marked `x-pii` | API-06, 07, 08 |
| Handler skeleton: thin controller → use case with the `policy.check` call already in place | API-04, 17 |
| Policy engine rules from Permission | API-04 |
| Tests for the permission matrix, tenant isolation, audit, G3 | API-05, 09, 12 |
| Web/mobile SDK | API-26 |
| k6 thresholds from the NFR | API-23 |

**Base library (shared, never rewritten in a module):** `RequestContext`, the error handler, the idempotency middleware, the HTTP client wrapper with timeout and allowlist, the outbox publisher, the repository with tenant scope and audit.

**Rules (`CLAUDE.md` / `AGENTS.md` / project rules)**: short, imperative, each line names its criterion code:

```markdown
- Report done only when `make verify` passes. Do not edit CI config, rules, baselines or waivers. (∀)
- New endpoint: change the ontology through claim.py → run the generator → write logic only in the use case. (API-01, 02, 04)
- Never read tenant/user from the body or path for authorization; use only RequestContext. (API-03)
- Never return an entity; return only the generated DTO. (API-06, 07)
- No PII in URLs, queries or logs. (API-08)
- Never create your own HTTP client or publish events directly; use the base library. (API-15, 16, 20)
- On a Group 2 violation: fix it first; only propose a waiver in the PR description. (Group 2)
```

**Agent skills** for repeated tasks, each with a self-check list before running `make verify`:

- `add-endpoint`: from an ontology action to a finished endpoint, following the golden path module.
- `add-mcp-tool`: the same, plus a confirmation flag for writes and PII masking.
- `fix-gate-failure`: read the gate error, look up the criterion code, fix the root cause; loosening a rule is forbidden.
- `change-contract`: an API change with a breaking change check and the deprecation process.

**Golden path module:** one real module that meets all 32 criteria, which rules and skills point to as the model. Every change to the base library must keep the golden path green.

## Hard gate pipeline

Every gate reads one configuration file. It is the source of truth for each criterion's group, check tools and compensating controls:

```yaml
# standards/api-standards.yaml  (CODEOWNERS: tech-lead; lowering a group needs G4)
version: 1
criteria:
  - id: API-05
    group: 1
    level: B
    checks: [test:tenant-isolation, test:bola]
    runtime: [rls]
  - id: API-22
    group: 2
    level: B
    checks: [test:query-count, sql:explain]
    compensating_allowed: [alert:slow-query]
    escalate_if: [nfr.critical, data.sensitive]
```

The last step of every pipeline is the **standards evaluator**. It gathers the tools' results by criterion code, matches them against the groups, waivers and baselines, and decides pass or fail. The check tools therefore need not know the group rules.

| Stage | When | Runs | Criteria covered | Time budget |
| --- | --- | --- | --- | --- |
| 1. Pre-commit | Every commit | gitleaks, format, Spectral on changed OpenAPI, quick Semgrep on changed files | 01, 02, 03, 06, 08 (URL), 14 | ≤ 30 seconds |
| 2. Local `make verify` | Before opening a PR; the agent must run it | The same as CI stages 3–6, except long fuzzing | All except 23 | ≤ 10 minutes |
| 3. CI – contract | Every PR | Full Spectral, oasdiff, `check-ontology.py` (G0–G2), routes compared with the ontology | 01, 02, 11, 13, 14, 18, 19, 25, 28, 30 |  |
| 4. CI – static code | Every PR | Semgrep, import lint, strict typecheck, complexity | 03, 04, 06, 10, 15, 16, 17, 20 |  |
| 5. CI – tests | Every PR | Unit, contract, permission matrix, tenant isolation, audit, log canary, query count, G3 | 04, 05, 07, 08, 09, 12, 15, 21, 22, 27, 29, 32 |  |
| 6. CI – fuzz | Every PR (time-boxed) | Schemathesis on changed operations + leak pattern scan | 10, 24 | ≤ 5 minutes |
| 7. Standards evaluator | End of every PR | Gather results, apply group rules, waivers, baselines, ratchet | All |  |
| 8. Independent review | Every PR | Another AI tool + a person; security/DPO when auth, permissions or PII are touched | Adds to level C |  |
| 9. Nightly | Every night on `main` | Schemathesis on every API, k6 smoke, dependency scan | 10, 23, 24 |  |
| 10. Release | Before every release | Full k6 by NFR, OWASP ZAP, waiver check on sensitive modules | 23, all of Group 2 |  |

For the gate to really block: stages 3–7 are **required status checks** on `main`; no one, admins included, may merge around them ("Do not allow bypassing" is on).

## Runtime guards

Runtime guards block at run time what the gates let through. The common principle is **fail closed**: when a guard is not sure, it refuses the request rather than letting it through.

| Guard | How it works | Protects |
| --- | --- | --- |
| Router checked at startup | The app does not start if a route is not in the ontology or lacks permission metadata | API-01, 02 |
| `RequestContext` | Only the authentication middleware can create it; a missing tenant returns 401 | API-03 |
| Base use case | Throws if it returns a result with no policy decision | API-04 |
| Policy engine | Deny by default: an action with no rule is refused | API-04, 05 |
| Row-Level Security | The database filters by `app.tenant_id`; a connection without a tenant sees no rows | API-05 |
| Response validation | A response that does not match the schema returns a generic 500 + an alert, and no data goes out | API-06, 07 |
| Mapper by purpose | PII fields not allowed for that purpose are removed | API-07 |
| Log redaction | Masks fields marked `x-pii` and secret patterns before logging | API-08 |
| Repository with audit | Writes the audit record itself when a sensitive field is read or written | API-09 |
| Global error handler | Every exception becomes safe Problem Details | API-10, 24, 27 |
| Idempotency middleware | A missing key returns 400; a repeated key returns the earlier result | API-13, 18 |
| Gateway | Body size limit, rate limit per tenant + subject, compression | API-14, 15, 31 |
| HTTP client wrapper + egress allowlist | Default timeout, calls only listed hosts | API-15, 16 |
| Version column in the database | An update carrying a stale version is refused | API-19 |

Every block by a guard emits a `guard.blocked` event with the criterion code. A guard that blocks means a gate let a fault through, so each event is handled as a fault: find the cause and add to the gate.

## Protecting the control system itself

The cheapest "fix" for a gate failure is to loosen the gate. This layer closes that road, for AI and people alike.

| Risk | Control | Checked by |
| --- | --- | --- |
| Loosening rules, thresholds, baselines, waivers | CODEOWNERS for `standards/`, `.semgrep/`, `.spectral.yaml`, `.github/workflows/`, `CLAUDE.md`, `AGENTS.md`, self-test files | Branch protection requires code owner review |
| Deleting or skipping tests | Semgrep forbids `.skip`, `.only`, `xit`, `@pytest.mark.skip` without a waiver code; `check-ontology.py` reports tests missing compared with the ontology | CI |
| Silencing warnings in place | Semgrep forbids `nosemgrep`, `eslint-disable`, `# type: ignore` without a waiver code | CI |
| A broken gate reporting green | Every gate has a **deliberately wrong fixture**; the self-test runs the gate on it and requires it to fail | Self-test job required on every PR that changes `standards/`, and nightly |
| Merging around the checks | Required status checks, no bypass even for admins, no force push to `main` | Repo settings, checked periodically by script |
| An AI with too much access | The agent's token has no repo admin rights, cannot change branch protection, has no production credentials | Quarterly access review |
| A wrong ontology makes the gate pass wrongly | S0, G1 block; G4 is signed by a person; ontology review is a required part of the human review | Process |
| Tool versions drift | Pin the versions of Spectral, Semgrep, Schemathesis, oasdiff; upgrade through a PR with the self-test | Lockfile |

Fixture example for API-08: an OpenAPI file with `GET /users?email=...`. Spectral must report API-08 on this fixture, or the self-test fails.

## Measurement and improvement

The most important measure is **the number of faults that slip past the merge**. Every other measure serves bringing that number to 0.

| Measure | How it is measured | Target |
| --- | --- | --- |
| Group 1 faults slipping past the merge | Incidents, `guard.blocked` in production, findings from pentests or reviews after the merge | 0 |
| Group 2 faults slipping past the merge (no waiver) | As above | 0 |
| `guard.blocked` by criterion code | Runtime events | Going down; each event has a root cause analysis |
| Open waivers | `waivers.yaml` | ≤ 2 per module; 0 on sensitive modules |
| Average waiver age | `waivers.yaml` | < 7 days |
| Group 3 debt | Sum of the baselines per module | Down every month |
| Share of AI PRs passing `make verify` on the first try | CI | Going up; a low share means rules, skills or the generator still lack something |
| Gate false alarms | Times the gate failed but the code was confirmed correct | < 5%; higher and people will look for ways around the gate |
| Gate self-test | Nightly job | 100% of fixtures caught |
| CI time per PR | CI | ≤ 15 minutes; slower and people skip running it locally |

**Improvement loop** for every fault that slips through (after the merge, or blocked by a guard):

1. Identify the violated criterion code, or record it as a new criterion.
2. Find the layer that let it through: the ontology was missing something, the generator was wrong, the gate missed a case, or a rule was unclear.
3. Add to the **earliest possible layer**: the generator first, then the gate, rules last.
4. Add a fixture that reproduces the fault to the self-test.
5. Consider raising the criterion's group under the raising rules.

An automatic weekly report covers: waivers about to expire, the Group 3 debt trend, new `guard.blocked` events, the AI's first-try pass rate.

## Rollout

The order puts protecting the control system first, then the highest-risk criteria, and the remaining criteria last. A phase is done when the golden path is green and the self-test of every gate in the phase passes.

**Phase 0 – Control frame**

- [ ] `standards/api-standards.yaml` with all 32 criteria; the standards evaluator reads groups, waivers, baselines
- [ ] CODEOWNERS, required status checks, bypass turned off, the agent token's rights limited
- [ ] Self-test frame with deliberately wrong fixtures
- [ ] One `make verify`, shared by local and CI

**Phase 1 – Level A gates and the base library**

- [ ] Spectral rules: API-01, 02, 08 (URL), 13, 14, 18, 19, 25, 28, 30
- [ ] Semgrep rules: API-03, 06, 15, 16, 20, forbidding skipped tests and silenced warnings
- [ ] oasdiff (API-11)
- [ ] Base library: sealed `RequestContext`, error handler, router checked at startup, HTTP client wrapper, idempotency middleware

**Phase 2 – Generator and level B tests** (needs an ontology with Permission, DataField, Exposure, NFR)

- [ ] Generator for OpenAPI, DTOs, handler skeletons, policy rules from the ontology
- [ ] Generated tests: permission matrix, tenant isolation/BOLA, PII by purpose, audit, log canary
- [ ] RLS, deny-by-default policy engine, mapper by purpose, log redaction
- [ ] Golden path module meeting all 32 criteria

**Phase 3 – Level C, release and operations**

- [ ] Schemathesis + leak pattern scan (API-10, 24); query count (API-22); k6 by NFR (API-23)
- [ ] Rules and the 4 agent skills; Group 3 baseline for existing code
- [ ] `guard.blocked` events, weekly report, measures dashboard
- [ ] Move 6 pilot modules to the framework: fix every Group 1 violation before new features

## Open questions

- The backend stack (language, framework, ORM), to write the Semgrep rules, the router guard and `RequestContext` concretely.
- Who approves waivers and who signs G4 for lowering a criterion's group.
- The list of actions with the `critical` flag in the 6 pilot modules.
- Whether the independent review tool stays as it is (Cursor reviews code written by Claude Code) or changes.

Standard references: OWASP API Security Top 10 (2023), RFC 9457 (Problem Details), RFC 8594 (Sunset header).
