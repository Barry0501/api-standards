---
id: "response-body-and-list-shape"
title: "Top-level shape of response bodies and lists"
object_type: "guide"
domain: "api-design"
description: "Whether a response root must be an object, how published guides shape a page of results, and what a top-level object does not solve."
when:
  - "Choosing the top-level shape of a response or a list"
trust_tier: "draft"
version: "1.0.0"
source_attribution:
  - uri: "_evidence/api-design-261130/sources/zalando-guidelines-r2.txt"
    sha256: "7f9b86638c0bbe1ba0c05cd3901a56e94f03cf896bb6dec09b01b2a25787f364"
  - uri: "_evidence/api-design-261130/sources/jsonapi-format.txt"
    sha256: "5d654cc01d40d798f97abda2d22de05637f919abbbbdff7f996284e62e8c17ac"
  - uri: "_evidence/api-design-261130/sources/aip-132.txt"
    sha256: "01f9a6cfc4c500ad99f2c83cf7f6ebf2ab7940ae4b7a5d7cf6414bc2b12ea88c"
  - uri: "_evidence/api-design-261130/sources/aip-158.txt"
    sha256: "024728716c12d2842cc5865a5fa77a3333c8b78c82473f6c4150caf122c4b863"
  - uri: "_evidence/api-design-261130/sources/azure-guidelines.txt"
    sha256: "e135266d4aa27cb24771e32dcea6658e9f2ba80b5497aeb42d3e93a544cec23e"
  - uri: "_evidence/api-design-261130/sources/stripe-pagination.txt"
    sha256: "aa78a42dd5645d813b4e8215111afdf639614ea2a906c8a40978eb1443048289"
  - uri: "_evidence/api-design-261130/sources/capec-111.txt"
    sha256: "80668b0eb35c4d83db796c4d13d07b520c5b1da36c4d03fb8b324e537c5e5a25"
link_types:
  - link_type: "cites"
    target_id: "zalando-top-level-object-required"
  - link_type: "cites"
    target_id: "zalando-top-level-no-maps"
  - link_type: "cites"
    target_id: "jsonapi-root-object"
  - link_type: "cites"
    target_id: "jsonapi-data-errors-exclusive"
  - link_type: "cites"
    target_id: "jsonapi-primary-data-shape"
  - link_type: "cites"
    target_id: "capec111-json-hijacking-mechanism-v2"
  - link_type: "cites"
    target_id: "capec111-anti-forgery-mitigation"
  - link_type: "cites"
    target_id: "zalando-page-items-array"
  - link_type: "cites"
    target_id: "zalando-248-next-absent-last-page"
  - link_type: "cites"
    target_id: "aip132-list-response-one-repeated-field"
  - link_type: "cites"
    target_id: "aip132-next-page-token-presence"
  - link_type: "cites"
    target_id: "aip158-end-of-collection-v2"
  - link_type: "cites"
    target_id: "azure-nextlink-absolute-url"
  - link_type: "cites"
    target_id: "azure-value-array-name"
  - link_type: "cites"
    target_id: "azure-nextlink-omitted-last-page-v2"
  - link_type: "cites"
    target_id: "jsonapi-pagination-links-keys"
  - link_type: "cites"
    target_id: "stripe-list-data-array"
  - link_type: "cites"
    target_id: "stripe-list-has-more"
  - link_type: "cites"
    target_id: "aip132-total-size-optional"
  - link_type: "cites"
    target_id: "azure-no-total-count-v2"
  - link_type: "cites"
    target_id: "zalando-top-level-object-allows-pagination-later-v2"
  - link_type: "cites"
    target_id: "aip158-rpc-paginate-from-start"
---

## Purpose

Collect what frozen sources say about the root of a response body and the shape of a list.

## When to Use / When NOT

Use it when choosing a response or list shape. It is not a security review of JSON endpoints, and it does not choose field names.

## Source Editions

All pages named here were frozen on 2026-12-01 (UTC) unless a row says otherwise. Most claims rest on one quotation; a claim with several lists each in its evidence.

Rows in this table record page and capture metadata (versions, dates, commits, errata counts); they are not claims.

| Source | Edition or date | Scope |
| --- | --- | --- |
| Zalando RESTful API Guidelines | Unversioned page. The request that led to this guide named rules 110 and 248; those numbers come from the live page's HTML anchors and are not in the frozen text, so no claim uses them. | Zalando APIs |
| JSON:API | Page states the latest version is 1.1 | APIs that use the JSON:API media type |
| AIP-132 | Approved; created 2019-01-21; latest changelog entry 2025-02-25 | List for RPCs |
| AIP-158 | Approved; frozen 2026-11-30; latest changelog entry 2025-07-08 | Pagination for RPCs |
| Azure REST API Guidelines | Repository commit 1c58ca7f | Azure data-plane APIs; the page sends management-plane (ARM) APIs to a separate contract |
| Stripe API reference, pagination | Page showed API version 2026-11-18.endive; v1 list format only | Stripe |
| CAPEC-111 | CAPEC version 3.9. The footer reads 'Last Updated or Reviewed' 2018-07-31; the latest listed modification is 2022-09-29 | An attack pattern description |

