---
id: "zalando-top-level-no-maps"
title: "Zalando also forbids maps as top-level structures of a response body, because they do not "
object_type: "claim"
status: "active"
statement: "Zalando also forbids maps as top-level structures of a response body, because they do not support compatible future extension."
claim_type: "FACT"
confidence: "HIGH"
atom_ids: ["r3-11"]
evidence:
  - atom: "r3-11"
    run: "api-design-261130"
    source: "opensource-zalando-com-restful-api-guidelines"
    evidence_uri: "_evidence/api-design-261130/sources/zalando-guidelines-r2.txt"
    quote: "Maps (see SHOULD define maps using additionalProperties), even though technically objects, are also forbidden as top\nlevel data structures, since they don’t support compatible, future extensions."
link_types:
  - link_type: "supported-by"
    target_id: "opensource-zalando-com-restful-api-guidelines"
---

## Statement

Zalando also forbids maps as top-level structures of a response body, because they do not support compatible future extension.

## Evidence

Quotes and captures are recorded in the evidence list of the frontmatter, one entry per ledger atom.
