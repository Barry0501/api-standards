#!/usr/bin/env python3
"""REL-002: every business table must have all audit columns, plus tenant_id in a multi-tenant project.

Reads the .sql files in the migrations directory, aggregates CREATE TABLE / ALTER TABLE ADD/DROP COLUMN,
then checks the final state of each table. Technical tables (audit_logs, idempotency_keys...)
are declared in the exemption file; that file is protected by CODEOWNERS.
Whether the project is multi-tenant comes from its api-standards.config.yaml (`tenancy`, default multi).

    python3 check_migrations.py --dir migrations --exempt migrations/.audit-exempt --config api-standards.config.yaml

Exit code: 0 pass, 1 violations, 2 the check could not run fully (bad config, or a CREATE TABLE it could not read, so
that table was not checked), 3 nothing to check (no directory, or no CREATE TABLE in its .sql files: the schema lives
elsewhere, e.g. an ORM). 3 is never a pass: local_check.py shows NOT RUN and leaves REL-002 to the review.
"""
import argparse
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import toolchain  # noqa: E402

if __name__ == "__main__":
    toolchain.reexec_in_venv(__file__)   # PyYAML comes from tools.lock, not from the machine

import project_config  # noqa: E402

AUDIT_COLUMNS = ["created_at", "created_by", "updated_at", "updated_by", "deleted_at", "version"]

# A name, plain or quoted ("name", or `name` as MySQL writes it), with or without a schema in front.
NAME_PART = r'(?:`[^`\n]+`|"[^"\n]+"|\w+)'
IDENT = rf'(?:{NAME_PART}(?:\.{NAME_PART})*)'
CREATE = re.compile(rf"CREATE\s+(?:UNLOGGED\s+)?TABLE\s+(?:IF\s+NOT\s+EXISTS\s+)?({IDENT})\s*\((.*?)\)\s*;", re.I | re.S)
# Every persistent CREATE TABLE (TEMP tables are not business tables). One that CREATE does not read, such as
# CREATE TABLE x AS SELECT or PARTITION OF, is reported: its columns were not checked.
# Its name is taken as it stands, so that a form IDENT does not know ([name]) is reported too, never skipped.
ANY_CREATE = re.compile(r"\bCREATE\s+(?:UNLOGGED\s+)?TABLE\s+(?:IF\s+NOT\s+EXISTS\s+)?([^\s(;]+)", re.I)
ALTER = re.compile(rf"ALTER\s+TABLE\s+(?:IF\s+EXISTS\s+)?(?:ONLY\s+)?({IDENT})\s+(.*?);", re.I | re.S)
ADD_COL = re.compile(rf"ADD\s+(?:COLUMN\s+)?(?:IF\s+NOT\s+EXISTS\s+)?({IDENT})", re.I)
DROP_COL = re.compile(rf"DROP\s+(?:COLUMN\s+)?(?:IF\s+EXISTS\s+)?({IDENT})", re.I)
RENAME_COL = re.compile(rf"RENAME\s+(?:COLUMN\s+)?({IDENT})\s+TO\s+({IDENT})", re.I)
DROP_TABLE = re.compile(rf"DROP\s+TABLE\s+(?:IF\s+EXISTS\s+)?({IDENT})", re.I)
CONSTRAINT_WORDS = {"constraint", "primary", "unique", "foreign", "check", "exclude", "key", "index"}


def norm(name: str) -> str:
    return name.replace('"', "").replace("`", "").split(".")[-1].lower()


def strip_comments(sql: str) -> str:
    sql = re.sub(r"--[^\n]*", "", sql)
    return re.sub(r"/\*.*?\*/", "", sql, flags=re.S)


def split_top_level(body: str) -> list[str]:
    parts, depth, cur = [], 0, []
    for ch in body:
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
        if ch == "," and depth == 0:
            parts.append("".join(cur))
            cur = []
        else:
            cur.append(ch)
    parts.append("".join(cur))
    return [p.strip() for p in parts if p.strip()]


def is_down_migration(path: Path) -> bool:
    """path is relative to the migrations directory: down.sql, *.down.sql, or a file in a folder named down."""
    return path.name == "down.sql" or path.name.endswith(".down.sql") or "down" in path.parts[:-1]


