---
id: "zalando-money-no-float"
title: "Zalando warns that converting the amount to float or double can lose precision."
object_type: "claim"
status: "deprecated"
statement: "Zalando warns that converting the amount to float or double can lose precision."
claim_type: "FAILURE_MODE"
confidence: "HIGH"
atom_ids: ["n9"]
evidence:
  - atom: "n9"
    run: "api-gaps-261201"
    source: "opensource-zalando-com-restful-api-guidelines"
    evidence_uri: "_evidence/api-gaps-261201/sources/zalando-guidelines.txt"
    quote: "Make sure that you don’t convert the \"amount\" field to float /\ndouble types when implementing this interface in a specific language\nor when doing calculations. Otherwise, you might lose precision."
link_types:
  - link_type: "supported-by"
    target_id: "opensource-zalando-com-restful-api-guidelines"
superseded_by: "zalando-money-no-float-r2"
---

## Statement

Zalando warns that converting the amount to float or double can lose precision.

## Evidence

Quotes and captures are recorded in the evidence list of the frontmatter, one entry per ledger atom.
