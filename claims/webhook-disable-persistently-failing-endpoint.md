---
id: "webhook-disable-persistently-failing-endpoint"
title: "Standard Webhooks says that when delivery fails consistently over a long period, the produ"
object_type: "claim"
status: "active"
statement: "Standard Webhooks says that when delivery fails consistently over a long period, the producer should notify the consumer through other channels and it is recommended to disable future delivery to the endpoint."
claim_type: "FACT"
confidence: "HIGH"
atom_ids: ["r2-91"]
evidence:
  - atom: "r2-91"
    run: "api-design-261130"
    source: "raw-githubusercontent-com-standard-webhooks-standard"
    evidence_uri: "_evidence/api-design-261130/sources/standard-webhooks-spec.txt"
    quote: "In some cases, webhook delivery may fail consistently over a long period of time. In that scenario it is important to both: notify the consumers using other channels (e.g. email), and is recommended to disable future delivery to the endpoint."
link_types:
  - link_type: "supported-by"
    target_id: "raw-githubusercontent-com-standard-webhooks-standard"
---

## Statement

Standard Webhooks says that when delivery fails consistently over a long period, the producer should notify the consumer through other channels and it is recommended to disable future delivery to the endpoint.

## Evidence

Quotes and captures are recorded in the evidence list of the frontmatter, one entry per ledger atom.
