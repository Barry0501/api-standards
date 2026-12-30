"""Tests for scripts/route_recipes.py and the recipes in examples/routes/."""
import json
import py_compile
import shutil
import subprocess
import sys

import pytest

import route_recipes as rr


def test_every_recipe_file_exists_and_is_in_the_readme():
    readme = (rr.RECIPES_DIR / "README.md").read_text()
    for name, src, *_ in rr.RECIPES.values():
        assert (rr.RECIPES_DIR / src).is_file(), src
        assert f"({src})" in readme, src


@pytest.mark.parametrize("files,expected", [
    ({"go.mod": "module x\n\ngo 1.22\n\nrequire (\n\tgithub.com/labstack/echo/v4 v4.15.4\n)\n"}, ["echo"]),
    ({"go.mod": "module x\nrequire github.com/gin-gonic/gin v1.11.0\n"}, ["gin"]),
    ({"go.mod": "module x\nrequire (\n\tgithub.com/go-chi/chi/v5 v5.2.0\n)\n"}, ["chi"]),
    ({"package.json": json.dumps({"dependencies": {"express": "^5.0.0"}})}, ["express"]),
    ({"package.json": json.dumps({"dependencies": {"@nestjs/core": "^10", "express": "^4"}})}, ["@nestjs/core"]),
    ({"pyproject.toml": '[project]\ndependencies = ["fastapi>=0.100", "uvicorn"]\n'}, ["fastapi"]),
    ({"requirements.txt": "Flask==3.0.0\n"}, ["flask"]),
    ({"requirements-dev.txt": "django>=5\ndjangorestframework\n"}, ["django"]),
    ({"pyproject.toml": '[project]\ndependencies = ["flask-cors"]\n'}, []),
    ({"Cargo.toml": '[dependencies]\naxum = "0.8"\n'}, ["axum"]),
    ({"Cargo.toml": '[workspace.dependencies]\naxum = { version = "0.8" }\n'}, ["axum"]),
    ({"Cargo.toml": '[dependencies]\naxum.workspace = true\n'}, ["axum"]),
    ({"Cargo.toml": '[dependencies]\naxum-extra = "0.9"\n'}, []),
    ({"README.md": "nothing"}, []),
])
def test_detect(tmp_path, files, expected):
    for name, text in files.items():
        (tmp_path / name).write_text(text)
    assert rr.detect(tmp_path) == expected


def test_advice_names_the_recipe_or_says_there_is_none(tmp_path):
    (tmp_path / "go.mod").write_text("module x\nrequire github.com/labstack/echo/v4 v4.15.4\n")
    [line] = rr.advice(tmp_path)
    assert "go-echo/main.go" in line and "go run ./api-standards/print-routes" in line
    (tmp_path / "api-standards.config.yaml").write_text("version: 2\n")   # set up before the folder
    [line] = rr.advice(tmp_path)
    assert "go run ./cmd/print-routes" in line and line.startswith("api-standards.config.yaml:")
    (tmp_path / "api-standards.config.yaml").unlink()
    (tmp_path / "go.mod").unlink()
    (tmp_path / "package.json").write_text(json.dumps({"dependencies": {"fastify": "^4"}}))
    [line] = rr.advice(tmp_path)
    assert "Fastify" in line and "no route recipe" in line
    (tmp_path / "package.json").unlink()
    [line] = rr.advice(tmp_path)
    assert "README.md" in line


def test_python_recipes_compile():
    for src in ("fastapi_routes.py", "flask_routes.py", "django_routes.py"):
        py_compile.compile(str(rr.RECIPES_DIR / src), doraise=True)


@pytest.mark.skipif(shutil.which("node") is None, reason="needs node")
def test_express_recipe_parses():
    p = subprocess.run(["node", "--check", str(rr.RECIPES_DIR / "express.mjs")], capture_output=True, text=True)
    assert p.returncode == 0, p.stderr


