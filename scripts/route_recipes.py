"""Which route recipe (examples/routes/) fits a service: read by init.py, so a new service is told exactly how to
set service.routes_command for the stage base.coverage instead of writing the command from nothing.

A recipe is detected from the service's own dependency files at the repo root: go.mod, package.json, and
pyproject.toml / requirements*.txt / Pipfile / setup.cfg, and Cargo.toml (root and crates/*).
"""
import json
import re
from pathlib import Path

import project_config

STANDARDS = Path(__file__).resolve().parent.parent
RECIPES_DIR = STANDARDS / "examples" / "routes"

# name, file in examples/routes, where to copy it, routes_command, what to change after copying
RECIPES = {
    "echo": ("Echo", "go-echo/main.go", "cmd/print-routes/main.go", "go run ./cmd/print-routes",
             "change buildRouter to register your routes as your main does, with zero-value deps, and set sample to false"),
    "gin": ("Gin", "go-gin/main.go", "cmd/print-routes/main.go", "go run ./cmd/print-routes",
            "change buildRouter to register your routes as your main does, with zero-value deps, and set sample to false"),
    "chi": ("chi", "go-chi/main.go", "cmd/print-routes/main.go", "go run ./cmd/print-routes",
            "change buildRouter to build your router as your main does, with zero-value deps, and set sample to false"),
    "express": ("Express", "express.mjs", "scripts/print-routes.mjs", "node scripts/print-routes.mjs ./src/app.js",
                "point the argument at the module that exports the app (module:export, or module:factory())"),
    "fastapi": ("FastAPI", "fastapi_routes.py", "scripts/print_routes.py", "python3 scripts/print_routes.py app.main:app",
                "point the argument at your app (module:attribute, or module:factory())"),
    "flask": ("Flask", "flask_routes.py", "scripts/print_routes.py", "python3 scripts/print_routes.py app:create_app()",
              "point the argument at your app (module:attribute, or module:factory())"),
    "django": ("Django", "django_routes.py", "scripts/print_routes.py",
               "DJANGO_SETTINGS_MODULE=project.settings python3 scripts/print_routes.py",
               "set DJANGO_SETTINGS_MODULE to your settings module"),
    "axum": ("Axum", "axum_routes.py", "scripts/print_routes.py", "python3 scripts/print_routes.py src",
             "name the source folders that register routes (e.g. crates/api/src)"),
}
# Frameworks seen but without a recipe yet: say so instead of staying silent.
NO_RECIPE = {"@nestjs/core": "NestJS", "fastify": "Fastify", "spring-boot": "Spring Boot", "fiber": "Fiber"}

GO_MODULES = {"github.com/labstack/echo": "echo", "github.com/gin-gonic/gin": "gin", "github.com/go-chi/chi": "chi",
              "github.com/gofiber/fiber": "fiber"}
PY_PACKAGES = {"fastapi": "fastapi", "flask": "flask", "django": "django"}


def _read(p: Path) -> str:
    try:
        return p.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return ""


def detect(root: Path) -> list[str]:
    """Keys of RECIPES or NO_RECIPE, in a stable order, for the frameworks the service depends on."""
    found: list[str] = []
    gomod = _read(root / "go.mod")
    for module, key in GO_MODULES.items():
        if re.search(rf"^\s*(require\s+)?{re.escape(module)}(/v\d+)?\s", gomod, re.M):
            found.append(key)
    try:
        pkg = json.loads(_read(root / "package.json") or "{}")
    except json.JSONDecodeError:
        pkg = {}
    deps = {**(pkg.get("dependencies") or {}), **(pkg.get("devDependencies") or {})} if isinstance(pkg, dict) else {}
    if "@nestjs/core" in deps:
        found.append("@nestjs/core")   # Nest runs on Express or Fastify, but the app is not an importable module
    else:
        found += [k for k in ("express", "fastify") if k in deps]
    py = " ".join(_read(p) for p in [root / "pyproject.toml", root / "Pipfile", root / "setup.cfg",
                                       *sorted(root.glob("requirements*.txt"))]).lower()
    for package, key in PY_PACKAGES.items():
        if re.search(rf"(^|[\s\"'\[,]){package}([\s\"'<>=~!\],;\[]|$)", py, re.M):
            found.append(key)
    if any(_read(p).find("spring-boot") >= 0 for p in (root / "pom.xml", root / "build.gradle", root / "build.gradle.kts")):
        found.append("spring-boot")
    cargo = [root / "Cargo.toml", *sorted(root.glob("crates/*/Cargo.toml"))]
    if any(re.search(r"^\s*(axum\s*[=.]|\[[\w.-]*dependencies\.axum\])", _read(p), re.M) for p in cargo):
        found.append("axum")
    return list(dict.fromkeys(found))


def placed(key: str, root: Path) -> tuple[str, str, str, str, str]:
    """A recipe with the places for this service: api-standards/print-routes/, or cmd/ and scripts/ in a service set
    up before that folder."""
    name, src, dest, command, change = RECIPES[key]
    if not project_config.is_legacy(root):
        here = f"{project_config.FOLDER}/print-routes"
        dest = f"{here}/{Path(dest).name}"
        command = command.replace("./cmd/print-routes", f"./{here}").replace("scripts/", f"{here}/")
    return name, src, dest, command, change


def advice(root: Path) -> list[str]:
    """Lines for init.py's to-do list about service.routes_command."""
    keys = detect(root)
    config = project_config.DEFAULT_PATH if project_config.is_legacy(root) else project_config.FOLDER_CONFIG
    lines = []
    for key in keys:
        if key in RECIPES:
            name, src, dest, command, change = placed(key, root)
            lines.append(f"{config}: {name} found. Copy {RECIPES_DIR / src} to {dest}, {change}, "
                         f"then set service.routes_command: {command}  (route coverage, base.coverage)")
        else:
            lines.append(f"{config}: {NO_RECIPE[key]} found, which has no route recipe yet; write a "
                         f"service.routes_command that prints the routes (see {RECIPES_DIR / 'README.md'})")
    if not keys:
        lines.append(f"{config}: set service.routes_command (prints the routes your code serves, see "
                     f"{RECIPES_DIR / 'README.md'}) so the check compares the code with the spec")
    return lines
