---
id: "w3c-traceparent-unparseable-version-restart-v3"
title: "Trace Context says vendors MUST follow these rules when parsing headers with an unexpected"
object_type: "claim"
status: "active"
statement: "Trace Context says vendors MUST follow these rules when parsing headers with an unexpected format: pass-through services should not analyze the version and should only disallow prohibitively large headers, and when the version prefix cannot be parsed (it is not 2 hex characters followed by a dash) the implementation should restart the trace."
claim_type: "FACT"
confidence: "HIGH"
atom_ids: ["g-01"]
evidence:
  - atom: "g-01"
    run: "api-design-261130"
    source: "www-w3-org-tr-trace-context"
    evidence_uri: "_evidence/api-design-261130/sources/w3c-trace-context.txt"
    quote: "Vendors MUST follow these rules when parsing headers with an unexpected format:\nPass-through services should not analyze the version. They should expect that headers may have larger size limits in the future and only disallow prohibitively large headers.\nWhen the version prefix cannot be parsed (it's not 2 hex characters followed by a dash (-)), the implementation should restart the trace."
link_types:
  - link_type: "supported-by"
    target_id: "www-w3-org-tr-trace-context"
---

## Statement

Trace Context says vendors MUST follow these rules when parsing headers with an unexpected format: pass-through services should not analyze the version and should only disallow prohibitively large headers, and when the version prefix cannot be parsed (it is not 2 hex characters followed by a dash) the implementation should restart the trace.

## Evidence

Quotes and captures are recorded in the evidence list of the frontmatter, one entry per ledger atom.
