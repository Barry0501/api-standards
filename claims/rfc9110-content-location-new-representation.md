---
id: "rfc9110-content-location-new-representation"
title: "In a 2xx response to a state-changing request such as PUT or POST, a Content-Location equa"
object_type: "claim"
status: "active"
statement: "In a 2xx response to a state-changing request such as PUT or POST, a Content-Location equal to the target URI implies that the response contains the new representation of that resource."
claim_type: "FACT"
confidence: "HIGH"
atom_ids: ["r2-10"]
evidence:
  - atom: "r2-10"
    run: "api-design-261130"
    source: "www-rfc-editor-org-rfc-rfc9110-html"
    evidence_uri: "_evidence/api-design-261130/sources/rfc9110.txt"
    quote: "If Content-Location is included in a 2xx (Successful)\nresponse message and its value refers (after conversion to absolute form)\nto a URI that is the same as the target URI, then\nthe recipient MAY consider the content to be a current representation of\nthat resource at the time indicated by the message origination date.\nFor a GET (Section 9.3.1) or HEAD (Section 9.3.2) request,\nthis is the same as the default semantics when no Content-Location is\nprovided by the server.\nFor a state-changing request like PUT (Section 9.3.4) or\nPOST (Section 9.3.3), it implies that the server's response\ncontains the new representation of that resource,"
link_types:
  - link_type: "supported-by"
    target_id: "www-rfc-editor-org-rfc-rfc9110-html"
---

## Statement

In a 2xx response to a state-changing request such as PUT or POST, a Content-Location equal to the target URI implies that the response contains the new representation of that resource.

## Evidence

Quotes and captures are recorded in the evidence list of the frontmatter, one entry per ledger atom.
