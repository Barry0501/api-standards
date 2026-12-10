function iso(value) {
  return value === null ? null : value.toISOString();
}

function money(amount, currency) {
  return { amount: Number(amount), currency };
}

function toUserDto(row) {
  return {
    id: row.id,
    email: row.email,
    display_name: row.display_name,
    role: row.role,
    created_at: iso(row.created_at),
  };
}

function toProductDto(row) {
  return {
    id: row.id,
    sku: row.sku,
    name: row.name,
    description: row.description,
    status: row.status,
    price: money(row.price_amount, row.price_currency),
    created_at: iso(row.created_at),
    updated_at: iso(row.updated_at),
    version: row.version,
  };
}

function toWarehouseDto(row) {
  return {
    id: row.id,
    code: row.code,
    name: row.name,
    address: row.address,
    region: row.region,
    created_at: iso(row.created_at),
    updated_at: iso(row.updated_at),
    version: row.version,
  };
}

function toStockLevelDto(row) {
  return {
    product_id: row.product_id,
    sku: row.sku,
    quantity: row.quantity,
    unit_price: money(row.price_amount, row.price_currency),
    stock_value: (row.quantity * Number(row.price_amount)) / 100,
    updated_at: iso(row.updated_at),
  };
}

function toTransferDto(row, lines) {
  return {
    id: row.id,
    source_warehouse_id: String(row.source_warehouse_id),
    destination_warehouse_id: String(row.destination_warehouse_id),
    status: row.status,
    expected_arrival_date: new Date(row.expected_arrival_date).toISOString(),
    note: row.note,
    lines: lines.map((line) => ({ product_id: line.product_id, quantity: line.quantity })),
    completed_at: iso(row.completed_at),
    created_at: iso(row.created_at),
    updated_at: iso(row.updated_at),
    version: row.version,
  };
}

function toAlertDto(row) {
  return {
    id: row.id,
    warehouse_id: String(row.warehouse_id),
    product_id: row.product_id,
    kind: row.kind,
    quantity: row.quantity,
    threshold: row.threshold,
    acknowledged_at: iso(row.acknowledged_at),
    created_at: iso(row.created_at),
  };
}

module.exports = { toAlertDto, toProductDto, toStockLevelDto, toTransferDto, toUserDto, toWarehouseDto };
