const { DependencyError } = require("./errors");

async function postJson(url, body, { timeoutMs = 3000 } = {}) {
  let response;
  try {
    response = await fetch(url, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
      signal: AbortSignal.timeout(timeoutMs),
    });
  } catch (err) {
    throw new DependencyError(new URL(url).host, err);
  }
  if (!response.ok) throw new DependencyError(new URL(url).host, new Error(`HTTP ${response.status}`));
  return response.status === 204 ? null : response.json();
}

module.exports = { postJson };
