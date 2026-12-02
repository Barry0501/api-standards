---
id: "money-models-precision-inference-v2"
title: "Inference from two sources: Zalando's Money (a decimal amount, with unlimited precision ac"
object_type: "claim"
status: "active"
statement: "Inference from two sources: Zalando's Money (a decimal amount, with unlimited precision accepted by default) and google.type.Money (int64 units plus int32 nanos, billionths of a unit) are different wire models. A Zalando value with a non-zero fractional part beyond the ninth decimal place cannot be held exactly in google.type.Money, and its int64 units bound the whole-unit magnitude. The sources do not choose between them for this pack."
claim_type: "INFERENCE"
confidence: "HIGH"
atom_ids: ["b4-01", "b4-02"]
evidence:
  - atom: "b4-01"
    run: "api-design-261130"
    source: "opensource-zalando-com-restful-api-guidelines"
    evidence_uri: "_evidence/api-design-261130/sources/zalando-guidelines-r2.txt"
    quote: "Please be aware that some business cases (e.g. transactions in Bitcoin) call for a higher precision, so applications must be prepared to accept values with unlimited precision, unless explicitly stated otherwise in the API specification."
  - atom: "b4-02"
    run: "api-design-261130"
    source: "raw-githubusercontent-com-googleapis-googleapis"
    evidence_uri: "_evidence/api-design-261130/sources/google-type-money.txt"
    quote: "message Money {\n// The three-letter currency code defined in ISO 4217.\nstring currency_code = 1;\n// The whole units of the amount.\n// For example if `currencyCode` is `\"USD\"`, then 1 unit is one US dollar.\nint64 units = 2;\n// Number of nano (10^-9) units of the amount.\n// The value must be between -999,999,999 and +999,999,999 inclusive.\n// If `units` is positive, `nanos` must be positive or zero.\n// If `units` is zero, `nanos` can be positive, zero, or negative.\n// If `units` is negative, `nanos` must be negative or zero.\n// For example $-1.75 is represented as `units`=-1 and `nanos`=-750,000,000.\nint32 nanos = 3;"
link_types:
  - link_type: "supported-by"
    target_id: "opensource-zalando-com-restful-api-guidelines"
  - link_type: "supported-by"
    target_id: "raw-githubusercontent-com-googleapis-googleapis"
---

## Statement

Inference from two sources: Zalando's Money (a decimal amount, with unlimited precision accepted by default) and google.type.Money (int64 units plus int32 nanos, billionths of a unit) are different wire models. A Zalando value with a non-zero fractional part beyond the ninth decimal place cannot be held exactly in google.type.Money, and its int64 units bound the whole-unit magnitude. The sources do not choose between them for this pack.

## Evidence

Quotes and captures are recorded in the evidence list of the frontmatter, one entry per ledger atom.
