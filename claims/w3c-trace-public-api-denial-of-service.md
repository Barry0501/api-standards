---
id: "w3c-trace-public-api-denial-of-service"
title: "Trace Context warns that a public API which naively continues any trace with the sampled f"
object_type: "claim"
status: "active"
statement: "Trace Context warns that a public API which naively continues any trace with the sampled flag set can be attacked with tracing overhead, forged trace-id collisions or higher tracing costs. Tracing vendors and platforms should have protections; examples are different behavior for unauthenticated requests and rate limits on data recording."
claim_type: "FAILURE_MODE"
confidence: "HIGH"
atom_ids: ["q14", "b3-q14"]
evidence:
  - atom: "q14"
    run: "api-gaps-261201b"
    source: "www-w3-org-tr-trace-context"
    evidence_uri: "_evidence/api-gaps-261201b/sources/w3c-trace-context.txt"
    quote: "When distributed tracing is enabled on a service with a public API and naively continues any trace with the sampled flag set, a malicious attacker could overwhelm an application with tracing overhead, forge trace-id collisions that make monitoring data unusable, or run up your tracing bill with your SaaS tracing vendor.\nTracing vendors and platforms should account for these situations and make sure that checks and balances are in place to protect denial of monitoring by malicious or badly authored callers.\nOne example of such protection may be different tracing behavior for authenticated and unauthenticated requests. Various rate limiters for data recording can also be implemented."
  - atom: "b3-q14"
    run: "api-design-261130"
    source: "www-w3-org-tr-trace-context"
    evidence_uri: "_evidence/api-design-261130/sources/w3c-trace-context.txt"
    quote: "When distributed tracing is enabled on a service with a public API and naively continues any trace with the sampled flag set, a malicious attacker could overwhelm an application with tracing overhead, forge trace-id collisions that make monitoring data unusable, or run up your tracing bill with your SaaS tracing vendor.\nTracing vendors and platforms should account for these situations and make sure that checks and balances are in place to protect denial of monitoring by malicious or badly authored callers.\nOne example of such protection may be different tracing behavior for authenticated and unauthenticated requests. Various rate limiters for data recording can also be implemented."
link_types:
  - link_type: "supported-by"
    target_id: "www-w3-org-tr-trace-context"
---

## Statement

Trace Context warns that a public API which naively continues any trace with the sampled flag set can be attacked with tracing overhead, forged trace-id collisions or higher tracing costs. Tracing vendors and platforms should have protections; examples are different behavior for unauthenticated requests and rate limits on data recording.

## Evidence

Quotes and captures are recorded in the evidence list of the frontmatter, one entry per ledger atom.
