---
id: "standard-webhooks-v1a-deprecated"
title: "Standard Webhooks says earlier versions defined v1a, which signed the content without an e"
object_type: "claim"
status: "active"
statement: "Standard Webhooks says earlier versions defined v1a, which signed the content without an endpoint ID, and that v1a has been deprecated in favor of v2a."
claim_type: "FACT"
confidence: "HIGH"
atom_ids: ["g-07"]
evidence:
  - atom: "g-07"
    run: "api-design-261130"
    source: "raw-githubusercontent-com-standard-webhooks-standard"
    evidence_uri: "_evidence/api-design-261130/sources/standard-webhooks-spec.txt"
    quote: "Earlier versions of this specification defined `v1a`, which signed the content itself (without an endpoint ID) and required a unique key pair per endpoint. It has been deprecated in favor of `v2a`"
link_types:
  - link_type: "supported-by"
    target_id: "raw-githubusercontent-com-standard-webhooks-standard"
---

## Statement

Standard Webhooks says earlier versions defined v1a, which signed the content without an endpoint ID, and that v1a has been deprecated in favor of v2a.

## Evidence

Quotes and captures are recorded in the evidence list of the frontmatter, one entry per ledger atom.
