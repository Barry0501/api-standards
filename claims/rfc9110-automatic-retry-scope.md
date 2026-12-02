---
id: "rfc9110-automatic-retry-scope"
title: "RFC 9110 says that idempotent methods are distinguished because a request can be repeated "
object_type: "claim"
status: "active"
statement: "RFC 9110 says that idempotent methods are distinguished because a request can be repeated automatically if a communication failure occurs before the client can read the response, that a client SHOULD NOT automatically retry a non-idempotent request unless it knows the semantics are idempotent or can detect the request was never applied, and that a client SHOULD NOT automatically retry a failed automatic retry."
claim_type: "FACT"
confidence: "HIGH"
atom_ids: ["g-14"]
evidence:
  - atom: "g-14"
    run: "api-design-261130"
    source: "www-rfc-editor-org-rfc-rfc9110-html"
    evidence_uri: "_evidence/api-design-261130/sources/rfc9110.txt"
    quote: "Idempotent methods are distinguished because the request can be repeated\nautomatically if a communication failure occurs before the client is\nable to read the server's response. For example, if a client sends a PUT\nrequest and the underlying connection is closed before any response is\nreceived, then the client can establish a new connection and retry the\nidempotent request. It knows that repeating the request will have\nthe same intended effect, even if the original request succeeded, though\nthe response might differ.¶\nA client SHOULD NOT automatically retry a request with a non-idempotent\nmethod unless it has some means to know that the request semantics are\nactually idempotent, regardless of the method, or some means to detect that\nthe original request was never applied.¶\nFor example, a user agent can repeat a POST request automatically if it\nknows (through design or configuration) that the request is safe for that\nresource. Likewise, a user agent designed specifically to operate on\na version control repository might be able to recover from partial failure\nconditions by checking the target resource revision(s) after a failed\nconnection, reverting or fixing any changes that were partially applied,\nand then automatically retrying the requests that failed.¶\nSome clients take a riskier approach and attempt to guess when an\nautomatic retry is possible. For example, a client might automatically\nretry a POST request if the underlying transport connection closed before\nany part of a response is received, particularly if an idle persistent\nconnection was used.¶\nA proxy MUST NOT automatically retry non-idempotent requests.\nA client SHOULD NOT automatically retry a failed automatic retry."
link_types:
  - link_type: "supported-by"
    target_id: "www-rfc-editor-org-rfc-rfc9110-html"
---

## Statement

RFC 9110 says that idempotent methods are distinguished because a request can be repeated automatically if a communication failure occurs before the client can read the response, that a client SHOULD NOT automatically retry a non-idempotent request unless it knows the semantics are idempotent or can detect the request was never applied, and that a client SHOULD NOT automatically retry a failed automatic retry.

## Evidence

Quotes and captures are recorded in the evidence list of the frontmatter, one entry per ledger atom.
