---
id: "zalando-248-page-object-items"
title: "Zalando rule 248 (SHOULD) puts the resources of the current page in an array field named i"
object_type: "claim"
status: "deprecated"
statement: "Zalando rule 248 (SHOULD) puts the resources of the current page in an array field named items, which may be replaced by a resource name."
claim_type: "FACT"
confidence: "HIGH"
atom_ids: ["r2-53"]
evidence:
  - atom: "r2-53"
    run: "api-design-261130"
    source: "opensource-zalando-com-restful-api-guidelines"
    evidence_uri: "_evidence/api-design-261130/sources/zalando-guidelines-r2.txt"
    quote: "Pagination responses should contain the following additional array field to\ntransport the page content:\nitems: array of resources, holding all the items of the current\npage (items may be replaced by a resource name)."
link_types:
  - link_type: "supported-by"
    target_id: "opensource-zalando-com-restful-api-guidelines"
superseded_by: "zalando-page-items-array"
---

## Statement

Zalando rule 248 (SHOULD) puts the resources of the current page in an array field named items, which may be replaced by a resource name.

## Evidence

Quotes and captures are recorded in the evidence list of the frontmatter, one entry per ledger atom.
