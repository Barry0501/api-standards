const express = require("express");
const config = require("../config");
const db = require("../db");
const { actorFrom, recordAudit } = require("../audit");
const { ApiError } = require("../errors");
const { requireSession } = require("../middleware/session");
const { asyncHandler, isSerialId } = require("../util");
const {
  Checker,
  allowQuery,
  pageEnvelope,
  parsePagination,
  parseSort,
  readString,
  requireObject,
} = require("../validation");
const { toStockLevelDto, toWarehouseDto } = require("../dto");

const router = express.Router();

const SORT_COLUMNS = { code: "code", name: "name", created_at: "created_at" };
const STOCK_SORT_COLUMNS = { sku: "p.sku", quantity: "s.quantity", updated_at: "s.updated_at" };
const CODE_RE = /^[A-Z0-9][A-Z0-9-]{1,19}$/;

function warehouseNotFound() {
  return new ApiError(404, "WAREHOUSE_NOT_FOUND", "Warehouse not found.");
}

async function loadWarehouse(tenantId, rawId, client = db.pool, { forUpdate = false } = {}) {
  if (!isSerialId(rawId)) return null;
  return db.one(
    `SELECT * FROM warehouses WHERE id = $1 AND tenant_id = $2 AND deleted_at IS NULL${forUpdate ? " FOR UPDATE" : ""}`,
    [Number(rawId), tenantId],
    client,
  );
}

router.get(
  "/warehouses",
  requireSession,
  asyncHandler(async (req, res) => {
    allowQuery(req.query, ["page", "page_size", "sort", "region"]);
    const { page, pageSize } = parsePagination(req.query);
    const orderBy = parseSort(req.query.sort, SORT_COLUMNS, "code");

    const params = [req.session.tenantId];
    const where = ["tenant_id = $1", "deleted_at IS NULL"];
    if (req.query.region !== undefined) {
      params.push(req.query.region.split(","));
      where.push(`region = ANY($${params.length})`);
    }

    const { n } = await db.one(`SELECT count(*) AS n FROM warehouses WHERE ${where.join(" AND ")}`, params);
    params.push(pageSize, (page - 1) * pageSize);
    const rows = await db.query(
      `SELECT * FROM warehouses WHERE ${where.join(" AND ")} ORDER BY ${orderBy}, id
        LIMIT $${params.length - 1} OFFSET $${params.length}`,
      params,
    );
    res.json(pageEnvelope(rows.map(toWarehouseDto), Number(n), { page, pageSize }));
  }),
);

router.post(
  "/warehouses",
  requireSession,
  asyncHandler(async (req, res) => {
    const body = requireObject(req.body);
    const code = readString(body, "code");
    const name = readString(body, "name");
    const address = readString(body, "address");

    const check = new Checker();
    if (!code) check.fail("code", "REQUIRED");
    else if (!CODE_RE.test(code)) check.fail("code", "INVALID_FORMAT");
    if (!name) check.fail("name", "REQUIRED");
    else if (name.length > 200) check.fail("name", "TOO_LONG");
    if (!address) check.fail("address", "REQUIRED");
    else if (address.length > 500) check.fail("address", "TOO_LONG");
    check.throwIfAny();

    const geo = await fetch(`${config.geocodeUrl}/v1/lookup?q=${encodeURIComponent(address)}`).then((r) => r.json());

    try {
      const row = await db.withTransaction(async (tx) => {
        const inserted = await db.one(
          `INSERT INTO warehouses (tenant_id, code, name, address, region,
                                   created_at, created_by, updated_at, updated_by, version)
           VALUES ($1, $2, $3, $4, $5, now(), $6, now(), $6, 1)
           RETURNING *`,
          [req.session.tenantId, code, name, address, geo.region ?? null, req.session.userId],
          tx,
        );
        await recordAudit(tx, actorFrom(req), {
          action: "WAREHOUSE_CREATED",
          entity: "warehouse",
          entityId: inserted.id,
          before: null,
          after: inserted,
        });
        return inserted;
      });
      res.set("ETag", `"${row.version}"`).json({ data: toWarehouseDto(row) });
    } catch (err) {
      if (err.code === "23505") throw new ApiError(409, "WAREHOUSE_CODE_TAKEN", err.detail);
      throw err;
    }
  }),
);

router.get(
  "/warehouses/:id",
  requireSession,
  asyncHandler(async (req, res) => {
    const row = await loadWarehouse(req.session.tenantId, req.params.id);
    if (!row) throw warehouseNotFound();
    res.json(toWarehouseDto(row));
  }),
);

router.delete(
  "/warehouses/:warehouse_id",
  requireSession,
  asyncHandler(async (req, res) => {
    const row = await db.withTransaction(async (tx) => {
      const current = await loadWarehouse(req.session.tenantId, req.params.warehouse_id, tx, { forUpdate: true });
      if (!current) throw warehouseNotFound();
      const deleted = await db.one(
        `UPDATE warehouses
            SET deleted_at = now(), updated_at = now(), updated_by = $1, version = version + 1
          WHERE id = $2
          RETURNING *`,
        [req.session.userId, current.id],
        tx,
      );
      await recordAudit(tx, actorFrom(req), {
        action: "WAREHOUSE_DELETED",
        entity: "warehouse",
        entityId: current.id,
        before: current,
        after: deleted,
      });
      return deleted;
    });
    res.json({ data: { id: String(row.id), deleted: true } });
  }),
);

router.get(
  "/warehouses/:warehouse_id/stock-levels",
  requireSession,
  asyncHandler(async (req, res) => {
    allowQuery(req.query, ["page", "page_size", "sort"]);
    const { page, pageSize } = parsePagination(req.query);
    const orderBy = parseSort(req.query.sort, STOCK_SORT_COLUMNS, "sku");
    const warehouse = await loadWarehouse(req.session.tenantId, req.params.warehouse_id);
    if (!warehouse) throw warehouseNotFound();

    const from = `FROM stock_levels s JOIN products p ON p.id = s.product_id
                  WHERE s.warehouse_id = $1 AND s.tenant_id = $2 AND s.deleted_at IS NULL AND p.deleted_at IS NULL`;
    const { n } = await db.one(`SELECT count(*) AS n ${from}`, [warehouse.id, req.session.tenantId]);
    const rows = await db.query(
      `SELECT s.*, p.sku, p.price_amount, p.price_currency ${from} ORDER BY ${orderBy}, s.id LIMIT $3 OFFSET $4`,
      [warehouse.id, req.session.tenantId, pageSize, (page - 1) * pageSize],
    );
    res.json(pageEnvelope(rows.map(toStockLevelDto), Number(n), { page, pageSize }));
  }),
);

module.exports = router;
