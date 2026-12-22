#!/usr/bin/env python3
"""Prints the routes a Django project serves, for the api-standards route coverage check
(service.routes_command in the api-standards config). Includes are followed. Django REST Framework view sets and
APIViews report the methods they implement; a plain function view reports every method, since Django cannot tell.

Copy to api-standards/print-routes/print_routes.py:
    routes_command: DJANGO_SETTINGS_MODULE=myproject.settings python3 api-standards/print-routes/print_routes.py
Placeholders <int:pk> and regex groups (?P<pk>...) are printed as {pk}.
"""
import json
import os
import re
import sys

sys.path.insert(0, os.getcwd())

METHODS = ["GET", "POST", "PUT", "PATCH", "DELETE"]


def clean(pattern: str) -> str:
    p = re.sub(r"\(\?P<([^>]+)>[^)]*\)", r"{\1}", pattern)   # regex group first: it also contains <name>
    p = re.sub(r"<(?:[^:<>]+:)?([^<>]+)>", r"{\1}", p)
    p = p.replace("^", "").replace("$", "").replace("\\", "")
    return "/" + p.lstrip("/")


def methods_of(callback):
    cls = getattr(callback, "cls", None) or getattr(callback, "view_class", None)
    actions = getattr(callback, "actions", None)        # DRF view set: {"get": "list", ...}
    if actions:
        return sorted(m.upper() for m in actions)
    if cls is not None:
        return [m for m in METHODS if hasattr(cls, m.lower())]
    return METHODS


def walk(patterns, prefix=""):
    from django.urls import URLPattern, URLResolver
    for p in patterns:
        if isinstance(p, URLResolver):
            yield from walk(p.url_patterns, prefix + str(p.pattern))
        elif isinstance(p, URLPattern):
            cb = p.callback
            cls = getattr(cb, "cls", None) or getattr(cb, "view_class", None)
            where = f"{cb.__module__}.{cls.__qualname__ if cls else getattr(cb, '__qualname__', '')}"
            for m in methods_of(cb):
                yield {"method": m, "path": clean(prefix + str(p.pattern)), "location": where}


if __name__ == "__main__":
    import django
    django.setup()
    from django.urls import get_resolver
    out = {(r["method"], r["path"]): r for r in walk(get_resolver().url_patterns)}
    print(json.dumps(sorted(out.values(), key=lambda d: (d["path"], d["method"]))))
