---
id: "rfc9110-post-created-201-location"
title: "RFC 9110 says that when a successful POST creates one or more resources, the origin server"
object_type: "claim"
status: "deprecated"
statement: "RFC 9110 says that when a successful POST creates one or more resources, the origin server SHOULD send 201 (Created) with a Location header field identifying the primary resource created."
claim_type: "FACT"
confidence: "HIGH"
atom_ids: ["r2-01"]
evidence:
  - atom: "r2-01"
    run: "api-design-261130"
    source: "www-rfc-editor-org-rfc-rfc9110-html"
    evidence_uri: "_evidence/api-design-261130/sources/rfc9110.txt"
    quote: "If one or more resources has been created on the origin server as a result\nof successfully processing a POST request, the origin server SHOULD send\na 201 (Created) response containing a Location\nheader field"
link_types:
  - link_type: "supported-by"
    target_id: "www-rfc-editor-org-rfc-rfc9110-html"
superseded_by: "rfc9110-post-201-location-and-representation"
---

## Statement

RFC 9110 says that when a successful POST creates one or more resources, the origin server SHOULD send 201 (Created) with a Location header field identifying the primary resource created.

## Evidence

Quotes and captures are recorded in the evidence list of the frontmatter, one entry per ledger atom.
