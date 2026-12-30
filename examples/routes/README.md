# Route recipes

The stage `base.coverage` compares the routes a service's code serves with its OpenAPI specs (GEN-001, both ways). It
needs `service.routes_command` in the service's config: a command that prints every route as JSON.

```json
[{"method": "GET", "path": "/v1/orders/{order_id}", "location": "handler.(*OrderHandler).Get"}]
```

`path` is the full path a client calls, server URL path included (`/v1/...`, or `/api/v1/...` if that is the server
URL). `:id`, `{id}` and `<int:id>`-style placeholders are all accepted. `location` is free text that the report shows
(a handler name or `file:line`). The command must exit 0 and print a non-empty list.

Each recipe but the Axum one asks the framework itself for its route table, so nested routers, groups and prefixes come
out as the framework sees them. Axum has no route table to ask, so its recipe reads the source (see below). `scripts/init.py` detects the framework and prints which recipe to copy.

| Framework | Recipe | Copy to | `routes_command` | What to change |
|---|---|---|---|---|
| Echo v4 | [go-echo/main.go](go-echo/main.go) | `api-standards/print-routes/main.go` | `go run ./api-standards/print-routes` | `buildRouter`: register your routes as `main` does, with zero-value deps; then `sample = false` (until then it fails) |
| Gin | [go-gin/main.go](go-gin/main.go) | `api-standards/print-routes/main.go` | `go run ./api-standards/print-routes` | `buildRouter`, same |
| chi v5 | [go-chi/main.go](go-chi/main.go) | `api-standards/print-routes/main.go` | `go run ./api-standards/print-routes` | `buildRouter`, same |
| Express 4 and 5 | [express.mjs](express.mjs) | `api-standards/print-routes/print-routes.mjs` | `node api-standards/print-routes/print-routes.mjs ./src/app.js` | the argument: the module that exports the app (`module:export`, `module:factory()`) |
| FastAPI | [fastapi_routes.py](fastapi_routes.py) | `api-standards/print-routes/print_routes.py` | `python3 api-standards/print-routes/print_routes.py app.main:app` | the argument |
| Flask | [flask_routes.py](flask_routes.py) | `api-standards/print-routes/print_routes.py` | `python3 api-standards/print-routes/print_routes.py app:create_app()` | the argument |
| Django (and DRF) | [django_routes.py](django_routes.py) | `api-standards/print-routes/print_routes.py` | `DJANGO_SETTINGS_MODULE=project.settings python3 api-standards/print-routes/print_routes.py` | the settings module |
| Axum 0.7 and 0.8 | [axum_routes.py](axum_routes.py) | `api-standards/print-routes/print_routes.py` | `python3 api-standards/print-routes/print_routes.py crates/api/src` | the source folders that register routes |

Tested against small apps with: Echo 4.16 (and a real 199-route Echo service), Gin 1.12, chi 5.5 (mounted
sub-routers), Express 4.22 and 5.3 (nested routers, mount paths with parameters, sub-apps), FastAPI 0.109 and 0.167
(nested `include_router`, mounted sub-apps), Flask 3.1 (blueprints, factories), Django 6.1 with DRF 3.18 (view sets,
`APIView`, `re_path`).

Run every command from the service root. A service set up before the `api-standards/` folder keeps `cmd/print-routes/` and `scripts/`, which `init.py` then prints.

## Things to know

- **The Axum recipe reads source, it does not run the app.** It reads `.route(path, methods)` where the path is a
  string, a `const` of the same file or `format!` of such constants; `merge` is fine. One `nest` is read when every
  `.route` and `.merge` of the source is inside what it nests (a `let` of the same function, `name()` of the same file,
  `module::name()` returns, each used there once). It fails, naming file and line, on any other
  `nest`, `nest_service`, `route_service`, `any`, `on`, `routes!`, `api_route`, `typed_*`, a path held in a variable or
  imported, or a method router built by a function: a route list with a hole in it would look like full coverage. A
  macro of another crate that adds routes in a way it does not recognise is not seen, so compare the count once. It
  leaves out `#[cfg(test)]` code and a crate's `tests/`, `benches/`, `examples/` and `target/` folders.
- **What a list with a `nest` does not prove.** The recipe compares names in the text; it does not follow values as
  Rust does. A router it takes to be only under the prefix may also be served without it (a legacy alias), and then the
  unprefixed routes are missing from the list. A test in the service closes this: call every path of the spec without
  the prefix and expect `404`.
- **Build the router without starting the service.** The Go recipes call the same registration functions as `main`
  with zero-value deps: registering a route stores it and never calls the handler. The Node and Python recipes import
  the app; importing it must not open a database connection or call `listen()`. If it does, split the app factory
  from the server start first: that also makes the app testable.
- **Turn on every optional route.** Routes behind a feature flag are part of the API: register them in the recipe so
  the spec must describe them.
- **Keep the Go copy in step with `main`.** A `Register*` function added to `main` but not to `buildRouter` is missed.
  Add a test that every registration function is called by `buildRouter` (a worked example: `go/ast` over the router
  package, failing on a `Register*` that `buildRouter` does not call).
- **Django function views** report every method, because Django cannot tell which ones a plain function accepts. Use
  class-based views (or DRF), or list the route in `service.infra_routes` if it is not a client API.
- **Not a client API** (health probes, metrics, protocol endpoints such as MCP, docs pages): list it in
  `service.infra_routes` (`/healthz`, `GET /metrics`, `/docs/*`) instead of writing it in the spec.
- **No recipe yet:** NestJS, Fastify, Fiber, Spring Boot. Write a command that prints the JSON above; for Spring Boot,
  `/actuator/mappings` of a running instance has the data.
