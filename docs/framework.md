# API criteria control framework

2026-12-02 · Tung Duong

Owner: the framework owner in `.github/CODEOWNERS`. Translated from the Vietnamese original into English on 2026-12-13, when it moved into this repo, and aligned the same day with the decisions of [design.md](design.md), section 5 (see "Criteria owned by tier 1").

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

Compared with the earlier classification, this framework **moves 3 criteria from Group 2 to Group 1** to match the priority of cutting risk: resource limits (API-14), rate limits and timeouts (API-15), and fuzzing produces no 500 (API-24). All three can be checked automatically and cost little to add from the start. The timeout part of API-15 is tier 1's `REL-007`, which stays Group 2 until a Semgrep rule for it runs ("Criteria owned by tier 1").

## Layered control model

No layer is strong enough on its own. The generator makes the right way the default, rules and skills guide the agent, hard gates block the merge, people review where the machine cannot check, and runtime guards block at run time. The layer that protects the control system keeps the other layers from being loosened.

[Diagram in the original document: control model · the layers along the life of one change]

The earlier (further left) a fault is caught, the cheaper it is. Every fault that slips to the right is a signal to add a layer on the left (see Measurement and improvement).

## API criteria catalogue

Group 1 is invariant, Group 2 is blocked unless waived, Group 3 is a ratchet. Of the 32 criteria, 22 are owned by this document (13 Group 1, 7 Group 2, 2 Group 3) and 10 by a tier 1 rule of [rules.md](rules.md) (column Owner); for those 10 the group is the tier 1 rule's, set in `rules/registry.yaml`, and a tool that finds a violation reports the tier 1 code. Check level: **A** is a complete static check; **B** is a check by tests generated from the ontology, whose coverage equals the ontology's completeness; **C** is a partial check that also relies on runtime guards. Criterion codes are used the same way in `rules/registry.yaml`, waivers, baselines and reports.

