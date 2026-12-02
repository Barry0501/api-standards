---
id: "standard-webhooks-verify-authenticity-r2"
title: "Standard Webhooks says that because webhooks are HTTP requests from an unknown source, ver"
object_type: "claim"
status: "active"
statement: "Standard Webhooks says that because webhooks are HTTP requests from an unknown source, verifying their authenticity is a requirement for any secure webhook implementation."
claim_type: "FACT"
confidence: "HIGH"
atom_ids: ["p16", "b3-p16"]
evidence:
  - atom: "p16"
    run: "api-gaps-261201b"
    source: "raw-githubusercontent-com-standard-webhooks-standard"
    evidence_uri: "_evidence/api-gaps-261201b/sources/standard-webhooks-spec.txt"
    quote: "Webhooks are just HTTP requests from an unknown source, so verifying the authenticity of webhooks is a requirement for any secure webhook implementation."
  - atom: "b3-p16"
    run: "api-design-261130"
    source: "raw-githubusercontent-com-standard-webhooks-standard"
    evidence_uri: "_evidence/api-design-261130/sources/standard-webhooks-spec.txt"
    quote: "Webhooks are just HTTP requests from an unknown source, so verifying the authenticity of webhooks is a requirement for any secure webhook implementation."
link_types:
  - link_type: "supported-by"
    target_id: "raw-githubusercontent-com-standard-webhooks-standard"
---

## Statement

Standard Webhooks says that because webhooks are HTTP requests from an unknown source, verifying their authenticity is a requirement for any secure webhook implementation.

## Evidence

Quotes and captures are recorded in the evidence list of the frontmatter, one entry per ledger atom.
