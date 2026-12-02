---
id: "web-api-design-foundations"
title: "Web API design foundations: HTTP semantics, resources, change and authorization"
object_type: "guide"
domain: "api-design"
description: "What HTTP guarantees, how to model resources, how to retry and change an API safely, and who may do what."
when:
  - "Designing or reviewing an HTTP web API"
trust_tier: "draft"
version: "1.0.0"
source_attribution:
  - uri: "_evidence/api-design-261130/sources/aip-121.txt"
    sha256: "4c9cdfca1461c3db498e9ccddf1e946b10f8cc29720063df43a643d927581888"
  - uri: "_evidence/api-design-261130/sources/aip-151.txt"
    sha256: "aaa8d3a099c989be5816a28d4aa32e09fb8b8e0b18c60852929d3449519c2eb8"
  - uri: "_evidence/api-design-261130/sources/aip-158.txt"
    sha256: "024728716c12d2842cc5865a5fa77a3333c8b78c82473f6c4150caf122c4b863"
  - uri: "_evidence/api-design-261130/sources/owasp-2023-top10.txt"
    sha256: "c1ea734face24f3fca19b33d3f2c49fe07bc7e264921bb777a54fb1e1a04a16f"
  - uri: "_evidence/api-design-261130/sources/owasp-api1-bola.txt"
    sha256: "d54b93b6af6f9f5bb31d88a8127704a73bd63505c912d29ec209d48da8e8c8c3"
  - uri: "_evidence/api-design-261130/sources/owasp-api10-consumption.txt"
    sha256: "d320105bd851e4d07931da62acf5973dd66f69e86528d379bb98e0838df5dd45"
  - uri: "_evidence/api-design-261130/sources/owasp-api2-auth.txt"
    sha256: "3c744afef2e435e863aab0f52ea2f3f7a06ee2c64bf9351c4cae5b12bda07a1c"
  - uri: "_evidence/api-design-261130/sources/owasp-api3-property.txt"
    sha256: "6d4cb97b2d7446bbf22cbbe6ddcaa2aee9fe1e1f60e19803e38d36e9314d43d5"
  - uri: "_evidence/api-design-261130/sources/owasp-api4-resources.txt"
    sha256: "0850cc14ced1510d0a607ad633b0670950f53f5dad59b59120844437ebb2cc75"
  - uri: "_evidence/api-design-261130/sources/owasp-api5-bfla.txt"
    sha256: "c4a9a24da326c728181aaf03058744a6a03afa2115260863934eb989d1846792"
  - uri: "_evidence/api-design-261130/sources/owasp-api6-flows.txt"
    sha256: "ef39d73291920d2bbcd3dfef9470c9e443fa5894a5bc69f1def94bc35964bd02"
  - uri: "_evidence/api-design-261130/sources/owasp-api7-ssrf.txt"
    sha256: "bd9cebf8cbd8a5fe5bd1f63402ed0228097d93e0745a606f12ca45ce5cd27d83"
  - uri: "_evidence/api-design-261130/sources/owasp-api8-misconfig.txt"
    sha256: "efc305cd5c30d4a2c5210094725d7cf6811d08ca762125b32c0e6659e907b1f8"
  - uri: "_evidence/api-design-261130/sources/owasp-api9-inventory.txt"
    sha256: "c8770127d5d942e80b7d508c0d61109015ccdffe011aaaa63fc6df2aa08f7924"
  - uri: "_evidence/api-design-261130/sources/rfc9110.txt"
    sha256: "38bd397fcc998a4c6b97868f0c6633bdf793435f481986015f646e10e03ed1e7"
  - uri: "_evidence/api-design-261130/sources/stripe-idempotency.txt"
    sha256: "1afb2f2bf81329352942032b30474670869fa87b269591eefc6fc35b5a8f0a80"
  - uri: "_evidence/api-design-261130/sources/stripe-versioning.txt"
    sha256: "28fe9cee8758b2f53dc841ca4d062a23019dc476f7a02e8705458d25b68c3054"