| Code | Criterion | Group | Owner | Level | CI gate | Runtime guard |
| --- | --- | --- | --- | --- | --- | --- |
| API-01 | Every operation has `x-ontology-id`; no route outside the Exposure | 1 | framework | A | Spectral; compare routes (introspection at startup) with the ontology | The router refuses to register a route that is not in the ontology |
| API-02 | Every operation has `security` and `x-permission` | 1 | framework | A | Spectral | The app does not start if a route lacks permission metadata |
| API-03 | Tenant and subject come only from the token; RequestContext is built once and is immutable | 1 | framework | A (through types) | Semgrep; a test sends a fake tenant in the body | Only the authentication middleware can create a `RequestContext` |
| API-04 | Authorization through the policy engine in the use case; MCP calls the same use case | 1 | framework | B | Import lint; permission matrix test | The use case throws if no policy decision was made |
| API-05 | Object-level authorization (BOLA), tenant isolation | 1 | framework | B | Tests generated from the ontology: another user's or tenant's ID → 404 | Row-Level Security |
| API-06 | DTOs in and out follow an allowlist; responses are validated (entities in responses: `GEN-003`) | 1 | framework | A | Semgrep; `additionalProperties: false`; response validation | Validate the response before sending |
| API-07 | A response holds only the PII its purpose allows | 1 | framework | B | Test comparing the response with the DataFields per action and purpose | Mapper filters by purpose |
| API-08 | No PII in URL or query, except a search over PII the ontology declares (ONT-005); no PII or secrets in logs | 1 | framework | A (URL), B (logs) | Spectral compares parameters with DataFields; canary test scans logs | Log redaction middleware |
| API-09 | Reading or writing sensitive data emits an audit event | 1 | framework | B | Tests generated from sensitive DataFields | The repository writes the audit record itself when a sensitive field is accessed |
| API-10 | Errors leak no stack trace, SQL or internal path | 1 | ERR-004 | C | Tier 1 runtime stage scans every error response; Schemathesis + leak pattern scan for paths it does not reach, reported as `ERR-004`; Semgrep forbids returning raw errors | One global error handler |
| API-11 | No unapproved breaking change in the spec (error codes: `ERR-003`) | 1 | framework | A (once API-01 holds) | oasdiff, pinned in `tools.lock`; `framework/check_breaking.py`, stage `framework.breaking`. Approval: a new major version next to the old one, or an owner's entry in `api-standards/breaking-changes.yaml` (`paths.breaking_changes`) | — |
| API-12 | Authorization, tenant and G3 tests exist and pass | 1 | framework | A | `check_ontology.py` + CI | — |
| API-13 | `Idempotency-Key` for critical writes (`x-critical-write: true`) | 1 | HDR-004 | A | Spectral; a test sends twice | Middleware refuses a request without a key |
| API-14 | `maxLength`, `maxItems` (body size limit: `RES-007`; pagination: `COL-001`) | 1 | framework | A | Spectral; the tier 1 runtime stage sends a body over the limit and expects 413 (`RES-007`) | Body limit in the service's shared middleware (`RES-007`), and at the gateway; upper bound on page size |
| API-15 | Rate limit per tenant + subject (timeouts on downstream calls: `REL-007`, tier 1, Group 2) | 1 | framework | B | Test over the limit → 429 | Rate limiter at the gateway |
| API-16 | Validate third-party responses; host allowlist | 2 | framework | B | Semgrep: outside clients go through the wrapper; tests | Egress allowlist in the network policy |
| API-17 | Controllers hold no business logic | 2 | framework | C | Lint: a controller does not import domain/repository; complexity limit | — |
| API-18 | `Idempotency-Key` for ordinary creates | 2 | framework | A | Spectral | Idempotency middleware |
| API-19 | `ETag` on reads and writes of a resource with `version`; `If-Match` required on its `PATCH`/`PUT`/`DELETE` (missing → 400, stale → 412) | 1 | HDR-005 | A | Spectral; tier 1 runtime stage sends missing and stale `If-Match` | Version column in the database |
| API-20 | Events are published through an outbox | 2 | framework | A | Semgrep forbids publishing directly in a use case | — |
| API-21 | Export and erasure endpoints for the data subject | 2 | framework | B | `check_ontology.py`: every entity with PII has a DSR handler | — |
| API-22 | No N+1; main-path queries have an index | 2 | framework | B | Count queries per request in tests; EXPLAIN | Slow query alert |
| API-23 | k6 thresholds from each action's NFR are met | 2 | framework | B | k6 (release gate) | SLO alert |
| API-24 | Fuzzing produces no 500 | 1 | STS-003 | C | Tier 1 runtime stage; Schemathesis, a 500 reported as `STS-003` | Global error handler |
| API-25 | Only the status codes of the table are declared (`STS-002`); `Retry-After` on 429/503 and `Location` on 201 (`HDR-007`) | 1, 3 | STS-002, HDR-007 | A | Spectral | — |
| API-26 | SDKs for web and mobile are generated | 3 | framework | A | CI generates the SDK when the OpenAPI changes | — |
| API-27 | Errors use the format `{ "error": { code, message, details, trace_id } }`; `code` comes from `errors/catalog.yaml`, `trace_id` equals `X-Request-Id` | 1 | ERR-001 | A | Spectral; tier 1 runtime stage | Global error handler |
| API-28 | The major version `/v1` is set once, in every server URL or at the start of every path (`URL-001`); a deprecated operation returns `Deprecation` and `Sunset` (`HDR-007`) | 1, 3 | URL-001, HDR-007 | A | Spectral | Router |
| API-29 | Work over 10 seconds returns `202` + a job | 2 | REL-006 | B | Test by NFR flag `async` | — |
| API-30 | Every list is paginated with `page`/`page_size` by default; cursor pagination only for infinite-scroll lists | 1 | COL-001, COL-004 | A | Spectral | Upper bound on page size |
| API-31 | User data is not cached: `Cache-Control: no-store` on every response of an operation that needs a session (`x-shared-data: true` marks shared data); response compression is left to the gateway and is not a criterion | 1 | HDR-006 | A | Tier 1 runtime stage | Shared middleware |
| API-32 | OTel spans carry `ontology.action_id` | 3 | framework | B | Trace test | Tracing middleware |

