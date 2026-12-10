const { ApiError } = require("./errors");

const DATE_RE = /^\d{4}-\d{2}-\d{2}$/;
const TIMESTAMP_RE = /^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(\.\d{1,6})?Z$/;

function invalid(message, details = []) {
  return new ApiError(400, "INVALID_REQUEST", message, details);
}

function typeError(path, expected) {
  return invalid(`${path} must be ${expected}.`, [{ field: path, issue: "INVALID_FORMAT" }]);
}

function requireObject(value, path = null) {
  if (value === null || typeof value !== "object" || Array.isArray(value)) {
    if (path) throw typeError(path, "a JSON object");
    throw invalid("The request body must be a JSON object.");
  }
  return value;
}

function readString(source, field, path = field) {
  const value = source[field];
  if (value === undefined || value === null) return value;
  if (typeof value !== "string") throw typeError(path, "a string");
  return value;
}

function readInteger(source, field, path = field) {
  const value = source[field];
  if (value === undefined || value === null) return value;
  if (!Number.isSafeInteger(value)) throw typeError(path, "an integer");
  return value;
}

function readArray(source, field, path = field) {
  const value = source[field];
  if (value === undefined || value === null) return value;
  if (!Array.isArray(value)) throw typeError(path, "an array");
  return value;
}

function readMoney(source, field, path = field) {
  const value = source[field];
  if (value === undefined || value === null) return value;
  requireObject(value, path);
  return {
    amount: readInteger(value, "amount", `${path}.amount`),
    currency: readString(value, "currency", `${path}.currency`),
  };
}

class Checker {
  constructor() {
    this.details = [];
  }

  fail(field, issue) {
    this.details.push({ field, issue });
  }

  money(field, money) {
    if (money.amount === undefined || money.amount === null) this.fail(`${field}.amount`, "REQUIRED");
    else if (money.amount <= 0) this.fail(`${field}.amount`, "MUST_BE_POSITIVE");
    if (money.currency === undefined || money.currency === null) this.fail(`${field}.currency`, "REQUIRED");
    else if (money.currency !== "VND") this.fail(`${field}.currency`, "NOT_ALLOWED_VALUE");
  }

  date(field, value) {
    const parsed = DATE_RE.test(value) ? new Date(`${value}T00:00:00Z`) : null;
    if (!parsed || Number.isNaN(parsed.getTime()) || parsed.toISOString().slice(0, 10) !== value) {
      this.fail(field, "INVALID_FORMAT");
    }
  }

  throwIfAny() {
    if (this.details.length) {
      throw new ApiError(422, "VALIDATION_FAILED", "Some fields are invalid.", this.details);
    }
  }
}

function allowQuery(query, allowed) {
  for (const [key, value] of Object.entries(query)) {
    if (!allowed.includes(key)) {
      throw invalid(`Unknown query parameter: ${key}.`, [{ field: key, issue: "NOT_ALLOWED_VALUE" }]);
    }
    if (typeof value !== "string") {
      throw invalid(`${key} must be given once, as a plain value.`, [{ field: key, issue: "INVALID_FORMAT" }]);
    }
  }
}

function parsePositiveInt(raw, field) {
  if (!/^[1-9][0-9]{0,8}$/.test(raw)) {
    throw invalid(`${field} must be a positive integer.`, [{ field, issue: "INVALID_FORMAT" }]);
  }
  return Number(raw);
}

function parsePagination(query) {
  const page = query.page === undefined ? 1 : parsePositiveInt(query.page, "page");
  const pageSize = query.page_size === undefined ? 10 : parsePositiveInt(query.page_size, "page_size");
  if (pageSize > 50) {
    throw invalid("page_size must be at most 50.", [{ field: "page_size", issue: "OUT_OF_RANGE" }]);
  }
  return { page, pageSize };
}

function parseSort(raw, columns, fallback) {
  const clauses = [];
  for (const part of (raw ?? fallback).split(",")) {
    const descending = part.startsWith("-");
    const name = descending ? part.slice(1) : part;
    if (!Object.hasOwn(columns, name)) {
      throw invalid(`Cannot sort by "${part}".`, [{ field: "sort", issue: "NOT_ALLOWED_VALUE" }]);
    }
    clauses.push(`${columns[name]} ${descending ? "DESC" : "ASC"}`);
  }
  return clauses.join(", ");
}

function parseEnumList(raw, allowed, field) {
  const values = raw.split(",");
  for (const value of values) {
    if (!allowed.includes(value)) {
      throw invalid(`${field} has an unknown value: ${value}.`, [{ field, issue: "NOT_ALLOWED_VALUE" }]);
    }
  }
  return values;
}

function parseTimestamp(raw, field) {
  if (!TIMESTAMP_RE.test(raw) || Number.isNaN(Date.parse(raw))) {
    throw invalid(`${field} must be an RFC 3339 UTC timestamp.`, [{ field, issue: "INVALID_FORMAT" }]);
  }
  return raw;
}

function readIfMatch(req) {
  const raw = req.get("If-Match");
  if (raw === undefined) throw new ApiError(400, "IF_MATCH_REQUIRED", "Send If-Match with the ETag you last read.");
  const match = /^"([1-9][0-9]{0,8})"$/.exec(raw);
  return match ? Number(match[1]) : null;
}

function pageEnvelope(items, totalItems, { page, pageSize }) {
  return {
    data: items,
    pagination: {
      page,
      page_size: pageSize,
      total_items: totalItems,
      total_pages: Math.ceil(totalItems / pageSize),
    },
  };
}

module.exports = {
  Checker,
  allowQuery,
  invalid,
  pageEnvelope,
  parseEnumList,
  parsePagination,
  parsePositiveInt,
  parseSort,
  parseTimestamp,
  readArray,
  readIfMatch,
  readInteger,
  readMoney,
  readString,
  requireObject,
};
