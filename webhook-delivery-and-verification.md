---
id: "webhook-delivery-and-verification"
title: "Webhooks: signing, verification and retries"
object_type: "guide"
domain: "api-design"
description: "What the Standard Webhooks specification says about headers, signatures, replay, SSRF and retries, and where its retry advice departs from RFC 9110."
when:
  - "Designing webhook delivery or verification"
trust_tier: "draft"
version: "1.0.0"
source_attribution:
  - uri: "_evidence/api-design-261130/sources/standard-webhooks-spec.txt"
    sha256: "eac45ecf22eb8446f1561f115d147d735bb29638fe95160b96550a7c8af43d40"
  - uri: "_evidence/api-design-261130/sources/zalando-guidelines-r2.txt"
    sha256: "7f9b86638c0bbe1ba0c05cd3901a56e94f03cf896bb6dec09b01b2a25787f364"
  - uri: "_evidence/api-design-261130/sources/rfc9110.txt"
    sha256: "38bd397fcc998a4c6b97868f0c6633bdf793435f481986015f646e10e03ed1e7"
link_types:
  - link_type: "cites"
    target_id: "standard-webhooks-headers-v2"
  - link_type: "cites"
    target_id: "standard-webhooks-signing-algorithms-v2"
  - link_type: "cites"
    target_id: "standard-webhooks-signed-bytes-v2"
  - link_type: "cites"
    target_id: "standard-webhooks-endpoint-id-v2"
  - link_type: "cites"
    target_id: "standard-webhooks-signed-id-v2"
  - link_type: "cites"
    target_id: "standard-webhooks-verify-authenticity-r2"
  - link_type: "cites"
    target_id: "standard-webhooks-trusted-keys"
  - link_type: "cites"
    target_id: "standard-webhooks-constant-time"
  - link_type: "cites"
    target_id: "standard-webhooks-timestamp-tolerance-v4"
  - link_type: "cites"
    target_id: "standard-webhooks-signature-not-encryption"
  - link_type: "cites"
    target_id: "standard-webhooks-ssrf-risk-r2"
  - link_type: "cites"
    target_id: "zalando-events-pubsub-scope-r2"
  - link_type: "cites"
    target_id: "webhook-multi-day-retry-schedule"
  - link_type: "cites"
    target_id: "webhook-producer-retries-v2"
  - link_type: "cites"
    target_id: "webhook-delivery-success-v2"
  - link_type: "cites"
    target_id: "webhook-410-disable-endpoint"
  - link_type: "cites"
    target_id: "webhook-throttle-on-429-502-504"
  - link_type: "cites"
    target_id: "webhook-retry-after-header"
  - link_type: "cites"
    target_id: "webhook-disable-persistently-failing-endpoint"
  - link_type: "cites"
    target_id: "webhook-attempt-timestamp-refreshed-on-retry"
  - link_type: "cites"
    target_id: "rfc9110-automatic-retry-scope"
  - link_type: "cites"
    target_id: "standard-webhooks-endpoint-id-from-producer"
  - link_type: "cites"
    target_id: "standard-webhooks-v1a-deprecated"
---

## Purpose

Collect what the frozen Standard Webhooks specification says, and one Zalando note on events.

## When to Use / When NOT

Use it when designing the producer or consumer of webhooks. It covers the specification's own text only: its extension documents were not frozen.

## Source Editions

Pages were frozen on 2026-12-01 or 2026-12-02 (UTC) unless a row says otherwise. Claims first made in earlier runs were re-checked against the new captures.

Rows in this table record page and capture metadata (versions, dates, commits, errata counts); they are not claims.

| Source | Edition or date | Scope |
| --- | --- | --- |
| Standard Webhooks | Specification version 1.0.0, repository commit 4a8ee40c. The older asymmetric scheme v1a is deprecated in favour of v2a | Webhooks |
| Zalando RESTful API Guidelines | Unversioned living page. When its guidelines change, new APIs have to respect the current ones; existing APIs do not have to be changed (Zalando recommends it) and their clients must cope with outdated rules, except that one becoming externally available must be re-reviewed and changed. Its date-time paragraph still cites RFC 7231, which RFC 9110 obsoletes | Zalando APIs |
| RFC 9110 | June 2022; frozen 2026-11-30 | HTTP semantics; named only in the note on retries |

## Core Knowledge Content

### What do the headers and signatures look like?

