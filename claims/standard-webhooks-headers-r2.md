---
id: "standard-webhooks-headers-r2"
title: "The Standard Webhooks specification says webhook metadata headers should be prefixed webho"
object_type: "claim"
status: "deprecated"
statement: "The Standard Webhooks specification says webhook metadata headers should be prefixed webhook- and named exactly: webhook-id, webhook-timestamp (integer Unix seconds) and webhook-signature."
claim_type: "FACT"
confidence: "HIGH"
atom_ids: ["p15", "b3-p15"]
evidence:
  - atom: "p15"
    run: "api-gaps-261201b"
    source: "raw-githubusercontent-com-standard-webhooks-standard"
    evidence_uri: "_evidence/api-gaps-261201b/sources/standard-webhooks-spec.txt"
    quote: "All of the headers should be prefixed with `webhook-` and follow the exact naming as below.\nThe headers are:\n- `webhook-id`: the unique webhook identifier described in the sections above.\n- `webhook-timestamp`: integer unix timestamp (seconds since epoch).\n- `webhook-signature`: the signature(s) of this webhook."
  - atom: "b3-p15"
    run: "api-design-261130"
    source: "raw-githubusercontent-com-standard-webhooks-standard"
    evidence_uri: "_evidence/api-design-261130/sources/standard-webhooks-spec.txt"
    quote: "All of the headers should be prefixed with `webhook-` and follow the exact naming as below.\nThe headers are:\n- `webhook-id`: the unique webhook identifier described in the sections above.\n- `webhook-timestamp`: integer unix timestamp (seconds since epoch).\n- `webhook-signature`: the signature(s) of this webhook."
link_types:
  - link_type: "supported-by"
    target_id: "raw-githubusercontent-com-standard-webhooks-standard"
superseded_by: "standard-webhooks-headers-v2"
---

## Statement

The Standard Webhooks specification says webhook metadata headers should be prefixed webhook- and named exactly: webhook-id, webhook-timestamp (integer Unix seconds) and webhook-signature.

## Evidence

Quotes and captures are recorded in the evidence list of the frontmatter, one entry per ledger atom.