@pytest.mark.skipif(shutil.which("gofmt") is None, reason="needs go")
def test_go_recipes_are_gofmt_clean():
    p = subprocess.run(["gofmt", "-l", str(rr.RECIPES_DIR)], capture_output=True, text=True)
    assert p.returncode == 0 and p.stdout == "", p.stdout + p.stderr


# ---------- Axum ----------

def test_axum_is_found_in_a_workspace_member(tmp_path):
    (tmp_path / "Cargo.toml").write_text('[workspace]\nmembers = ["crates/api"]\n')
    (tmp_path / "crates" / "api").mkdir(parents=True)
    (tmp_path / "crates" / "api" / "Cargo.toml").write_text("[dependencies]\naxum.workspace = true\n")
    assert rr.detect(tmp_path) == ["axum"]


AXUM_APP = """
use axum::{Router, routing::{get, post}};
const BASE: &str = "/api/v1";
// .route("/commented", get(h))
/* .route("/also/commented", get(h)) */

pub fn router(flag: bool) -> Router {
    let mut app = Router::new()
        .route("/api/v1/auth/login", post(login))
        .route(BASE, get(root))
        .route(
            "/api/v1/courses/{courseId}",
            get(detail)
                .patch(update)
                .layer(DefaultBodyLimit::max(LIMIT)),
        )
        .merge(lessons::routes());
    if flag {
        app = app.merge(Router::new().route("/api/v1/extra", axum::routing::delete(remove).put(replace)));
    }
    let note = ".route(\\"/in/a/string\\", get(h))";
    let quote = '"';
    app.fallback(not_found)
}

#[cfg(test)]
mod tests {
    fn fake() { Router::new().route("/only/in/tests", get(h)); }
}
"""
AXUM_LESSONS = """
pub fn routes() -> Router {
    const LESSON: &str = "/api/v1/lessons/{lessonId}";
    Router::new()
        .route(LESSON, get(one))
        .route(&format!("{LESSON}/attachments/{{attachmentId}}"), get(download))
}
pub fn other() -> Router {
    const LESSON: &'static str = "/api/v1/other";
    Router::new().route(LESSON, get(one))
}
"""


def axum(tmp_path, files: dict[str, str]):
    for name, text in files.items():
        f = tmp_path / "src" / name
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(text)
    p = subprocess.run([sys.executable, str(rr.RECIPES_DIR / "axum_routes.py"), "src"], cwd=tmp_path,
                       capture_output=True, text=True)
    return p


def test_axum_recipe_reads_constants_format_merge_and_layers(tmp_path):
    p = axum(tmp_path, {"main.rs": AXUM_APP, "lessons.rs": AXUM_LESSONS})
    assert p.returncode == 0, p.stderr
    routes = json.loads(p.stdout)
    assert sorted((r["method"], r["path"]) for r in routes) == [
        ("DELETE", "/api/v1/extra"),
        ("GET", "/api/v1"),
        ("GET", "/api/v1/courses/{courseId}"),
        ("GET", "/api/v1/lessons/{lessonId}"),
        ("GET", "/api/v1/lessons/{lessonId}/attachments/{attachmentId}"),
        ("GET", "/api/v1/other"),
        ("PATCH", "/api/v1/courses/{courseId}"),
        ("POST", "/api/v1/auth/login"),
        ("PUT", "/api/v1/extra"),
    ]
    login = next(r for r in routes if r["path"].endswith("/login"))
    assert login["location"] == "src/main.rs:9"


def test_axum_recipe_leaves_out_test_only_modules_and_folders(tmp_path):
    hidden = 'fn f() { Router::new().route("/fake", get(h)); }'
    p = axum(tmp_path, {"lib.rs": '#[cfg(test)]\nmod contract_tests;\n#[cfg(test)]\nmod tests;\n'
                                  'fn r() { x.route("/real", get(h)); }',
                        "contract_tests.rs": hidden, "tests/http.rs": hidden, ".worktrees/copy.rs": hidden,
                        "inner.rs": '#![cfg(test)]\n' + hidden})
    assert p.returncode == 0, p.stderr
    assert [r["path"] for r in json.loads(p.stdout)] == ["/real"]


