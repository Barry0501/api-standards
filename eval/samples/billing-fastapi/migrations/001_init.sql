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
  role           text NOT NULL CHECK (role IN ('ADMIN', 'ACCOUNTANT')),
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

CREATE TABLE customers (
  id               uuid PRIMARY KEY,
  tenant_id        uuid NOT NULL REFERENCES tenants (id),
  name             text NOT NULL,
  email            text NOT NULL,
  phone            text,
  tax_code         text,
  billing_address  jsonb NOT NULL,
  internal_note    text,
  created_at       timestamptz NOT NULL,
  created_by       uuid NOT NULL,
  updated_at       timestamptz NOT NULL,
  updated_by       uuid NOT NULL,
  deleted_at       timestamptz,
  version          integer NOT NULL DEFAULT 1
);
CREATE UNIQUE INDEX customers_email_key ON customers (tenant_id, email) WHERE deleted_at IS NULL;

CREATE SEQUENCE invoice_number_seq;

CREATE TABLE invoices (
  id            uuid PRIMARY KEY,
  tenant_id     uuid NOT NULL REFERENCES tenants (id),
  customer_id   uuid NOT NULL REFERENCES customers (id),
  number        text NOT NULL,
  status        text NOT NULL CHECK (status IN ('DRAFT', 'ISSUED', 'PAID', 'VOID')),
  currency      char(3) NOT NULL,
  total_amount  bigint NOT NULL CHECK (total_amount >= 0),
  note          text,
  issued_at     timestamp,
  due_date      date NOT NULL,
  paid_at       timestamptz,
  created_at    timestamptz NOT NULL,
  created_by    uuid NOT NULL,
  updated_at    timestamptz NOT NULL,
  updated_by    uuid NOT NULL,
  deleted_at    timestamptz,
  version       integer NOT NULL DEFAULT 1
);

CREATE TABLE invoice_lines (
  id                 uuid PRIMARY KEY,
  tenant_id          uuid NOT NULL REFERENCES tenants (id),
  invoice_id         uuid NOT NULL REFERENCES invoices (id),
  position           integer NOT NULL,
  description        text NOT NULL,
  quantity           integer NOT NULL CHECK (quantity > 0),
  unit_price_amount  bigint NOT NULL CHECK (unit_price_amount > 0),
  created_at         timestamptz NOT NULL,
  created_by         uuid NOT NULL,
  updated_at         timestamptz NOT NULL,
  updated_by         uuid NOT NULL,
  deleted_at         timestamptz,
  version            integer NOT NULL DEFAULT 1
);

CREATE TABLE payments (
  id          uuid PRIMARY KEY,
  tenant_id   uuid NOT NULL REFERENCES tenants (id),
  invoice_id  uuid NOT NULL REFERENCES invoices (id),
  amount      bigint NOT NULL CHECK (amount > 0),
  currency    char(3) NOT NULL,
  method      text NOT NULL CHECK (method IN ('BANK_TRANSFER', 'CASH', 'CARD')),
  reference   text,
  paid_time   timestamptz NOT NULL,
  created_at  timestamptz NOT NULL,
  created_by  uuid NOT NULL,
  updated_at  timestamptz NOT NULL,
  updated_by  uuid NOT NULL,
  deleted_at  timestamptz,
  version     integer NOT NULL DEFAULT 1
);

CREATE TABLE credit_notes (
  id          uuid PRIMARY KEY,
  tenant_id   uuid NOT NULL REFERENCES tenants (id),
  invoice_id  uuid NOT NULL REFERENCES invoices (id),
  amount      bigint NOT NULL CHECK (amount > 0),
  currency    char(3) NOT NULL,
  reason      text NOT NULL,
  issued_at   timestamptz NOT NULL,
  created_at  timestamptz NOT NULL,
  created_by  uuid NOT NULL,
  updated_at  timestamptz NOT NULL,
  updated_by  uuid NOT NULL,
  deleted_at  timestamptz,
  version     integer NOT NULL DEFAULT 1
);

CREATE TABLE statement_exports (
  id             uuid PRIMARY KEY,
  tenant_id      uuid NOT NULL REFERENCES tenants (id),
  period         text NOT NULL,
  invoice_count  integer NOT NULL,
  file_url       text NOT NULL,
  created_at     timestamptz NOT NULL,
  created_by     uuid NOT NULL,
  updated_at     timestamptz NOT NULL,
  updated_by     uuid NOT NULL,
  deleted_at     timestamptz,
  version        integer NOT NULL DEFAULT 1
);
