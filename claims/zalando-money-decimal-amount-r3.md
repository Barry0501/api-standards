---
id: "zalando-money-decimal-amount-r3"
title: "Zalando says APIs MUST use its common Money object: a required amount of type number with "
object_type: "claim"
status: "deprecated"
statement: "Zalando says APIs MUST use its common Money object: a required amount of type number with format decimal, holding major and minor units in one value, and a required ISO-4217 currency. The number of decimal places is not limited to the currency's minor unit: applications must be prepared to accept unlimited precision unless the API specification explicitly says otherwise."
claim_type: "FACT"
confidence: "HIGH"
atom_ids: ["q2", "q2b"]
evidence:
  - atom: "q2"
    run: "api-gaps-261201b"
    source: "opensource-zalando-com-restful-api-guidelines"
    evidence_uri: "_evidence/api-gaps-261201b/sources/zalando-guidelines.txt"
    quote: "MUST use the common money object\nUse the following common money structure:\nMoney:\ntype: object\nproperties:\namount:\ntype: number\ndescription: >\nThe amount describes unit and subunit of the currency in a single value,\nwhere the integer part (digits before the decimal point) is for the\nmajor unit and fractional part (digits after the decimal point) is for\nthe minor unit.\nformat: decimal\nexample: 99.95\ncurrency:\ntype: string\ndescription: 3 letter currency code as defined by ISO-4217\nformat: iso-4217\nexample: EUR\nrequired:\n- amount\n- currency"
  - atom: "q2b"
    run: "api-gaps-261201b"
    source: "opensource-zalando-com-restful-api-guidelines"
    evidence_uri: "_evidence/api-gaps-261201b/sources/zalando-guidelines.txt"
    quote: "Please be aware that some business cases (e.g. transactions in Bitcoin) call for a higher precision, so applications must be prepared to accept values with unlimited precision, unless explicitly stated otherwise in the API specification."
link_types:
  - link_type: "supported-by"
    target_id: "opensource-zalando-com-restful-api-guidelines"
superseded_by: "zalando-money-common-object-v2"
---

## Statement

Zalando says APIs MUST use its common Money object: a required amount of type number with format decimal, holding major and minor units in one value, and a required ISO-4217 currency. The number of decimal places is not limited to the currency's minor unit: applications must be prepared to accept unlimited precision unless the API specification explicitly says otherwise.

## Evidence

Quotes and captures are recorded in the evidence list of the frontmatter, one entry per ledger atom.
