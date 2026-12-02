---
id: "standard-webhooks-constant-time"
title: "Standard Webhooks says to compare symmetric signatures with a constant-time function, othe"
object_type: "claim"
status: "active"
statement: "Standard Webhooks says to compare symmetric signatures with a constant-time function, otherwise consumers can be exposed to timing attacks."
claim_type: "FACT"
confidence: "HIGH"
atom_ids: ["p19", "b3-p19"]
evidence:
  - atom: "p19"
    run: "api-gaps-261201b"
    source: "raw-githubusercontent-com-standard-webhooks-standard"
    evidence_uri: "_evidence/api-gaps-261201b/sources/standard-webhooks-spec.txt"
    quote: "When verifying symmetric signatures, use a constant time comparison function to compare the calculated with the expected signature. Failing to do so can expose consumers to timing-attacks and turn them into signing oracles."
  - atom: "b3-p19"
    run: "api-design-261130"
    source: "raw-githubusercontent-com-standard-webhooks-standard"
    evidence_uri: "_evidence/api-design-261130/sources/standard-webhooks-spec.txt"
    quote: "When verifying symmetric signatures, use a constant time comparison function to compare the calculated with the expected signature. Failing to do so can expose consumers to timing-attacks and turn them into signing oracles."
link_types:
  - link_type: "supported-by"
    target_id: "raw-githubusercontent-com-standard-webhooks-standard"
---

## Statement

Standard Webhooks says to compare symmetric signatures with a constant-time function, otherwise consumers can be exposed to timing attacks.

## Evidence

Quotes and captures are recorded in the evidence list of the frontmatter, one entry per ledger atom.
