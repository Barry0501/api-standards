---
id: "standard-webhooks-trusted-keys"
title: "Standard Webhooks says consumers should keep a trust list of public keys and signature sch"
object_type: "claim"
status: "active"
statement: "Standard Webhooks says consumers should keep a trust list of public keys and signature schemes, and not blindly trust signatures from untrusted keys, for example a key read from the request."
claim_type: "FACT"
confidence: "HIGH"
atom_ids: ["q9", "b3-q9"]
evidence:
  - atom: "q9"
    run: "api-gaps-261201b"
    source: "raw-githubusercontent-com-standard-webhooks-standard"
    evidence_uri: "_evidence/api-gaps-261201b/sources/standard-webhooks-spec.txt"
    quote: "Consumers should establish a trust list of public keys and signature schemes. Do not blindly trust signatures produced by untrusted public keys (e.g. by reading the public key from an additional header from the request payload)."
  - atom: "b3-q9"
    run: "api-design-261130"
    source: "raw-githubusercontent-com-standard-webhooks-standard"
    evidence_uri: "_evidence/api-design-261130/sources/standard-webhooks-spec.txt"
    quote: "Consumers should establish a trust list of public keys and signature schemes. Do not blindly trust signatures produced by untrusted public keys (e.g. by reading the public key from an additional header from the request payload)."
link_types:
  - link_type: "supported-by"
    target_id: "raw-githubusercontent-com-standard-webhooks-standard"
---

## Statement

Standard Webhooks says consumers should keep a trust list of public keys and signature schemes, and not blindly trust signatures from untrusted keys, for example a key read from the request.

## Evidence

Quotes and captures are recorded in the evidence list of the frontmatter, one entry per ledger atom.