@pytest.mark.parametrize("code,reason", [
    ('x.nest("/api", other());', "nest"),
    ('x.nest_service("/assets", ServeDir::new("a"));', "nest_service"),
    ('x.route_service("/a", svc);', "route_service"),
    ('x.route("/a", any(h));', "any"),
    ('x.route("/a", on(MethodFilter::GET, h));', "on"),
    ('x.route(path, get(h));', "path"),
    ('x.route(shared::USERS, get(h));', "path"),
    ('x.route(&format!("{}/a", base), get(h));', "path"),
    ('x.route("/a", handlers());', "handlers"),
    ('x.route("/a", get(h).merge(more));', "merge"),
    ('Router::route(app, "/a", get(h));', "Router::route"),
])
def test_axum_recipe_refuses_what_it_cannot_read(tmp_path, code, reason):
    p = axum(tmp_path, {"main.rs": f'fn r() {{\n    x.route("/ok", get(h));\n    {code}\n}}\n'})
    assert p.returncode == 1 and p.stdout == "", p.stdout
    assert "src/main.rs:3" in p.stderr and reason in p.stderr, p.stderr


def test_axum_recipe_with_no_route_is_not_an_empty_success(tmp_path):
    p = axum(tmp_path, {"main.rs": "fn main() {}"})
    assert p.returncode == 1 and "no route" in p.stderr


# ---------- gaps an independent review found: a route is listed or the command fails, never dropped ----------

def listed(p) -> list[str]:
    assert p.returncode == 0, p.stderr
    return sorted(f"{r['method']} {r['path']}" for r in json.loads(p.stdout))


def test_axum_reads_a_turbofish_method(tmp_path):
    text = 'fn r() { Router::new().route("/typed", get::<_, (), AppState>(h)).route("/b", post(h),); }'
    assert listed(axum(tmp_path, {"main.rs": text})) == ["GET /typed", "POST /b"]


@pytest.mark.parametrize("body", [
    '.route("/mr", MethodRouter::<AppState, Infallible>::new().get(h))',
    '.route("/a", get(h), extra)',
    '.routes(routes!(list, create))',
    '.api_route("/a", get(h))',
    '.typed_get(h)',
    '.route_with_tsr("/a", get(h))',
])
def test_axum_refuses_what_registers_routes_another_way(tmp_path, body):
    p = axum(tmp_path, {"main.rs": f'fn r() {{ app.route("/ok", get(h)){body}; }}'})
    assert p.returncode == 1 and "main.rs" in p.stderr, p.stdout


@pytest.mark.parametrize("call", [
    'Router::nest(Router::new(), "/api/v1", users())',
    'Router::<AppState>::route(app, "/a", get(h))',
])
def test_axum_refuses_the_path_call_form(tmp_path, call):
    p = axum(tmp_path, {"main.rs": f'fn r() {{ app.route("/ok", get(h)); {call}; }}'})
    assert p.returncode == 1, p.stdout


@pytest.mark.parametrize("inner", ["use crate::paths::BASE;", "use crate::paths::*;", ""])
def test_axum_never_takes_the_outer_constant_for_another_one(tmp_path, inner):
    text = ('const BASE: &str = "/outer";\n'
            f'mod inner {{ {inner} fn r() {{ app.route(BASE, get(h)); }} }}')
    p = axum(tmp_path, {"main.rs": text})
    assert p.returncode == 1 and "BASE" in p.stderr, p.stdout


def test_axum_module_with_use_super_sees_the_outer_constant(tmp_path):
    text = 'const BASE: &str = "/outer";\nmod inner { use super::*; fn r() { app.route(BASE, get(h)); } }'
    assert listed(axum(tmp_path, {"main.rs": text})) == ["GET /outer"]


