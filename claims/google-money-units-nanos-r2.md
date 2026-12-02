---
id: "google-money-units-nanos-r2"
title: "google.type.Money has a string currency_code (ISO 4217), int64 units for whole units, and "
object_type: "claim"
status: "active"
statement: "google.type.Money has a string currency_code (ISO 4217), int64 units for whole units, and int32 nanos for billionths of a unit, from -999,999,999 to +999,999,999, with sign rules tied to the sign of units."
claim_type: "FACT"
confidence: "HIGH"
atom_ids: ["p7", "b3-p7"]
evidence:
  - atom: "p7"
    run: "api-gaps-261201b"
    source: "raw-githubusercontent-com-googleapis-googleapis"
    evidence_uri: "_evidence/api-gaps-261201b/sources/google-type-money.txt"
    quote: "message Money {\n// The three-letter currency code defined in ISO 4217.\nstring currency_code = 1;\n// The whole units of the amount.\n// For example if `currencyCode` is `\"USD\"`, then 1 unit is one US dollar.\nint64 units = 2;\n// Number of nano (10^-9) units of the amount.\n// The value must be between -999,999,999 and +999,999,999 inclusive.\n// If `units` is positive, `nanos` must be positive or zero.\n// If `units` is zero, `nanos` can be positive, zero, or negative.\n// If `units` is negative, `nanos` must be negative or zero.\n// For example $-1.75 is represented as `units`=-1 and `nanos`=-750,000,000.\nint32 nanos = 3;"
  - atom: "b3-p7"
    run: "api-design-261130"
    source: "raw-githubusercontent-com-googleapis-googleapis"
    evidence_uri: "_evidence/api-design-261130/sources/google-type-money.txt"
    quote: "message Money {\n// The three-letter currency code defined in ISO 4217.\nstring currency_code = 1;\n// The whole units of the amount.\n// For example if `currencyCode` is `\"USD\"`, then 1 unit is one US dollar.\nint64 units = 2;\n// Number of nano (10^-9) units of the amount.\n// The value must be between -999,999,999 and +999,999,999 inclusive.\n// If `units` is positive, `nanos` must be positive or zero.\n// If `units` is zero, `nanos` can be positive, zero, or negative.\n// If `units` is negative, `nanos` must be negative or zero.\n// For example $-1.75 is represented as `units`=-1 and `nanos`=-750,000,000.\nint32 nanos = 3;"
link_types:
  - link_type: "supported-by"
    target_id: "raw-githubusercontent-com-googleapis-googleapis"
---

## Statement

google.type.Money has a string currency_code (ISO 4217), int64 units for whole units, and int32 nanos for billionths of a unit, from -999,999,999 to +999,999,999, with sign rules tied to the sign of units.

## Evidence

Quotes and captures are recorded in the evidence list of the frontmatter, one entry per ledger atom.
