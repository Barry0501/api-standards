---
id: "rfc9110-201-primary-resource-identification"
title: "In RFC 9110, the primary resource created by a 201 response is identified by the Location "
object_type: "claim"
status: "deprecated"
statement: "In RFC 9110, the primary resource created by a 201 response is identified by the Location header field, or by the target URI when no Location is received."
claim_type: "FACT"
confidence: "HIGH"
atom_ids: ["r2-03"]
evidence:
  - atom: "r2-03"
    run: "api-design-261130"
    source: "www-rfc-editor-org-rfc-rfc9110-html"
    evidence_uri: "_evidence/api-design-261130/sources/rfc9110.txt"
    quote: "The primary resource created by the request is identified by either a\nLocation header field in the response or, if no\nLocation header field is received, by the target URI."
link_types:
  - link_type: "supported-by"
    target_id: "www-rfc-editor-org-rfc-rfc9110-html"
superseded_by: "rfc9110-201-primary-resource-of-request"
---

## Statement

In RFC 9110, the primary resource created by a 201 response is identified by the Location header field, or by the target URI when no Location is received.

## Evidence

Quotes and captures are recorded in the evidence list of the frontmatter, one entry per ledger atom.
