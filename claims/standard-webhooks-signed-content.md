---
id: "standard-webhooks-signed-content"
title: "In Standard Webhooks the signed content joins message ID, timestamp and body with full sto"
object_type: "claim"
status: "deprecated"
statement: "In Standard Webhooks the signed content joins message ID, timestamp and body with full stops; asymmetric signatures also put the endpoint ID first."
claim_type: "FACT"
confidence: "HIGH"
atom_ids: ["p17"]
evidence:
  - atom: "p17"
    run: "api-gaps-261201b"
    source: "raw-githubusercontent-com-standard-webhooks-standard"
    evidence_uri: "_evidence/api-gaps-261201b/sources/standard-webhooks-spec.txt"
    quote: "To achieve this, the message's: ID, timestamp and body are concatenated (delimited by full-stops) and then signed.\nThe content to be signed is therefore:\n- Symmetric signatures: `msg_id.timestamp.payload`\n- Asymmetric signatures: `endpoint_id.msg_id.timestamp.payload` (more on the endpoint ID below)"
link_types:
  - link_type: "supported-by"
    target_id: "raw-githubusercontent-com-standard-webhooks-standard"
superseded_by: "standard-webhooks-signed-content-r3"
---

## Statement

In Standard Webhooks the signed content joins message ID, timestamp and body with full stops; asymmetric signatures also put the endpoint ID first.

## Evidence

Quotes and captures are recorded in the evidence list of the frontmatter, one entry per ledger atom.
