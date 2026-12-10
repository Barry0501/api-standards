class ApiError extends Error {
  constructor(status, code, message, details = []) {
    super(message);
    this.status = status;
    this.code = code;
    this.details = details;
  }
}

class DependencyError extends Error {
  constructor(service, cause) {
    super(`${service} is unavailable`);
    this.service = service;
    this.cause = cause;
  }
}

const DB_UNAVAILABLE_CODES = new Set(["ECONNREFUSED", "ETIMEDOUT", "57014", "57P01", "53300"]);

function isDependencyFailure(err) {
  if (err instanceof DependencyError) return true;
  if (DB_UNAVAILABLE_CODES.has(err.code)) return true;
  return typeof err.message === "string" && err.message.includes("timeout exceeded when trying to connect");
}

function sendError(req, res, status, code, message, details = []) {
  res.status(status).json({ error: { code, message, details, trace_id: req.id ?? null } });
}

function notFoundHandler(req, res) {
  sendError(req, res, 404, "NOT_FOUND", "The requested resource was not found.");
}

// eslint-disable-next-line no-unused-vars
function errorHandler(err, req, res, next) {
  if (res.headersSent) return next(err);
  if (err instanceof ApiError) {
    return sendError(req, res, err.status, err.code, err.message, err.details);
  }
  if (err.type === "entity.parse.failed") {
    return sendError(req, res, 400, "INVALID_REQUEST", "The request body is not valid JSON.");
  }
  if (err.type && err.status >= 400 && err.status < 500) {
    return sendError(req, res, 400, "INVALID_REQUEST", "The request body could not be read.");
  }
  if (isDependencyFailure(err)) {
    res.set("Retry-After", "5");
    return sendError(req, res, 503, "SERVICE_UNAVAILABLE", "A dependency is temporarily unavailable. Try again later.");
  }
  console.error(JSON.stringify({ level: "error", trace_id: req.id, name: err.name, message: err.message, stack: err.stack }));
  return sendError(req, res, 500, "INTERNAL_ERROR", "An unexpected error occurred.");
}

module.exports = { ApiError, DependencyError, errorHandler, notFoundHandler };
