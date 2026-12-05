//! RES-001/002: responses are always wrapped in `data`; lists always have `pagination`.
//! COL-001..004: pagination and sorting parameters are validated in one place.
//! DAT-008: `Option` serializes as `null`; do not use `skip_serializing_if` in DTOs
//! (the ast-grep rule `dat-008-no-skip-serializing` blocks this).

use crate::error::{ApiError, ErrorDetail};
use serde::{Deserialize, Serialize};

#[derive(Debug, Clone, Serialize)]
pub struct ApiResponse<T> {
    pub data: T,
}

impl<T> ApiResponse<T> {
    pub fn new(data: T) -> Self {
        Self { data }
    }
}

#[derive(Debug, Clone, Serialize)]
pub struct ApiListResponse<T> {
    pub data: Vec<T>,
    pub pagination: Pagination,
}

impl<T> ApiListResponse<T> {
    pub fn new(data: Vec<T>, page: PageParams, total_items: u64) -> Self {
        Self { data, pagination: Pagination::new(page, total_items) }
    }
}

#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize)]
pub struct Pagination {
    pub page: u32,
    pub page_size: u32,
    pub total_items: u64,
    pub total_pages: u64,
}

impl Pagination {
    pub fn new(page: PageParams, total_items: u64) -> Self {
        let size = u64::from(page.page_size);
        let total_pages = if total_items == 0 { 0 } else { total_items.div_ceil(size) };
        Self { page: page.page, page_size: page.page_size, total_items, total_pages }
    }
}

#[derive(Debug, Clone, Serialize)]
pub struct ApiCursorListResponse<T> {
    pub data: Vec<T>,
    pub pagination: CursorPagination,
}

#[derive(Debug, Clone, PartialEq, Eq, Serialize)]
pub struct CursorPagination {
    pub page_size: u32,
    /// `null` when there is no more data.
    pub next_cursor: Option<String>,
    pub has_more: bool,
}

/// Raw parameters from the query string.
#[derive(Debug, Clone, Copy, Default, Deserialize)]
pub struct PageQuery {
    pub page: Option<u32>,
    pub page_size: Option<u32>,
}

/// Validated pagination parameters: page ≥ 1, 1 ≤ page_size ≤ 50, default 10.
#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub struct PageParams {
    pub page: u32,
    pub page_size: u32,
}

impl PageParams {
    pub const DEFAULT_PAGE_SIZE: u32 = 10;
    pub const MAX_PAGE_SIZE: u32 = 50;

    pub fn offset(&self) -> u64 {
        u64::from(self.page - 1) * u64::from(self.page_size)
    }

    pub fn limit(&self) -> u64 {
        u64::from(self.page_size)
    }
}

impl TryFrom<PageQuery> for PageParams {
    type Error = ApiError;

    /// Out-of-range values return 400; they are not clamped (COL-001).
    fn try_from(q: PageQuery) -> Result<Self, Self::Error> {
        let page = q.page.unwrap_or(1);
        let page_size = q.page_size.unwrap_or(Self::DEFAULT_PAGE_SIZE);
        let mut details = Vec::new();
        if page < 1 {
            details.push(ErrorDetail::new("page", crate::error::issues::OUT_OF_RANGE));
        }
        if !(1..=Self::MAX_PAGE_SIZE).contains(&page_size) {
            details.push(ErrorDetail::new("page_size", crate::error::issues::OUT_OF_RANGE));
        }
        if details.is_empty() {
            Ok(Self { page, page_size })
        } else {
            Err(ApiError::invalid_request().with_details(details))
        }
    }
}

#[derive(Debug, Clone, Copy, PartialEq, Eq)]
pub enum Direction {
    Asc,
    Desc,
}

/// COL-003: `sort=-created_at,order_number`. A field outside the whitelist or with a `+` prefix returns 400.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct SortSpec(pub Vec<(&'static str, Direction)>);

impl SortSpec {
    pub fn parse(raw: Option<&str>, allowed: &[&'static str], default: SortSpec) -> Result<Self, ApiError> {
        let Some(raw) = raw.filter(|s| !s.is_empty()) else { return Ok(default) };
        let mut out = Vec::new();
        for part in raw.split(',') {
            // "+" in a query string is decoded as a space, so both are rejected.
            if part.starts_with('+') || part.starts_with(' ') {
                return Err(sort_error());
            }
            let (name, dir) = match part.strip_prefix('-') {
                Some(rest) => (rest, Direction::Desc),
                None => (part, Direction::Asc),
            };
            let Some(field) = allowed.iter().copied().find(|f| *f == name) else {
                return Err(sort_error());
            };
            out.push((field, dir));
        }
        Ok(SortSpec(out))
    }
}

fn sort_error() -> ApiError {
    ApiError::invalid_request().with_details(vec![ErrorDetail::new("sort", crate::error::issues::NOT_ALLOWED_VALUE)])
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn pagination_math() {
        let p = Pagination::new(PageParams { page: 2, page_size: 20 }, 1342);
        assert_eq!(p.total_pages, 68);
        assert_eq!(Pagination::new(PageParams { page: 1, page_size: 10 }, 0).total_pages, 0);
    }

    #[test]
    fn page_size_over_limit_is_rejected() {
        let err = PageParams::try_from(PageQuery { page: Some(1), page_size: Some(1000) }).unwrap_err();
        assert_eq!(err.status(), 400);
    }

    #[test]
    fn defaults_to_ten() {
        let p = PageParams::try_from(PageQuery::default()).unwrap();
        assert_eq!(p, PageParams { page: 1, page_size: 10 });
    }

    #[test]
    fn sort_parsing() {
        let allowed = ["created_at", "order_number"];
        let s = SortSpec::parse(Some("-created_at,order_number"), &allowed, SortSpec(vec![])).unwrap();
        assert_eq!(s.0, vec![("created_at", Direction::Desc), ("order_number", Direction::Asc)]);
        assert!(SortSpec::parse(Some("+created_at"), &allowed, SortSpec(vec![])).is_err());
        assert!(SortSpec::parse(Some(" created_at"), &allowed, SortSpec(vec![])).is_err());
        assert!(SortSpec::parse(Some("password"), &allowed, SortSpec(vec![])).is_err());
    }

    #[test]
    fn option_serializes_as_null() {
        let c = CursorPagination { page_size: 20, next_cursor: None, has_more: false };
        assert_eq!(serde_json::to_string(&c).unwrap(), r#"{"page_size":20,"next_cursor":null,"has_more":false}"#);
    }
}
