import os
from dataclasses import dataclass, field


def _origins() -> tuple[str, ...]:
    return tuple(o.strip() for o in os.environ.get("ALLOWED_ORIGINS", "").split(",") if o.strip())


@dataclass(frozen=True)
class Settings:
    database_url: str = os.environ.get("DATABASE_URL", "postgresql+psycopg://localhost/billing")
    allowed_origins: tuple[str, ...] = field(default_factory=_origins)
    session_cookie_name: str = "billing_session"
    session_ttl_hours: int = 12
    renderer_url: str = os.environ.get("RENDERER_URL", "http://renderer.internal")


settings = Settings()
