const crypto = require("node:crypto");
const express = require("express");
const db = require("../db");
const { actorFrom, recordAudit } = require("../audit");
const { ApiError } = require("../errors");
const { requireSession } = require("../middleware/session");
const { asyncHandler, isUuid } = require("../util");
const {
  Checker,
  allowQuery,
  pageEnvelope,
  parseEnumList,
  parsePositiveInt,
  parseSort,
  readIfMatch,
  readMoney,
  readString,
  requireObject,
} = require("../validation");
const { toProductDto } = require("../dto");

const router = express.Router();

const SORT_COLUMNS = { created_at: "created_at", name: "name", sku: "sku" };
const STATUSES = ["ACTIVE", "ARCHIVED"];
const SKU_RE = /^[A-Z0-9][A-Z0-9-]{1,39}$/;

function productNotFound() {
  return new ApiError(404, "PRODUCT_NOT_FOUND", "Product not found.");
}

function versionConflict() {
  return new ApiError(412, "VERSION_CONFLICT", "The product was changed by someone else. Reload it and try again.");
}

async function loadProduct(req, client = db.pool, { forUpdate = false } = {}) {
  if (!isUuid(req.params.product_id)) return null;
  return db.one(
    `SELECT * FROM products WHERE id = $1 AND tenant_id = $2 AND deleted_at IS NULL${forUpdate ? " FOR UPDATE" : ""}`,
    [req.params.product_id, req.session.tenantId],
    client,
  );
}

function sendProduct(res, status, row) {
  res.status(status).set("ETag", `"${row.version}"`).json({ data: toProductDto(row) });
}

router.get(
  "/products",
  requireSession,
  asyncHandler(async (req, res) => {
    allowQuery(req.query, ["page", "page_size", "sort", "status", "sku"]);
    const page = req.query.page === undefined ? 1 : parsePositiveInt(req.query.page, "page");
    const pageSize = Math.min(req.query.page_size === undefined ? 10 : parsePositiveInt(req.query.page_size, "page_size"), 50);
    const orderBy = parseSort(req.query.sort, SORT_COLUMNS, "-created_at");

    const params = [req.session.tenantId];
    const where = ["tenant_id = $1", "deleted_at IS NULL"];
    if (req.query.status !== undefined) {
      params.push(parseEnumList(req.query.status, STATUSES, "status"));
      where.push(`status = ANY($${params.length})`);
    }
    if (req.query.sku !== undefined) {
      params.push(req.query.sku.split(","));
      where.push(`sku = ANY($${params.length})`);
    }

    const { n } = await db.one(`SELECT count(*) AS n FROM products WHERE ${where.join(" AND ")}`, params);
    params.push(pageSize, (page - 1) * pageSize);
    const rows = await db.query(
      `SELECT * FROM products WHERE ${where.join(" AND ")} ORDER BY ${orderBy}, id
        LIMIT $${params.length - 1} OFFSET $${params.length}`,
      params,
    );
    res.json(pageEnvelope(rows.map(toProductDto), Number(n), { page, pageSize }));
  }),
);

