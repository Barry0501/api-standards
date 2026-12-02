---
id: "aip158-end-of-collection"
title: "An empty next_page_token is the only way an AIP-158 API tells the client that the collecti"
object_type: "claim"
status: "active"
statement: "An empty next_page_token is the only way an AIP-158 API tells the client that the collection has ended."
claim_type: "FACT"
confidence: "HIGH"
atom_ids: ["a6"]
evidence:
  - atom: "a6"
    run: "api-design-261130"
    source: "google-aip-dev-158"
    evidence_uri: "_evidence/api-design-261130/sources/aip-158.txt"
    quote: "If the end of the collection has been reached, the next_page_token field\nmust be empty. This is the only way to communicate\n\"end-of-collection\" to users."
link_types:
  - link_type: "supported-by"
    target_id: "google-aip-dev-158"
---

## Statement

An empty next_page_token is the only way an AIP-158 API tells the client that the collection has ended.

## Evidence

Quotes and captures are recorded in the evidence list of the frontmatter, one entry per ledger atom.
