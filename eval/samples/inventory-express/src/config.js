module.exports = {
  port: Number(process.env.PORT || 8080),
  databaseUrl: process.env.DATABASE_URL,
  allowedOrigins: (process.env.ALLOWED_ORIGINS || "")
    .split(",")
    .map((origin) => origin.trim())
    .filter(Boolean),
  sessionCookieName: "__Host-inv_session",
  sessionTtlHours: 12,
  notifyUrl: process.env.NOTIFY_URL,
  geocodeUrl: process.env.GEOCODE_URL,
};
