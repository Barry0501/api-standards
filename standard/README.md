# API standard: errors

| Path | Content |
|---|---|
| `rules/errors.yaml` | Rules, reasons, origin, check level, quoted basis |
| `checks/api_check.py` | Contract and black-box checks |
| `fixtures/` | OpenAPI pass/fail examples, black-box template |
| `tests/test_checks.py` | Tests of the checks and of every quote |
| `ai/errors.txt` | Short instructions for AI agents |
| `integrations/` | Templates for Claude Code, Cursor and CI; see its README |

Requires Python 3 and PyYAML. The checked API can use any language or framework.

```bash
python3 standard/checks/api_check.py --spec openapi.yaml --blackbox cases.yaml
python3 standard/checks/api_check.py --config .api-check.json
python3 standard/tests/test_checks.py
```

## Results
| Exit | Result | Meaning |
|---|---|---|
| 0 | PASS | Contract and black-box both ran; no violation of a MUST or SHOULD rule found. Not proof of compliance |
| 1 | FAIL | Violations, each listed with location, the rule text and its reason |
| 2 | CANNOT VERIFY | A required part did not run or the checker failed. Violations found by the other part are still listed |

A SHOULD rule can only be deviated from with an approved exception. A leaked canary can be neither excepted
nor baselined. Heuristic ERR-007 path warnings do not fail. `--write-baseline` exits 2.

## Coverage map
C = contract check (the spec), B = black-box cases (observed responses), P = a person.
A PASS means only what is in the "Checked by" column found no violation.

| Rule | Checked by | What a PASS does not show |
|---|---|---|
| 001 problem+json | C declared responses; B each case | Undeclared codes; 5xx, 406, 409, 412, 413, 428, 429 that no case provokes; framework, proxy and CORS errors; an exception's justification (P) |
| 002 title, status, type | C schema; B observed (type syntax only in B) | Endpoints without a case; whether a type resolves or is stable |
| 003 status equals code | C const/enum only; B per case | Endpoints without a case |
| 004 extension names | C and B, top-level members | Nested names, runtime-created names |
| 005 stable own type, data not only in detail | P. Only a `code` member is detected, as a warning | All of the rest |
| 006 422 shape | C: declared, required type not about:blank, errors array; B: one case | Other operations' real 422; that a pointer addresses the invalid field; headers |
| 007 no internals | B: canaries (case and URL-encoding ignored) and signatures of 9 runtime groups; P | Unprovoked 5xx paths, success responses, logs, signatures not listed, whether the API was started with the canary |
| 008 WWW-Authenticate, Allow | C declared 401/405; B observed header and its syntax | Other 401s without a case |
| 009 Retry-After | C declared 429; B observed value, only if a 429 case exists | A 429 is never provoked |
| 010 declare 4xx and 500 | C full | Spec versus code; `webhooks`, `callbacks` |
| 011 failure never 2xx | B cases; P | Failures without a case, batch operations |
| 012 status per failure | B: `expect_status` the case author set; P | 406, 409, 412, 413, 428, 429, 5xx; 403 vs 404; invalid headers |
| 013 trace_id | C required string; B non-empty string | That it finds the request in logs; equality with a W3C trace-id |
| 014 a case of each kind | B: kinds inferred from the spec; each case must fit a spec operation of its kind | One case per kind says nothing about other endpoints; that base_url is the API under test; CI rerun; local run (P) |

What only a person can judge: stability and documentation of types (005), whether an exposed detail leaks (007),
batch semantics (011), the right code for an unlisted situation (012), trace lookup (013), whether a kind
truly does not apply and every exception and its approval (014), and whether the spec matches the code.

## What the checks do not cover
- OpenAPI 3.0 and 3.1 only; 3.2 gives CANNOT VERIFY. `webhooks` are not checked. An extra
  `application/problem+xml` declaration is accepted.
- The spec decides which cases and rules apply. Removing security, a request body, parameters or operations
  from it removes obligations; nothing here checks the spec against the code.
- An exception excuses every finding of that rule at that location (except canaries). A baseline entry matches
  rule, location and message. `approved_by` is not verified.
- The `invalid_query` case accepts only 400, although ERR-012 allows a more specific code.
- A baseline needs `approved_by`, `reason` and an `expires` date, and is ignored after it expires; a person fills
  these in after `--write-baseline`. It can hide violations of any rule, so protect it like the exceptions file.
- An approved ERR-001 exception at a case also excuses ERR-002/003/004/006/013 there (an externally fixed format).
- `other_users_resource` is required when the spec has any secured operation and any templated path, even if no
  single operation has both.
- Contract checks read only what the spec declares. They do not follow external `$ref` (bundle first). `not`, `if/then`, `patternProperties`, `additionalProperties` and `nullable` are ignored, which can cause both missed and false violations.
- Black-box checks see only the cases you list. They do not compare responses with the spec.
- ERR-007 blocks on declared canaries and on clear signatures of Rust, Python, Java/Kotlin, Node, Go, .NET, PHP,
  Ruby and databases (one tested sample each; other runtimes are not covered); paths just warn. It misses other leaks, can
  report false positives on clear signatures, and does not require canaries to be declared.
- ERR-005 has no automatic check.
- ERR-014 trusts each case's `kind` label, infers which kinds apply only from the spec, and one case per
  kind says nothing about other endpoints.
- ERR-006 errors items cover request content only. ERR-011 does not cover batch operations.
- All rules apply to both public and internal APIs; no profile differs yet.

## Not done yet
- All 14 rules are approved. No gate is enabled yet.
- Integrations are templates only: not installed anywhere, not tried live. Until then `ai/errors.txt` binds nothing.
- Trial against a real API.
- Two independent reviews of rules and checker (2026-12-01, 2026-12-02) found false passes, false failures and
  bypasses; the fixes were checked against the reviewers' own probes. The latest version has not been reviewed again.
- New captures (`_evidence/api-errors-261130/`) are not registered as claims in the evidence pack, and have had no independent review.
- Errata for RFC 9457, checked 2026-11-30: one reported and one held for document update, both in Appendix A. Errata and later updates for RFC 6585 were not checked.
