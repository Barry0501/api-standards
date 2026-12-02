---
id: "response-return-preference"
title: "Letting the client choose the response body with Prefer"
object_type: "guide"
domain: "api-design"
description: "How a client can ask for a full or minimal response with the Prefer header, and what the server is and is not obliged to do."
when:
  - "Considering a client option for full or minimal write responses"
trust_tier: "draft"
version: "1.0.0"
source_attribution:
  - uri: "_evidence/api-design-261130/sources/rfc7240.txt"
    sha256: "e1b9a11e08ecbfa66be81fde4a2d7f571863c1ff2ce3444581724f1431d61bb1"
  - uri: "_evidence/api-design-261130/sources/rfc8144.txt"
    sha256: "c4b22ee051dc0b112653d8e4d1fc7fe2c196832ad9904ecc6bd80b4d9c4c3a85"
link_types:
  - link_type: "cites"
    target_id: "prefer-is-optional-and-ignorable"
  - link_type: "cites"
    target_id: "prefer-return-representation"
  - link_type: "cites"
    target_id: "prefer-return-representation-content-location"
  - link_type: "cites"
    target_id: "prefer-return-minimal-successful-v2"
  - link_type: "cites"
    target_id: "rfc8144-minimal-defined-for-webdav"
  - link_type: "cites"
    target_id: "prefer-applied-header-for-ambiguity"
  - link_type: "cites"
    target_id: "prefer-vary-when-caching-affected"
  - link_type: "cites"
    target_id: "prefer-vary-star-blocks-proxy-cache"
  - link_type: "cites"
    target_id: "prefer-not-for-content-negotiation"
  - link_type: "cites"
    target_id: "rfc8144-412-conditional-representation"
  - link_type: "cites"
    target_id: "prefer-return-preferences-mutually-exclusive"
---

## Purpose

Collect what RFC 7240, and the RFC that updates it, say about return preferences.

## When to Use / When NOT

Use it when deciding whether clients may choose between a full and a minimal response. Do not use it to promise a client a particular body: a preference is not a requirement.

## Source Editions

All pages named here were frozen on 2026-12-01 (UTC) unless a row says otherwise. Most claims rest on one quotation; a claim with several lists each in its evidence.

Rows in this table record page and capture metadata (versions, dates, commits, errata counts); they are not claims.

| Source | Edition or date | Scope |
| --- | --- | --- |
| RFC 7240 | June 2014, Proposed Standard; the record shows it is updated by RFC 8144. Errata page: 2 verified (one on header syntax, one editorial), 3 reported but unverified (syntax, an example, section references) and 1 rejected (separators in examples) | The Prefer header |
| RFC 8144 | April 2017; updates RFC 7240; framed around WebDAV. Its errata were not checked | Prefer in WebDAV |

## Core Knowledge Content

### What must a server do with a preference?

- A preference the server does not recognise or cannot honour MUST be ignored, without an error.
<!-- ease:claim id=prefer-is-optional-and-ignorable -->

### What can a client ask for?

- return=representation asks for the current state of the resource in a successful response.
<!-- ease:claim id=prefer-return-representation -->
- That representation might not be of the effective request URI when the request affects another resource; Content-Location can identify its URI.
<!-- ease:claim id=prefer-return-representation-content-location -->
- return=minimal and return=representation are mutually exclusive; a request with both can be treated as though neither were specified.
<!-- ease:claim id=prefer-return-preferences-mutually-exclusive -->
- return=minimal asks for only a minimal response to a successful request, typically 204 though other codes such as 200 with a zero-length body MAY be used; what is appropriate is solely at the server's discretion.
<!-- ease:claim id=prefer-return-minimal-successful-v2 -->
- RFC 8144 defines precisely what a server is expected to do for minimal responses to successful WebDAV requests.
<!-- ease:claim id=rfc8144-minimal-defined-for-webdav -->

### How does the client know what happened, and what about caches?

- A client may be unable to tell from the body whether a return preference was applied; Preference-Applied can be used then.
<!-- ease:claim id=prefer-applied-header-for-ambiguity -->
- If supporting a preference can change how a cache should treat the response, a Vary header listing Prefer MUST be sent even when the client did not use Prefer; Vary: * is the stated alternative.
<!-- ease:claim id=prefer-vary-when-caching-affected -->
- Vary: * makes it impossible for a proxy to cache the response.
<!-- ease:claim id=prefer-vary-star-blocks-proxy-cache -->
- Implementers are urged to be cautious when preferences affect caching, and SHOULD NOT use Prefer for content negotiation.
<!-- ease:claim id=prefer-not-for-content-negotiation -->

### What changed after RFC 7240?

- RFC 8144, written for WebDAV, says that when a conditional state-changing request carries return=representation and its condition evaluates to false, the server SHOULD include the current state of the resource in the 412 response.
<!-- ease:claim id=rfc8144-412-conditional-representation -->

Derived: RFC 8144 is titled for WebDAV, and its minimal-response rules are scoped to successful WebDAV requests; its 412 rule is worded for any conditional state-changing request. The pack does not conclude how far either applies to other HTTP APIs.

Derived: a client cannot depend on a preference alone for correctness. A client that needs the resource has to cope with a response that does not contain it.

## Failure Modes (Mandatory)

- Rejecting a request because it carries a preference the server does not support.
<!-- ease:claim id=prefer-is-optional-and-ignorable -->
- Sending both return preferences and expecting a particular body.
<!-- ease:claim id=prefer-return-preferences-mutually-exclusive -->
- Varying cacheable responses by preference without listing Prefer in Vary.
<!-- ease:claim id=prefer-vary-when-caching-affected -->
