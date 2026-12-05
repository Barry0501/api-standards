//! REL-007: every HTTP client must be created here so it always has a timeout.
//! The ast-grep rule `rel-007-shared-http-client` blocks `reqwest::Client::new()` and
//! `reqwest::Client::builder()` everywhere else.

use std::time::Duration;

#[derive(Debug, Clone, Copy)]
pub struct HttpClientConfig {
    pub connect_timeout: Duration,
    pub request_timeout: Duration,
}

impl Default for HttpClientConfig {
    fn default() -> Self {
        Self { connect_timeout: Duration::from_secs(2), request_timeout: Duration::from_secs(10) }
    }
}

pub fn http_client(config: HttpClientConfig) -> reqwest::Result<reqwest::Client> {
    reqwest::Client::builder().connect_timeout(config.connect_timeout).timeout(config.request_timeout).build()
}
