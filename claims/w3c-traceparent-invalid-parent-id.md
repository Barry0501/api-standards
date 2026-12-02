---
id: "w3c-traceparent-invalid-parent-id"
title: "Trace Context says vendors MUST ignore the traceparent when its parent-id is invalid, for "
object_type: "claim"
status: "deprecated"
statement: "Trace Context says vendors MUST ignore the traceparent when its parent-id is invalid, for example if it contains non-lowercase hex characters."
claim_type: "FACT"
confidence: "HIGH"
atom_ids: ["r2-84"]
evidence:
  - atom: "r2-84"
    run: "api-design-261130"
    source: "www-w3-org-tr-trace-context"
    evidence_uri: "_evidence/api-design-261130/sources/w3c-trace-context.txt"
    quote: "Vendors MUST ignore the traceparent when the parent-id is invalid (for example, if it contains non-lowercase hex characters)."
link_types:
  - link_type: "supported-by"
    target_id: "www-w3-org-tr-trace-context"
superseded_by: "w3c-traceparent-invalid-parent-id-v2"
---

## Statement

Trace Context says vendors MUST ignore the traceparent when its parent-id is invalid, for example if it contains non-lowercase hex characters.

## Evidence

Quotes and captures are recorded in the evidence list of the frontmatter, one entry per ledger atom.
