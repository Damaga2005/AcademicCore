# SPDX-License-Identifier: MIT
"""Guardar desde una pantalla: entero o nada."""

from __future__ import annotations

import os
import re
from pathlib import Path

import pytest

pytest.importorskip("PySide6")

from academic_core import ui  # noqa: E402
from academic_core.ui.save_file import save  # noqa: E402


def test_text_and_bytes(tmp_path):
    f = tmp_path / "a.csv"
    save(str(f), "ñ;1\r\n2")
    assert f.read_bytes() == "ñ;1\n2".encode()
    save(f, bytearray(b"a\r\n"))                            # en bytes no se toca nada
    assert f.read_bytes() == b"a\r\n" and os.listdir(tmp_path) == ["a.csv"]


def test_a_failure_leaves_the_old_one(tmp_path, monkeypatch):
    f = tmp_path / "a.txt"
    save(f, "bueno")

    def full(_fd):
        raise OSError("disco lleno")
    monkeypatch.setattr(os, "fsync", full)
    with pytest.raises(OSError):
        save(f, "a medias")
    with pytest.raises(FileNotFoundError):
        save(tmp_path / "no está" / "a.txt", "x")
    assert f.read_text() == "bueno" and os.listdir(tmp_path) == ["a.txt"]


@pytest.mark.skipif(os.name != "posix", reason="permisos y enlaces de Linux y macOS")
def test_permissions_and_links(tmp_path):
    f, link = tmp_path / "a.txt", tmp_path / "enlace.txt"
    old = os.umask(0o022)
    try:
        save(f, "x")
    finally:
        os.umask(old)
    assert f.stat().st_mode & 0o777 == 0o644
    f.chmod(0o640)
    link.symlink_to(f)
    save(link, "y")
    assert link.is_symlink() and f.read_text() == "y" and f.stat().st_mode & 0o777 == 0o640


def test_no_screen_writes_straight_over_a_file():
    """La foto que se lee va a una carpeta temporal de la app: esa no sustituye a nada del alumno."""
    found = [p.name for p in Path(ui.__file__).parent.glob("qml_*.py") if re.search(r"\.write_(text|bytes)\(", p.read_text(encoding="utf-8"))]
    assert found == ["qml_logic_photo.py"]
