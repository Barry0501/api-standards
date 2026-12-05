//! tenant_id comes only from the authenticated session. `TenantContext` does not implement `Deserialize`, so it cannot
//! come from the body or query. Only the authentication middleware may call `from_verified_claims`
//! (the ast-grep rule `tenant-context-only-in-auth` blocks other call sites).

use crate::id::Id;

#[derive(Debug, Clone, PartialEq, Eq)]
pub struct TenantContext {
    tenant_id: Id,
    user_id: Id,
    roles: Vec<String>,
}

impl TenantContext {
    /// Call only after the session cookie has been verified (valid, not expired, not logged out).
    pub fn from_verified_claims(tenant_id: Id, user_id: Id, roles: Vec<String>) -> Self {
        Self { tenant_id, user_id, roles }
    }

    pub fn tenant_id(&self) -> &Id {
        &self.tenant_id
    }

    pub fn user_id(&self) -> &Id {
        &self.user_id
    }

    pub fn has_role(&self, role: &str) -> bool {
        self.roles.iter().any(|r| r == role)
    }
}
