---
id: "webhook-retry-after-header"
title: "Standard Webhooks says a retry-after header, for example on 503, should be taken into cons"
object_type: "claim"
status: "active"
statement: "Standard Webhooks says a retry-after header, for example on 503, should be taken into consideration when scheduling the next attempt."
claim_type: "FACT"
confidence: "HIGH"
atom_ids: ["r2-90"]
evidence:
  - atom: "r2-90"
    run: "api-design-261130"
    source: "raw-githubusercontent-com-standard-webhooks-standard"
    evidence_uri: "_evidence/api-design-261130/sources/standard-webhooks-spec.txt"
    quote: "Additionally, some responses may also include a `retry-after` header (e.g. `503 Service Unavailable`), which should be taken into consideration when scheduling the next attempt."
link_types:
  - link_type: "supported-by"
    target_id: "raw-githubusercontent-com-standard-webhooks-standard"
---

## Statement

Standard Webhooks says a retry-after header, for example on 503, should be taken into consideration when scheduling the next attempt.

## Evidence

Quotes and captures are recorded in the evidence list of the frontmatter, one entry per ledger atom.
