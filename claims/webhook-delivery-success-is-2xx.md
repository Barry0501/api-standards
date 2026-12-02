---
id: "webhook-delivery-success-is-2xx"
title: "Standard Webhooks counts a delivery as successful only when it is answered with a 2xx stat"
object_type: "claim"
status: "deprecated"
statement: "Standard Webhooks counts a delivery as successful only when it is answered with a 2xx status code, and as a failure in any other scenario."
claim_type: "FACT"
confidence: "HIGH"
atom_ids: ["r2-87"]
evidence:
  - atom: "r2-87"
    run: "api-design-261130"
    source: "raw-githubusercontent-com-standard-webhooks-standard"
    evidence_uri: "_evidence/api-design-261130/sources/standard-webhooks-spec.txt"
    quote: "A webhook delivery is considered successful if it was responded to with a `2xx` status code (status codes 200-299), and it is considered a failure in any other scenario."
link_types:
  - link_type: "supported-by"
    target_id: "raw-githubusercontent-com-standard-webhooks-standard"
superseded_by: "webhook-delivery-success-v2"
---

## Statement

Standard Webhooks counts a delivery as successful only when it is answered with a 2xx status code, and as a failure in any other scenario.

## Evidence

Quotes and captures are recorded in the evidence list of the frontmatter, one entry per ledger atom.