Raising the group by context: when an action has the `critical` flag in its NFR, or touches a sensitive DataField, every Group 2 and Group 3 criterion of that action counts as Group 1. The ontology decides the raise, not the reviewer.

### Criteria owned by tier 1

Each rule belongs to one tier only, so one violation never gives two findings with two groups and two waiver books ([design.md](design.md), sections 5 and 6). Ten criteria are owned by a tier 1 rule: API-10 (`ERR-004`), API-13 (`HDR-004`), API-19 (`HDR-005`), API-24 (`STS-003`), API-25 (`STS-002`, `HDR-007`), API-27 (`ERR-001`), API-28 (`URL-001`, `HDR-007`), API-29 (`REL-006`), API-30 (`COL-001`, `COL-004`) and API-31 (`HDR-006`). They are not in `rules/registry.yaml` as `API-xx`; their group is the tier 1 rule's. A tier 2 tool that finds one of them writes the tier 1 code: Schemathesis reports a 500 as `STS-003` (API-24) and a leak as `ERR-004` (API-10).

Four criteria are narrowed to the part tier 1 does not cover: API-06 (the allowlist and response validation; entities in responses: `GEN-003`), API-11 (oasdiff; error codes: `ERR-003`), API-14 (`maxLength`, `maxItems`; body size: `RES-007`; pagination: `COL-001`) and API-15 (rate limiting; timeouts: `REL-007`).

Changes from the original criteria (decisions of 2026-12-11 and the releases since):

| Criterion | Original | Now |
| --- | --- | --- |
| API-27 | RFC 9457 Problem Details, `type` points to the ontology error code, `traceId` | The `ERR-001` format above; RFC 9457 is not used |
| API-30 | Cursor pagination | `page`/`page_size` by default; cursor only for infinite-scroll lists (`COL-004`) |
| API-31 | `ETag` caching for GET, compression | `Cache-Control: no-store` for user data (`HDR-006`); compression left to the gateway |
| API-15 | Timeouts part of a Group 1 criterion | `REL-007`, Group 2 until a Semgrep rule that finds an outbound call without a timeout runs on a service's code and has a deliberately wrong fixture; then it moves to Group 1 |
| API-28 | `/v1` prefix and `Deprecation`/`Sunset` headers, Group 3 | Version: `URL-001`, Group 1. Headers: `HDR-007`, Group 3 (2026-12-13) |
| API-19 | Group 2 | `HDR-005`, Group 1 since `v1.6.0` (machine-checked) |
| API-08 | No PII in URL or query, no exception | A search over `PII` (never `SENSITIVE`) may go in `q` when the ontology declares it with a reason and purposes; `q` is masked in logs (2026-12-14, `ONT-005`) |

## Handling by group

All three groups share one set of check scripts. The only difference is what `make verify` does when it finds a violation.

`make verify` is the service's one command, the same locally and in CI: tier 1's `check.py --emit-only`, the tier 2 checks, then the standards evaluator `gate.py` ([design.md](design.md), section 2). Until tier 2 has checks, tier 1's `check.py` is the whole of it. `check_ontology.py`, named below, checks the ontology itself: a draft is in `ontology/` (rules `ONT-001` to `ONT-008`), not yet part of `make verify`.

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

A waiver is the only way for a Group 2 violation to pass CI. Waivers are stored as code, with an approver, an expiry and a compensating control checked by machine. One waiver book, `standards/waivers.yaml` in the service repo, serves Group 2 of both tiers: tier 1 rules (`REL-007`) and framework criteria (`API-22`). Its format is [waivers.example.yaml](waivers.example.yaml), checked by `scripts/gate.py`:

