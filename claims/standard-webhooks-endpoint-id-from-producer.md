---
id: "standard-webhooks-endpoint-id-from-producer"
title: "Standard Webhooks says that when verifying asymmetric signatures a consumer should use the"
object_type: "claim"
status: "active"
statement: "Standard Webhooks says that when verifying asymmetric signatures a consumer should use the endpoint ID the producer shared, never one taken from the request."
claim_type: "FACT"
confidence: "HIGH"
atom_ids: ["g-09"]
evidence:
  - atom: "g-09"
    run: "api-design-261130"
    source: "raw-githubusercontent-com-standard-webhooks-standard"
    evidence_uri: "_evidence/api-design-261130/sources/standard-webhooks-spec.txt"
    quote: "When verifying asymmetric signatures, use the endpoint ID the producer shared with you, never one taken from the request."
link_types:
  - link_type: "supported-by"
    target_id: "raw-githubusercontent-com-standard-webhooks-standard"
---

## Statement

Standard Webhooks says that when verifying asymmetric signatures a consumer should use the endpoint ID the producer shared, never one taken from the request.

## Evidence

Quotes and captures are recorded in the evidence list of the frontmatter, one entry per ledger atom.
