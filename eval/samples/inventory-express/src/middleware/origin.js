const config = require("../config");
const { ApiError } = require("../errors");

const WRITE_METHODS = new Set(["POST", "PUT", "PATCH", "DELETE"]);

function checkOrigin(req, res, next) {
  if (!WRITE_METHODS.has(req.method)) return next();
  const origin = req.get("Origin");
  if (!origin || !config.allowedOrigins.includes(origin)) {
    return next(new ApiError(403, "FORBIDDEN", "This origin may not send write requests."));
  }
  next();
}

module.exports = { checkOrigin };
