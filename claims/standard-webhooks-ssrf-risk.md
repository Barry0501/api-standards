---
id: "standard-webhooks-ssrf-risk"
title: "Standard Webhooks describes SSRF as a particular risk because consumers can register any U"
object_type: "claim"
status: "deprecated"
statement: "Standard Webhooks describes SSRF as a particular risk because consumers can register any URL for the service to call."
claim_type: "FAILURE_MODE"
confidence: "HIGH"
atom_ids: ["n17"]
evidence:
  - atom: "n17"
    run: "api-gaps-261201"
    source: "raw-githubusercontent-com-standard-webhooks-standard"
    evidence_uri: "_evidence/api-gaps-261201/sources/standard-webhooks-spec.md"
    quote: "Webhooks implementations are especially vulnerable to SSRF as they let their consumers (customers) add any URLs they want"
link_types:
  - link_type: "supported-by"
    target_id: "raw-githubusercontent-com-standard-webhooks-standard"
superseded_by: "standard-webhooks-ssrf-risk-r2"
---

## Statement

Standard Webhooks describes SSRF as a particular risk because consumers can register any URL for the service to call.

## Evidence

Quotes and captures are recorded in the evidence list of the frontmatter, one entry per ledger atom.