link_types:
  - link_type: "cites"
    target_id: "aip121-design-considerations"
  - link_type: "cites"
    target_id: "aip121-not-database-schema"
  - link_type: "cites"
    target_id: "aip121-resources-standard-methods"
  - link_type: "cites"
    target_id: "aip151-execution-error-field"
  - link_type: "cites"
    target_id: "aip151-should-return-operation"
  - link_type: "cites"
    target_id: "aip158-end-of-collection"
  - link_type: "cites"
    target_id: "aip158-opaque-page-tokens"
  - link_type: "cites"
    target_id: "aip158-rpc-paginate-from-start"
  - link_type: "cites"
    target_id: "aip158-token-grants-no-access"
  - link_type: "cites"
    target_id: "http-202-noncommittal"
  - link_type: "cites"
    target_id: "http-404-hides-existence"
  - link_type: "cites"
    target_id: "http-idempotent-methods"
  - link_type: "cites"
    target_id: "http-if-match-lost-update"
  - link_type: "cites"
    target_id: "http-method-caching"
  - link_type: "cites"
    target_id: "http-no-blind-retry"
  - link_type: "cites"
    target_id: "http-safe-methods"
  - link_type: "cites"
    target_id: "http-uniform-interface"
  - link_type: "cites"
    target_id: "owasp-api-keys-client-only"
  - link_type: "cites"
    target_id: "owasp-bola-id-compare-insufficient"
  - link_type: "cites"
    target_id: "owasp-bola-object-checks"
  - link_type: "cites"
    target_id: "owasp-broken-authentication"
  - link_type: "cites"
    target_id: "owasp-function-deny-by-default"
  - link_type: "cites"
    target_id: "owasp-http-verbs-allowlist"
  - link_type: "cites"
    target_id: "owasp-property-access-validation"
  - link_type: "cites"
    target_id: "owasp-ssrf"
  - link_type: "cites"
    target_id: "owasp-unsafe-consumption"
  - link_type: "cites"
    target_id: "owasp-validate-record-count"
  - link_type: "cites"
    target_id: "owasp-version-retirement"
  - link_type: "cites"
    target_id: "stripe-2017-additive-changes"
  - link_type: "cites"
    target_id: "stripe-2017-ambiguous-failure"
  - link_type: "cites"
    target_id: "stripe-2017-backoff-jitter"
  - link_type: "cites"
    target_id: "stripe-2017-breaking-fields"
  - link_type: "cites"
    target_id: "stripe-2017-change-modules"
  - link_type: "cites"
    target_id: "stripe-2017-idempotency-keys"
  - link_type: "cites"
    target_id: "stripe-2017-keyed-retry-replay"
  - link_type: "cites"
    target_id: "stripe-2017-versioning-cost"
  - link_type: "cites"
    target_id: "stripe-account-pinning"
  - link_type: "cites"
    target_id: "owasp-sensitive-flow-excess"
  - link_type: "cites"
    target_id: "http-idempotency-requested-effect"
  - link_type: "cites"
    target_id: "stripe-2017-idempotent-effects-once"
  - link_type: "cites"
    target_id: "http-no-retry-of-failed-retry"
  - link_type: "cites"
    target_id: "stripe-2017-retry-until-success"
---



## Purpose

Collect quoted evidence from frozen sources on five questions: what HTTP defines, how to model resources, how to retry safely, how to change an API without breaking clients, and who may do what. A supplementary section covers other OWASP risks.

## When to Use / When NOT

Use it as input when designing or reviewing an HTTP web API. It is a selection of statements, not a complete account of any source. It does not cover discovery from user needs: Principles of Web API Design was not among the frozen sources. Check the editions below before relying on a statement.

## Source Editions

The editions in this table are the pack's target editions. All source pages were frozen on 2026-11-30. Checks made that day:

- RFC 9110: the RFC Editor record listed nothing under obsoleted_by or updated_by. The errata page listed six verified errata, in sections 8.3.2, 12.5.1, 14.1.1, 15.4.9, B.1 and B.2. None is in a section this pack quotes (1.1, 9.2.1, 9.2.2, 9.2.3, 13.1.1, 15.3.3, 15.5.5).
- OWASP: the API Security Project page gave 2023 as the latest version.
- AIPs: the table describes the pages as served that day. AIPs can change afterwards.
- Stripe: the posts are used only as 2017 descriptions. Current Stripe behavior was not checked.

| Source | Edition or date shown on the frozen page | Scope |
| --- | --- | --- |
| RFC 9110 | June 2022 | HTTP semantics |
| AIP-121 | Approved; header created and updated 2019-01-26; latest changelog entry 2024-07-08 | Resource-oriented design, a pattern for RPC APIs; AIPs can change |
| AIP-151 | Approved; header created and updated 2019-07-25; latest changelog entry 2025-02-04 | Long-running RPC methods, with protobuf types; AIPs can change |
| AIP-158 | Approved; header created and updated 2019-02-18; latest changelog entry 2025-07-08 | Pagination of RPCs, with protobuf messages; AIPs can change |
| Stripe, idempotency post | 2017-02-22 | Stripe's approach as described then, not evidence of current behavior |
| Stripe, versioning post | 2017-08-05 | Stripe's approach as described then, not evidence of current behavior |
| OWASP API Security Top 10 | 2023 edition: overview and the ten risk pages | API security risks and prevention advice |

