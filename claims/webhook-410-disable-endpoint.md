---
id: "webhook-410-disable-endpoint"
title: "Standard Webhooks says a 410 Gone response means the consumer no longer wants webhooks, an"
object_type: "claim"
status: "active"
statement: "Standard Webhooks says a 410 Gone response means the consumer no longer wants webhooks, and the sender should disable the endpoint and stop sending messages to it."
claim_type: "FACT"
confidence: "HIGH"
atom_ids: ["r2-88"]
evidence:
  - atom: "r2-88"
    run: "api-design-261130"
    source: "raw-githubusercontent-com-standard-webhooks-standard"
    evidence_uri: "_evidence/api-design-261130/sources/standard-webhooks-spec.txt"
    quote: "`410 Gone`: This is an indication by the server that it's no longer interested in receiving webhooks from this source. Sender should disable the webhook endpoint, and stop sending it messages."
link_types:
  - link_type: "supported-by"
    target_id: "raw-githubusercontent-com-standard-webhooks-standard"
---

## Statement

Standard Webhooks says a 410 Gone response means the consumer no longer wants webhooks, and the sender should disable the endpoint and stop sending messages to it.

## Evidence

Quotes and captures are recorded in the evidence list of the frontmatter, one entry per ledger atom.
