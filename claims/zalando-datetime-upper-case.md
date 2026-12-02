---
id: "zalando-datetime-upper-case"
title: "Zalando requires upper-case T and Z when generating time or date-time values."
object_type: "claim"
status: "deprecated"
statement: "Zalando requires upper-case T and Z when generating time or date-time values."
claim_type: "FACT"
confidence: "HIGH"
atom_ids: ["n10"]
evidence:
  - atom: "n10"
    run: "api-gaps-261201"
    source: "opensource-zalando-com-restful-api-guidelines"
    evidence_uri: "_evidence/api-gaps-261201/sources/zalando-guidelines.txt"
    quote: "APIs MUST use the upper-case T as a separator between date and time and\nupper-case Z at the end when generating time or date-time"
link_types:
  - link_type: "supported-by"
    target_id: "opensource-zalando-com-restful-api-guidelines"
superseded_by: "zalando-datetime-upper-case-r2"
---

## Statement

Zalando requires upper-case T and Z when generating time or date-time values.

## Evidence

Quotes and captures are recorded in the evidence list of the frontmatter, one entry per ledger atom.
