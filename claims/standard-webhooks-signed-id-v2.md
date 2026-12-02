---
id: "standard-webhooks-signed-id-v2"
title: "Standard Webhooks says it is important that the message ID and the timestamp not be user c"
object_type: "claim"
status: "active"
statement: "Standard Webhooks says it is important that the message ID and the timestamp not be user controlled, or at the very least not be allowed to include a full stop, to prevent certain attacks."
claim_type: "FACT"
confidence: "HIGH"
atom_ids: ["g-12"]
evidence:
  - atom: "g-12"
    run: "api-design-261130"
    source: "raw-githubusercontent-com-standard-webhooks-standard"
    evidence_uri: "_evidence/api-design-261130/sources/standard-webhooks-spec.txt"
    quote: "It's important that both the message id and the timestamp not be user controlled, or at the very least not be allowed to include any `.` to prevent certain attacks."
link_types:
  - link_type: "supported-by"
    target_id: "raw-githubusercontent-com-standard-webhooks-standard"
---

## Statement

Standard Webhooks says it is important that the message ID and the timestamp not be user controlled, or at the very least not be allowed to include a full stop, to prevent certain attacks.

## Evidence

Quotes and captures are recorded in the evidence list of the frontmatter, one entry per ledger atom.
