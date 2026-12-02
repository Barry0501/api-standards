---
id: "standard-webhooks-signature-not-encryption"
title: "Standard Webhooks says signatures do not encrypt the payload, and that depending on the co"
object_type: "claim"
status: "active"
statement: "Standard Webhooks says signatures do not encrypt the payload, and that depending on the content it may be advisable to require HTTPS on all webhook endpoints."
claim_type: "FACT"
confidence: "HIGH"
atom_ids: ["q11", "b3-q11"]
evidence:
  - atom: "q11"
    run: "api-gaps-261201b"
    source: "raw-githubusercontent-com-standard-webhooks-standard"
    evidence_uri: "_evidence/api-gaps-261201b/sources/standard-webhooks-spec.txt"
    quote: "Depending on the content of the webhooks being sent, it may be advisable to ensure that all webhook endpoints are HTTPS. While the signature scheme above covers the authenticity and validity of the payloads (so they can't be tampered with), it doesn't encrypt the data, which means it may be possible to eavesdrop and view the content of the payloads."
  - atom: "b3-q11"
    run: "api-design-261130"
    source: "raw-githubusercontent-com-standard-webhooks-standard"
    evidence_uri: "_evidence/api-design-261130/sources/standard-webhooks-spec.txt"
    quote: "Depending on the content of the webhooks being sent, it may be advisable to ensure that all webhook endpoints are HTTPS. While the signature scheme above covers the authenticity and validity of the payloads (so they can't be tampered with), it doesn't encrypt the data, which means it may be possible to eavesdrop and view the content of the payloads."
link_types:
  - link_type: "supported-by"
    target_id: "raw-githubusercontent-com-standard-webhooks-standard"
---

## Statement

Standard Webhooks says signatures do not encrypt the payload, and that depending on the content it may be advisable to require HTTPS on all webhook endpoints.

## Evidence

Quotes and captures are recorded in the evidence list of the frontmatter, one entry per ledger atom.
