---
id: "zalando-110-no-top-level-maps"
title: "Zalando rule 110 also forbids maps as top-level response structures because they cannot be"
object_type: "claim"
status: "deprecated"
statement: "Zalando rule 110 also forbids maps as top-level response structures because they cannot be extended compatibly."
claim_type: "FACT"
confidence: "HIGH"
atom_ids: ["r2-51"]
evidence:
  - atom: "r2-51"
    run: "api-design-261130"
    source: "opensource-zalando-com-restful-api-guidelines"
    evidence_uri: "_evidence/api-design-261130/sources/zalando-guidelines-r2.txt"
    quote: "Maps (see SHOULD define maps using additionalProperties), even though technically objects, are also forbidden as top\nlevel data structures, since they don’t support compatible, future extensions."
link_types:
  - link_type: "supported-by"
    target_id: "opensource-zalando-com-restful-api-guidelines"
superseded_by: "zalando-top-level-no-maps"
---

## Statement

Zalando rule 110 also forbids maps as top-level response structures because they cannot be extended compatibly.

## Evidence

Quotes and captures are recorded in the evidence list of the frontmatter, one entry per ledger atom.
