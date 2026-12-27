// Rule table for the Spectral ruleset of API Conventions v1.0, and the builders that apply a project's config.
// Kept apart from ruleset.mjs because Spectral cannot load an entry ruleset that has named exports
// next to its default export ("exports is not defined").
// Rule name = rule code in the standard; rule text: api-standards/docs/rules.md#<code>. Severity by group:
//   Group 1 → error (CI fail), Group 2 → warn (needs an approved waiver), Group 3 → info.
import * as f from "./functions/index.mjs";

const G1 = "error";
const G2 = "warn";
const G3 = "info";

// [code, description, group, function, options]
const RULES = [
  ["gen-002", "Use shared schemas via $ref; do not redefine them", G1, f.gen002SharedSchemas, { resolved: false }],

  ["url-001", "URLs start with the major version (/v1)", G1, f.url001VersionPrefix],
  ["url-002", "Lowercase, hyphen-separated", G1, f.url002KebabCase],
  ["url-003", "Resources are plural nouns", G1, f.url003PluralResources],
  ["url-004", "No verbs for CRUD operations", G1, f.url004NoCrudVerbs],
  ["url-005", "Path and query parameters use snake_case", G1, f.url005ParamSnakeCase],
  ["url-006", "No trailing / and no format extension", G1, f.url006NoTrailingSlash],
  ["url-007", "Non-CRUD actions use POST", G2, f.url007ActionPost],
  ["url-008", "Nest at most 2 levels", G3, f.url008MaxDepth],

  ["mth-001", "Use only the five standard methods", G1, f.mth001AllowedMethods],
  ["mth-002", "GET has no body", G1, f.mth002GetNoBody],
  ["mth-003", "POST that creates returns 201", G1, f.mth003PostCreate201],
  ["mth-005", "PUT only for full replacement: every body field is required", G1, f.mth005PutFullReplacement],
  ["mth-006", "DELETE returns 204", G1, f.mth006Delete204],

  ["sts-001", "Never return 2xx on failure", G1, f.sts001No2xxError],
  ["sts-002", "Use only status codes from the allowed list", G1, f.sts002AllowedCodes],

  ["res-001", "Response wrapped in data, with only allowed top-level keys", G1, f.res001DataEnvelope],
  ["res-002", "List responses include pagination", G1, f.res002ListPagination],
  ["res-004", "Request body is not wrapped", G1, f.res004RequestNoEnvelope],
  ["res-005", "After a write, return the object in its new state", G3, f.res005WriteReturnsResource],

  ["dat-001", "Field names in snake_case", G1, f.dat001SnakeCaseProperties],
  ["dat-002", "Timestamps in RFC 3339 UTC", G1, f.dat002Timestamp],
  ["dat-003", "Dates use YYYY-MM-DD", G1, f.dat003DateFields],
  ["dat-004", "Time field naming", G3, f.dat004TimeFieldNaming],
  ["dat-005", "Money is an integer with a currency code", G1, f.dat005Money],
  ["dat-006", "IDs are strings", G1, f.dat006IdString],
  ["dat-007", "Enums are UPPER_SNAKE_CASE strings", G1, f.dat007EnumUpperSnake],
  ["dat-008", "null for empty values, [] for empty lists", G1, f.dat008AllFieldsPresent],

  ["err-001", "Standard error format", G1, f.err001ErrorFormat],
  ["err-002", "Error codes in UPPER_SNAKE_CASE", G1, f.err002ErrorCodePattern],

  ["col-001", "Every list must be paginated", G1, f.col001Pagination],
  ["col-002", "Pagination structure", G1, f.col002PaginationShape],
  ["col-003", "Sorting via the sort parameter", G1, f.col003Sort],
  ["col-004", "Cursor pagination for infinite-scroll lists", G1, f.col004CursorPagination],
  ["col-005", "Filtering via parameters named after fields", G2, f.col005FilterNaming],

  ["hdr-001", "X-Request-Id on every response", G1, f.hdr001RequestId],
  ["hdr-002", "Content-Type JSON", G1, f.hdr002ContentType],
  ["hdr-003", "Authentication: session cookie for browsers, bearer token for other clients", G1, f.hdr003SessionCookie],
  ["hdr-004", "Idempotency-Key for critical writes", G1, f.hdr004IdempotencyKey],
  ["hdr-005", "ETag and If-Match for resources with a version", G1, f.hdr005EtagIfMatch],
  ["hdr-007", "Location, Retry-After, Deprecation and Sunset", G3, f.hdr007LocationRetryAfter],
  ["hdr-008", "Custom headers", G1, f.hdr008CustomHeaders],

  ["rel-006", "Long-running jobs use 202 + job", G2, f.rel006AsyncJob],
];

export const RULE_TABLE = RULES.map(([id, description, severity]) => ({ id, description, severity }));

// Per-project options, from the project's api-standards config (see scripts/project_config.py).
// Only project facts go here, such as its vocabulary; nothing here can turn a rule off.
function optionsFor(config = {}) {
  const allowlist = [...(config.plural_allowlist ?? [])];
  const prefixes = [...(config.path_prefixes ?? [])];
  const cookieName = config.session_cookie_name ?? f.DEFAULT_SESSION_COOKIE_NAME;
  return { "url-003": { allowlist, prefixes }, "url-007": { allowlist }, "url-008": { allowlist, prefixes, pluralWords: allowlist }, "mth-003": { allowlist }, "hdr-003": { cookieName } };
}

// Code → function mapping with the options that apply, used by makeRuleset, tests and scripts that run without Spectral.
export function makeRuleFunctions(config = {}) {
  const options = optionsFor(config);
  return RULES.map(([id, description, severity, fn, extra = {}]) => ({
    id, description, severity, fn, resolved: extra.resolved !== false, options: options[id] ?? {},
  }));
}

export function makeRuleset(config = {}) {
  return {
    rules: Object.fromEntries(
      makeRuleFunctions(config).map(({ id, description, severity, fn, resolved, options }) => [
        id,
        {
          description: `${id.toUpperCase()} ${description}`,
          message: `${id.toUpperCase()}: {{error}} (api-standards/docs/rules.md#${id})`,
          severity,
          given: "$",
          ...(resolved ? {} : { resolved: false }),
          then: { function: fn, ...(Object.keys(options).length ? { functionOptions: options } : {}) },
        },
      ]),
    ),
  };
}

export const RULE_FUNCTIONS = makeRuleFunctions();

