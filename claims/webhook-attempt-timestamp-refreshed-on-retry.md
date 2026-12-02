---
id: "webhook-attempt-timestamp-refreshed-on-retry"
title: "Standard Webhooks says that every time an attempt is retried the timestamp of the attempt "
object_type: "claim"
status: "active"
statement: "Standard Webhooks says that every time an attempt is retried the timestamp of the attempt is updated while the timestamp of the original event stays the same."
claim_type: "FACT"
confidence: "HIGH"
atom_ids: ["e-03"]
evidence:
  - atom: "e-03"
    run: "api-design-261130"
    source: "raw-githubusercontent-com-standard-webhooks-standard"
    evidence_uri: "_evidence/api-design-261130/sources/standard-webhooks-spec.txt"
    quote: "Every time an attempt is retried the timestamp of the attempt is updated, while the timestamp of the original event remains the same."
link_types:
  - link_type: "supported-by"
    target_id: "raw-githubusercontent-com-standard-webhooks-standard"
---

## Statement

Standard Webhooks says that every time an attempt is retried the timestamp of the attempt is updated while the timestamp of the original event stays the same.

## Evidence

Quotes and captures are recorded in the evidence list of the frontmatter, one entry per ledger atom.
