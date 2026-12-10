const { Pool, types } = require("pg");
const config = require("./config");

// DATE columns stay "YYYY-MM-DD" strings instead of local-midnight Date objects.
types.setTypeParser(1082, (value) => value);

const pool = new Pool({
  connectionString: config.databaseUrl,
  max: 20,
  connectionTimeoutMillis: 2000,
  statement_timeout: 5000,
  query_timeout: 6000,
});

async function query(text, params = [], client = pool) {
  const result = await client.query(text, params);
  return result.rows;
}

async function one(text, params = [], client = pool) {
  const rows = await query(text, params, client);
  return rows[0] ?? null;
}

async function withTransaction(work) {
  const client = await pool.connect();
  try {
    await client.query("BEGIN");
    const result = await work(client);
    await client.query("COMMIT");
    return result;
  } catch (err) {
    await client.query("ROLLBACK");
    throw err;
  } finally {
    client.release();
  }
}

module.exports = { pool, query, one, withTransaction };
