---
id: "standard-webhooks-endpoint-id"
title: "For v2a, Standard Webhooks says the producer chooses an endpoint ID that must be unique, m"
object_type: "claim"
status: "deprecated"
statement: "For v2a, Standard Webhooks says the producer chooses an endpoint ID that must be unique, must not change and must not include a full stop. It is not sent with the webhook; the consumer verifies with the ID the producer shared, so a webhook signed for another endpoint fails."
claim_type: "FACT"
confidence: "HIGH"
atom_ids: ["q10", "b3-q10"]
evidence:
  - atom: "q10"
    run: "api-gaps-261201b"
    source: "raw-githubusercontent-com-standard-webhooks-standard"
    evidence_uri: "_evidence/api-gaps-261201b/sources/standard-webhooks-spec.txt"
    quote: "The endpoint ID is chosen by the producer, must be unique per endpoint, must not change for the lifetime of the endpoint, and must not include a `.`. It is not sent with the webhook: the producer shares it with the consumer together with the public key when the endpoint is created, and the consumer uses the endpoint ID it was given when verifying. This is what ensures that a webhook signed for another endpoint fails verification."
  - atom: "b3-q10"
    run: "api-design-261130"
    source: "raw-githubusercontent-com-standard-webhooks-standard"
    evidence_uri: "_evidence/api-design-261130/sources/standard-webhooks-spec.txt"
    quote: "The endpoint ID is chosen by the producer, must be unique per endpoint, must not change for the lifetime of the endpoint, and must not include a `.`. It is not sent with the webhook: the producer shares it with the consumer together with the public key when the endpoint is created, and the consumer uses the endpoint ID it was given when verifying. This is what ensures that a webhook signed for another endpoint fails verification."
link_types:
  - link_type: "supported-by"
    target_id: "raw-githubusercontent-com-standard-webhooks-standard"
superseded_by: "standard-webhooks-endpoint-id-v2"
---

## Statement

For v2a, Standard Webhooks says the producer chooses an endpoint ID that must be unique, must not change and must not include a full stop. It is not sent with the webhook; the consumer verifies with the ID the producer shared, so a webhook signed for another endpoint fails.

## Evidence

Quotes and captures are recorded in the evidence list of the frontmatter, one entry per ledger atom.