## Core Knowledge Content

### What does HTTP define?

- HTTP hides how a service is implemented behind a uniform interface that is independent of resource type.
<!-- ease:claim id=http-uniform-interface -->
- A method is safe when its defined semantics are essentially read-only: the client neither requests nor expects a state change.
<!-- ease:claim id=http-safe-methods -->
- Idempotency is about intended effect: several identical requests are meant to have the same effect as one. Of the methods RFC 9110 defines, PUT, DELETE and the safe methods are idempotent.
<!-- ease:claim id=http-idempotent-methods -->
- RFC 9110 defines caching semantics for GET, HEAD and POST; most cache implementations support only GET and HEAD.
<!-- ease:claim id=http-method-caching -->
- If-Match is mostly used with state-changing methods to prevent lost updates.
<!-- ease:claim id=http-if-match-lost-update -->
- A 202 response does not guarantee that the request will eventually be acted on, and HTTP cannot send a later status code for the operation.
<!-- ease:claim id=http-202-noncommittal -->

### How does Google's guidance keep a model consistent?

- AIP-121 says to consider, roughly in logical order, resources, relationships and hierarchies, schemas and methods, relying on standard verbs as much as possible.
<!-- ease:claim id=aip121-design-considerations -->
- In AIP-121, named resources are the building blocks, and a few standard methods cover most common operations.
<!-- ease:claim id=aip121-resources-standard-methods -->
- AIP-121 calls an API identical to the database schema an anti-pattern.
<!-- ease:claim id=aip121-not-database-schema -->
- AIP-158 requires RPCs that return collections to paginate from the outset, because adding pagination later is backwards-incompatible.
<!-- ease:claim id=aip158-rpc-paginate-from-start -->
- AIP-158 requires page tokens to be opaque.
<!-- ease:claim id=aip158-opaque-page-tokens -->
- In AIP-158, an empty next_page_token is the only way to tell users the collection has ended.
<!-- ease:claim id=aip158-end-of-collection -->
- AIP-151 says methods that might take a significant amount of time should return an Operation.
<!-- ease:claim id=aip151-should-return-operation -->
- AIP-151 requires errors from an operation that fails during execution to go in its error field.
<!-- ease:claim id=aip151-execution-error-field -->

Derived: AIP-151 and AIP-158 are written for RPCs. Using their ideas in a plain HTTP API is an adaptation that these claims do not themselves require. For example, because HTTP will not send a later status code after a 202, such an API can give the client something it can check, and an AIP-151-style operation is one possible design.

### How can a client retry safely?

- Stripe's 2017 post says that after many kinds of failure the client cannot tell whether the operation succeeded.
<!-- ease:claim id=stripe-2017-ambiguous-failure -->
- RFC 9110 says a client should not automatically retry a non-idempotent request unless it knows the request is actually idempotent or can detect that the original was never applied.
<!-- ease:claim id=http-no-blind-retry -->
- RFC 9110 also says a client should not automatically retry a failed automatic retry.
<!-- ease:claim id=http-no-retry-of-failed-retry -->
- Stripe's 2017 post goes further than that: it says a client can keep retrying after any kind of error until it verifiably succeeds. Neither source reconciles the two statements.
<!-- ease:claim id=stripe-2017-retry-until-success -->
<!-- ease:claim id=http-no-retry-of-failed-retry -->

Derived: for HTTP clients, take RFC 9110 as the default and do not automatically retry a failed automatic retry. Repeated automatic retries as Stripe describes them depart from that default, and these sources do not show that idempotency keys, backoff or jitter remove the difference.

- In the 2017 Stripe design, the client gives an operation a unique ID and retries with the same ID; the server decides how to handle it from the state tied to that ID.
<!-- ease:claim id=stripe-2017-idempotency-keys -->
- In that design, if the operation succeeded but the response was lost, the server answers the retry with the cached result.
<!-- ease:claim id=stripe-2017-keyed-retry-replay -->
- For the repeated retries it describes, the same post recommends random jitter so that clients failing together do not retry in step. This does not change the RFC 9110 statement about retrying a failed automatic retry.
<!-- ease:claim id=stripe-2017-backoff-jitter -->
<!-- ease:claim id=http-no-retry-of-failed-retry -->
- RFC 9110 applies idempotency to what the user requested. A server may still log each request, keep revision history or have other non-idempotent side effects.
<!-- ease:claim id=http-idempotency-requested-effect -->
- Stripe's 2017 post describes idempotent endpoints as guaranteeing that side effects occur only once. That wording differs from RFC 9110's allowance for other side effects.
<!-- ease:claim id=stripe-2017-idempotent-effects-once -->
<!-- ease:claim id=http-idempotency-requested-effect -->

