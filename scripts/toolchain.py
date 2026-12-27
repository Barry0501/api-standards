#!/usr/bin/env python3
"""Install and locate the pinned tools of api-standards.

tools.lock pins every tool with a version and a checksum. They are installed into a cache per api-standards
version and lock content, never taken from the machine:

    ~/.cache/api-standards/<VERSION>-<hash of the lock files>/
        venv/       Python with PyYAML (pip --require-hashes, scripts/requirements.lock)
        spectral/   npm ci of spectral/package-lock.json (integrity hashes), --ignore-scripts
        oasdiff/    the release archive of tools.lock, downloaded over https and unpacked only when its sha256 matches

    python3 scripts/toolchain.py install     # install everything now (check.py does this on demand)
    python3 scripts/toolchain.py paths       # print the tool paths as JSON

API_STANDARDS_CACHE overrides ~/.cache/api-standards. Needs python3, node, npm and git on the machine.
Standard library only: this module runs before the venv exists.
"""
import hashlib
import json
import os
import platform
import shutil
import subprocess
import sys
import tarfile
import tempfile
import urllib.request
from pathlib import Path

STANDARDS = Path(__file__).resolve().parent.parent
LOCK = STANDARDS / "tools.lock"
VENV_MARK = "API_STANDARDS_VENV"


class ToolchainError(Exception):
    """The tools cannot be installed or verified: check.py exits 2."""


def version() -> str:
    return (STANDARDS / "VERSION").read_text(encoding="utf-8").strip()


def lock() -> dict:
    return json.loads(LOCK.read_text(encoding="utf-8"))


def cache_dir() -> Path:
    base = Path(os.environ.get("API_STANDARDS_CACHE") or Path.home() / ".cache" / "api-standards")
    lk = lock()
    h = hashlib.sha256()
    for rel in ("tools.lock", lk["python"]["requirements"], lk["spectral"]["package"], lk["spectral"]["lockfile"]):
        h.update((STANDARDS / rel).read_bytes())
    return base / f"{version()}-{h.hexdigest()[:12]}"


def require_commands(*names: str) -> None:
    missing = [n for n in names if shutil.which(n) is None]
    if missing:
        raise ToolchainError(f"missing on this machine: {', '.join(missing)} (api-standards needs python3, node, npm and git)")


def _run(cmd: list, what: str, cwd=None) -> None:
    r = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True)
    if r.returncode != 0:
        tail = (r.stderr or r.stdout).strip().splitlines()[-15:]
        raise ToolchainError(f"{what} failed (exit {r.returncode}):\n  " + "\n  ".join(tail))


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _install_dir(final: Path, build, verify=None) -> Path:
    """Build into a temporary sibling, then rename, so a half-finished install is never used.
    verify(dir) runs on every call for an existing install and raises ToolchainError if it was tampered with."""
    if (final / ".ok").exists():
        if verify is not None:
            verify(final)
        return final
    final.parent.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix=final.name + ".", dir=final.parent))
    try:
        build(tmp)
        (tmp / ".ok").write_text("ok\n", encoding="utf-8")
        if final.exists():
            shutil.rmtree(final)
        tmp.rename(final)
    except BaseException:
        shutil.rmtree(tmp, ignore_errors=True)
        raise
    return final


# ---------- Python venv with PyYAML ----------

def venv_dir() -> Path:
    return cache_dir() / "venv"


def venv_python() -> Path:
    return venv_dir() / "bin" / "python"


