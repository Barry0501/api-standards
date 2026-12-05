//! REL-002: required audit columns and an audit record for every write operation.
//! A service's base repository uses these types to write the audit record automatically in the same
//! transaction as the write (REL-001). The `check_migrations.py` script checks the database side.

use crate::{Id, Timestamp};
use serde::Serialize;

/// Columns required on every business table.
pub const REQUIRED_COLUMNS: [&str; 7] =
    ["created_at", "created_by", "updated_at", "updated_by", "deleted_at", "version", "tenant_id"];

#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize)]
#[serde(rename_all = "SCREAMING_SNAKE_CASE")]
pub enum AuditAction {
    Create,
    Update,
    Delete,
    StateTransition,
}

#[derive(Debug, Clone, Serialize)]
pub struct AuditEntry {
    pub tenant_id: Id,
    pub actor_id: Id,
    pub occurred_at: Timestamp,
    pub action: AuditAction,
    pub resource_type: &'static str,
    pub resource_id: Id,
    pub before: Option<serde_json::Value>,
    pub after: Option<serde_json::Value>,
    pub trace_id: String,
    pub ip: Option<String>,
}

/// The base repository implements this trait; every write goes through `record` in the same transaction.
pub trait AuditSink {
    type Error;
    fn record(&mut self, entry: AuditEntry) -> Result<(), Self::Error>;
}
