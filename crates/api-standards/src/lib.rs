//! Implements API Conventions v1.0 through data types: when you use the types in this crate,
//! code that violates the conventions does not compile, or cannot be written at all.
//!
//! | Module        | Rule    |
//! |---------------|---------|
//! | [`id`]        | DAT-006 |
//! | [`money`]     | DAT-005 |
//! | [`datetime`]  | DAT-002, DAT-003 |
//! | [`response`]  | RES-001, RES-002, COL-001..004, DAT-008 |
//! | [`error`]     | ERR-001..005, STS-001 |
//! | [`tenant`]    | tenant_id comes only from the authenticated session |
//! | [`audit`]     | REL-002 |
//! | `web`         | HDR-001, HDR-002, HDR-006, ERR-005 (feature `axum`) |
//! | `http_client` | REL-007 (feature `reqwest`) |

pub mod audit;
pub mod datetime;
pub mod error;
pub mod id;
pub mod money;
pub mod response;
pub mod tenant;

#[cfg(feature = "reqwest")]
pub mod http_client;
#[cfg(feature = "axum")]
pub mod web;

pub use datetime::{Date, Timestamp};
pub use error::{ApiError, ErrorDetail};
pub use id::Id;
pub use money::{Currency, Money};
pub use response::{ApiListResponse, ApiResponse, PageParams, PageQuery, Pagination, SortSpec};
pub use tenant::TenantContext;
