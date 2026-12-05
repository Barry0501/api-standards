//! DAT-002: timestamps are RFC 3339 in UTC, ending in Z.
//! DAT-003: dates without a time use the form YYYY-MM-DD.

use serde::{Deserialize, Deserializer, Serialize, Serializer};
use time::format_description::well_known::Rfc3339;
use time::macros::format_description;
use time::{OffsetDateTime, UtcOffset};

#[derive(Debug, Clone, Copy, PartialEq, Eq, PartialOrd, Ord, Hash)]
pub struct Timestamp(OffsetDateTime);

impl Timestamp {
    pub fn now() -> Self {
        Self(OffsetDateTime::now_utc())
    }

    /// Every timestamp is converted to UTC on creation.
    pub fn from_datetime(value: OffsetDateTime) -> Self {
        Self(value.to_offset(UtcOffset::UTC))
    }

    pub fn as_datetime(&self) -> OffsetDateTime {
        self.0
    }
}

impl Serialize for Timestamp {
    fn serialize<S: Serializer>(&self, serializer: S) -> Result<S::Ok, S::Error> {
        let text = self.0.to_offset(UtcOffset::UTC).format(&Rfc3339).map_err(serde::ser::Error::custom)?;
        serializer.serialize_str(&text)
    }
}

impl<'de> Deserialize<'de> for Timestamp {
    fn deserialize<D: Deserializer<'de>>(deserializer: D) -> Result<Self, D::Error> {
        let text = String::deserialize(deserializer)?;
        if !text.ends_with('Z') {
            return Err(serde::de::Error::custom("timestamp must be in UTC, ending in Z"));
        }
        let value = OffsetDateTime::parse(&text, &Rfc3339).map_err(serde::de::Error::custom)?;
        Ok(Timestamp(value))
    }
}

#[derive(Debug, Clone, Copy, PartialEq, Eq, PartialOrd, Ord, Hash)]
pub struct Date(time::Date);

const DATE_FORMAT: &[time::format_description::FormatItem<'static>] = format_description!("[year]-[month]-[day]");

impl Date {
    pub fn new(value: time::Date) -> Self {
        Self(value)
    }

    pub fn as_date(&self) -> time::Date {
        self.0
    }
}

impl Serialize for Date {
    fn serialize<S: Serializer>(&self, serializer: S) -> Result<S::Ok, S::Error> {
        let text = self.0.format(DATE_FORMAT).map_err(serde::ser::Error::custom)?;
        serializer.serialize_str(&text)
    }
}

impl<'de> Deserialize<'de> for Date {
    fn deserialize<D: Deserializer<'de>>(deserializer: D) -> Result<Self, D::Error> {
        let text = String::deserialize(deserializer)?;
        time::Date::parse(&text, DATE_FORMAT).map(Date).map_err(serde::de::Error::custom)
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    use time::macros::datetime;

    #[test]
    fn serializes_in_utc_with_z() {
        let ts = Timestamp::from_datetime(datetime!(2026-12-04 10:00:00 +07:00));
        assert_eq!(serde_json::to_string(&ts).unwrap(), "\"2026-12-04T03:00:00Z\"");
    }

    #[test]
    fn rejects_non_utc_input() {
        assert!(serde_json::from_str::<Timestamp>("\"2026-12-04T10:00:00+07:00\"").is_err());
    }

    #[test]
    fn date_round_trip() {
        let d: Date = serde_json::from_str("\"2026-12-04\"").unwrap();
        assert_eq!(serde_json::to_string(&d).unwrap(), "\"2026-12-04\"");
    }
}
