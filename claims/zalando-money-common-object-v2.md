---
id: "zalando-money-common-object-v2"
title: "Zalando says APIs MUST use its common Money object: a required amount of type number with "
object_type: "claim"
status: "active"
statement: "Zalando says APIs MUST use its common Money object: a required amount of type number with format decimal, holding major and minor units in one value, and a required ISO-4217 currency. Its text says decimal is not a standard OpenAPI format and that applications must be prepared to accept unlimited precision unless the API specification says otherwise."
claim_type: "FACT"
confidence: "HIGH"
atom_ids: ["b4-03", "b4-04", "r2-80"]
evidence:
  - atom: "b4-03"
    run: "api-design-261130"
    source: "opensource-zalando-com-restful-api-guidelines"
    evidence_uri: "_evidence/api-design-261130/sources/zalando-guidelines-r2.txt"
    quote: "MUST use the common money object\nUse the following common money structure:\nMoney:\ntype: object\nproperties:\namount:\ntype: number\ndescription: >\nThe amount describes unit and subunit of the currency in a single value,\nwhere the integer part (digits before the decimal point) is for the\nmajor unit and fractional part (digits after the decimal point) is for\nthe minor unit.\nformat: decimal\nexample: 99.95\ncurrency:\ntype: string\ndescription: 3 letter currency code as defined by ISO-4217\nformat: iso-4217\nexample: EUR\nrequired:\n- amount\n- currency"
  - atom: "b4-04"
    run: "api-design-261130"
    source: "opensource-zalando-com-restful-api-guidelines"
    evidence_uri: "_evidence/api-design-261130/sources/zalando-guidelines-r2.txt"
    quote: "Please be aware that some business cases (e.g. transactions in Bitcoin) call for a higher precision, so applications must be prepared to accept values with unlimited precision, unless explicitly stated otherwise in the API specification."
  - atom: "r2-80"
    run: "api-design-261130"
    source: "opensource-zalando-com-restful-api-guidelines"
    evidence_uri: "_evidence/api-design-261130/sources/zalando-guidelines-r2.txt"
    quote: "After discussing the pros and cons we’ve decided on \"decimal\" as our amount\nformat. It is not a standard OpenAPI format, but should help us to avoid parsing\nnumbers as float / doubles."
link_types:
  - link_type: "supported-by"
    target_id: "opensource-zalando-com-restful-api-guidelines"
---

## Statement

Zalando says APIs MUST use its common Money object: a required amount of type number with format decimal, holding major and minor units in one value, and a required ISO-4217 currency. Its text says decimal is not a standard OpenAPI format and that applications must be prepared to accept unlimited precision unless the API specification says otherwise.

## Evidence

Quotes and captures are recorded in the evidence list of the frontmatter, one entry per ledger atom.
