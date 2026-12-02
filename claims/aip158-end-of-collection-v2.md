---
id: "aip158-end-of-collection-v2"
title: "AIP-158 says that when the end of the collection has been reached the next_page_token fiel"
object_type: "claim"
status: "active"
statement: "AIP-158 says that when the end of the collection has been reached the next_page_token field must be empty, and that if the end has not been reached, or the API cannot determine this in time, the API must provide a next_page_token."
claim_type: "FACT"
confidence: "HIGH"
atom_ids: ["g-23"]
evidence:
  - atom: "g-23"
    run: "api-design-261130"
    source: "google-aip-dev-158"
    evidence_uri: "_evidence/api-design-261130/sources/aip-158.txt"
    quote: "If the end of the collection has been reached, the next_page_token field\nmust be empty. This is the only way to communicate\n\"end-of-collection\" to users.\nIf the end of the collection has not been reached (or if the API can not\ndetermine in time), the API must provide a next_page_token."
link_types:
  - link_type: "supported-by"
    target_id: "google-aip-dev-158"
---

## Statement

AIP-158 says that when the end of the collection has been reached the next_page_token field must be empty, and that if the end has not been reached, or the API cannot determine this in time, the API must provide a next_page_token.

## Evidence

Quotes and captures are recorded in the evidence list of the frontmatter, one entry per ledger atom.
