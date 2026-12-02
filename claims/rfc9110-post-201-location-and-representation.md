---
id: "rfc9110-post-201-location-and-representation"
title: "RFC 9110 says that when a successful POST creates resources, the origin server SHOULD send"
object_type: "claim"
status: "active"
statement: "RFC 9110 says that when a successful POST creates resources, the origin server SHOULD send 201 (Created) with a Location header field identifying the primary resource created and a representation that describes the status of the request while referring to the new resource(s)."
claim_type: "FACT"
confidence: "HIGH"
atom_ids: ["r3-01"]
evidence:
  - atom: "r3-01"
    run: "api-design-261130"
    source: "www-rfc-editor-org-rfc-rfc9110-html"
    evidence_uri: "_evidence/api-design-261130/sources/rfc9110.txt"
    quote: "If one or more resources has been created on the origin server as a result\nof successfully processing a POST request, the origin server SHOULD send\na 201 (Created) response containing a Location\nheader field that provides an identifier for the primary resource created\n(Section 10.2.2) and a representation that describes the\nstatus of the request while referring to the new resource(s)."
link_types:
  - link_type: "supported-by"
    target_id: "www-rfc-editor-org-rfc-rfc9110-html"
---

## Statement

RFC 9110 says that when a successful POST creates resources, the origin server SHOULD send 201 (Created) with a Location header field identifying the primary resource created and a representation that describes the status of the request while referring to the new resource(s).

## Evidence

Quotes and captures are recorded in the evidence list of the frontmatter, one entry per ledger atom.
