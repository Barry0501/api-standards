import httpx

from app.config import settings
from app.errors import DependencyError

_renderer = httpx.Client(base_url=settings.renderer_url, timeout=httpx.Timeout(30.0, connect=2.0))


def render(path: str, payload: dict) -> dict:
    try:
        response = _renderer.post(path, json=payload)
        response.raise_for_status()
    except httpx.HTTPError as exc:
        raise DependencyError("renderer") from exc
    return response.json()
