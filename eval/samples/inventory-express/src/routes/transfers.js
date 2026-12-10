const crypto = require("node:crypto");
const express = require("express");
const config = require("../config");
const db = require("../db");
const http = require("../http-client");
const { actorFrom, recordAudit } = require("../audit");
const { ApiError } = require("../errors");
const { requireSession } = require("../middleware/session");
const { asyncHandler, isSerialId, isUuid } = require("../util");
const {
  Checker,
  allowQuery,
  invalid,
  pageEnvelope,
  parseEnumList,
  parsePagination,
  readArray,
  readIfMatch,
  readInteger,
  readString,
  requireObject,
} = require("../validation");
const { toTransferDto } = require("../dto");

const router = express.Router();

const STATUSES = ["in_transit", "completed"];
const SORT_BY = { created_at: "created_at", expected_arrival_date: "expected_arrival_date" };

function transferNotFound() {
  return new ApiError(404, "TRANSFER_NOT_FOUND", "Transfer not found.");
}

async function loadLines(transferIds, client = db.pool) {
  const rows = await db.query(
    "SELECT * FROM transfer_lines WHERE transfer_id = ANY($1) AND deleted_at IS NULL ORDER BY position",
    [transferIds],
    client,
  );
  const byTransfer = new Map();
  for (const row of rows) {
    if (!byTransfer.has(row.transfer_id)) byTransfer.set(row.transfer_id, []);
    byTransfer.get(row.transfer_id).push(row);
  }
  return byTransfer;
}

function readLines(body) {
  const raw = readArray(body, "lines");
  if (raw === undefined || raw === null) return raw;
  return raw.map((line, i) => {
    const path = `lines[${i}]`;
    const source = Array.isArray(line) ? { product_id: line[0], quantity: line[1] } : requireObject(line, path);
    return {
      product_id: readString(source, "product_id", `${path}.product_id`),
      quantity: readInteger(source, "quantity", `${path}.quantity`),
    };
  });
}

router.get(
  "/transfers",
  requireSession,
  asyncHandler(async (req, res) => {
    allowQuery(req.query, ["page", "page_size", "sort_by", "order", "status", "created_at_from", "created_at_to", "tenant_id"]);
    const { page, pageSize } = parsePagination(req.query);
    const tenantId = req.query.tenant_id ?? req.session.tenantId;

    const sortKey = req.query.sort_by ?? "created_at";
    if (!Object.hasOwn(SORT_BY, sortKey)) {
      throw invalid(`Cannot sort by "${sortKey}".`, [{ field: "sort_by", issue: "NOT_ALLOWED_VALUE" }]);
    }
    const direction = req.query.order === "asc" ? "ASC" : "DESC";

    const params = [tenantId];
    const where = ["tenant_id = $1"];
    if (req.query.status !== undefined) {
      params.push(parseEnumList(req.query.status, STATUSES, "status"));
      where.push(`status = ANY($${params.length})`);
    }
    if (req.query.created_at_from !== undefined) {
      params.push(new Date(req.query.created_at_from).toISOString());
      where.push(`created_at >= $${params.length}`);
    }
    if (req.query.created_at_to !== undefined) {
      params.push(new Date(req.query.created_at_to).toISOString());
      where.push(`created_at < $${params.length}`);
    }

    const { n } = await db.one(`SELECT count(*) AS n FROM transfers WHERE ${where.join(" AND ")}`, params);
    params.push(pageSize, (page - 1) * pageSize);
    const rows = await db.query(
      `SELECT * FROM transfers WHERE ${where.join(" AND ")} ORDER BY ${SORT_BY[sortKey]} ${direction}, id
        LIMIT $${params.length - 1} OFFSET $${params.length}`,
      params,
    );
    const lines = await loadLines(rows.map((row) => row.id));
    const items = rows.map((row) => toTransferDto(row, lines.get(row.id) ?? []));
    res.json(pageEnvelope(items, Number(n), { page, pageSize }));
  }),
);