- Headers should be prefixed webhook- and named webhook-id, webhook-timestamp (integer Unix seconds) and webhook-signature, the last a space-delimited list of signatures, a list so that secrets can be rotated without downtime.
<!-- ease:claim id=standard-webhooks-headers-v2 -->
- A symmetric signature is the HMAC-SHA256 of msg_id.timestamp.payload, keyed with the base64-decoded part of the secret after whsec_; an asymmetric one signs, with standard (pure) ed25519, the raw 32-byte SHA-256 hash (not a hex or base64 form) of endpoint_id.msg_id.timestamp.payload.
<!-- ease:claim id=standard-webhooks-signing-algorithms-v2 -->
- The earlier scheme v1a, which signed without an endpoint ID, is deprecated in favour of v2a.
<!-- ease:claim id=standard-webhooks-v1a-deprecated -->
- Minimising the JSON body is OK and recommended, but it is important that the payload sent is the payload signed; parsing the body as JSON and serialising it again is a very common failure mode.
<!-- ease:claim id=standard-webhooks-signed-bytes-v2 -->
- In v2a the producer chooses the endpoint ID, which must be unique per endpoint, must not change and must not include a full stop; it is not sent with the webhook but shared with the public key when the endpoint is created.
<!-- ease:claim id=standard-webhooks-endpoint-id-v2 -->
- When verifying asymmetric signatures a consumer should use the endpoint ID the producer shared, never one taken from the request.
<!-- ease:claim id=standard-webhooks-endpoint-id-from-producer -->
- It is important that the message ID and the timestamp not be user controlled, or at the very least not be allowed to include a full stop, to prevent certain attacks.
<!-- ease:claim id=standard-webhooks-signed-id-v2 -->

### What must a consumer do?

- Verifying authenticity is a requirement for any secure webhook implementation.
<!-- ease:claim id=standard-webhooks-verify-authenticity-r2 -->
- Consumers should keep a trust list of public keys and schemes, and not blindly trust signatures from untrusted keys, for example a key read from the request.
<!-- ease:claim id=standard-webhooks-trusted-keys -->
- Compare symmetric signatures in constant time.
<!-- ease:claim id=standard-webhooks-constant-time -->
- Check the timestamp tolerance against replay, and use webhook-id as an idempotency key; the 5-minute storage figure is only an example, and the ID stays the same across retries.
<!-- ease:claim id=standard-webhooks-timestamp-tolerance-v4 -->
- Signatures do not encrypt the payload; depending on the content, it may be advisable to ensure all webhook endpoints use HTTPS.
<!-- ease:claim id=standard-webhooks-signature-not-encryption -->

- The timestamp of each attempt is updated on every retry, while the original event's timestamp stays the same.
<!-- ease:claim id=webhook-attempt-timestamp-refreshed-on-retry -->

Derived: because the ID is unchanged across retries, an ID record kept for five minutes cannot recognise a repeat that arrives later in a schedule that spans days. Timestamp tolerance alone does not stop a replay inside its window; the ID record does. The specification text quoted does not state this combination.

### What are the risks for a producer?

- Webhooks are especially exposed to SSRF because consumers can add any URL; the specification describes a proxy that filters internal IP addresses, and webhook workers (or that proxy) in a private subnet without access to internal services.
<!-- ease:claim id=standard-webhooks-ssrf-risk-r2 -->
- Zalando says events are distinguished by asynchronous publish-subscribe delivery, and may also be offered through a REST API.
<!-- ease:claim id=zalando-events-pubsub-scope-r2 -->

### How should a producer treat responses and failures?

- A producer retries until a delivery succeeds or until it is determined that delivery may not be possible.
<!-- ease:claim id=webhook-producer-retries-v2 -->
- Only a 2xx answer is a success; anything else is a failure, and for a 3xx, updating the webhook URL is recommended instead of following the redirect.
<!-- ease:claim id=webhook-delivery-success-v2 -->
- On 410 Gone the sender should disable the endpoint and stop sending.
<!-- ease:claim id=webhook-410-disable-endpoint -->
- After 429, 502 or 504, throttling further requests is recommended.
<!-- ease:claim id=webhook-throttle-on-429-502-504 -->
- A retry-after header, for example on a 503, should be taken into consideration when scheduling the next attempt.
<!-- ease:claim id=webhook-retry-after-header -->
- When delivery fails consistently for a long time, notify the consumer by another channel; disabling future delivery to the endpoint is recommended.
<!-- ease:claim id=webhook-disable-persistently-failing-endpoint -->

### What does the retry schedule say?

- The specification recommends retries over several days with exponential backoff and jitter.
<!-- ease:claim id=webhook-multi-day-retry-schedule -->

Derived: this is not recorded as a contradiction of RFC 9110. That RFC's "SHOULD NOT automatically retry a failed automatic retry" sits in its discussion of idempotent methods and repeating a request after a communication failure before a response is read, while the webhook schedule is an application delivery policy that also retries after non-2xx responses. Whether the two interact for a given producer is left to the reader.
<!-- ease:claim id=rfc9110-automatic-retry-scope -->
<!-- ease:claim id=webhook-delivery-success-v2 -->

## Failure Modes (Mandatory)

- Re-serialising the body before verifying the signature.
<!-- ease:claim id=standard-webhooks-signed-bytes-v2 -->
- Trusting a public key supplied in the request.
<!-- ease:claim id=standard-webhooks-trusted-keys -->
- Letting consumers register any URL without SSRF controls.
<!-- ease:claim id=standard-webhooks-ssrf-risk-r2 -->
- Continuing to send to an endpoint that answered 410 Gone.
<!-- ease:claim id=webhook-410-disable-endpoint -->
- Sending at the normal rate to an endpoint that answered 429, 502 or 504.
<!-- ease:claim id=webhook-throttle-on-429-502-504 -->
