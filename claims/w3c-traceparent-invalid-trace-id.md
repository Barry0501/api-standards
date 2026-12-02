---
id: "w3c-traceparent-invalid-trace-id"
title: "Trace Context says that if the trace-id is invalid, for example with disallowed characters"
object_type: "claim"
status: "active"
statement: "Trace Context says that if the trace-id is invalid, for example with disallowed characters or all zeros, vendors MUST ignore the traceparent."
claim_type: "FACT"
confidence: "HIGH"
atom_ids: ["q12", "b3-q12"]
evidence:
  - atom: "q12"
    run: "api-gaps-261201b"
    source: "www-w3-org-tr-trace-context"
    evidence_uri: "_evidence/api-gaps-261201b/sources/w3c-trace-context.txt"
    quote: "If the trace-id value is invalid (for example if it contains non-allowed characters or all zeros), vendors MUST ignore the traceparent."
  - atom: "b3-q12"
    run: "api-design-261130"
    source: "www-w3-org-tr-trace-context"
    evidence_uri: "_evidence/api-design-261130/sources/w3c-trace-context.txt"
    quote: "If the trace-id value is invalid (for example if it contains non-allowed characters or all zeros), vendors MUST ignore the traceparent."
link_types:
  - link_type: "supported-by"
    target_id: "www-w3-org-tr-trace-context"
---

## Statement

Trace Context says that if the trace-id is invalid, for example with disallowed characters or all zeros, vendors MUST ignore the traceparent.

## Evidence

Quotes and captures are recorded in the evidence list of the frontmatter, one entry per ledger atom.