router.post(
  "/transfers",
  requireSession,
  asyncHandler(async (req, res) => {
    const body = requireObject(req.body);
    const sourceId = readString(body, "source_warehouse_id");
    const destinationId = readString(body, "destination_warehouse_id");
    const expectedArrivalDate = readString(body, "expected_arrival_date");
    const note = readString(body, "note") ?? null;
    const lines = readLines(body);

    const check = new Checker();
    if (!sourceId) check.fail("source_warehouse_id", "REQUIRED");
    if (!destinationId) check.fail("destination_warehouse_id", "REQUIRED");
    else if (destinationId === sourceId) check.fail("destination_warehouse_id", "NOT_ALLOWED_VALUE");
    if (!expectedArrivalDate) check.fail("expected_arrival_date", "REQUIRED");
    else check.date("expected_arrival_date", expectedArrivalDate);
    if (note !== null && note.length > 500) check.fail("note", "TOO_LONG");
    if (!lines || lines.length === 0) check.fail("lines", "REQUIRED");
    else if (lines.length > 100) check.fail("lines", "OUT_OF_RANGE");
    else {
      const seen = new Set();
      lines.forEach((line, i) => {
        if (!line.product_id) check.fail(`lines[${i}].product_id`, "REQUIRED");
        else if (!isUuid(line.product_id)) check.fail(`lines[${i}].product_id`, "INVALID_FORMAT");
        else if (seen.has(line.product_id)) check.fail(`lines[${i}].product_id`, "NOT_ALLOWED_VALUE");
        else seen.add(line.product_id);
        if (line.quantity === undefined || line.quantity === null) check.fail(`lines[${i}].quantity`, "REQUIRED");
        else if (line.quantity <= 0) check.fail(`lines[${i}].quantity`, "MUST_BE_POSITIVE");
        else if (line.quantity > 100000) check.fail(`lines[${i}].quantity`, "OUT_OF_RANGE");
      });
    }
    check.throwIfAny();

    const tenantId = req.session.tenantId;
    const actor = actorFrom(req);
    const id = crypto.randomUUID();
    const result = await db.withTransaction(async (tx) => {
      const source = isSerialId(sourceId)
        ? await db.one("SELECT id FROM warehouses WHERE id = $1 AND tenant_id = $2 AND deleted_at IS NULL", [Number(sourceId), tenantId], tx)
        : null;
      const destination = isSerialId(destinationId)
        ? await db.one("SELECT id FROM warehouses WHERE id = $1 AND tenant_id = $2 AND deleted_at IS NULL", [Number(destinationId), tenantId], tx)
        : null;
      const missing = new Checker();
      if (!source) missing.fail("source_warehouse_id", "NOT_ALLOWED_VALUE");
      if (!destination) missing.fail("destination_warehouse_id", "NOT_ALLOWED_VALUE");
      missing.throwIfAny();

      for (const line of lines) {
        const stock = await db.one(
          `SELECT * FROM stock_levels
            WHERE tenant_id = $1 AND warehouse_id = $2 AND product_id = $3 AND deleted_at IS NULL
            FOR UPDATE`,
          [tenantId, source.id, line.product_id],
          tx,
        );
        if (!stock || stock.quantity < line.quantity) {
          throw new ApiError(409, "STOCK_TOO_LOW", "The source warehouse does not hold enough stock for a line.");
        }
        const updated = await db.one(
          `UPDATE stock_levels
              SET quantity = quantity - $1, updated_at = now(), updated_by = $2, version = version + 1
            WHERE id = $3
            RETURNING *`,
          [line.quantity, actor.actorId, stock.id],
          tx,
        );
        await recordAudit(tx, actor, { action: "STOCK_LEVEL_UPDATED", entity: "stock_level", entityId: stock.id, before: stock, after: updated });
      }

      const transfer = await db.one(
        `INSERT INTO transfers (id, tenant_id, source_warehouse_id, destination_warehouse_id, status,
                                expected_arrival_date, note, created_at, created_by, updated_at, version)
         VALUES ($1, $2, $3, $4, 'in_transit', $5, $6, now(), $7, now(), 1)
         RETURNING *`,
        [id, tenantId, source.id, destination.id, expectedArrivalDate, note, actor.actorId],
        tx,
      );
      const savedLines = [];
      for (const [position, line] of lines.entries()) {
        savedLines.push(
          await db.one(
            `INSERT INTO transfer_lines (id, tenant_id, transfer_id, position, product_id, quantity,
                                         created_at, created_by, updated_at, updated_by, version)
             VALUES ($1, $2, $3, $4, $5, $6, now(), $7, now(), $7, 1)
             RETURNING *`,
            [crypto.randomUUID(), tenantId, id, position, line.product_id, line.quantity, actor.actorId],
            tx,
          ),
        );
      }
      await recordAudit(tx, actor, { action: "TRANSFER_CREATED", entity: "transfer", entityId: id, before: null, after: { ...transfer, lines: savedLines } });
      await http.postJson(`${config.notifyUrl}/events`, { type: "transfer.created", tenant_id: tenantId, transfer_id: id });
      return { transfer, lines: savedLines };
    });

    res
      .status(201)
      .location(`/transfers/${id}`)
      .set("ETag", `"${result.transfer.version}"`)
      .json({ data: toTransferDto(result.transfer, result.lines) });
  }),
);

