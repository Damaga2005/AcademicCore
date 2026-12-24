# SPDX-License-Identifier: MIT
"""Borrar lo que no usa nada, y nada más: cada sitio donde puede estar escrita una huella, por separado."""

from __future__ import annotations

import os
import sqlite3
import time

import pytest

from academic_core.application.disk_space import RECENT, DiskSpace, said
from academic_core.errors import ValidationError
from academic_core.infrastructure.cas import FileBlobStore


@pytest.fixture
def place(tmp_path):
    db = tmp_path / "academic.db"
    with sqlite3.connect(db) as cx:
        cx.execute("CREATE TABLE cosas (id INTEGER, texto TEXT, bytes BLOB)")
    cas = FileBlobStore(tmp_path / "cas")

    def put(data: bytes, age: float = 2 * RECENT) -> str:
        h = cas.put_bytes(data)
        os.utime(cas._path(h), (time.time() - age,) * 2)
        return h

    def write(text=None, raw=None):
        with sqlite3.connect(db) as cx:
            cx.execute("INSERT INTO cosas VALUES (1, ?, ?)", (text, raw))
    return cas, put, write, DiskSpace(db, tmp_path, tmp_path / "cas"), tmp_path


def _names(s):
    return {h for h, _n in s.items}


def test_only_what_nothing_mentions(place):
    cas, put, write, disk, folder = place
    loose, column, inside, upper, raw, draft = (put(n.encode()) for n in ("suelto", "columna", "json", "mayusculas", "crudo", "borrador"))
    write(column)
    write('{"a": ["cas:' + inside + '"]}')
    write(upper.upper(), bytes.fromhex(raw))
    (folder / "autosave").mkdir()
    (folder / "autosave" / "doc.json").write_text(f"![x](cas:{draft})")
    s = disk.spare()
    assert _names(s) == {loose} and s.size == len("suelto") and s.kept == 5
    assert _names(disk.free(s)) == {loose} and not cas.exists(loose) and all(map(cas.exists, (column, inside, upper, raw, draft)))
    assert disk.spare().items == ()


def test_a_picture_inside_a_document(place):
    """La imagen solo la nombra el documento, y ese contenido solo lo nombra otro."""
    cas, put, write, disk, _f = place
    picture = put(b"\x89PNG imagen")
    page = put(b"x" * (1 << 20) + b"![](cas:" + picture.encode() + b")")      # pasado el primer trozo que se lee
    split = put(b"otra")
    cut = put(b"y" * ((1 << 20) - 30) + split.encode())                       # partida entre dos trozos
    index = put(f"{page} {cut}".encode())
    write(index)
    assert disk.spare().items == ()
    lost = put(b"vieja")
    alone = put(b"nadie me nombra: " + lost.encode())       # lo que nombra algo que sobra, sobra también
    assert _names(disk.spare()) == {lost, alone}


def test_a_copy_of_the_database_still_counts(place):
    _cas, put, _w, disk, folder = place
    h = put(b"solo en la copia")
    with sqlite3.connect(folder / "academic-2025.db") as cx:
        cx.execute("CREATE TABLE t (x)")
        cx.execute("INSERT INTO t VALUES (?)", (h,))
    assert disk.spare().items == ()


def test_recent_and_used_again(place):
    cas, put, write, disk, _f = place
    fresh, old, back = put(b"de hoy", 60), put(b"viejo"), put(b"vuelve")
    s = disk.spare()
    assert _names(s) == {old, back} and fresh not in _names(s)
    cas.put_bytes(b"vuelve")                                # se añade otra vez antes de borrar
    write(old)
    assert disk.free(s).items == () and cas.exists(old) and cas.exists(back)


def test_what_is_not_ours_is_left_alone(place):
    cas, _put, _w, disk, folder = place
    odd = folder / "cas" / "aa" / "bb"
    odd.mkdir(parents=True)
    (odd / "notas.txt").write_text("mías")
    (odd / ("f" * 64)).write_text("en otra carpeta que la suya")
    left, now = folder / "cas" / "tmp" / "ink-viejo", folder / "cas" / "tmp" / "ink-ahora"
    left.write_text("a medias")
    now.write_text("a medias")
    os.utime(left, (time.time() - 2 * RECENT,) * 2)
    assert disk.spare().items == ()
    disk.free(disk.spare())
    assert (odd / "notas.txt").exists() and (odd / ("f" * 64)).exists() and not left.exists() and now.exists()


def test_if_something_cannot_be_read_nothing_goes(place):
    cas, put, _w, disk, folder = place
    h = put(b"suelto")
    s = disk.spare()
    (folder / "rota.db").write_bytes(b"SQLite format 3\x00" + b"basura" * 400)
    with pytest.raises(ValidationError, match="No se ha borrado nada"):
        disk.free(s)
    assert cas.exists(h)


def test_said():
    assert [said(n) for n in (12, 1536, 5 << 20, 3 << 30)] == ["12 bytes", "1,5 kB", "5 MB", "3 GB"]
