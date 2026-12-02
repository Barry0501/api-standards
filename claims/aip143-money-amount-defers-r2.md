---
id: "aip143-money-amount-defers-r2"
title: "For an amount of money in a currency, as opposed to the currency code itself, AIP-143 says"
object_type: "claim"
status: "active"
statement: "For an amount of money in a currency, as opposed to the currency code itself, AIP-143 says to use google.type.Money."
claim_type: "FACT"
confidence: "HIGH"
atom_ids: ["p6", "b3-p6"]
evidence:
  - atom: "p6"
    run: "api-gaps-261201b"
    source: "google-aip-dev-143"
    evidence_uri: "_evidence/api-gaps-261201b/sources/aip-143.txt"
    quote: "Note: For representing an amount of money in a particular currency, rather\nthan the currency code itself, use google.type.Money."
  - atom: "b3-p6"
    run: "api-design-261130"
    source: "google-aip-dev-143"
    evidence_uri: "_evidence/api-design-261130/sources/aip-143.txt"
    quote: "Note: For representing an amount of money in a particular currency, rather\nthan the currency code itself, use google.type.Money."
link_types:
  - link_type: "supported-by"
    target_id: "google-aip-dev-143"
---

## Statement

For an amount of money in a currency, as opposed to the currency code itself, AIP-143 says to use google.type.Money.

## Evidence

Quotes and captures are recorded in the evidence list of the frontmatter, one entry per ledger atom.
