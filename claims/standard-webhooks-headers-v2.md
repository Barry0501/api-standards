---
id: "standard-webhooks-headers-v2"
title: "Standard Webhooks says webhook headers should be prefixed webhook- and named webhook-id, w"
object_type: "claim"
status: "active"
statement: "Standard Webhooks says webhook headers should be prefixed webhook- and named webhook-id, webhook-timestamp (integer Unix seconds) and webhook-signature, where the signature header is a space-delimited list of signatures, a list to support zero-downtime secret rotation."
claim_type: "FACT"
confidence: "HIGH"
atom_ids: ["g-10"]
evidence:
  - atom: "g-10"
    run: "api-design-261130"
    source: "raw-githubusercontent-com-standard-webhooks-standard"
    evidence_uri: "_evidence/api-design-261130/sources/standard-webhooks-spec.txt"
    quote: "All of the headers should be prefixed with `webhook-` and follow the exact naming as below.\nThe headers are:\n- `webhook-id`: the unique webhook identifier described in the sections above.\n- `webhook-timestamp`: integer unix timestamp (seconds since epoch).\n- `webhook-signature`: the signature(s) of this webhook.\nThe signature header is a space delimited list of signatures associated with this webhook. The reason it is a list, and not just one signature is to support zero downtime secret rotation."
link_types:
  - link_type: "supported-by"
    target_id: "raw-githubusercontent-com-standard-webhooks-standard"
---

## Statement

Standard Webhooks says webhook headers should be prefixed webhook- and named webhook-id, webhook-timestamp (integer Unix seconds) and webhook-signature, where the signature header is a space-delimited list of signatures, a list to support zero-downtime secret rotation.

## Evidence

Quotes and captures are recorded in the evidence list of the frontmatter, one entry per ledger atom.
