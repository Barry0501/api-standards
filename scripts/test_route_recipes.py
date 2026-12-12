"""Tests for scripts/route_recipes.py and the recipes in examples/routes/."""
import json
import py_compile
import shutil
import subprocess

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
    ({"README.md": "nothing"}, []),
])
def test_detect(tmp_path, files, expected):
    for name, text in files.items():
        (tmp_path / name).write_text(text)
    assert rr.detect(tmp_path) == expected


def test_advice_names_the_recipe_or_says_there_is_none(tmp_path):
    (tmp_path / "go.mod").write_text("module x\nrequire github.com/labstack/echo/v4 v4.15.4\n")
    [line] = rr.advice(tmp_path)
    assert "go-echo/main.go" in line and "go run ./cmd/print-routes" in line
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
