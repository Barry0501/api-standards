---
id: "rfc9110-content-location-201-matches-location"
title: "In a 201 response to a state-changing method, a Content-Location identical to Location ind"
object_type: "claim"
status: "active"
statement: "In a 201 response to a state-changing method, a Content-Location identical to Location indicates that the content is a current representation of the new resource."
claim_type: "FACT"
confidence: "HIGH"
atom_ids: ["r2-11"]
evidence:
  - atom: "r2-11"
    run: "api-design-261130"
    source: "www-rfc-editor-org-rfc-rfc9110-html"
    evidence_uri: "_evidence/api-design-261130/sources/rfc9110.txt"
    quote: "For a 201 (Created) response to a state-changing method,\na Content-Location field value that is identical to the\nLocation field value indicates that this content is a\ncurrent representation of the newly created resource."
link_types:
  - link_type: "supported-by"
    target_id: "www-rfc-editor-org-rfc-rfc9110-html"
---

## Statement

In a 201 response to a state-changing method, a Content-Location identical to Location indicates that the content is a current representation of the new resource.

## Evidence

Quotes and captures are recorded in the evidence list of the frontmatter, one entry per ledger atom.
