---
id: "currency-field-name-tension-inference"
title: "Inference from two sources: AIP-143 requires the currency field to be named currency_code,"
object_type: "claim"
status: "active"
statement: "Inference from two sources: AIP-143 requires the currency field to be named currency_code, while the required properties of Zalando's Money object name it currency. One field cannot follow both rules."
claim_type: "INFERENCE"
confidence: "MEDIUM"
atom_ids: ["q5", "q5b", "b3-q5", "b3-q5b"]
evidence:
  - atom: "q5"
    run: "api-gaps-261201b"
    source: "google-aip-dev-143"
    evidence_uri: "_evidence/api-gaps-261201b/sources/aip-143.txt"
    quote: "Fields representing currency must use ISO-4217 currency codes,\nsuch as USD or CHF, and the field must be called currency_code."
  - atom: "q5b"
    run: "api-gaps-261201b"
    source: "opensource-zalando-com-restful-api-guidelines"
    evidence_uri: "_evidence/api-gaps-261201b/sources/zalando-guidelines.txt"
    quote: "currency:\ntype: string\ndescription: 3 letter currency code as defined by ISO-4217\nformat: iso-4217\nexample: EUR\nrequired:\n- amount\n- currency"
  - atom: "b3-q5"
    run: "api-design-261130"
    source: "google-aip-dev-143"
    evidence_uri: "_evidence/api-design-261130/sources/aip-143.txt"
    quote: "Fields representing currency must use ISO-4217 currency codes,\nsuch as USD or CHF, and the field must be called currency_code."
  - atom: "b3-q5b"
    run: "api-design-261130"
    source: "opensource-zalando-com-restful-api-guidelines"
    evidence_uri: "_evidence/api-design-261130/sources/zalando-guidelines-r2.txt"
    quote: "currency:\ntype: string\ndescription: 3 letter currency code as defined by ISO-4217\nformat: iso-4217\nexample: EUR\nrequired:\n- amount\n- currency"
link_types:
  - link_type: "supported-by"
    target_id: "google-aip-dev-143"
  - link_type: "supported-by"
    target_id: "opensource-zalando-com-restful-api-guidelines"
---

## Statement

Inference from two sources: AIP-143 requires the currency field to be named currency_code, while the required properties of Zalando's Money object name it currency. One field cannot follow both rules.

## Evidence

Quotes and captures are recorded in the evidence list of the frontmatter, one entry per ledger atom.
