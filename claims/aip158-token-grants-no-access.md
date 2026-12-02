---
id: "aip158-token-grants-no-access"
title: "AIP-158 says page tokens must not provide authorization, and the request must be authorize"
object_type: "claim"
status: "active"
statement: "AIP-158 says page tokens must not provide authorization, and the request must be authorized like any other whether or not a token is present."
claim_type: "FACT"
confidence: "HIGH"
atom_ids: ["a9"]
evidence:
  - atom: "a9"
    run: "api-design-261130"
    source: "google-aip-dev-158"
    evidence_uri: "_evidence/api-design-261130/sources/aip-158.txt"
    quote: "They must not provide any form of\nauthorization to the underlying resources, and authorization must be\nperformed on the request as with any other regardless of the presence of a page\ntoken."
link_types:
  - link_type: "supported-by"
    target_id: "google-aip-dev-158"
---

## Statement

AIP-158 says page tokens must not provide authorization, and the request must be authorized like any other whether or not a token is present.

## Evidence

Quotes and captures are recorded in the evidence list of the frontmatter, one entry per ledger atom.