def read_tables(directory: Path, key=norm) -> tuple[dict[str, set[str]], dict[str, str], list[str]]:
    """The tables the .sql files under directory leave: table -> columns, table -> file that created it, and the
    CREATE TABLE statements that could not be read. key names a table (default: without its schema)."""
    tables: dict[str, set[str]] = {}
    origin: dict[str, str] = {}
    unread: list[str] = []
    for file in sorted(p for p in directory.rglob("*.sql") if not is_down_migration(p.relative_to(directory))):
        sql = strip_comments(file.read_text(encoding="utf-8"))
        read_at = {m.start() for m in CREATE.finditer(sql)}
        for m in ANY_CREATE.finditer(sql):
            if m.start() not in read_at:
                line = sql.count("\n", 0, m.start()) + 1
                unread.append(f"{file}:{line} (table {norm(m.group(1))})")
        events = []
        events += [(m.start(), "create", m) for m in CREATE.finditer(sql)]
        events += [(m.start(), "alter", m) for m in ALTER.finditer(sql)]
        events += [(m.start(), "drop", m) for m in DROP_TABLE.finditer(sql)]
        for _, kind, m in sorted(events, key=lambda e: e[0]):
            table = key(m.group(1))
            if kind == "create":
                cols = set()
                for part in split_top_level(m.group(2)):
                    first = part.split()[0].lower() if part.split() else ""
                    if first not in CONSTRAINT_WORDS:
                        cols.add(norm(part.split()[0]))
                tables[table] = cols
                origin[table] = str(file)
            elif kind == "drop":
                tables.pop(table, None)
            else:
                cols = tables.setdefault(table, set())
                action = m.group(2)
                for c in ADD_COL.findall(action):
                    if norm(c) not in CONSTRAINT_WORDS:
                        cols.add(norm(c))
                for c in DROP_COL.findall(action):
                    if norm(c) not in CONSTRAINT_WORDS:
                        cols.discard(norm(c))
                for old, new in RENAME_COL.findall(action):
                    cols.discard(norm(old))
                    cols.add(norm(new))
    return tables, origin, unread


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dir", required=True, type=Path)
    ap.add_argument("--exempt", type=Path)
    ap.add_argument("--config", help="project config (default: the one of the current folder; missing = multi-tenant)")
    args = ap.parse_args()

    try:
        cfg = project_config.load(args.config or project_config.config_path("."))
    except project_config.ConfigError as e:
        print(f"api-standards config error: {e}")
        return 2
    required = AUDIT_COLUMNS + (["tenant_id"] if cfg["tenancy"] == "multi" else [])

    exempt = set()
    if args.exempt and args.exempt.exists():
        exempt = {norm(l.split("#")[0].strip()) for l in args.exempt.read_text().splitlines() if l.split("#")[0].strip()}

    if not args.dir.is_dir():
        print(f"check_migrations: nothing checked: no directory {args.dir} (REL-002 audit columns are left to the review)")
        return 3
    tables, origin, unread = read_tables(args.dir)

    errors = []
    by_column: dict[str, int] = {}
    for table, cols in sorted(tables.items()):
        if table in exempt:
            continue
        missing = [c for c in required if c not in cols]
        if missing:
            errors.append(f"REL-002: table '{table}' ({origin.get(table, '?')}) is missing columns: {', '.join(missing)}")
            for c in missing:
                by_column[c] = by_column.get(c, 0) + 1

    if not tables and not unread:
        print(f"check_migrations: nothing checked: no CREATE TABLE in the .sql files under {args.dir} (the schema may "
              "live in an ORM or another directory; REL-002 audit columns are left to the review)")
        return 3
    for e in errors:
        print(e)
    if errors:
        print("Rule text: api-standards/docs/rules.md#rel-002")
        # The same columns are usually missing everywhere: one migration per column fixes many tables at once.
        print("Missing, by column: " + ", ".join(f"{c} in {n} table(s)" for c, n in
                                                  sorted(by_column.items(), key=lambda kv: (-kv[1], kv[0]))))
        if len(errors) == len(tables) - len(exempt & set(tables)):
            print("Every table fails: this looks like an existing service adopting the conventions. Add the columns "
                  "with new migrations; .audit-exempt is only for technical tables (audit log, idempotency keys, "
                  "outbox), never to defer a business table. See api-standards README, 'Adopting on an existing service'.")
    for u in unread:
        print(f"REL-002 not checked: could not read the CREATE TABLE at {u}; write it as CREATE TABLE name (...);")
    print(f"check_migrations: {len(tables)} tables, {len(exempt)} exempt, tenancy {cfg['tenancy']}, {len(errors)} errors"
          + (f", {len(unread)} CREATE TABLE not read" if unread else ""))
    return 2 if unread else 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