router.post(
  "/products",
  requireSession,
  asyncHandler(async (req, res) => {
    const body = requireObject(req.body);
    const sku = readString(body, "sku");
    const name = readString(body, "name");
    const description = readString(body, "description") ?? null;
    const price = readMoney(body, "price");

    const check = new Checker();
    if (!sku) check.fail("sku", "REQUIRED");
    else if (!SKU_RE.test(sku)) check.fail("sku", "INVALID_FORMAT");
    if (!name) check.fail("name", "REQUIRED");
    else if (name.length > 200) check.fail("name", "TOO_LONG");
    if (description !== null && description.length > 2000) check.fail("description", "TOO_LONG");
    if (!price) check.fail("price", "REQUIRED");
    else check.money("price", price);
    check.throwIfAny();

    const id = crypto.randomUUID();
    const row = await db.withTransaction(async (tx) => {
      const inserted = await db.one(
        `INSERT INTO products (id, tenant_id, sku, name, description, status, price_amount, price_currency,
                               created_at, created_by, updated_at, updated_by, version)
         VALUES ($1, $2, $3, $4, $5, 'ACTIVE', $6, $7, now(), $8, now(), $8, 1)
         ON CONFLICT DO NOTHING
         RETURNING *`,
        [id, req.session.tenantId, sku, name, description, price.amount, price.currency, req.session.userId],
        tx,
      );
      if (!inserted) throw new ApiError(409, "PRODUCT_SKU_TAKEN", "Another product already uses this SKU.");
      await recordAudit(tx, actorFrom(req), {
        action: "PRODUCT_CREATED",
        entity: "product",
        entityId: id,
        before: null,
        after: inserted,
      });
      return inserted;
    });

    res.location(`/products/${row.id}`);
    sendProduct(res, 201, row);
  }),
);

router.get(
  "/products/:product_id",
  requireSession,
  asyncHandler(async (req, res) => {
    const row = await loadProduct(req);
    if (!row) throw productNotFound();
    sendProduct(res, 200, row);
  }),
);

router.patch(
  "/products/:product_id",
  requireSession,
  asyncHandler(async (req, res) => {
    const expectedVersion = readIfMatch(req);
    const body = requireObject(req.body);
    const name = readString(body, "name");
    const description = readString(body, "description");
    const price = readMoney(body, "price");

    const check = new Checker();
    if (name === null || name === "") check.fail("name", "REQUIRED");
    else if (name !== undefined && name.length > 200) check.fail("name", "TOO_LONG");
    if (typeof description === "string" && description.length > 2000) check.fail("description", "TOO_LONG");
    if (price === null) check.fail("price", "REQUIRED");
    else if (price !== undefined) check.money("price", price);
    check.throwIfAny();

    const row = await db.withTransaction(async (tx) => {
      const current = await loadProduct(req, tx, { forUpdate: true });
      if (!current) throw productNotFound();
      if (current.version !== expectedVersion) {
        throw new ApiError(409, "VERSION_CONFLICT", "The product was changed by someone else. Reload it and try again.");
      }
      const next = {
        name: name ?? current.name,
        description: description != null ? description : current.description,
        priceAmount: price ? price.amount : current.price_amount,
        priceCurrency: price ? price.currency : current.price_currency,
      };
      const updated = await db.one(
        `UPDATE products
            SET name = $1, description = $2, price_amount = $3, price_currency = $4,
                updated_at = now(), updated_by = $5, version = version + 1
          WHERE id = $6
          RETURNING *`,
        [next.name, next.description, next.priceAmount, next.priceCurrency, req.session.userId, current.id],
        tx,
      );
      await recordAudit(tx, actorFrom(req), {
        action: "PRODUCT_UPDATED",
        entity: "product",
        entityId: current.id,
        before: current,
        after: updated,
      });
      return updated;
    });

    sendProduct(res, 200, row);
  }),
);

router.delete(
  "/products/:product_id",
  requireSession,
  asyncHandler(async (req, res) => {
    const expectedVersion = readIfMatch(req);
    await db.withTransaction(async (tx) => {
      const current = await loadProduct(req, tx, { forUpdate: true });
      if (!current) throw productNotFound();
      if (current.version !== expectedVersion) throw versionConflict();
      await tx.query("DELETE FROM stock_levels WHERE product_id = $1 AND tenant_id = $2", [current.id, current.tenant_id]);
      await tx.query("DELETE FROM products WHERE id = $1", [current.id]);
      await recordAudit(tx, actorFrom(req), {
        action: "PRODUCT_DELETED",
        entity: "product",
        entityId: current.id,
        before: current,
        after: null,
      });
    });
    res.status(204).end();
  }),
);

module.exports = router;
