---
id: "owasp-api-keys-client-only"
title: "OWASP API2:2023 says OAuth is not authentication and neither are API keys; API keys should"
object_type: "claim"
status: "active"
statement: "OWASP API2:2023 says OAuth is not authentication and neither are API keys; API keys should not be used for user authentication, only for API client authentication."
claim_type: "FACT"
confidence: "HIGH"
atom_ids: ["a14"]
evidence:
  - atom: "a14"
    run: "api-design-261130"
    source: "owasp-org-api-security-editions-2023-en-0xa2-broken"
    evidence_uri: "_evidence/api-design-261130/sources/owasp-api2-auth.txt"
    quote: "Read about your authentication mechanisms. Make sure you understand what and\nhow they are used. OAuth is not authentication, and neither are API keys.\nDon't reinvent the wheel in authentication, token generation, or password\nstorage. Use the standards.\nCredential recovery/forgot password endpoints should be treated as login\nendpoints in terms of brute force, rate limiting, and lockout protections.\nRequire re-authentication for sensitive operations (e.g. changing the account\nowner email address/2FA phone number).\nUse the OWASP Authentication Cheatsheet.\nWhere possible, implement multi-factor authentication.\nImplement anti-brute force mechanisms to mitigate credential stuffing,\ndictionary attacks, and brute force attacks on your authentication endpoints.\nThis mechanism should be stricter than the regular rate limiting mechanisms\non your APIs.\nImplement account lockout/captcha mechanisms to prevent brute force\nattacks against specific users. Implement weak-password checks.\nAPI keys should not be used for user authentication. They should only be used\nfor API clients authentication."
link_types:
  - link_type: "supported-by"
    target_id: "owasp-org-api-security-editions-2023-en-0xa2-broken"
---

## Statement

OWASP API2:2023 says OAuth is not authentication and neither are API keys; API keys should not be used for user authentication, only for API client authentication.

## Evidence

Quotes and captures are recorded in the evidence list of the frontmatter, one entry per ledger atom.
