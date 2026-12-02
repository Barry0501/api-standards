---
id: "standard-webhooks-timestamp-tolerance"
title: "Standard Webhooks says consumers should verify that webhook-timestamp is within an allowed"
object_type: "claim"
status: "deprecated"
statement: "Standard Webhooks says consumers should verify that webhook-timestamp is within an allowed tolerance, to prevent replay attacks."
claim_type: "FACT"
confidence: "HIGH"
atom_ids: ["n16"]
evidence:
  - atom: "n16"
    run: "api-gaps-261201"
    source: "raw-githubusercontent-com-standard-webhooks-standard"
    evidence_uri: "_evidence/api-gaps-261201/sources/standard-webhooks-spec.md"
    quote: "Make sure to verify the `webhook-timestamp` header has a timestamp that is within some allowable tolerance of the current timestamp to prevent replay attacks."
link_types:
  - link_type: "supported-by"
    target_id: "raw-githubusercontent-com-standard-webhooks-standard"
superseded_by: "standard-webhooks-timestamp-tolerance-r2"
---

## Statement

Standard Webhooks says consumers should verify that webhook-timestamp is within an allowed tolerance, to prevent replay attacks.

## Evidence

Quotes and captures are recorded in the evidence list of the frontmatter, one entry per ledger atom.
