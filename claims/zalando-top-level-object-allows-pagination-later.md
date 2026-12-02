---
id: "zalando-top-level-object-allows-pagination-later"
title: "Zalando says that returning a top-level JSON object makes it easy to extend a response, fo"
object_type: "claim"
status: "deprecated"
statement: "Zalando says that returning a top-level JSON object makes it easy to extend a response, for example by adding pagination later, without breaking backwards compatibility."
claim_type: "FACT"
confidence: "HIGH"
atom_ids: ["r3-08"]
evidence:
  - atom: "r3-08"
    run: "api-design-261130"
    source: "opensource-zalando-com-restful-api-guidelines"
    evidence_uri: "_evidence/api-design-261130/sources/zalando-guidelines-r2.txt"
    quote: "This allows you\nto easily extend your response and e.g. add pagination later, without breaking\nbackwards compatibility."
link_types:
  - link_type: "supported-by"
    target_id: "opensource-zalando-com-restful-api-guidelines"
superseded_by: "zalando-top-level-object-allows-pagination-later-v2"
---

## Statement

Zalando says that returning a top-level JSON object makes it easy to extend a response, for example by adding pagination later, without breaking backwards compatibility.

## Evidence

Quotes and captures are recorded in the evidence list of the frontmatter, one entry per ledger atom.
