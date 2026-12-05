//! axum 0.8 integration.
//!
//! - [`standards_middleware`]: HDR-001 (X-Request-Id, reusing the UUID sent by the client), HDR-002
//!   (`charset=utf-8`), HDR-006 (`Cache-Control: no-store` by default).
//! - `impl IntoResponse for ApiError`: ERR-001, ERR-005 (`trace_id` = X-Request-Id).
//! - [`ApiJson`], [`ApiQuery`]: parse errors return the standard format with 400 instead of axum's default text.
//! - [`IfMatch`]: HDR-005, a missing header returns `IF_MATCH_REQUIRED`.
//!
//! ```ignore
//! let app = Router::new()
//!     .route("/v1/orders", get(list_orders).post(create_order))
//!     .fallback(not_found_fallback)
//!     .layer(axum::middleware::from_fn(standards_middleware));
//! ```

use crate::error::{codes, ApiError};
use crate::response::{ApiListResponse, ApiResponse};
use crate::tenant::TenantContext;
use axum::extract::{FromRequest, FromRequestParts, Json, Query, Request};
use axum::http::request::Parts;
use axum::http::{header, HeaderValue, StatusCode};
use axum::middleware::Next;
use axum::response::{IntoResponse, Response};
use serde::de::DeserializeOwned;
use serde::Serialize;
use uuid::Uuid;

tokio::task_local! {
    static REQUEST_ID: String;
}

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct RequestId(pub String);

/// X-Request-Id of the request being processed; empty if called outside the middleware.
pub fn current_request_id() -> String {
    REQUEST_ID.try_with(|id| id.clone()).unwrap_or_default()
}

pub async fn standards_middleware(mut req: Request, next: Next) -> Response {
    let id = req
        .headers()
        .get("x-request-id")
        .and_then(|v| v.to_str().ok())
        .and_then(|v| Uuid::parse_str(v).ok())
        .unwrap_or_else(Uuid::new_v4)
        .to_string();
    req.extensions_mut().insert(RequestId(id.clone()));

    let mut res = REQUEST_ID.scope(id.clone(), next.run(req)).await;

    let headers = res.headers_mut();
    if let Ok(value) = HeaderValue::from_str(&id) {
        headers.insert("x-request-id", value);
    }
    if !headers.contains_key(header::CACHE_CONTROL) {
        headers.insert(header::CACHE_CONTROL, HeaderValue::from_static("no-store"));
    }
    let is_bare_json = headers.get(header::CONTENT_TYPE).is_some_and(|v| v.as_bytes() == b"application/json");
    if is_bare_json {
        headers.insert(header::CONTENT_TYPE, HeaderValue::from_static("application/json; charset=utf-8"));
    }
    res
}

impl IntoResponse for ApiError {
    fn into_response(self) -> Response {
        let status = StatusCode::from_u16(self.status()).unwrap_or(StatusCode::INTERNAL_SERVER_ERROR);
        (status, Json(self.to_body(&current_request_id()))).into_response()
    }
}

impl<T: Serialize> IntoResponse for ApiResponse<T> {
    fn into_response(self) -> Response {
        Json(self).into_response()
    }
}

impl<T: Serialize> IntoResponse for ApiListResponse<T> {
    fn into_response(self) -> Response {
        Json(self).into_response()
    }
}

/// MTH-003: 201 with Location (HDR-007).
pub struct Created<T> {
    pub location: String,
    pub body: ApiResponse<T>,
}

impl<T: Serialize> IntoResponse for Created<T> {
    fn into_response(self) -> Response {
        (StatusCode::CREATED, [(header::LOCATION, self.location)], Json(self.body)).into_response()
    }
}

/// MTH-006: DELETE returns 204.
pub struct NoContent;

impl IntoResponse for NoContent {
    fn into_response(self) -> Response {
        StatusCode::NO_CONTENT.into_response()
    }
}

pub async fn not_found_fallback() -> ApiError {
    ApiError::not_found(codes::NOT_FOUND)
}

/// Use instead of `axum::Json` when receiving a body.
pub struct ApiJson<T>(pub T);

impl<S, T> FromRequest<S> for ApiJson<T>
where
    T: DeserializeOwned,
    S: Send + Sync,
{
    type Rejection = ApiError;

    async fn from_request(req: Request, state: &S) -> Result<Self, Self::Rejection> {
        Json::<T>::from_request(req, state)
            .await
            .map(|Json(value)| ApiJson(value))
            .map_err(|_| ApiError::invalid_request())
    }
}

/// Use instead of `axum::extract::Query`.
pub struct ApiQuery<T>(pub T);

impl<S, T> FromRequestParts<S> for ApiQuery<T>
where
    T: DeserializeOwned,
    S: Send + Sync,
{
    type Rejection = ApiError;

    async fn from_request_parts(parts: &mut Parts, state: &S) -> Result<Self, Self::Rejection> {
        Query::<T>::from_request_parts(parts, state)
            .await
            .map(|Query(value)| ApiQuery(value))
            .map_err(|_| ApiError::invalid_request())
    }
}

/// The authentication middleware puts `TenantContext` into extensions after verifying the session.
impl<S: Send + Sync> FromRequestParts<S> for TenantContext {
    type Rejection = ApiError;

    async fn from_request_parts(parts: &mut Parts, _state: &S) -> Result<Self, Self::Rejection> {
        parts.extensions.get::<TenantContext>().cloned().ok_or_else(ApiError::unauthenticated)
    }
}

/// HDR-005: version sent by the client in `If-Match: "3"`.
pub struct IfMatch(pub i64);

impl<S: Send + Sync> FromRequestParts<S> for IfMatch {
    type Rejection = ApiError;

    async fn from_request_parts(parts: &mut Parts, _state: &S) -> Result<Self, Self::Rejection> {
        let raw = parts.headers.get(header::IF_MATCH).ok_or_else(ApiError::if_match_required)?;
        raw.to_str()
            .ok()
            .map(|v| v.trim().trim_start_matches("W/").trim_matches('"'))
            .and_then(|v| v.parse::<i64>().ok())
            .map(IfMatch)
            .ok_or_else(ApiError::invalid_request)
    }
}

/// HDR-005: ETag value from the version field.
pub fn etag(version: i64) -> (header::HeaderName, String) {
    (header::ETAG, format!("\"{version}\""))
}
