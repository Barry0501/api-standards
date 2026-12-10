const UUID_RE = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;
const SERIAL_RE = /^[1-9][0-9]{0,8}$/;

function asyncHandler(handler) {
  return (req, res, next) => Promise.resolve(handler(req, res, next)).catch(next);
}

function isUuid(value) {
  return typeof value === "string" && UUID_RE.test(value);
}

function isSerialId(value) {
  return typeof value === "string" && SERIAL_RE.test(value);
}

module.exports = { asyncHandler, isUuid, isSerialId };
