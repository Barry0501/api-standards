---
id: "zalando-top-level-object-allows-pagination-later-v2"
title: "Zalando says JSON objects support compatible extension by additional attributes, so a top-"
object_type: "claim"
status: "active"
statement: "Zalando says JSON objects support compatible extension by additional attributes, so a top-level object makes it easy to extend a response, for example by adding pagination later, without breaking backwards compatibility."
claim_type: "FACT"
confidence: "HIGH"
atom_ids: ["d-07"]
evidence:
  - atom: "d-07"
    run: "api-design-261130"
    source: "opensource-zalando-com-restful-api-guidelines"
    evidence_uri: "_evidence/api-design-261130/sources/zalando-guidelines-r2.txt"
    quote: "JSON\nobjects support compatible extension by additional attributes. This allows you\nto easily extend your response and e.g. add pagination later, without breaking\nbackwards compatibility."
link_types:
  - link_type: "supported-by"
    target_id: "opensource-zalando-com-restful-api-guidelines"
---

## Statement

Zalando says JSON objects support compatible extension by additional attributes, so a top-level object makes it easy to extend a response, for example by adding pagination later, without breaking backwards compatibility.

## Evidence

Quotes and captures are recorded in the evidence list of the frontmatter, one entry per ledger atom.
