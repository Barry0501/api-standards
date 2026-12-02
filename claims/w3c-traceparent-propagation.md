---
id: "w3c-traceparent-propagation"
title: "Trace Context says a vendor that receives a traceparent request header MUST send it on out"
object_type: "claim"
status: "deprecated"
statement: "Trace Context says a vendor that receives a traceparent request header MUST send it on outgoing requests, and MAY change its value first."
claim_type: "FACT"
confidence: "HIGH"
atom_ids: ["n12"]
evidence:
  - atom: "n12"
    run: "api-gaps-261201"
    source: "www-w3-org-tr-trace-context"
    evidence_uri: "_evidence/api-gaps-261201/sources/w3c-trace-context.txt"
    quote: "A vendor receiving a traceparent request header MUST send it to outgoing requests. It MAY mutate the value of this header before passing it to outgoing requests."
link_types:
  - link_type: "supported-by"
    target_id: "www-w3-org-tr-trace-context"
superseded_by: "w3c-traceparent-propagation-r2"
---

## Statement

Trace Context says a vendor that receives a traceparent request header MUST send it on outgoing requests, and MAY change its value first.

## Evidence

Quotes and captures are recorded in the evidence list of the frontmatter, one entry per ledger atom.
