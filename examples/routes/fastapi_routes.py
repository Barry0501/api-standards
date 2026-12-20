#!/usr/bin/env python3
"""Prints the routes a FastAPI (or Starlette) app serves, for the api-standards route coverage check
(service.routes_command in the api-standards config). Included routers and mounted sub-apps are followed.

Copy to api-standards/print-routes/print_routes.py:
    routes_command: python3 api-standards/print-routes/print_routes.py myservice.main:app
    routes_command: python3 api-standards/print-routes/print_routes.py myservice.main:create_app()   # a factory, called with no arguments
Importing the module must not need a database or network; FastAPI does not run startup events on import.
"""
import importlib
import inspect
import json
import os
import sys

sys.path.insert(0, os.getcwd())


def load(target: str):
    module, _, attr = target.partition(":")
    obj = importlib.import_module(module)
    call = attr.endswith("()")
    obj = getattr(obj, (attr[:-2] if call else attr) or "app")
    return obj() if call else obj


def walk(routes, prefix=""):
    from starlette.routing import Mount, Route, WebSocketRoute
    for r in routes:
        if hasattr(r, "original_router") and hasattr(r, "include_context"):
            # FastAPI >= 0.16x keeps include_router() lazy: the routes stay on the included router
            yield from walk(r.original_router.routes, prefix + (r.include_context.prefix or ""))
        elif isinstance(r, Mount):
            yield from walk(getattr(r, "routes", None) or getattr(getattr(r, "app", None), "routes", []) or [],
                            prefix + r.path)
        elif isinstance(r, WebSocketRoute):
            continue
        elif isinstance(r, Route) or hasattr(r, "methods"):
            fn = getattr(r, "endpoint", None)
            if getattr(fn, "__module__", "").startswith(("fastapi.", "starlette.")):
                continue   # FastAPI's own /docs, /redoc, /openapi.json
            where = ""
            if fn is not None:
                try:
                    where = f"{os.path.relpath(inspect.getsourcefile(fn))}:{inspect.getsourcelines(fn)[1]}"
                except (TypeError, OSError):
                    where = getattr(fn, "__qualname__", "")
            for m in sorted(set(r.methods or []) - {"HEAD", "OPTIONS"}):
                yield {"method": m, "path": prefix + r.path, "location": where}


if __name__ == "__main__":
    app = load(sys.argv[1] if len(sys.argv) > 1 else "main:app")
    out = {(d["method"], d["path"]): d for d in walk(app.routes)}
    print(json.dumps(sorted(out.values(), key=lambda d: (d["path"], d["method"]))))