```yaml
# standards/waivers.yaml  (CODEOWNERS: the waiver approver)
waivers:
  - id: WVR-2026-014
    rule: API-22                    # a Group 2 code of either tier
    target: QIZ-ACT-012             # an action id, <spec>:<path in the spec>, or src:<file>
    reason: End-of-term report, low load; refactor in LMS-1832
    compensating: ALERT-SLOWQ-QIZ-012
    approved_by: tech-lead
    created: 2026-12-02
    expires: 2026-12-16             # at most 14 days
```

**Conditions for a valid waiver:**

| # | Condition | Checked by `gate.py` |
| --- | --- | --- |
| 1 | `rule` is in Group 2, and the action in `target` has no `critical` flag and touches no sensitive DataField | Group 2: yes. The flag and sensitive data: not yet (needs the ontology) |
| 2 | `target` is one specific action, spec path or file, not a whole module | Yes: the target grammar; matched as a prefix on whole segments |
| 3 | Every code in `compensating` really exists (alert, rule, job) and is on the list of accepted compensating controls for that criterion | Not yet: the field must be present, its content is not checked |
| 4 | The owner differs from `approved_by`; `approved_by` is in CODEOWNERS | Not yet: the format has no `owner` field |
| 5 | `expires` is at most 14 days after `created`; at most one renewal | 14 days: yes. Renewals: not yet (the format has no `renewals` field) |
| 6 | A ticket exists and is open | Not yet: the format has no `ticket` field |

The checks marked "not yet", the waiver budget below and the raise for `critical` actions and sensitive data are planned for `gate.py`; until then the approver in CODEOWNERS checks them by hand.

**Accepted compensating controls** (API-19 had one; it is `HDR-005`, Group 1 since `v1.6.0`, and can no longer be waived):

| Waived criterion | Required compensating control |
| --- | --- |
| API-16 Validate third-party responses | Egress allowlist + a dedicated timeout for that host |
| API-17 Logic in the controller | The action is not exposed through MCP until fixed |
| API-18 Ordinary idempotency | A unique constraint in the database |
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
- No PII in URLs, queries or logs; the one exception is a search over PII declared in the ontology, whose `q` is masked in logs. (API-08)
- Never create your own HTTP client or publish events directly; use the base library. (REL-007, API-16, 20)
- On a Group 2 violation: fix it first; only propose a waiver in the PR description. (Group 2)
```

**Agent skills** for repeated tasks, each with a self-check list before running `make verify`:

- `add-endpoint`: from an ontology action to a finished endpoint, following the golden path module.
- `add-mcp-tool`: the same, plus a confirmation flag for writes and PII masking.
- `fix-gate-failure`: read the gate error, look up the criterion code, fix the root cause; loosening a rule is forbidden.
- `change-contract`: an API change with a breaking change check and the deprecation process.

**Golden path module:** one real module that meets all 32 criteria, which rules and skills point to as the model. Every change to the base library must keep the golden path green.

## Hard gate pipeline

Every gate reads one file, `rules/registry.yaml` in api-standards, pinned by the service's `standards_version`. It is the source of truth for the group of every code: tier 1 rules (`policy: conventions`), this document's criteria (`policy: framework`), the toolkit's own errors (`ENG-xxx`) and, with `project_rules`, a service's own rules. Its `tool_ids` map each tool's result ids (Spectral rule names) to codes. Lowering a group there needs the G4 signer's approval (`.github/CODEOWNERS`):

```yaml
# rules/registry.yaml  (CODEOWNERS: the G4 signer)
version: 1
rules:
  API-05: { group: 1, policy: framework, title: "Object-level authorization (BOLA) and tenant isolation" }
  API-22: { group: 2, policy: framework, title: "No N+1 queries; main-path queries use an index" }
  REL-007: { group: 2, policy: conventions, title: "Timeouts on every outbound call" }
tool_ids:
  spectral:
    hdr-005: HDR-005
