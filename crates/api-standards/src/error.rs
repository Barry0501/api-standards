//! ERR-001..005: a single error type, always serialized as
//! `{ "error": { "code", "message", "details", "trace_id" } }`.
//! There is no way to put a library's raw error message into `message` (ERR-004):
//! internal errors always use [`ApiError::internal`] with a generic message.

use serde::Serialize;
use std::borrow::Cow;
use std::fmt;

/// Shared error codes (docs/rules.md#error-catalog). Business-specific error codes are declared in the service's error code catalog.
pub mod codes {
    pub const INVALID_REQUEST: &str = "INVALID_REQUEST";
    pub const IF_MATCH_REQUIRED: &str = "IF_MATCH_REQUIRED";
    pub const UNAUTHENTICATED: &str = "UNAUTHENTICATED";
    pub const FORBIDDEN: &str = "FORBIDDEN";
    pub const NOT_FOUND: &str = "NOT_FOUND";
    pub const IDEMPOTENCY_KEY_REUSED: &str = "IDEMPOTENCY_KEY_REUSED";
    pub const REQUEST_IN_PROGRESS: &str = "REQUEST_IN_PROGRESS";
    pub const VERSION_CONFLICT: &str = "VERSION_CONFLICT";
    pub const VALIDATION_FAILED: &str = "VALIDATION_FAILED";
    pub const RATE_LIMITED: &str = "RATE_LIMITED";
    pub const INTERNAL_ERROR: &str = "INTERNAL_ERROR";
    pub const SERVICE_UNAVAILABLE: &str = "SERVICE_UNAVAILABLE";
}

/// Shared `issue` codes used in `details` (docs/rules.md#error-catalog).
pub mod issues {
    pub const REQUIRED: &str = "REQUIRED";
    pub const INVALID_FORMAT: &str = "INVALID_FORMAT";
    pub const TOO_SHORT: &str = "TOO_SHORT";
    pub const TOO_LONG: &str = "TOO_LONG";
    pub const OUT_OF_RANGE: &str = "OUT_OF_RANGE";
    pub const MUST_BE_POSITIVE: &str = "MUST_BE_POSITIVE";
    pub const NOT_ALLOWED_VALUE: &str = "NOT_ALLOWED_VALUE";
    pub const INVALID_STATE_TRANSITION: &str = "INVALID_STATE_TRANSITION";
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize)]
pub struct ErrorDetail {
    /// Path of the field in the body, e.g. `items[0].quantity`.
    pub field: String,
    pub issue: Cow<'static, str>,
}

impl ErrorDetail {
    pub fn new(field: impl Into<String>, issue: &'static str) -> Self {
        Self { field: field.into(), issue: Cow::Borrowed(issue) }
    }
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct ApiError {
    status: u16,
    code: Cow<'static, str>,
    message: Cow<'static, str>,
    details: Vec<ErrorDetail>,
}

impl ApiError {
    /// Accepts only `&'static str` code and message: the message is a fixed end-user sentence,
    /// never built from a library's raw error (ERR-004).
    pub fn new(status: u16, code: &'static str, message: &'static str) -> Self {
        debug_assert!(is_upper_snake(code), "error code must be UPPER_SNAKE_CASE: {code}");
        debug_assert!((400..600).contains(&status), "errors must use a 4xx or 5xx status code");
        Self { status, code: Cow::Borrowed(code), message: Cow::Borrowed(message), details: Vec::new() }
    }

    /// Message translated according to Accept-Language (ERR-007). Do not pass technical error messages here.
    pub fn with_localized_message(mut self, message: String) -> Self {
        self.message = Cow::Owned(message);
        self
    }

    pub fn with_details(mut self, details: Vec<ErrorDetail>) -> Self {
        self.details = details;
        self
    }

    pub fn invalid_request() -> Self {
        Self::new(400, codes::INVALID_REQUEST, "The request is invalid")
    }
    pub fn if_match_required() -> Self {
        Self::new(400, codes::IF_MATCH_REQUIRED, "The If-Match header is missing")
    }
    pub fn unauthenticated() -> Self {
        Self::new(401, codes::UNAUTHENTICATED, "Please sign in again")
    }
    pub fn forbidden() -> Self {
        Self::new(403, codes::FORBIDDEN, "You do not have permission to perform this action")
    }
    /// 404 both when the resource does not exist and when the caller may not know it exists (does not reveal existence).
    pub fn not_found(code: &'static str) -> Self {
        Self::new(404, code, "The requested data was not found")
    }
    pub fn conflict(code: &'static str, message: &'static str) -> Self {
        Self::new(409, code, message)
    }
    pub fn idempotency_key_reused() -> Self {
        Self::new(
            409,
            codes::IDEMPOTENCY_KEY_REUSED,
            "This Idempotency-Key has already been used for a different request",
        )
    }
    pub fn request_in_progress() -> Self {
        Self::new(409, codes::REQUEST_IN_PROGRESS, "The request is being processed")
    }
    pub fn version_conflict() -> Self {
        Self::new(412, codes::VERSION_CONFLICT, "The data was changed by someone else; please reload")
    }
    pub fn validation_failed(details: Vec<ErrorDetail>) -> Self {
        Self::new(422, codes::VALIDATION_FAILED, "The data is invalid").with_details(details)
    }
    pub fn rate_limited() -> Self {
        Self::new(429, codes::RATE_LIMITED, "Too many requests; please try again later")
    }
    /// Unexpected error. Log the details under the trace_id before returning this error.
    pub fn internal() -> Self {
        Self::new(500, codes::INTERNAL_ERROR, "Something went wrong; please try again")
    }
    pub fn service_unavailable() -> Self {
        Self::new(503, codes::SERVICE_UNAVAILABLE, "The service is temporarily unavailable")
    }

    pub fn status(&self) -> u16 {
        self.status
    }
    pub fn code(&self) -> &str {
        &self.code
    }

    /// Standard body; `trace_id` is taken from the request's X-Request-Id (ERR-005).
    pub fn to_body(&self, trace_id: &str) -> serde_json::Value {
        serde_json::json!({
            "error": {
                "code": self.code,
                "message": self.message,
                "details": self.details,
                "trace_id": trace_id,
            }
        })
    }
}

impl fmt::Display for ApiError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        write!(f, "{} {}", self.status, self.code)
    }
}

impl std::error::Error for ApiError {}

pub(crate) fn is_upper_snake(code: &str) -> bool {
    let mut chars = code.chars();
    matches!(chars.next(), Some('A'..='Z')) && chars.all(|c| c.is_ascii_uppercase() || c.is_ascii_digit() || c == '_')
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn body_has_all_fields() {
        let body = ApiError::validation_failed(vec![ErrorDetail::new("items[0].quantity", issues::MUST_BE_POSITIVE)])
            .to_body("7f3a9c2e");
        let err = &body["error"];
        assert_eq!(err["code"], "VALIDATION_FAILED");
        assert_eq!(err["details"][0]["issue"], "MUST_BE_POSITIVE");
        assert_eq!(err["trace_id"], "7f3a9c2e");
    }

    #[test]
    fn empty_details_is_array() {
        let body = ApiError::internal().to_body("t");
        assert!(body["error"]["details"].as_array().unwrap().is_empty());
    }

    #[test]
    fn upper_snake_check() {
        assert!(is_upper_snake("ORDER_ALREADY_SHIPPED"));
        assert!(!is_upper_snake("orderShipped"));
        assert!(!is_upper_snake("E1001_x"));
    }
}
