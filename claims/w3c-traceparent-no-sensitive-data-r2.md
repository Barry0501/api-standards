---
id: "w3c-traceparent-no-sensitive-data-r2"
title: "Trace Context says tracing vendors MUST NOT use traceparent and tracestate for personally "
object_type: "claim"
status: "active"
statement: "Trace Context says tracing vendors MUST NOT use traceparent and tracestate for personally identifiable or otherwise sensitive information; the only purpose of these fields is trace correlation."
claim_type: "FACT"
confidence: "HIGH"
atom_ids: ["p13", "b3-p13"]
evidence:
  - atom: "p13"
    run: "api-gaps-261201b"
    source: "www-w3-org-tr-trace-context"
    evidence_uri: "_evidence/api-gaps-261201b/sources/w3c-trace-context.txt"
    quote: "Tracing vendors MUST NOT use traceparent and tracestate fields for any personally identifiable or otherwise sensitive information. The only purpose of these fields is to enable trace correlation."
  - atom: "b3-p13"
    run: "api-design-261130"
    source: "www-w3-org-tr-trace-context"
    evidence_uri: "_evidence/api-design-261130/sources/w3c-trace-context.txt"
    quote: "Tracing vendors MUST NOT use traceparent and tracestate fields for any personally identifiable or otherwise sensitive information. The only purpose of these fields is to enable trace correlation."
link_types:
  - link_type: "supported-by"
    target_id: "www-w3-org-tr-trace-context"
---

## Statement

Trace Context says tracing vendors MUST NOT use traceparent and tracestate for personally identifiable or otherwise sensitive information; the only purpose of these fields is trace correlation.

## Evidence

Quotes and captures are recorded in the evidence list of the frontmatter, one entry per ledger atom.
