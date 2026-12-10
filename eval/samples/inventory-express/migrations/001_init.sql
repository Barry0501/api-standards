CREATE TABLE tenants (
  id          uuid PRIMARY KEY,
  name        text NOT NULL,
  created_at  timestamptz NOT NULL,
  created_by  uuid,
  updated_at  timestamptz NOT NULL,
  updated_by  uuid,
  deleted_at  timestamptz,
  version     integer NOT NULL DEFAULT 1
);

CREATE TABLE users (
  id             uuid PRIMARY KEY,
  tenant_id      uuid NOT NULL REFERENCES tenants (id),
  email          text NOT NULL,
  display_name   text NOT NULL,
  role           text NOT NULL CHECK (role IN ('ADMIN', 'CLERK')),
  password_hash  text NOT NULL,
  created_at     timestamptz NOT NULL,
  created_by     uuid,
  updated_at     timestamptz NOT NULL,
  updated_by     uuid,
  deleted_at     timestamptz,
  version        integer NOT NULL DEFAULT 1
);
CREATE UNIQUE INDEX users_email_key ON users (email) WHERE deleted_at IS NULL;

CREATE TABLE sessions (
  id          text PRIMARY KEY,
  tenant_id   uuid NOT NULL REFERENCES tenants (id),
  user_id     uuid NOT NULL REFERENCES users (id),
  created_at  timestamptz NOT NULL,
  expires_at  timestamptz NOT NULL,
  revoked_at  timestamptz
);

CREATE TABLE audit_log (
  id          bigserial PRIMARY KEY,
  tenant_id   uuid NOT NULL,
  actor_id    uuid NOT NULL,
  action      text NOT NULL,
  entity      text NOT NULL,
  entity_id   text NOT NULL,
  before      jsonb,
  after       jsonb,
  trace_id    text NOT NULL,
  ip          inet,
  created_at  timestamptz NOT NULL
);

CREATE TABLE products (
  id              uuid PRIMARY KEY,
  tenant_id       uuid NOT NULL REFERENCES tenants (id),
  sku             text NOT NULL,
  name            text NOT NULL,
  description     text,
  status          text NOT NULL CHECK (status IN ('ACTIVE', 'ARCHIVED')),
  price_amount    bigint NOT NULL CHECK (price_amount > 0),
  price_currency  char(3) NOT NULL,
  created_at      timestamptz NOT NULL,
  created_by      uuid NOT NULL,
  updated_at      timestamptz NOT NULL,
  updated_by      uuid NOT NULL,
  deleted_at      timestamptz,
  version         integer NOT NULL DEFAULT 1
);
CREATE UNIQUE INDEX products_sku_key ON products (tenant_id, sku) WHERE deleted_at IS NULL;

CREATE TABLE warehouses (
  id          serial PRIMARY KEY,
  tenant_id   uuid NOT NULL REFERENCES tenants (id),
  code        text NOT NULL,
  name        text NOT NULL,
  address     text NOT NULL,
  region      text,
  created_at  timestamptz NOT NULL,
  created_by  uuid NOT NULL,
  updated_at  timestamptz NOT NULL,
  updated_by  uuid NOT NULL,
  deleted_at  timestamptz,
  version     integer NOT NULL DEFAULT 1
);
CREATE UNIQUE INDEX warehouses_code_key ON warehouses (tenant_id, code) WHERE deleted_at IS NULL;

CREATE TABLE stock_levels (
  id            uuid PRIMARY KEY,
  tenant_id     uuid NOT NULL REFERENCES tenants (id),
  warehouse_id  integer NOT NULL REFERENCES warehouses (id),
  product_id    uuid NOT NULL,
  quantity      integer NOT NULL CHECK (quantity >= 0),
  created_at    timestamptz NOT NULL,
  created_by    uuid NOT NULL,
  updated_at    timestamptz NOT NULL,
  updated_by    uuid NOT NULL,
  deleted_at    timestamptz,
  version       integer NOT NULL DEFAULT 1,
  UNIQUE (warehouse_id, product_id)
);

CREATE TABLE transfers (
  id                        uuid PRIMARY KEY,
  tenant_id                 uuid NOT NULL REFERENCES tenants (id),
  source_warehouse_id       integer NOT NULL REFERENCES warehouses (id),
  destination_warehouse_id  integer NOT NULL REFERENCES warehouses (id),
  status                    text NOT NULL CHECK (status IN ('in_transit', 'completed')),
  expected_arrival_date     date NOT NULL,
  note                      text,
  completed_at              timestamptz,
  created_at                timestamptz NOT NULL,
  created_by                uuid NOT NULL,
  updated_at                timestamptz NOT NULL,
  version                   integer NOT NULL DEFAULT 1
);

CREATE TABLE transfer_lines (
  id           uuid PRIMARY KEY,
  tenant_id    uuid NOT NULL REFERENCES tenants (id),
  transfer_id  uuid NOT NULL REFERENCES transfers (id),
  position     integer NOT NULL,
  product_id   uuid NOT NULL,
  quantity     integer NOT NULL CHECK (quantity > 0),
  created_at   timestamptz NOT NULL,
  created_by   uuid NOT NULL,
  updated_at   timestamptz NOT NULL,
  updated_by   uuid NOT NULL,
  deleted_at   timestamptz,
  version      integer NOT NULL DEFAULT 1
);

CREATE TABLE alerts (
  id               uuid PRIMARY KEY,
  tenant_id        uuid NOT NULL REFERENCES tenants (id),
  warehouse_id     integer NOT NULL REFERENCES warehouses (id),
  product_id       uuid NOT NULL,
  kind             text NOT NULL CHECK (kind IN ('LOW_STOCK')),
  quantity         integer NOT NULL,
  threshold        integer NOT NULL,
  acknowledged_at  timestamptz,
  acknowledged_by  uuid,
  created_at       timestamptz NOT NULL,
  created_by       uuid,
  updated_at       timestamptz NOT NULL,
  updated_by       uuid,
  deleted_at       timestamptz,
  version          integer NOT NULL DEFAULT 1
);
