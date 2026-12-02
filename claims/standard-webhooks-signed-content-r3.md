---
id: "standard-webhooks-signed-content-r3"
title: "In Standard Webhooks, symmetric signatures sign message ID, timestamp and body joined by f"
object_type: "claim"
status: "deprecated"
statement: "In Standard Webhooks, symmetric signatures sign message ID, timestamp and body joined by full stops. The current asymmetric scheme, v2a, also puts the endpoint ID first, and signs the raw SHA-256 hash of that content with ed25519. The earlier v1a scheme, without an endpoint ID, is deprecated."
claim_type: "FACT"
confidence: "HIGH"
atom_ids: ["q6", "q6b", "q6c", "b3-q6", "b3-q6b", "b3-q6c"]
evidence:
  - atom: "q6"
    run: "api-gaps-261201b"
    source: "raw-githubusercontent-com-standard-webhooks-standard"
    evidence_uri: "_evidence/api-gaps-261201b/sources/standard-webhooks-spec.txt"
    quote: "To achieve this, the message's: ID, timestamp and body are concatenated (delimited by full-stops) and then signed.\nThe content to be signed is therefore:\n- Symmetric signatures: `msg_id.timestamp.payload`\n- Asymmetric signatures: `endpoint_id.msg_id.timestamp.payload` (more on the endpoint ID below)"
  - atom: "q6b"
    run: "api-gaps-261201b"
    source: "raw-githubusercontent-com-standard-webhooks-standard"
    evidence_uri: "_evidence/api-gaps-261201b/sources/standard-webhooks-spec.txt"
    quote: "The signed content is hashed with SHA-256, and the resulting hash (the raw 32 bytes, not a hex or base64 representation of them) is signed using standard (pure) ed25519:"
  - atom: "q6c"
    run: "api-gaps-261201b"
    source: "raw-githubusercontent-com-standard-webhooks-standard"
    evidence_uri: "_evidence/api-gaps-261201b/sources/standard-webhooks-spec.txt"
    quote: "Earlier versions of this specification defined `v1a`, which signed the content itself (without an endpoint ID) and required a unique key pair per endpoint. It has been deprecated in favor of `v2a`, which works with KMS and HSM signers, and lets a single key pair serve all endpoints, making key management and operations much simpler. Producers should send `v2a` instead."
  - atom: "b3-q6"
    run: "api-design-261130"
    source: "raw-githubusercontent-com-standard-webhooks-standard"
    evidence_uri: "_evidence/api-design-261130/sources/standard-webhooks-spec.txt"
    quote: "To achieve this, the message's: ID, timestamp and body are concatenated (delimited by full-stops) and then signed.\nThe content to be signed is therefore:\n- Symmetric signatures: `msg_id.timestamp.payload`\n- Asymmetric signatures: `endpoint_id.msg_id.timestamp.payload` (more on the endpoint ID below)"
  - atom: "b3-q6b"
    run: "api-design-261130"
    source: "raw-githubusercontent-com-standard-webhooks-standard"
    evidence_uri: "_evidence/api-design-261130/sources/standard-webhooks-spec.txt"
    quote: "The signed content is hashed with SHA-256, and the resulting hash (the raw 32 bytes, not a hex or base64 representation of them) is signed using standard (pure) ed25519:"
  - atom: "b3-q6c"
    run: "api-design-261130"
    source: "raw-githubusercontent-com-standard-webhooks-standard"
    evidence_uri: "_evidence/api-design-261130/sources/standard-webhooks-spec.txt"
    quote: "Earlier versions of this specification defined `v1a`, which signed the content itself (without an endpoint ID) and required a unique key pair per endpoint. It has been deprecated in favor of `v2a`, which works with KMS and HSM signers, and lets a single key pair serve all endpoints, making key management and operations much simpler. Producers should send `v2a` instead."
link_types:
  - link_type: "supported-by"
    target_id: "raw-githubusercontent-com-standard-webhooks-standard"
superseded_by: "standard-webhooks-signing-algorithms"
---

## Statement

In Standard Webhooks, symmetric signatures sign message ID, timestamp and body joined by full stops. The current asymmetric scheme, v2a, also puts the endpoint ID first, and signs the raw SHA-256 hash of that content with ed25519. The earlier v1a scheme, without an endpoint ID, is deprecated.

## Evidence

Quotes and captures are recorded in the evidence list of the frontmatter, one entry per ledger atom.
