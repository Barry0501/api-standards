---
id: "aip143-money-amount-defers"
title: "For an amount of money, AIP-143 says to use google.type.Money; it does not itself define h"
object_type: "claim"
status: "deprecated"
statement: "For an amount of money, AIP-143 says to use google.type.Money; it does not itself define how the amount is represented."
claim_type: "FACT"
confidence: "HIGH"
atom_ids: ["n6"]
evidence:
  - atom: "n6"
    run: "api-gaps-261201"
    source: "google-aip-dev-143"
    evidence_uri: "_evidence/api-gaps-261201/sources/aip-143.txt"
    quote: "Note: For representing an amount of money in a particular currency, rather\nthan the currency code itself, use google.type.Money."
link_types:
  - link_type: "supported-by"
    target_id: "google-aip-dev-143"
superseded_by: "aip143-money-amount-defers-r2"
---

## Statement

For an amount of money, AIP-143 says to use google.type.Money; it does not itself define how the amount is represented.

## Evidence

Quotes and captures are recorded in the evidence list of the frontmatter, one entry per ledger atom.
