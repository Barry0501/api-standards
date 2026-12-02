---
id: "zalando-110-top-level-object"
title: "Zalando rule 110 requires a JSON object, not for example an array, as the top-level struct"
object_type: "claim"
status: "deprecated"
statement: "Zalando rule 110 requires a JSON object, not for example an array, as the top-level structure of a response body, to support future extension."
claim_type: "FACT"
confidence: "HIGH"
atom_ids: ["r2-50"]
evidence:
  - atom: "r2-50"
    run: "api-design-261130"
    source: "opensource-zalando-com-restful-api-guidelines"
    evidence_uri: "_evidence/api-design-261130/sources/zalando-guidelines-r2.txt"
    quote: "In a response body, you must always return a JSON object (and not e.g. an\narray) as a top level data structure to support future extensibility."
link_types:
  - link_type: "supported-by"
    target_id: "opensource-zalando-com-restful-api-guidelines"
superseded_by: "zalando-top-level-object-required"
---

## Statement

Zalando rule 110 requires a JSON object, not for example an array, as the top-level structure of a response body, to support future extension.

## Evidence

Quotes and captures are recorded in the evidence list of the frontmatter, one entry per ledger atom.