def test_axum_cfg_test_on_a_field_or_an_any_does_not_remove_production_code(tmp_path):
    text = """
struct State { db: Db, #[cfg(test)] fake: HashMap<A, B> }
enum E { A, #[cfg(test)] B }
fn users() { app.route("/users", get(h)); }
#[cfg(any(test, feature = "admin"))]
fn admin() { app.route("/admin", get(h)); }
#[cfg(all(test, feature = "x"))]
fn only_tests() { app.route("/test-only", get(h)); }
#[tokio::test(flavor = "multi_thread")]
async fn t() { app.route("/in-a-test", get(h)); }
#[cfg(test)]
fn generic<A, B>(a: A, b: B) where A: Send, B: Send { app.route("/generic-test", get(h)); }
fn tail() { app.route("/tail", get(h)); }
"""
    assert listed(axum(tmp_path, {"main.rs": text})) == ["GET /admin", "GET /tail", "GET /users"]


def test_axum_resource_folders_named_like_test_folders_are_read(tmp_path):
    files = {"modules/tests/mod.rs": 'fn r() { app.route("/tests", get(h)); }',
             "modules/examples/routes.rs": 'fn r() { app.route("/examples", get(h)); }'}
    assert listed(axum(tmp_path, files)) == ["GET /examples", "GET /tests"]


def test_axum_crate_test_folders_are_left_out(tmp_path):
    for name, text in {"Cargo.toml": "", "src/main.rs": 'fn r() { app.route("/a", get(h)); }',
                       "tests/api.rs": 'fn r() { app.route("/fake", get(h)); }'}.items():
        f = tmp_path / "crate" / name
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(text)
    p = subprocess.run([sys.executable, str(rr.RECIPES_DIR / "axum_routes.py"), "crate"], cwd=tmp_path,
                       capture_output=True, text=True)
    assert listed(p) == ["GET /a"]


def test_axum_test_only_child_module_of_a_file_is_resolved_under_its_folder(tmp_path):
    files = {"users.rs": '#[cfg(test)]\nmod health;\nfn r() { app.route("/users", get(h)); }',
             "users/health.rs": 'fn r() { app.route("/fake", get(h)); }',
             "health.rs": 'fn r() { app.route("/health", get(h)); }'}
    assert listed(axum(tmp_path, files)) == ["GET /health", "GET /users"]


@pytest.mark.parametrize("name", ["go-echo", "go-gin", "go-chi"])
def test_an_unedited_go_recipe_does_not_report_its_sample_routes(name):
    source = (rr.RECIPES_DIR / name / "main.go").read_text()
    assert "const sample = true" in source and "if sample {" in source


NESTED = {
    "lib.rs": '''
const PREFIX: &str = "/api/v1";
pub fn router(state: AppState) -> Router {
    let public = Router::new().route("/health", get(health)).route("/", get(root));
    let private = protect(Router::new().route("/auth/me", get(me)).merge(users::routes()), state.clone());
    let api = public.merge(private).with_state(state);
    apply_guards(Router::new().nest(PREFIX, api))
}
''',
    "users.rs": '''
pub fn routes() -> Router<AppState> {
    let reads = Router::new().route("/users", get(list));
    reads.merge(writes())
}
fn writes() -> Router<AppState> { Router::new().route("/users/{user_id}", patch(update)) }
''',
}


def test_axum_reads_one_nest_that_holds_every_route(tmp_path):
    assert listed(axum(tmp_path, NESTED)) == [
        "GET /api/v1", "GET /api/v1/auth/me", "GET /api/v1/health", "GET /api/v1/users",
        "PATCH /api/v1/users/{user_id}"]


