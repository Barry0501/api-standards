const { ApiError } = require("../errors");

const BODY_METHODS = new Set(["POST", "PUT", "PATCH"]);

function requireJsonBody(req, res, next) {
  if (BODY_METHODS.has(req.method) && req.is("application/json") === false) {
    return next(new ApiError(400, "INVALID_REQUEST", "Content-Type must be application/json."));
  }
  next();
}

module.exports = { requireJsonBody };
