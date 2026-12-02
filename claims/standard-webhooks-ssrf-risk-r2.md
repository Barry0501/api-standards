---
id: "standard-webhooks-ssrf-risk-r2"
title: "Standard Webhooks says webhooks are especially exposed to SSRF because consumers can add a"
object_type: "claim"
status: "active"
statement: "Standard Webhooks says webhooks are especially exposed to SSRF because consumers can add any URL for the internal webhook system to call. To block calls into internal networks it describes two measures: a proxy that filters internal IP addresses, and webhook workers or that proxy in a private subnet without access to internal services."
claim_type: "FAILURE_MODE"
confidence: "HIGH"
atom_ids: ["p21", "b3-p21"]
evidence:
  - atom: "p21"
    run: "api-gaps-261201b"
    source: "raw-githubusercontent-com-standard-webhooks-standard"
    evidence_uri: "_evidence/api-gaps-261201b/sources/standard-webhooks-spec.txt"
    quote: "Webhooks implementations are especially vulnerable to SSRF as they let their consumers (customers) add any URLs they want, which will be called from the internal webhook system.\nThe main way to protect against SSRF is to prevent the webhooks from calling into internal networks and services. To achieve this you'd want to do two things: the first would be to proxy all webhook requests through a special proxy (like[ smokescreen](https://github.com/stripe/smokescreen)) that filters internal IP addresses, and the second would be to put the webhook workers (or proxy) in their own private subnet that can't access internal services."
  - atom: "b3-p21"
    run: "api-design-261130"
    source: "raw-githubusercontent-com-standard-webhooks-standard"
    evidence_uri: "_evidence/api-design-261130/sources/standard-webhooks-spec.txt"
    quote: "Webhooks implementations are especially vulnerable to SSRF as they let their consumers (customers) add any URLs they want, which will be called from the internal webhook system.\nThe main way to protect against SSRF is to prevent the webhooks from calling into internal networks and services. To achieve this you'd want to do two things: the first would be to proxy all webhook requests through a special proxy (like[ smokescreen](https://github.com/stripe/smokescreen)) that filters internal IP addresses, and the second would be to put the webhook workers (or proxy) in their own private subnet that can't access internal services."
link_types:
  - link_type: "supported-by"
    target_id: "raw-githubusercontent-com-standard-webhooks-standard"
---

## Statement

Standard Webhooks says webhooks are especially exposed to SSRF because consumers can add any URL for the internal webhook system to call. To block calls into internal networks it describes two measures: a proxy that filters internal IP addresses, and webhook workers or that proxy in a private subnet without access to internal services.

## Evidence

Quotes and captures are recorded in the evidence list of the frontmatter, one entry per ledger atom.
