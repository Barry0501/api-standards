---
id: "standard-webhooks-headers"
title: "Standard Webhooks sends three metadata headers: webhook-id, webhook-timestamp and webhook-"
object_type: "claim"
status: "deprecated"
statement: "Standard Webhooks sends three metadata headers: webhook-id, webhook-timestamp and webhook-signature."
claim_type: "FACT"
confidence: "HIGH"
atom_ids: ["n14"]
evidence:
  - atom: "n14"
    run: "api-gaps-261201"
    source: "raw-githubusercontent-com-standard-webhooks-standard"
    evidence_uri: "_evidence/api-gaps-261201/sources/standard-webhooks-spec.md"
    quote: "- `webhook-id`: the unique webhook identifier described in the sections above.\n- `webhook-timestamp`: integer unix timestamp (seconds since epoch).\n- `webhook-signature`: the signature(s) of this webhook."
link_types:
  - link_type: "supported-by"
    target_id: "raw-githubusercontent-com-standard-webhooks-standard"
superseded_by: "standard-webhooks-headers-r2"
---

## Statement

Standard Webhooks sends three metadata headers: webhook-id, webhook-timestamp and webhook-signature.

## Evidence

Quotes and captures are recorded in the evidence list of the frontmatter, one entry per ledger atom.