Derived: the pack reads Stripe's sentence as being about the requested effect, such as not charging twice, and follows RFC 9110 for HTTP semantics. Sending a key does not by itself make a POST safe to retry: the client needs to know that the server implements the key so that retrying has the same intended effect as sending the request once. The server may still resume or safely redo internal work.

### How can the API change without breaking clients?

- Stripe's 2017 post treats replacing a response field that clients depend on as backwards-incompatible, and says existing fields should stay, with the same name and type.
<!-- ease:claim id=stripe-2017-breaking-fields -->
- It gives new endpoints and never-before-present fields as examples of safe changes.
<!-- ease:claim id=stripe-2017-additive-changes -->

Derived: a change that only adds fields can still change behavior. AIP-158 shows this for RPCs: after adding pagination, an unchanged client receives only part of the collection and does not know to ask for more.
<!-- ease:claim id=aip158-rpc-paginate-from-start -->

- The 2017 post says Stripe pinned each account to the newest version available at its first request and used it by default; a single request could override it with the Stripe-Version header.
<!-- ease:claim id=stripe-account-pinning -->
- It describes isolating each backwards-incompatible change in a version change module.
<!-- ease:claim id=stripe-2017-change-modules -->
- It says every new version is more code to understand and maintain.
<!-- ease:claim id=stripe-2017-versioning-cost -->
- OWASP API9:2023 says running multiple versions needs more management resources and expands the attack surface.
<!-- ease:claim id=owasp-version-retirement -->

### Who may do what?

- OWASP says every endpoint that takes an object ID and acts on the object should check that this user may perform that action on it.
<!-- ease:claim id=owasp-bola-object-checks -->
- OWASP says comparing the session user ID with the ID parameter is not a sufficient solution.
<!-- ease:claim id=owasp-bola-id-compare-insufficient -->
- OWASP says it is important to check access to the specific properties, not only to the object.
<!-- ease:claim id=owasp-property-access-validation -->
- OWASP advises denying function access by default and requiring explicit grants to roles.
<!-- ease:claim id=owasp-function-deny-by-default -->
- AIP-158 says a page token must not grant authorization; each request is authorized as usual.
<!-- ease:claim id=aip158-token-grants-no-access -->
- In RFC 9110, a 404 can mean the server is not willing to disclose that the resource exists.
<!-- ease:claim id=http-404-hides-existence -->
- OWASP says authentication mechanisms are often implemented incorrectly.
<!-- ease:claim id=owasp-broken-authentication -->
- OWASP says OAuth is not authentication, and neither are API keys. Do not use API keys to authenticate users; use them only to authenticate API clients.
<!-- ease:claim id=owasp-api-keys-client-only -->

### Which other OWASP risks shape the design?

- API4: validate query and body parameters on the server, especially the one controlling how many records come back.
<!-- ease:claim id=owasp-validate-record-count -->
- API6: excessive access to some business flows may harm the business, and the risk can differ between industries and businesses. An endpoint is vulnerable if it exposes a sensitive flow without appropriately restricting access.
<!-- ease:claim id=owasp-sensitive-flow-excess -->
- API7: fetching a remote resource without validating a user-supplied URL is SSRF.
<!-- ease:claim id=owasp-ssrf -->
- API8: specify which HTTP verbs each API accepts and disable the others.
<!-- ease:claim id=owasp-http-verbs-allowlist -->
- API10: validate and sanitize data from integrated APIs before using it.
<!-- ease:claim id=owasp-unsafe-consumption -->

## Failure Modes (Mandatory)

- Automatically retrying a non-idempotent request without knowing it is safe or was never applied.
<!-- ease:claim id=http-no-blind-retry -->
- Treating a comparison of the session's user ID with the object-ID parameter as a sufficient object-level authorization check.
<!-- ease:claim id=owasp-bola-id-compare-insufficient -->
- For an RPC covered by AIP-158, shipping an unpaginated collection and adding pagination later.
<!-- ease:claim id=aip158-rpc-paginate-from-start -->
- Treating 202 as proof that processing has completed or will happen.
<!-- ease:claim id=http-202-noncommittal -->
- Automatically retrying a failed automatic retry, which RFC 9110 says a client should not do.
<!-- ease:claim id=http-no-retry-of-failed-retry -->
- In a design that does retry repeatedly, letting clients that failed together retry in step.
<!-- ease:claim id=stripe-2017-backoff-jitter -->