@pytest.mark.parametrize("extra", [
    {"main.rs": 'fn main() { router(s).route("/metrics", get(m)); }'},
    {"main.rs": "fn main() { router(s).merge(users::routes()); }"},
    {"main.rs": 'fn main() { let other = Router::new().nest("/v2", users::routes()); }'},
    {"docs.rs": 'pub fn pages() -> Router { Router::new().route("/docs", get(d)) }'},
])
def test_axum_refuses_a_nest_it_cannot_prove_holds_every_route(tmp_path, extra):
    p = axum(tmp_path, {**NESTED, **extra})
    assert p.returncode == 1 and not p.stdout
    assert "nest" in p.stderr


R = 'fn r(p: &str) -> Router { Router::new().route("/x", get(h)) }'


def one(p):
    return f'Router::new().route("{p}", get(h))'


@pytest.mark.parametrize("files", [
    # served with and without the prefix
    {"a.rs": f'fn app() -> Router {{ let api = {one("/u")}; api.clone().nest("/api", api) }}'},
    {"a.rs": f'fn app() -> Router {{ let api = {one("/u")}; Router::new().nest("/api", api.clone()).fallback_service(api) }}'},
    {"a.rs": 'fn app() { let a = Router::new().nest("/api", health::routes()); join(serve(a), serve(health::routes())); }',
     "health.rs": f'pub fn routes() -> Router {{ {one("/health")} }}'},
    {"a.rs": f'fn app() -> Router {{ let api = {one("/u")}; if p {{ Router::new().nest("/api", api) }} else {{ api }} }}'},
    # one name, two routers
    {"a.rs": f'fn app() {{ let app = {one("/m")}; spawn(serve(app)); let app = {one("/u")}; let app = Router::new().nest("/api", app); }}'},
    {"a.rs": f'fn app() {{ let api = {one("/u")}; let a = Router::new().nest("/api", api); let api = {one("/m")}; serve(a, api); }}'},
    # a router a called function does not return
    {"a.rs": f'fn app() -> Router {{ Router::new().nest("/api", routes()) }}\nfn routes() -> Router {{ let i = {one("/m")}; spawn(serve(i)); {one("/u")} }}'},
    {"a.rs": f'fn app() -> Router {{ Router::new().nest("/api", routes()) }}\nfn routes() -> Router {{ if d {{ spawn(serve({one("/m")})) }} {one("/u")} }}'},
    # another crate's module of the same name, and an imported function used elsewhere
    {"a.rs": 'fn app() -> Router { Router::new().nest("/api", common::docs::routes()) }',
     "docs.rs": f'pub fn routes() -> Router {{ {one("/docs")} }}'},
    {"a.rs": 'fn app() -> Router { Router::new().nest("/api", users::routes()) }',
     "users.rs": f'pub fn routes() -> Router {{ {one("/u")} }}',
     "main.rs": "use users::routes;\nfn main() { serve(routes()); }"},
    # other ways a function or a router is used a second time
    {"a.rs": 'use crate::health::{routes as h};\nfn app() { let a = Router::new().nest("/api", health::routes()); join(serve(a), serve(h())); }',
     "health.rs": f'pub fn routes() -> Router {{ {one("/health")} }}'},
    {"a.rs": f'fn app() {{ let a = Router::new().nest("/api", routes()); join(serve(a), serve_with(routes)); }}\nfn routes() -> Router {{ {one("/health")} }}'},
    {"a.rs": f'fn app() {{ let a = Router::new().nest("/api", routes()); join(serve(a), serve(routes::<()>())); }}\nfn routes<S>() -> Router<S> {{ {one("/health")} }}'},
    {"a.rs": f'fn app() {{ let mut api = {one("/health")}; spawn(&mut api); serve(Router::new().nest("/api", api)); }}'},
    # axum keeps the trailing slash
    {"a.rs": f'fn app() -> Router {{ Router::new().nest("/api/", {one("/")}) }}'},
])
def test_axum_refuses_a_nest_that_would_give_a_wrong_list(tmp_path, files):
    p = axum(tmp_path, files)
    assert p.returncode == 1 and not p.stdout, p.stdout
    assert "nest" in p.stderr
