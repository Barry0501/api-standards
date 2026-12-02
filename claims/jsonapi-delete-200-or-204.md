---
id: "jsonapi-delete-200-or-204"
title: "JSON:API requires a successful deletion to return either 200 with a response document or 2"
object_type: "claim"
status: "active"
statement: "JSON:API requires a successful deletion to return either 200 with a response document or 204 with none."
claim_type: "FACT"
confidence: "HIGH"
atom_ids: ["r2-39"]
evidence:
  - atom: "r2-39"
    run: "api-design-261130"
    source: "jsonapi-org-format"
    evidence_uri: "_evidence/api-design-261130/sources/jsonapi-format.txt"
    quote: "If a deletion request is successful, the server MUST return either a 200\nOK status code and response document (as described above) or a 204 No Content\nstatus code with no response document."
link_types:
  - link_type: "supported-by"
    target_id: "jsonapi-org-format"
---

## Statement

JSON:API requires a successful deletion to return either 200 with a response document or 204 with none.

## Evidence

Quotes and captures are recorded in the evidence list of the frontmatter, one entry per ledger atom.
