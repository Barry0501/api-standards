---
id: "zalando-top-level-object-required"
title: "Zalando requires a JSON object, not for example an array, as the top-level structure of a "
object_type: "claim"
status: "active"
statement: "Zalando requires a JSON object, not for example an array, as the top-level structure of a response body, to support future extensibility."
claim_type: "FACT"
confidence: "HIGH"
atom_ids: ["r3-10"]
evidence:
  - atom: "r3-10"
    run: "api-design-261130"
    source: "opensource-zalando-com-restful-api-guidelines"
    evidence_uri: "_evidence/api-design-261130/sources/zalando-guidelines-r2.txt"
    quote: "In a response body, you must always return a JSON object (and not e.g. an\narray) as a top level data structure to support future extensibility."
link_types:
  - link_type: "supported-by"
    target_id: "opensource-zalando-com-restful-api-guidelines"
---

## Statement

Zalando requires a JSON object, not for example an array, as the top-level structure of a response body, to support future extensibility.

## Evidence

Quotes and captures are recorded in the evidence list of the frontmatter, one entry per ledger atom.
