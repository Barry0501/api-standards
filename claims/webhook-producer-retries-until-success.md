---
id: "webhook-producer-retries-until-success"
title: "Standard Webhooks says it is up to the webhook producer to retry sending until a delivery "
object_type: "claim"
status: "deprecated"
statement: "Standard Webhooks says it is up to the webhook producer to retry sending until a delivery succeeds or it is determined that delivery may not be possible."
claim_type: "FACT"
confidence: "HIGH"
atom_ids: ["r2-92"]
evidence:
  - atom: "r2-92"
    run: "api-design-261130"
    source: "raw-githubusercontent-com-standard-webhooks-standard"
    evidence_uri: "_evidence/api-design-261130/sources/standard-webhooks-spec.txt"
    quote: "It's therefore up to the webhook producer to retry sending the webhook until a successful attempt or until it's determined that delivery may not be possible."
link_types:
  - link_type: "supported-by"
    target_id: "raw-githubusercontent-com-standard-webhooks-standard"
superseded_by: "webhook-producer-retries-v2"
---

## Statement

Standard Webhooks says it is up to the webhook producer to retry sending until a delivery succeeds or it is determined that delivery may not be possible.

## Evidence

Quotes and captures are recorded in the evidence list of the frontmatter, one entry per ledger atom.
