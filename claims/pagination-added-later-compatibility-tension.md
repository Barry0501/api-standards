---
id: "pagination-added-later-compatibility-tension"
title: "Zalando says a top-level object lets you add pagination later without breaking backwards c"
object_type: "claim"
status: "deprecated"
statement: "Zalando says a top-level object lets you add pagination later without breaking backwards compatibility, which is in tension with AIP-158's statement that adding pagination to an existing method is backwards-incompatible."
claim_type: "CONTRADICTION"
confidence: "HIGH"
atom_ids: ["r2-52"]
evidence:
  - atom: "r2-52"
    run: "api-design-261130"
    source: "opensource-zalando-com-restful-api-guidelines"
    evidence_uri: "_evidence/api-design-261130/sources/zalando-guidelines-r2.txt"
    quote: "This allows you\nto easily extend your response and e.g. add pagination later, without breaking\nbackwards compatibility."
link_types:
  - link_type: "supported-by"
    target_id: "opensource-zalando-com-restful-api-guidelines"
  - link_type: "contradicts"
    target_id: "aip158-rpc-paginate-from-start"
resolution: "Both stand; they judge different things. Zalando speaks about response shape: a top-level object can gain attributes. AIP-158 speaks about RPC behaviour: an unchanged client starts receiving only part of the collection. The pack does not treat a top-level object as making later pagination safe."
superseded_by: "zalando-top-level-object-allows-pagination-later"
---

## Statement

Zalando says a top-level object lets you add pagination later without breaking backwards compatibility, which is in tension with AIP-158's statement that adding pagination to an existing method is backwards-incompatible.

## Evidence

Quotes and captures are recorded in the evidence list of the frontmatter, one entry per ledger atom.
