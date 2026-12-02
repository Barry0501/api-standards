---
id: "zalando-248-next-absent-last-page"
title: "In Zalando's pagination response object, next is a link or cursor to the next page and is "
object_type: "claim"
status: "active"
statement: "In Zalando's pagination response object, next is a link or cursor to the next page and is not provided on the last page."
claim_type: "FACT"
confidence: "HIGH"
atom_ids: ["r2-54"]
evidence:
  - atom: "r2-54"
    run: "api-design-261130"
    source: "opensource-zalando-com-restful-api-guidelines"
    evidence_uri: "_evidence/api-design-261130/sources/zalando-guidelines-r2.txt"
    quote: "next: the link or cursor pointing to the next page.\nIt is not provided, if it is the last page."
link_types:
  - link_type: "supported-by"
    target_id: "opensource-zalando-com-restful-api-guidelines"
---

## Statement

In Zalando's pagination response object, next is a link or cursor to the next page and is not provided on the last page.

## Evidence

Quotes and captures are recorded in the evidence list of the frontmatter, one entry per ledger atom.
