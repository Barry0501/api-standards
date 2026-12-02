---
id: "jsonapi-delete-404-missing"
title: "JSON:API says a server SHOULD return 404 when a deletion request fails because the resourc"
object_type: "claim"
status: "active"
statement: "JSON:API says a server SHOULD return 404 when a deletion request fails because the resource does not exist."
claim_type: "FACT"
confidence: "HIGH"
atom_ids: ["r2-75"]
evidence:
  - atom: "r2-75"
    run: "api-design-261130"
    source: "jsonapi-org-format"
    evidence_uri: "_evidence/api-design-261130/sources/jsonapi-format.txt"
    quote: "A server SHOULD return a 404 Not Found status code if a deletion request fails\ndue to the resource not existing."
link_types:
  - link_type: "supported-by"
    target_id: "jsonapi-org-format"
---

## Statement

JSON:API says a server SHOULD return 404 when a deletion request fails because the resource does not exist.

## Evidence

Quotes and captures are recorded in the evidence list of the frontmatter, one entry per ledger atom.
