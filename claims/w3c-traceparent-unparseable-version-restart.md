---
id: "w3c-traceparent-unparseable-version-restart"
title: "Trace Context says that when the version prefix of a traceparent cannot be parsed, the imp"
object_type: "claim"
status: "deprecated"
statement: "Trace Context says that when the version prefix of a traceparent cannot be parsed, the implementation should restart the trace."
claim_type: "FACT"
confidence: "HIGH"
atom_ids: ["r2-86"]
evidence:
  - atom: "r2-86"
    run: "api-design-261130"
    source: "www-w3-org-tr-trace-context"
    evidence_uri: "_evidence/api-design-261130/sources/w3c-trace-context.txt"
    quote: "When the version prefix cannot be parsed (it's not 2 hex characters followed by a dash (-)), the implementation should restart the trace."
link_types:
  - link_type: "supported-by"
    target_id: "www-w3-org-tr-trace-context"
superseded_by: "w3c-traceparent-unparseable-version-restart-v2"
---

## Statement

Trace Context says that when the version prefix of a traceparent cannot be parsed, the implementation should restart the trace.

## Evidence

Quotes and captures are recorded in the evidence list of the frontmatter, one entry per ledger atom.
