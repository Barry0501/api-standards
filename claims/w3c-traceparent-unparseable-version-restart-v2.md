---
id: "w3c-traceparent-unparseable-version-restart-v2"
title: "Trace Context says pass-through services should not analyze the version; when an implement"
object_type: "claim"
status: "deprecated"
statement: "Trace Context says pass-through services should not analyze the version; when an implementation that parses the header cannot parse the version prefix (not two hex characters followed by a dash), it should restart the trace."
claim_type: "FACT"
confidence: "HIGH"
atom_ids: ["e-01"]
evidence:
  - atom: "e-01"
    run: "api-design-261130"
    source: "www-w3-org-tr-trace-context"
    evidence_uri: "_evidence/api-design-261130/sources/w3c-trace-context.txt"
    quote: "Pass-through services should not analyze the version. They should expect that headers may have larger size limits in the future and only disallow prohibitively large headers.\nWhen the version prefix cannot be parsed (it's not 2 hex characters followed by a dash (-)), the implementation should restart the trace."
link_types:
  - link_type: "supported-by"
    target_id: "www-w3-org-tr-trace-context"
superseded_by: "w3c-traceparent-unparseable-version-restart-v3"
---

## Statement

Trace Context says pass-through services should not analyze the version; when an implementation that parses the header cannot parse the version prefix (not two hex characters followed by a dash), it should restart the trace.

## Evidence

Quotes and captures are recorded in the evidence list of the frontmatter, one entry per ledger atom.
