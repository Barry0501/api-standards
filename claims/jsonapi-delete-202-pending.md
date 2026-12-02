---
id: "jsonapi-delete-202-pending"
title: "JSON:API requires 202 when a deletion request has been accepted for processing but is not "
object_type: "claim"
status: "active"
statement: "JSON:API requires 202 when a deletion request has been accepted for processing but is not complete when the server responds."
claim_type: "FACT"
confidence: "HIGH"
atom_ids: ["r2-74"]
evidence:
  - atom: "r2-74"
    run: "api-design-261130"
    source: "jsonapi-org-format"
    evidence_uri: "_evidence/api-design-261130/sources/jsonapi-format.txt"
    quote: "If a deletion request has been accepted for processing, but the processing has\nnot been completed by the time the server responds, the server MUST\nreturn a 202 Accepted status code."
link_types:
  - link_type: "supported-by"
    target_id: "jsonapi-org-format"
---

## Statement

JSON:API requires 202 when a deletion request has been accepted for processing but is not complete when the server responds.

## Evidence

Quotes and captures are recorded in the evidence list of the frontmatter, one entry per ledger atom.
