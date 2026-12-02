---
id: "standard-webhooks-signed-bytes-v2"
title: "Standard Webhooks says it is OK and recommended to minimize the JSON body, but important t"
object_type: "claim"
status: "active"
statement: "Standard Webhooks says it is OK and recommended to minimize the JSON body, but important that the payload sent is the same as the payload signed."
claim_type: "FACT"
confidence: "HIGH"
atom_ids: ["g-11", "g-26"]
evidence:
  - atom: "g-11"
    run: "api-design-261130"
    source: "raw-githubusercontent-com-standard-webhooks-standard"
    evidence_uri: "_evidence/api-design-261130/sources/standard-webhooks-spec.txt"
    quote: "Note: while it's OK (and recommended) to minimize the JSON body when serialized for sending, it's important to make sure that the payload sent is the same as the payload signed."
  - atom: "g-26"
    run: "api-design-261130"
    source: "raw-githubusercontent-com-standard-webhooks-standard"
    evidence_uri: "_evidence/api-design-261130/sources/standard-webhooks-spec.txt"
    quote: "This is a very common failure mode as many webhook consumers often accidentally parse the body as json, and then serialize it again, which can cause for failed verification"
link_types:
  - link_type: "supported-by"
    target_id: "raw-githubusercontent-com-standard-webhooks-standard"
---

## Statement

Standard Webhooks says it is OK and recommended to minimize the JSON body, but important that the payload sent is the same as the payload signed.

## Evidence

Quotes and captures are recorded in the evidence list of the frontmatter, one entry per ledger atom.
