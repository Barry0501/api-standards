---
id: "zalando-money-no-float-r2"
title: "Zalando warns not to convert the money amount to float or double when implementing or calc"
object_type: "claim"
status: "active"
statement: "Zalando warns not to convert the money amount to float or double when implementing or calculating, because precision can be lost."
claim_type: "FAILURE_MODE"
confidence: "HIGH"
atom_ids: ["p9", "b3-p9"]
evidence:
  - atom: "p9"
    run: "api-gaps-261201b"
    source: "opensource-zalando-com-restful-api-guidelines"
    evidence_uri: "_evidence/api-gaps-261201b/sources/zalando-guidelines.txt"
    quote: "Make sure that you don’t convert the \"amount\" field to float /\ndouble types when implementing this interface in a specific language\nor when doing calculations. Otherwise, you might lose precision."
  - atom: "b3-p9"
    run: "api-design-261130"
    source: "opensource-zalando-com-restful-api-guidelines"
    evidence_uri: "_evidence/api-design-261130/sources/zalando-guidelines-r2.txt"
    quote: "Make sure that you don’t convert the \"amount\" field to float /\ndouble types when implementing this interface in a specific language\nor when doing calculations. Otherwise, you might lose precision."
link_types:
  - link_type: "supported-by"
    target_id: "opensource-zalando-com-restful-api-guidelines"
---

## Statement

Zalando warns not to convert the money amount to float or double when implementing or calculating, because precision can be lost.

## Evidence

Quotes and captures are recorded in the evidence list of the frontmatter, one entry per ledger atom.