```

Not in the registry yet: each criterion's check level, its check tools and runtime guards (the catalogue above holds them), its accepted compensating controls ("Waivers for Group 2") and the raise for `critical` actions and sensitive data. They are added to the registry when `gate.py` checks them.

The last step of every pipeline is the **standards evaluator**. It gathers the tools' results by criterion code, matches them against the groups, waivers and baselines, and decides pass or fail. The check tools therefore need not know the group rules.

| Stage | When | Runs | Criteria covered | Time budget |
| --- | --- | --- | --- | --- |
| 1. Pre-commit | Every commit | gitleaks, format, Spectral on changed OpenAPI, quick Semgrep on changed files | 01, 02, 03, 06, 08 (URL), 14 | ≤ 30 seconds |
| 2. Local `make verify` | Before opening a PR; the agent must run it | The same as CI stages 3–6, except long fuzzing | All except 23 | ≤ 10 minutes |
| 3. CI – contract | Every PR | Full Spectral, oasdiff, `check_ontology.py` (G0–G2), routes compared with the ontology | 01, 02, 11, 13, 14, 18, 19, 25, 28, 30 |  |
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
| Global error handler | Every exception becomes a safe error in the `ERR-001` format | API-10, 24, 27 |
| Idempotency middleware | A missing key returns 400; a repeated key returns the earlier result | API-13, 18 |
| Gateway | Body size limit (a second layer: the service enforces its own, `RES-007`), rate limit per tenant + subject, compression (not a criterion) | API-14, 15 |
| HTTP client wrapper + egress allowlist | Default timeout, calls only listed hosts | REL-007, API-16 |
| Version column in the database | An update carrying a stale version is refused | API-19 |

Every block by a guard emits a `guard.blocked` event with the criterion code. A guard that blocks means a gate let a fault through, so each event is handled as a fault: find the cause and add to the gate.

## Protecting the control system itself

The cheapest "fix" for a gate failure is to loosen the gate. This layer closes that road, for AI and people alike.

| Risk | Control | Checked by |
| --- | --- | --- |
| Loosening rules, thresholds, baselines, waivers | CODEOWNERS for `standards/`, `.semgrep/`, `.spectral.yaml`, `.github/workflows/`, `CLAUDE.md`, `AGENTS.md`, self-test files | Branch protection requires code owner review |
| Deleting or skipping tests | Semgrep forbids `.skip`, `.only`, `xit`, `@pytest.mark.skip` without a waiver code; `check_ontology.py` reports tests missing compared with the ontology | CI |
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

- [x] `rules/registry.yaml` with all 32 criteria (22 as `API-xx`, 10 through their tier 1 rules); `gate.py` reads groups and waivers. Baselines: not yet
- [ ] CODEOWNERS (done for api-standards, one person for now), required status checks, bypass turned off, the agent token's rights limited
- [x] Self-test frame with deliberately wrong fixtures (`examples/bad.openapi.yaml`, the runtime canary, `self-test.yml`)
- [ ] One `make verify`, shared by local and CI (tier 1: `check.py`, the same command locally and in CI)

**Phase 1 – Level A gates and the base library**

- [ ] Spectral rules: API-01, 02, 08 (URL), 13, 14, 18, 19, 25, 28, 30
- [ ] Semgrep rules: API-03, 06, 15, 16, 20, forbidding skipped tests and silenced warnings
- [x] oasdiff (API-11): `framework/check_breaking.py`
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
- Who approves waivers and who signs G4 for lowering a criterion's group. For now one person holds both roles and the framework owner's (`.github/CODEOWNERS`); the roles still need people.
- The list of actions with the `critical` flag in the 6 pilot modules.
- Whether the independent review tool stays as it is (Cursor reviews code written by Claude Code) or changes.

Standard references: OWASP API Security Top 10 (2023), RFC 8594 (Sunset header), RFC 9745 (Deprecation header). RFC 9457 (Problem Details) is not used: errors follow `ERR-001`.
