---
id: "trace-context-propagation"
title: "Trace Context: traceparent handling"
object_type: "guide"
domain: "api-design"
description: "What W3C Trace Context requires of a service that receives, forwards, validates or restarts a traceparent header."
when:
  - "Handling traceparent in an API or gateway"
trust_tier: "draft"
version: "1.0.0"
source_attribution:
  - uri: "_evidence/api-design-261130/sources/w3c-trace-context.txt"
    sha256: "8fff7ac62bd0432fad84717719047c3c95bfd3be5a7ac7f70743048f33c5a9bf"
link_types:
  - link_type: "cites"
    target_id: "w3c-traceparent-identifies-request-r2"
  - link_type: "cites"
    target_id: "w3c-traceparent-propagation-v4"
  - link_type: "cites"
    target_id: "w3c-traceparent-invalid-trace-id"
  - link_type: "cites"
    target_id: "w3c-traceparent-invalid-parent-id-v2"
  - link_type: "cites"
    target_id: "w3c-traceparent-version-ff-invalid"
  - link_type: "cites"
    target_id: "w3c-traceparent-unparseable-version-restart-v3"
  - link_type: "cites"
    target_id: "w3c-traceparent-no-sensitive-data-r2"
  - link_type: "cites"
    target_id: "w3c-traceparent-correlation-risk"
  - link_type: "cites"
    target_id: "w3c-traceparent-random-seed"
  - link_type: "cites"
    target_id: "w3c-trace-public-api-denial-of-service"
---

## Purpose

Collect what frozen text of the W3C Trace Context Recommendation says about traceparent.

## When to Use / When NOT

Use it when a service receives or forwards traceparent. It does not cover tracestate in depth or any vendor's tracing product.

## Source Editions

Pages were frozen on 2026-12-01 or 2026-12-02 (UTC) unless a row says otherwise. Claims first made in earlier runs were re-checked against the new captures.

Rows in this table record page and capture metadata (versions, dates, commits, errata counts); they are not claims.

| Source | Edition or date | Scope |
| --- | --- | --- |
| W3C Trace Context | Recommendation of 23 November 2021 with editorial updates since the 6 February 2020 Recommendation. The page says errata exist; they were not frozen, so their effect on these claims is not known | Trace propagation over HTTP |

## Core Knowledge Content

### What does traceparent do?

- It identifies the incoming request in a tracing system.
<!-- ease:claim id=w3c-traceparent-identifies-request-r2 -->
- A vendor MUST forward it and MAY mutate it only by updating parent-id (the default), updating the sampled flag (the parent-id MUST then be set to a new value), restarting the trace (vendors SHOULD clean up tracestate; keeping it is for rare cases and should be an explicit decision), or downgrading the version; no other mutation is allowed, and if it is unchanged, tracestate MUST NOT be modified.
<!-- ease:claim id=w3c-traceparent-propagation-v4 -->

### What counts as invalid?

- An invalid trace-id, such as disallowed characters or all zeros: MUST ignore the traceparent.
<!-- ease:claim id=w3c-traceparent-invalid-trace-id -->
- An invalid parent-id, such as all zero bytes or non-lowercase hex: MUST ignore the traceparent.
<!-- ease:claim id=w3c-traceparent-invalid-parent-id-v2 -->
- Version ff is invalid.
<!-- ease:claim id=w3c-traceparent-version-ff-invalid -->
- Vendors MUST follow these rules for headers with an unexpected format: pass-through services should not analyze the version and should only disallow prohibitively large headers, and when the version prefix cannot be parsed (it is not 2 hex characters followed by a dash) the implementation should restart the trace.
<!-- ease:claim id=w3c-traceparent-unparseable-version-restart-v3 -->

### What are the privacy and security cautions?

- MUST NOT use traceparent or tracestate for sensitive information.
<!-- ease:claim id=w3c-traceparent-no-sensitive-data-r2 -->
- The header still lets a downstream service correlate requests; the page calls this theoretical, and says services MAY restart a traceparent, vendors SHOULD minimize restarts, and instead of restarts other techniques may be used, for example defining trust boundaries.
<!-- ease:claim id=w3c-traceparent-correlation-risk -->
- Random number generators MUST NOT rely on user-identifiable seed information.
<!-- ease:claim id=w3c-traceparent-random-seed -->
- A public API that naively continues any sampled trace can be attacked with overhead, forged trace-id collisions or cost.
<!-- ease:claim id=w3c-trace-public-api-denial-of-service -->

## Failure Modes (Mandatory)

- Continuing a trace from a traceparent whose trace-id or parent-id is invalid.
<!-- ease:claim id=w3c-traceparent-invalid-trace-id -->
<!-- ease:claim id=w3c-traceparent-invalid-parent-id-v2 -->
- A public endpoint that honours every sampled trace from callers.
<!-- ease:claim id=w3c-trace-public-api-denial-of-service -->
- Seeding trace ids from identifiable data.
<!-- ease:claim id=w3c-traceparent-random-seed -->