## Core Knowledge Content

### What may be at the root of a response?

- Zalando requires: a JSON object, not for example an array, to support future extension.
<!-- ease:claim id=zalando-top-level-object-required -->
- Zalando also forbids maps at the root, because they cannot be extended compatibly.
<!-- ease:claim id=zalando-top-level-no-maps -->
- JSON:API: documents that contain data have a JSON object at the root.
<!-- ease:claim id=jsonapi-root-object -->
- JSON:API: data and errors never appear together.
<!-- ease:claim id=jsonapi-data-errors-exclusive -->
- JSON:API: a collection is an array, even with one item or none.
<!-- ease:claim id=jsonapi-primary-data-shape -->

Derived: JSON:API's data member is a wrapper for single resources and for collections within that format. No frozen source here says that JSON:API originated the data envelope, so the pack does not say it.

### Is there a security reason?

- CAPEC-111 describes theft of data returned in a JSON object, using the browser allowing one site to include and run script from another.
<!-- ease:claim id=capec111-json-hijacking-mechanism-v2 -->
- Its first mitigation is for the server to tell legitimate requests from forged ones, much as in CSRF protection.
<!-- ease:claim id=capec111-anti-forgery-mitigation -->

Derived: these CAPEC-111 claims do not say that a root array in particular is the vulnerable shape, that a root object prevents the attack, or whether current browsers are still affected. The pack therefore does not use CAPEC-111 to justify a root object. The reason it can support is Zalando's: extensibility. Whether browsers have since closed this attack is not established by any claim in the pack.

### How is a page of results shaped?

- Zalando recommends: current-page items in an array named items, or by a resource name.
<!-- ease:claim id=zalando-page-items-array -->
- Zalando: next is not provided on the last page.
<!-- ease:claim id=zalando-248-next-absent-last-page -->
- AIP-132: one repeated field holds the resources, and there should be no other repeated field unless another AIP describes it.
<!-- ease:claim id=aip132-list-response-one-repeated-field -->
- AIP-132: next_page_token is set when more pages follow and not set on the last one.
<!-- ease:claim id=aip132-next-page-token-presence -->
- AIP-158: when the end has been reached next_page_token must be empty; otherwise, or when the API cannot tell in time, it must provide a token.
<!-- ease:claim id=aip158-end-of-collection-v2 -->
- Azure: nextLink is an absolute URL for the next page.
<!-- ease:claim id=azure-nextlink-absolute-url -->
- Azure SHOULD: name the array value unless a better name is available.
<!-- ease:claim id=azure-value-array-name -->
- Azure: do not return nextLink at all on the last page, and never with a null value.
<!-- ease:claim id=azure-nextlink-omitted-last-page-v2 -->
- JSON:API: an unavailable pagination link is omitted or null.
<!-- ease:claim id=jsonapi-pagination-links-keys -->
- Stripe v1: data is the array of results.
<!-- ease:claim id=stripe-list-data-array -->
- Stripe v1: has_more false marks the end of the list.
<!-- ease:claim id=stripe-list-has-more -->

Derived: these sources do not agree on one envelope. The array is named items, value or data, or after the resource, and the end of a list is signalled by an absent link or token, an empty token, an omitted or null link, or a false flag. A client cannot assume one of these across APIs.

### Should a list report a total?

- AIP-132 allows an optional total_size.
<!-- ease:claim id=aip132-total-size-optional -->
- Azure says a service should not return a count of all objects, because it may be expensive to compute.
<!-- ease:claim id=azure-no-total-count-v2 -->

Derived: one source permits a total and the other advises against it. Permission and advice against are not logically contradictory, so no contradiction is recorded.

### Does a root object make later pagination safe?

- Zalando says a top-level object makes it easy to extend a response, for example by adding pagination later, without breaking backwards compatibility.
<!-- ease:claim id=zalando-top-level-object-allows-pagination-later-v2 -->
- AIP-158 requires RPCs returning collections to paginate from the outset, because adding pagination later is backwards-incompatible.
<!-- ease:claim id=aip158-rpc-paginate-from-start -->

Derived: the two statements are not recorded as a contradiction because they come from different technologies: Zalando writes about JSON objects in REST response bodies, which can gain attributes, and AIP-158 about RPC methods. Neither source says how an existing client would behave when pagination is added, so the pack does not say. Which reading applies to a given API is left to the reader.

## Failure Modes (Mandatory)

- Returning a root array or map, against Zalando's rule, and losing the room to add fields.
<!-- ease:claim id=zalando-top-level-object-required -->
<!-- ease:claim id=zalando-top-level-no-maps -->
- Adding pagination to an unpaginated RPC because the response is already an object.
<!-- ease:claim id=aip158-rpc-paginate-from-start -->
<!-- ease:claim id=zalando-top-level-object-allows-pagination-later-v2 -->
- Omitting CAPEC-111's listed mitigation of telling legitimate requests from forged ones on the server.
<!-- ease:claim id=capec111-anti-forgery-mitigation -->
