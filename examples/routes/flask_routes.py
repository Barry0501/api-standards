#!/usr/bin/env python3
"""Prints the routes a Flask app serves, for the api-standards route coverage check
(service.routes_command in the api-standards config). Blueprints are included: Flask's url_map has full paths.

Copy to api-standards/print-routes/print_routes.py:
    routes_command: python3 api-standards/print-routes/print_routes.py myservice.app:app
    routes_command: python3 api-standards/print-routes/print_routes.py myservice:create_app()   # an application factory
Flask writes <int:order_id> placeholders; they are printed as {order_id}.
"""
import importlib
import inspect
import json
import os
import re
import sys

sys.path.insert(0, os.getcwd())


def load(target: str):
    module, _, attr = target.partition(":")
    obj = importlib.import_module(module)
    call = attr.endswith("()")
    obj = getattr(obj, (attr[:-2] if call else attr) or "app")
    return obj() if call else obj


if __name__ == "__main__":
    app = load(sys.argv[1] if len(sys.argv) > 1 else "app:app")
    out = []
    for rule in app.url_map.iter_rules():
        if rule.endpoint == "static":
            continue
        fn = app.view_functions.get(rule.endpoint)
        try:
            where = f"{os.path.relpath(inspect.getsourcefile(fn))}:{inspect.getsourcelines(fn)[1]}"
        except (TypeError, OSError):
            where = rule.endpoint
        path = re.sub(r"<(?:[^:<>]+:)?([^<>]+)>", r"{\1}", rule.rule)
        for m in sorted(rule.methods - {"HEAD", "OPTIONS"}):
            out.append({"method": m, "path": path, "location": where})
    print(json.dumps(sorted(out, key=lambda d: (d["path"], d["method"]))))
