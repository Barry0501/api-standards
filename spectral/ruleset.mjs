// Spectral ruleset for API Conventions v1.0.
// Rule name = rule code in the standard; rule text: api-standards/docs/rules.md#<code>. Severity by group:
//   Group 1 → error (CI fail), Group 2 → warn (needs an approved exception), Group 3 → info.
// Run: spectral lint api/openapi.yaml --ruleset spectral/ruleset.mjs
import { makeRuleset } from "./rules.mjs";

// Shared defaults, without a project config. A project's CI uses the generated ruleset.project.mjs instead
// (scripts/project_config.py --emit-ruleset), which applies its api-standards.config.yaml.
// Spectral needs this entry file to have a default export only; the rule table is in rules.mjs.
export default makeRuleset();
