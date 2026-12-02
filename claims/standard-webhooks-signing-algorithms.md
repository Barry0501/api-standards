---
id: "standard-webhooks-signing-algorithms"
title: "Standard Webhooks says a symmetric signature is the HMAC-SHA256 of msg_id.timestamp.payloa"
object_type: "claim"
status: "deprecated"
statement: "Standard Webhooks says a symmetric signature is the HMAC-SHA256 of msg_id.timestamp.payload keyed with the base64-decoded part of the secret after whsec_, and that an asymmetric signature is made by hashing endpoint_id.msg_id.timestamp.payload with SHA-256 and signing the raw 32-byte hash (not a hex or base64 form) with standard (pure) ed25519."
claim_type: "FACT"
confidence: "HIGH"
atom_ids: ["g-06"]
evidence:
  - atom: "g-06"
    run: "api-design-261130"
    source: "raw-githubusercontent-com-standard-webhooks-standard"
    evidence_uri: "_evidence/api-design-261130/sources/standard-webhooks-spec.txt"
    quote: "The signature is the HMAC-SHA256 of the signed content, using the signing secret (the base64 decoded part after `whsec_`) as the key:\n```\nsignature = base64(HMAC-SHA256(key=secret, msg=\"msg_id.timestamp.payload\"))\n```\n##### Asymmetric signatures\nAsymmetric signing keys are often held by a KMS or an HSM, and are expensive (or impossible) to generate for every endpoint. Asymmetric key pairs can therefore be shared across endpoints. In fact, it's recommended to use just one key pair per environment of the product (e.g. one for production and one for staging), as it makes key management much easier, and works much better with KMSs and HSMs. To prevent a webhook sent to one endpoint from being replayed to another endpoint that trusts the same public key, the signed content includes the endpoint ID: a unique identifier of the endpoint the webhook is sent to.\nThe signed content is hashed with SHA-256, and the resulting hash (the raw 32 bytes, not a hex or base64 representation of them) is signed using standard (pure) ed25519:"
link_types:
  - link_type: "supported-by"
    target_id: "raw-githubusercontent-com-standard-webhooks-standard"
superseded_by: "standard-webhooks-signing-algorithms-v2"
---

## Statement

Standard Webhooks says a symmetric signature is the HMAC-SHA256 of msg_id.timestamp.payload keyed with the base64-decoded part of the secret after whsec_, and that an asymmetric signature is made by hashing endpoint_id.msg_id.timestamp.payload with SHA-256 and signing the raw 32-byte hash (not a hex or base64 form) with standard (pure) ed25519.

## Evidence

Quotes and captures are recorded in the evidence list of the frontmatter, one entry per ledger atom.