def ensure_python() -> Path:
    def build(d: Path):
        _run([sys.executable, "-I", "-m", "venv", str(d)], "creating the Python venv")
        req = STANDARDS / lock()["python"]["requirements"]
        _run([str(d / "bin" / "python"), "-I", "-m", "pip", "install", "--quiet", "--disable-pip-version-check",
              "--no-deps", "--require-hashes", "-r", str(req)], "pip install --require-hashes")

    # -I: the current directory is the service repo, and `-m` would import its venv.py or pip.py first.
    # A venv records its own path, so it is built in place rather than renamed.
    d = venv_dir()
    if not (d / ".ok").exists():
        shutil.rmtree(d, ignore_errors=True)
        d.parent.mkdir(parents=True, exist_ok=True)
        try:
            build(d)
        except BaseException:
            shutil.rmtree(d, ignore_errors=True)
            raise
        (d / ".ok").write_text("ok\n", encoding="utf-8")
    return venv_python()


def reexec_in_venv(script: str) -> None:
    """Run the calling script again under the toolchain venv, unless it already runs there."""
    if Path(sys.prefix).resolve() == venv_dir().resolve():
        return
    if os.environ.get(VENV_MARK):
        raise ToolchainError(f"re-exec loop: {sys.executable} is not the toolchain venv {venv_dir()}")
    try:
        py = ensure_python()
    except ToolchainError as e:
        print(f"api-standards: tool error: {e}", file=sys.stderr)
        sys.exit(2)
    env = {**os.environ, VENV_MARK: str(venv_dir())}
    os.execve(str(py), [str(py), script, *sys.argv[1:]], env)


# ---------- Spectral ----------

def spectral_bin() -> Path:
    return cache_dir() / "spectral" / "node_modules" / ".bin" / "spectral"


def ensure_spectral() -> Path:
    spec = lock()["spectral"]

    def build(d: Path):
        require_commands("node", "npm")
        shutil.copy(STANDARDS / spec["package"], d / "package.json")
        shutil.copy(STANDARDS / spec["lockfile"], d / "package-lock.json")
        _run(["npm", "ci", "--ignore-scripts", "--no-audit", "--no-fund", "--loglevel=error"], "npm ci (Spectral)", cwd=d)
        r = subprocess.run([str(d / "node_modules" / ".bin" / "spectral"), "--version"], capture_output=True, text=True)
        if r.returncode != 0 or r.stdout.strip() != spec["version"]:
            raise ToolchainError(f"Spectral reports version {r.stdout.strip()!r}, tools.lock pins {spec['version']}")

    def verify(d: Path):
        pkg = d / "node_modules" / "@stoplight" / "spectral-cli" / "package.json"
        got = json.loads(pkg.read_text(encoding="utf-8")).get("version") if pkg.exists() else None
        if got != spec["version"] or not spectral_bin().exists():
            raise ToolchainError(f"cached Spectral is {got!r}, tools.lock pins {spec['version']}: delete {d} and run again")

    _install_dir(cache_dir() / "spectral", build, verify)
    return spectral_bin()


# ---------- oasdiff (breaking changes, API-11) ----------

OASDIFF_MAX_BYTES = 200 * 1024 * 1024


def oasdiff_platform() -> str | None:
    """The key of tools.lock oasdiff.sha256 for this machine, or None when no build is pinned for it."""
    system, machine = platform.system(), platform.machine().lower()
    if system == "Darwin":
        return "darwin_all"
    if system == "Linux":
        return {"x86_64": "linux_amd64", "amd64": "linux_amd64", "aarch64": "linux_arm64", "arm64": "linux_arm64"}.get(machine)
    return None


def oasdiff_bin() -> Path:
    return cache_dir() / "oasdiff" / "oasdiff"


def _download(url: str, dest: Path) -> None:
    """Fetch url over https into dest, at most OASDIFF_MAX_BYTES. The bytes are trusted only after the checksum."""
    if not url.startswith("https://"):
        raise ToolchainError(f"refusing to download {url}: tools.lock urls must be https")
    try:
        with urllib.request.urlopen(url, timeout=120) as r, dest.open("wb") as out:   # noqa: S310 - https only, checked above
            size = 0
            for chunk in iter(lambda: r.read(1 << 20), b""):
                size += len(chunk)
                if size > OASDIFF_MAX_BYTES:
                    raise ToolchainError(f"{url} is larger than {OASDIFF_MAX_BYTES} bytes: not an oasdiff release archive")
                out.write(chunk)
    except OSError as e:
        raise ToolchainError(f"could not download {url}: {e}") from e


