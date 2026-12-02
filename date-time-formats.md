---
id: "date-time-formats"
title: "Date-time formats: RFC 3339, RFC 9557 and Zalando"
object_type: "guide"
domain: "api-design"
description: "What RFC 3339 and its update RFC 9557 say about T, Z and UTC, and how Zalando's rule fits."
when:
  - "Choosing how an API writes date-time values"
trust_tier: "draft"
version: "1.0.0"
source_attribution:
  - uri: "_evidence/api-design-261130/sources/rfc3339.txt"
    sha256: "9d950d7a80a95d682eac544e20faee35818eb7fb5b34c49fc593eb97607e9c5f"
  - uri: "_evidence/api-design-261130/sources/rfc3339-info.txt"
    sha256: "ef8088b871ac4baa14bcdd97173fbb6a70734ba2b6fcccda3854f6a9f1c3d7d2"
  - uri: "_evidence/api-design-261130/sources/rfc9557.txt"
    sha256: "71d5b9edf4d8efcd77d342c3d3d80740f2ebd1e8e683dca9c861c8d1d059de91"
  - uri: "_evidence/api-design-261130/sources/zalando-guidelines-r2.txt"
    sha256: "7f9b86638c0bbe1ba0c05cd3901a56e94f03cf896bb6dec09b01b2a25787f364"
link_types:
  - link_type: "cites"
    target_id: "rfc3339-profile-recommended-r2"
  - link_type: "cites"
    target_id: "rfc3339-upper-case-t-z-r2"
  - link_type: "cites"
    target_id: "rfc3339-updated-by-rfc9557-r2"
  - link_type: "cites"
    target_id: "rfc9557-z-offset-meaning-r3"
  - link_type: "cites"
    target_id: "zalando-datetime-upper-case-v3"
  - link_type: "cites"
    target_id: "zalando-guidelines-scope-v2"
  - link_type: "cites"
    target_id: "utc-notation-tension-inference"
  - link_type: "cites"
    target_id: "zalando-datetime-utc-without-offset"
---

## Purpose

Collect what frozen sources say about writing date-time values on the wire.

## When to Use / When NOT

Use it when choosing a date-time notation. It does not cover ISO 8601 itself, which was not frozen, and it does not cover errata of RFC 3339 or RFC 9557, which were not checked.

## Source Editions

Pages were frozen on 2026-12-01 or 2026-12-02 (UTC) unless a row says otherwise. Claims first made in earlier runs were re-checked against the new captures.

Rows in this table record page and capture metadata (versions, dates, commits, errata counts); they are not claims.

| Source | Edition or date | Scope |
| --- | --- | --- |
| RFC 3339 | July 2002, Proposed Standard; the RFC Editor page shows it is updated by RFC 9557 | Internet date/time profile |
| RFC 9557 | April 2024, Standards Track; updates RFC 3339 | Date and time with extra information |
| Zalando RESTful API Guidelines | Unversioned living page. When its guidelines change, new APIs have to respect the current ones; existing APIs do not have to be changed, except that one becoming externally available must be re-reviewed and changed. Its date-time paragraph still cites RFC 7231, which RFC 9110 obsoletes | Zalando APIs |

## Core Knowledge Content

### What does RFC 3339 say to use?

- The profile SHOULD be used in new Internet protocols.
<!-- ease:claim id=rfc3339-profile-recommended-r2 -->
- T and Z may be lower case; specifications where case matters MAY require upper case, and generators SHOULD use upper case.
<!-- ease:claim id=rfc3339-upper-case-t-z-r2 -->
- The RFC Editor page shows RFC 3339 as updated by RFC 9557.
<!-- ease:claim id=rfc3339-updated-by-rfc9557-r2 -->

### What did RFC 9557 change?

- Z now means UTC is known but the local offset is unknown, the same as -00:00, while +00:00 keeps its meaning; -00:00 is not formally deprecated but Z should now be used instead.
<!-- ease:claim id=rfc9557-z-offset-meaning-r3 -->

### What does Zalando say?

- APIs MUST use upper-case T and Z when generating time or date-time, except in standard protocol headers; offsets remain allowed, but times without offsets are recommended.
<!-- ease:claim id=zalando-datetime-upper-case-v3 -->
- Its guidelines bind new APIs; existing APIs need not change (Zalando recommends it) and their clients must cope with outdated rules, except that one becoming externally available must be re-reviewed and changed.
<!-- ease:claim id=zalando-guidelines-scope-v2 -->
- It says time and date-time relate to UTC, recommends times without offsets such as 2015-05-28T14:07:17Z rather than +00:00, and recommends storing all dates consistently in UTC without offset.
<!-- ease:claim id=zalando-datetime-utc-without-offset -->

Derived: Zalando's wording and RFC 9557 do not line up exactly. A writer who means "UTC is the preferred reference point" cannot express that with Z under RFC 9557, and Zalando, which also ties the value to UTC and prefers Z over +00:00, does not say which RFC 9557 meaning it intends.
<!-- ease:claim id=utc-notation-tension-inference -->

## Failure Modes (Mandatory)

- Assuming lower-case t or z is invalid, or that it is always valid, instead of checking what the specification in use requires.
<!-- ease:claim id=rfc3339-upper-case-t-z-r2 -->
- Reading Z as "the offset is zero" after RFC 9557 changed what it means.
<!-- ease:claim id=rfc9557-z-offset-meaning-r3 -->
