---
id: "standard-webhooks-endpoint-id-v2"
title: "Standard Webhooks says the v2a endpoint ID is chosen by the producer, must be unique per e"
object_type: "claim"
status: "active"
statement: "Standard Webhooks says the v2a endpoint ID is chosen by the producer, must be unique per endpoint, must not change for the lifetime of the endpoint and must not include a full stop; it is not sent with the webhook but shared by the producer with the consumer together with the public key when the endpoint is created."
claim_type: "FACT"
confidence: "HIGH"
atom_ids: ["g-08"]
evidence:
  - atom: "g-08"
    run: "api-design-261130"
    source: "raw-githubusercontent-com-standard-webhooks-standard"
    evidence_uri: "_evidence/api-design-261130/sources/standard-webhooks-spec.txt"
    quote: "The endpoint ID is chosen by the producer, must be unique per endpoint, must not change for the lifetime of the endpoint, and must not include a `.`. It is not sent with the webhook: the producer shares it with the consumer together with the public key when the endpoint is created"
link_types:
  - link_type: "supported-by"
    target_id: "raw-githubusercontent-com-standard-webhooks-standard"
---

## Statement

Standard Webhooks says the v2a endpoint ID is chosen by the producer, must be unique per endpoint, must not change for the lifetime of the endpoint and must not include a full stop; it is not sent with the webhook but shared by the producer with the consumer together with the public key when the endpoint is created.

## Evidence

Quotes and captures are recorded in the evidence list of the frontmatter, one entry per ledger atom.