def unpack_oasdiff(archive: Path, expected_sha256: str, dest: Path) -> Path:
    """Check the archive against its pinned sha256, then unpack only the member `oasdiff` into dest. Nothing is unpacked
    when the checksum differs."""
    got = _sha256(archive)
    if got != expected_sha256:
        raise ToolchainError(f"oasdiff archive has sha256 {got}, tools.lock pins {expected_sha256}: not installing it")
    dest.mkdir(parents=True, exist_ok=True)
    with tarfile.open(archive) as tar:
        member = next((m for m in tar.getmembers() if m.isfile() and m.name in ("oasdiff", "./oasdiff")), None)
        if member is None:
            raise ToolchainError("the oasdiff archive has no file named oasdiff")
        src = tar.extractfile(member)
        target = dest / "oasdiff"
        with src as s, target.open("wb") as out:
            shutil.copyfileobj(s, out)
    target.chmod(0o755)
    return target


def ensure_oasdiff() -> Path:
    """The pinned oasdiff, installed on demand. Raises ToolchainError when it cannot be installed or verified: the
    stage that needs it is then NOT RUN, never a pass."""
    spec = lock().get("oasdiff")
    if not spec:
        raise ToolchainError("tools.lock pins no oasdiff")
    plat = oasdiff_platform()
    if plat is None or plat not in spec["sha256"]:
        raise ToolchainError(f"tools.lock pins no oasdiff build for this machine ({platform.system()} {platform.machine()}); "
                             f"pinned: {', '.join(sorted(spec['sha256']))}")
    version = spec["version"]
    marker = "binary.sha256"

    def build(d: Path):
        archive = d / "download.tar.gz"
        _download(spec["url"].format(version=version, platform=plat), archive)
        binary = unpack_oasdiff(archive, spec["sha256"][plat], d)
        archive.unlink()
        r = subprocess.run([str(binary), "--version"], capture_output=True, text=True)
        if r.returncode != 0 or r.stdout.strip() != f"oasdiff version {version}":
            raise ToolchainError(f"oasdiff reports {r.stdout.strip() or r.stderr.strip()!r}, tools.lock pins {version}")
        (d / marker).write_text(_sha256(binary) + "\n", encoding="utf-8")

    def verify(d: Path):
        recorded = (d / marker).read_text(encoding="utf-8").strip() if (d / marker).exists() else None
        if not (d / "oasdiff").exists() or recorded != _sha256(d / "oasdiff"):
            raise ToolchainError(f"the cached oasdiff differs from what was installed: delete {d} and run again")

    _install_dir(cache_dir() / "oasdiff", build, verify)
    return oasdiff_bin()


def ensure_all() -> dict:
    require_commands("node", "npm", "git")
    paths = {"python": str(ensure_python()), "spectral": str(ensure_spectral())}
    try:
        paths["oasdiff"] = str(ensure_oasdiff())
    except ToolchainError as e:   # the stage framework.breaking is then NOT RUN; the other tools are still usable
        paths["oasdiff"] = f"not installed: {e}"
    return paths


def main(argv) -> int:
    cmd = argv[0] if argv else "install"
    try:
        if cmd == "install":
            paths = ensure_all()
            print(f"api-standards {version()} tools ready in {cache_dir()}")
            for k, v in paths.items():
                print(f"  {k}: {v}")
        elif cmd == "paths":
            print(json.dumps({"cache": str(cache_dir()), "python": str(venv_python()),
                              "spectral": str(spectral_bin()), "oasdiff": str(oasdiff_bin())}, indent=2))
        else:
            print(__doc__, file=sys.stderr)
            return 2
    except ToolchainError as e:
        print(f"api-standards: tool error: {e}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