router.get(
  "/transfers/:transfer_id",
  requireSession,
  asyncHandler(async (req, res) => {
    if (!isUuid(req.params.transfer_id)) throw transferNotFound();
    const row = await db.one("SELECT * FROM transfers WHERE id = $1 AND tenant_id = $2", [
      req.params.transfer_id,
      req.session.tenantId,
    ]);
    if (!row) throw transferNotFound();
    const lines = await loadLines([row.id]);
    res.set("ETag", `"${row.version}"`).json({ data: toTransferDto(row, lines.get(row.id) ?? []) });
  }),
);

router.post(
  "/transfers/:transfer_id/complete",
  requireSession,
  asyncHandler(async (req, res) => {
    const expectedVersion = readIfMatch(req);
    if (!isUuid(req.params.transfer_id)) throw transferNotFound();
    const actor = actorFrom(req);
    const result = await db.withTransaction(async (tx) => {
      const current = await db.one("SELECT * FROM transfers WHERE id = $1 FOR UPDATE", [req.params.transfer_id], tx);
      if (!current) throw transferNotFound();
      if (current.version !== expectedVersion) {
        throw new ApiError(412, "VERSION_CONFLICT", "The transfer was changed by someone else. Reload it and try again.");
      }
      if (current.status === "completed") return { alreadyCompleted: true };

      const lines = (await loadLines([current.id], tx)).get(current.id) ?? [];
      for (const line of lines) {
        const before = await db.one(
          "SELECT * FROM stock_levels WHERE warehouse_id = $1 AND product_id = $2 FOR UPDATE",
          [current.destination_warehouse_id, line.product_id],
          tx,
        );
        const after = await db.one(
          `INSERT INTO stock_levels (id, tenant_id, warehouse_id, product_id, quantity,
                                     created_at, created_by, updated_at, updated_by, version)
           VALUES (gen_random_uuid(), $1, $2, $3, $4, now(), $5, now(), $5, 1)
           ON CONFLICT (warehouse_id, product_id) DO UPDATE
              SET quantity = stock_levels.quantity + EXCLUDED.quantity, deleted_at = NULL,
                  updated_at = now(), updated_by = $5, version = stock_levels.version + 1
           RETURNING *`,
          [current.tenant_id, current.destination_warehouse_id, line.product_id, line.quantity, actor.actorId],
          tx,
        );
        await recordAudit(tx, actor, { action: "STOCK_LEVEL_UPDATED", entity: "stock_level", entityId: after.id, before, after });
      }
      const updated = await db.one(
        `UPDATE transfers SET status = 'completed', completed_at = now(), updated_at = now(), version = version + 1
          WHERE id = $1
          RETURNING *`,
        [current.id],
        tx,
      );
      await recordAudit(tx, actor, { action: "TRANSFER_COMPLETED", entity: "transfer", entityId: current.id, before: current, after: updated });
      return { transfer: updated, lines };
    });

    if (result.alreadyCompleted) {
      return res.json({ data: { completed: false, reason: "The transfer is already completed." } });
    }
    res.set("ETag", `"${result.transfer.version}"`).json({ data: toTransferDto(result.transfer, result.lines) });
  }),
);

module.exports = router;
