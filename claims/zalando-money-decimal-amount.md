---
id: "zalando-money-decimal-amount"
title: "Zalando requires a Money object whose amount is a single decimal number holding major and "
object_type: "claim"
status: "deprecated"
statement: "Zalando requires a Money object whose amount is a single decimal number holding major and minor units."
claim_type: "FACT"
confidence: "HIGH"
atom_ids: ["n8"]
evidence:
  - atom: "n8"
    run: "api-gaps-261201"
    source: "opensource-zalando-com-restful-api-guidelines"
    evidence_uri: "_evidence/api-gaps-261201/sources/zalando-guidelines.txt"
    quote: "The amount describes unit and subunit of the currency in a single value,\n        where the integer part (digits before the decimal point) is for the\n        major unit and fractional part (digits after the decimal point) is for\n        the minor unit."
link_types:
  - link_type: "supported-by"
    target_id: "opensource-zalando-com-restful-api-guidelines"
superseded_by: "zalando-money-decimal-amount-r2"
---

## Statement

Zalando requires a Money object whose amount is a single decimal number holding major and minor units.

## Evidence

Quotes and captures are recorded in the evidence list of the frontmatter, one entry per ledger atom.
