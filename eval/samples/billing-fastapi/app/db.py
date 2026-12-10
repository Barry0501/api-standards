from collections.abc import Iterator
from contextlib import contextmanager

from sqlalchemy import Connection, create_engine

from app.config import settings

engine = create_engine(
    settings.database_url,
    pool_size=10,
    pool_timeout=2,
    pool_pre_ping=True,
    connect_args={"connect_timeout": 2, "options": "-c statement_timeout=5000 -c timezone=UTC"},
)


@contextmanager
def unit_of_work() -> Iterator[Connection]:
    """One transaction: commits when the block ends, rolls back on any exception."""
    with engine.begin() as conn:
        yield conn


def get_conn() -> Iterator[Connection]:
    """Read-only connection for a request."""
    with engine.connect() as conn:
        yield conn
