# SPDX-License-Identifier: MIT
"""Recuperar una copia: lo que cambia, lo que se aparta, volver atrás y qué pasa si se corta en cada paso."""

from __future__ import annotations

import sqlite3
import zipfile
from pathlib import Path

import pytest

from academic_core.application import AcademicApp
from academic_core.application import restore as R
from academic_core.application.backup import BackupService
from academic_core.config import Settings
from academic_core.application.forms import FormError


def _app(folder) -> AcademicApp:
    s = Settings()
    s.storage.location = str(folder)
    return AcademicApp(s)


def _write(core, text):
    core.personal.set_setting("prueba", text)
    return core.blobs.put_bytes(text.encode())


def _says(folder) -> str:
    return _app(folder).personal.setting("prueba")


@pytest.fixture
def two(tmp_path):
    """La copia dice «antes»; la app, «ahora»."""
    data = tmp_path / "data"
    core = _app(data)
    old = _write(core, "antes")
    path = tmp_path / "copia.zip"
    core.backup.export_zip(path, core.blobs.root)
    new = _write(core, "ahora")
    (data / "autosave").mkdir(exist_ok=True)
    (data / "autosave" / "x.json").write_text("borrador de ahora")
    (data / "otra cosa.txt").write_text("no es nuestra")
    return data, path, old, new, core


def test_there_and_back(two):
    data, path, old, new, core = two
    found = core.restore.prepare(path)
    assert (found.files, found.subjects, len(found.made)) == (1, 0, 10)
    assert not core.restore.pending and core.personal.setting("prueba") == "ahora"
    core.restore.confirm()
    assert core.restore.pending and _says(data) == "ahora"  # hasta que se abra otra vez
    kept = R.Restore(data).apply()
    app = _app(data)
    assert app.personal.setting("prueba") == "antes" and app.blobs.exists(old) and not app.blobs.exists(new)
    assert not (data / "autosave").exists() or not list((data / "autosave").iterdir())
    assert (data / kept / "autosave" / "x.json").read_text() == "borrador de ahora" and (data / "otra cosa.txt").exists()
    assert not app.restore.pending and app.restore.before() == [kept] and R.Restore(data).apply() == ""
    app.restore.back(kept)
    again = R.Restore(data).apply()
    app = _app(data)
    assert app.personal.setting("prueba") == "ahora" and app.blobs.exists(new) and app.restore.before() == [again]
    assert (data / "autosave" / "x.json").exists()


def test_saying_no(two):
    data, path, _o, _n, core = two
    core.restore.prepare(path)
    core.restore.cancel()
    assert not (data / R.MAKING).exists()
    core.restore.prepare(path)
    core.restore.confirm()
    core.restore.cancel()
    assert R.Restore(data).apply() == "" and _says(data) == "ahora"
    core.restore.prepare(path)                              # cerrada sin contestar
    assert R.Restore(data).apply() == "" and not (data / R.MAKING).exists() and _says(data) == "ahora"


def test_going_back_can_be_cancelled(two):
    data, path, _o, new, core = two
    core.restore.prepare(path)
    core.restore.confirm()
    kept = R.Restore(data).apply()
    r = _app(data).restore
    r.back(kept)
    assert r.pending
    r.cancel()
    assert r.before() == [kept] and (data / kept / "cas" / new[:2] / new[2:4] / new).exists()
    r.back(kept)
    r.prepare(path)                                         # otra copia encima: lo apartado no se pierde
    assert r.before() == [kept]


def _cuts(monkeypatch, n):
    """El cambio de nombre número ``n`` falla."""
    real, seen = Path.rename, [0]

    def rename(self, target):
        seen[0] += 1
        if seen[0] == n:
            raise OSError("se ha ido la luz")
        return real(self, target)
    monkeypatch.setattr(Path, "rename", rename)


@pytest.mark.parametrize("n", range(1, 6))
def test_cut_at_every_step(two, monkeypatch, n):
    data, path, old, new, core = two
    del core
    r = _app(data).restore
    r.prepare(path)
    r.confirm()
    with monkeypatch.context() as m:
        _cuts(m, n)
        with pytest.raises(OSError):
            r.apply()
    kept = R.Restore(data).apply()                          # se abre otra vez
    app = _app(data)
    assert app.personal.setting("prueba") == "antes" and app.blobs.exists(old) and app.restore.before() == [kept]
    with sqlite3.connect(data / kept / "academic.db") as cx:
        assert "ahora" in str(cx.execute("SELECT * FROM app_settings").fetchall())
    assert (data / kept / "cas" / new[:2] / new[2:4] / new).exists()


def test_what_is_not_a_copy(two, tmp_path):
    data, path, _o, _n, core = two
    bad = tmp_path / "mala.zip"
    bad.write_bytes(b"no es un zip")
    with pytest.raises(FormError, match="no es una copia"):
        core.restore.prepare(bad)
    with zipfile.ZipFile(path) as z, zipfile.ZipFile(bad, "w") as out:
        for i in z.infolist():
            out.writestr(i.filename, z.read(i) if "cas/" not in i.filename else b"otra cosa")
    with pytest.raises(FormError, match="dañado"):
        core.restore.prepare(bad)
    with sqlite3.connect(core.db.path) as cx:
        cx.execute("INSERT INTO schema_version VALUES (999)")
    core.backup.export_zip(bad, core.blobs.root)
    with pytest.raises(FormError, match="más nueva"):
        core.restore.prepare(bad)
    assert not (data / R.MAKING).exists() and not core.restore.pending
    for call in (core.restore.confirm, lambda: core.restore.back("../fuera")):
        with pytest.raises(FormError):
            call()


def test_a_repetitive_file_does_not_spoil_the_copy(tmp_path):
    core = _app(tmp_path / "data")
    sha = core.blobs.put_bytes(b"0,0,0\n" * 300_000)
    core.backup.export_zip(tmp_path / "c.zip", core.blobs.root)
    assert BackupService.restore_zip(tmp_path / "c.zip", tmp_path / "otra")["blobs"] == 1 and (tmp_path / "otra" / "cas" / sha[:2] / sha[2:4] / sha).stat().st_size == 1_800_000


def test_a_copy_cut_half_way_keeps_the_good_one(tmp_path, monkeypatch):
    core = _app(tmp_path / "data")
    dest = tmp_path / "c.zip"
    core.backup.export_zip(dest, core.blobs.root)
    good = dest.read_bytes()

    def full(*a, **k):
        raise OSError("disco lleno")
    monkeypatch.setattr(zipfile.ZipFile, "write", full)
    with pytest.raises(OSError):
        core.backup.export_zip(dest, core.blobs.root)
    assert dest.read_bytes() == good and not (tmp_path / "c.zip.part").exists()
