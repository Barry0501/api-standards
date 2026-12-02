---
id: "standard-webhooks-signed-id-no-full-stop"
title: "Standard Webhooks says the message ID and timestamp should not be user controlled, or at t"
object_type: "claim"
status: "deprecated"
statement: "Standard Webhooks says the message ID and timestamp should not be user controlled, or at the very least must not be allowed to include a full stop, to prevent certain attacks."
claim_type: "FACT"
confidence: "HIGH"
atom_ids: ["q8", "b3-q8"]
evidence:
  - atom: "q8"
    run: "api-gaps-261201b"
    source: "raw-githubusercontent-com-standard-webhooks-standard"
    evidence_uri: "_evidence/api-gaps-261201b/sources/standard-webhooks-spec.txt"
    quote: "It's important that both the message id and the timestamp not be user controlled, or at the very least not be allowed to include any `.` to prevent certain attacks."
  - atom: "b3-q8"
    run: "api-design-261130"
    source: "raw-githubusercontent-com-standard-webhooks-standard"
    evidence_uri: "_evidence/api-design-261130/sources/standard-webhooks-spec.txt"
    quote: "It's important that both the message id and the timestamp not be user controlled, or at the very least not be allowed to include any `.` to prevent certain attacks."
link_types:
  - link_type: "supported-by"
    target_id: "raw-githubusercontent-com-standard-webhooks-standard"
superseded_by: "standard-webhooks-signed-id-v2"
---

## Statement

Standard Webhooks says the message ID and timestamp should not be user controlled, or at the very least must not be allowed to include a full stop, to prevent certain attacks.

## Evidence

Quotes and captures are recorded in the evidence list of the frontmatter, one entry per ledger atom.
