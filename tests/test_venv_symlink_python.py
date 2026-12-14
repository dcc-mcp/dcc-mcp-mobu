"""Regression coverage for venv interpreter paths used by the installer."""

import os
import sys
from pathlib import Path

import pytest

from dcc_mcp_mobu.install_cli import _venv_safe_python_path


def test_venv_python_symlink_is_not_followed(tmp_path):
    venv_bin = tmp_path / "venv" / ("Scripts" if os.name == "nt" else "bin")
    venv_bin.mkdir(parents=True)
    link = venv_bin / ("python.exe" if os.name == "nt" else "python")
    try:
        os.symlink(sys.executable, link)
    except (OSError, NotImplementedError) as exc:
        pytest.skip(f"symlinks are unavailable: {exc}")

    result = _venv_safe_python_path(link)

    assert result == link
    assert result != Path(link).resolve()


def test_dotdot_through_a_directory_symlink_keeps_venv_leaf(tmp_path):
    """Parent ``..`` must follow directory symlinks, not collapse lexically.

    A caller can reach the interpreter through a directory symlink combined
    with ``..`` (for example ``link/../python`` where ``link`` points to a
    nested directory inside the venv). POSIX resolves ``..`` *after* following
    the symlink, so ``link/..`` is the venv bin directory. Lexical ``abspath``
    would instead collapse ``..`` first and select a decoy at ``tmp_path``.
    """
    python_name = "python.exe" if os.name == "nt" else "python"
    venv_bin = tmp_path / "venv" / ("Scripts" if os.name == "nt" else "bin")
    venv_bin.mkdir(parents=True)
    nested = venv_bin / "nested"
    nested.mkdir()
    interpreter = venv_bin / python_name
    interpreter.write_bytes(b"")

    link = tmp_path / "venv-link"
    try:
        os.symlink(nested, link, target_is_directory=True)
    except (OSError, NotImplementedError) as exc:
        pytest.skip(f"directory symlinks are unavailable: {exc}")

    # Decoy at the location a purely lexical `..` collapse would reach.
    decoy = tmp_path / python_name
    decoy.write_bytes(b"")

    candidate = link / ".." / python_name

    # POSIX resolves `..` after following the symlink; some platforms collapse
    # `..` lexically first, in which case this case does not apply.
    if (link / "..").resolve() != venv_bin:
        pytest.skip("this platform collapses '..' before symlink resolution")

    result = _venv_safe_python_path(candidate)

    assert result == interpreter
    assert result != decoy
