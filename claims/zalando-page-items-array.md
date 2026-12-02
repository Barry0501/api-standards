---
id: "zalando-page-items-array"
title: "Zalando says pagination responses should carry the resources of the current page in an arr"
object_type: "claim"
status: "active"
statement: "Zalando says pagination responses should carry the resources of the current page in an array field named items, which may be replaced by a resource name."
claim_type: "FACT"
confidence: "HIGH"
atom_ids: ["r3-12"]
evidence:
  - atom: "r3-12"
    run: "api-design-261130"
    source: "opensource-zalando-com-restful-api-guidelines"
    evidence_uri: "_evidence/api-design-261130/sources/zalando-guidelines-r2.txt"
    quote: "Pagination responses should contain the following additional array field to\ntransport the page content:\nitems: array of resources, holding all the items of the current\npage (items may be replaced by a resource name)."
link_types:
  - link_type: "supported-by"
    target_id: "opensource-zalando-com-restful-api-guidelines"
---

## Statement

Zalando says pagination responses should carry the resources of the current page in an array field named items, which may be replaced by a resource name.

## Evidence

Quotes and captures are recorded in the evidence list of the frontmatter, one entry per ledger atom.
