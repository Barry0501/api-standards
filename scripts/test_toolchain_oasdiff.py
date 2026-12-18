"""Tests for the oasdiff part of scripts/toolchain.py: only an archive that matches its pinned sha256 is unpacked."""
import hashlib
import io
import json
import tarfile
from pathlib import Path

import pytest
import toolchain

ROOT = Path(__file__).resolve().parent.parent


def archive(path: Path, members: dict[str, bytes]) -> str:
    with tarfile.open(path, "w:gz") as tar:
        for name, data in members.items():
            info = tarfile.TarInfo(name)
            info.size = len(data)
            tar.addfile(info, io.BytesIO(data))
    return hashlib.sha256(path.read_bytes()).hexdigest()


def test_tools_lock_pins_oasdiff_for_every_platform_with_a_full_sha256():
    spec = json.loads((ROOT / "tools.lock").read_text())["oasdiff"]
    assert spec["url"].startswith("https://") and "{version}" in spec["url"]
    assert set(spec["sha256"]) >= {"darwin_all", "linux_amd64", "linux_arm64"}
    assert all(len(v) == 64 and set(v) <= set("0123456789abcdef") for v in spec["sha256"].values())


def test_a_matching_archive_unpacks_only_the_oasdiff_member(tmp_path):
    digest = archive(tmp_path / "a.tar.gz", {"oasdiff": b"#!/bin/sh\n", "LICENSE": b"x", "../evil": b"x"})
    out = toolchain.unpack_oasdiff(tmp_path / "a.tar.gz", digest, tmp_path / "dest")
    assert out == tmp_path / "dest" / "oasdiff" and out.stat().st_mode & 0o111
    assert sorted(p.name for p in (tmp_path / "dest").iterdir()) == ["oasdiff"]
    assert not (tmp_path / "evil").exists()


def test_a_different_archive_installs_nothing(tmp_path):
    archive(tmp_path / "a.tar.gz", {"oasdiff": b"changed"})
    with pytest.raises(toolchain.ToolchainError, match="not installing it"):
        toolchain.unpack_oasdiff(tmp_path / "a.tar.gz", "0" * 64, tmp_path / "dest")
    assert not (tmp_path / "dest").exists()


def test_an_archive_without_the_binary_is_refused(tmp_path):
    digest = archive(tmp_path / "a.tar.gz", {"LICENSE": b"x"})
    with pytest.raises(toolchain.ToolchainError, match="no file named oasdiff"):
        toolchain.unpack_oasdiff(tmp_path / "a.tar.gz", digest, tmp_path / "dest")


def test_a_machine_without_a_pinned_build_cannot_install_it(monkeypatch):
    monkeypatch.setattr(toolchain, "oasdiff_platform", lambda: None)
    with pytest.raises(toolchain.ToolchainError, match="pins no oasdiff build"):
        toolchain.ensure_oasdiff()
