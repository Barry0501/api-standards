---
id: "standard-webhooks-signed-bytes"
title: "Standard Webhooks says the payload sent must be the same as the payload signed; parsing th"
object_type: "claim"
status: "deprecated"
statement: "Standard Webhooks says the payload sent must be the same as the payload signed; parsing the JSON body and serializing it again is a common cause of failed verification."
claim_type: "FAILURE_MODE"
confidence: "HIGH"
atom_ids: ["p18", "b3-p18"]
evidence:
  - atom: "p18"
    run: "api-gaps-261201b"
    source: "raw-githubusercontent-com-standard-webhooks-standard"
    evidence_uri: "_evidence/api-gaps-261201b/sources/standard-webhooks-spec.txt"
    quote: "it's important to make sure that the payload sent is the same as the payload signed. Cryptographic signatures are sensitive to even the smallest changes, and even a stray space can cause the signature to be invalid. This is a very common failure mode as many webhook consumers often accidentally parse the body as json, and then serialize it again, which can cause for failed verification due to minor changes in serialization of JSON (which is not necessarily the same across implementations, or even multiple invocations of the same implementation)."
  - atom: "b3-p18"
    run: "api-design-261130"
    source: "raw-githubusercontent-com-standard-webhooks-standard"
    evidence_uri: "_evidence/api-design-261130/sources/standard-webhooks-spec.txt"
    quote: "it's important to make sure that the payload sent is the same as the payload signed. Cryptographic signatures are sensitive to even the smallest changes, and even a stray space can cause the signature to be invalid. This is a very common failure mode as many webhook consumers often accidentally parse the body as json, and then serialize it again, which can cause for failed verification due to minor changes in serialization of JSON (which is not necessarily the same across implementations, or even multiple invocations of the same implementation)."
link_types:
  - link_type: "supported-by"
    target_id: "raw-githubusercontent-com-standard-webhooks-standard"
superseded_by: "standard-webhooks-signed-bytes-v2"
---

## Statement

Standard Webhooks says the payload sent must be the same as the payload signed; parsing the JSON body and serializing it again is a common cause of failed verification.

## Evidence

Quotes and captures are recorded in the evidence list of the frontmatter, one entry per ledger atom.
