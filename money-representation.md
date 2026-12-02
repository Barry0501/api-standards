---
id: "money-representation"
title: "Money in an API: three published models"
object_type: "guide"
domain: "api-design"
description: "How AIP-143, google.type.Money and Zalando's Money object represent currency and amounts, and where they cannot be mixed."
when:
  - "Choosing how an API represents money"
trust_tier: "draft"
version: "1.0.0"
source_attribution:
  - uri: "_evidence/api-design-261130/sources/aip-143.txt"
    sha256: "7848c43efc6339acf5dc1805aeea45194b4c14d3a2fcbf91874991082028c300"
  - uri: "_evidence/api-design-261130/sources/google-type-money.txt"
    sha256: "1f4b4723dda96e9d17434f44e47781d02f6782b22a4863570f9597a1961cfc55"
  - uri: "_evidence/api-design-261130/sources/zalando-guidelines-r2.txt"
    sha256: "7f9b86638c0bbe1ba0c05cd3901a56e94f03cf896bb6dec09b01b2a25787f364"
link_types:
  - link_type: "cites"
    target_id: "aip143-currency-code-r2"
  - link_type: "cites"
    target_id: "currency-field-name-tension-inference"
  - link_type: "cites"
    target_id: "aip143-money-amount-defers-r2"
  - link_type: "cites"
    target_id: "google-money-units-nanos-r2"
  - link_type: "cites"
    target_id: "zalando-money-common-object-v2"
  - link_type: "cites"
    target_id: "zalando-guidelines-scope-v2"
  - link_type: "cites"
    target_id: "zalando-money-no-float-r2"
  - link_type: "cites"
    target_id: "money-models-precision-inference-v2"
---

## Purpose

Collect what frozen sources say about currency codes and money amounts.

## When to Use / When NOT

Use it when choosing a money representation. It does not choose one: the sources describe different wire models.

## Source Editions

Pages were frozen on 2026-12-01 or 2026-12-02 (UTC) unless a row says otherwise. Claims first made in earlier runs were re-checked against the new captures.

Rows in this table record page and capture metadata (versions, dates, commits, errata counts); they are not claims.

| Source | Edition or date | Scope |
| --- | --- | --- |
| AIP-143 | Approved; the header says updated 2019-07-24, while the changelog runs to 2024-12-03 | Standardised codes for RPCs |
| google.type.Money | googleapis commit fc38bc19 | A protobuf message |
| Zalando RESTful API Guidelines | Unversioned living page. When its guidelines change, new APIs have to respect the current ones; existing APIs do not have to be changed, except that one becoming externally available must be re-reviewed and changed. Its date-time paragraph still cites RFC 7231, which RFC 9110 obsoletes | Zalando APIs |

## Core Knowledge Content

### What do the sources say about the currency?

- AIP-143: currency fields use ISO-4217 codes and are named currency_code.
<!-- ease:claim id=aip143-currency-code-r2 -->
- Zalando's Money object names the currency field currency; one field cannot follow both rules.
<!-- ease:claim id=currency-field-name-tension-inference -->

### What do they say about the amount?

- AIP-143 sends an amount of money to google.type.Money.
<!-- ease:claim id=aip143-money-amount-defers-r2 -->
- google.type.Money: string currency_code, int64 units, int32 nanos in billionths from -999,999,999 to +999,999,999, with sign rules.
<!-- ease:claim id=google-money-units-nanos-r2 -->
- Zalando: APIs MUST use its Money object, with a required amount of JSON type number and format decimal and a required ISO-4217 currency; decimal is not a standard OpenAPI format, and unlimited precision must be accepted unless the API says otherwise.
<!-- ease:claim id=zalando-money-common-object-v2 -->
- Zalando's guidelines bind new APIs; existing APIs need not change (Zalando recommends it) and their clients must cope with outdated rules, except that one becoming externally available must be re-reviewed and changed.
<!-- ease:claim id=zalando-guidelines-scope-v2 -->
- Zalando warns against converting the amount to float or double.
<!-- ease:claim id=zalando-money-no-float-r2 -->

### How do the models relate?

Derived: they are different wire models, and the sources do not choose between them.
<!-- ease:claim id=money-models-precision-inference-v2 -->

## Failure Modes (Mandatory)

- Converting a decimal money amount to float or double.
<!-- ease:claim id=zalando-money-no-float-r2 -->
- Mapping a Zalando amount with a non-zero fraction beyond nine decimal places to google.type.Money.
<!-- ease:claim id=money-models-precision-inference-v2 -->
