# SPDX-License-Identifier: MIT
"""Contenidos que ya no usa nada: al quitar un archivo de un proyecto, sus bytes se quedan en la carpeta de datos.

No se pregunta tabla por tabla, porque bastaría olvidar una para borrar algo en uso. Se busca la huella (64 cifras hexadecimales)
en toda la base de datos, en los demás ficheros de la carpeta —copias y borradores incluidos— y dentro de los contenidos que sí
se usan, porque un documento guarda ahí sus imágenes. Lo que no se encuentra en ningún sitio es lo que sobra. Lo de las últimas
24 horas no se toca, y si algo no se puede leer, no se borra nada."""

from __future__ import annotations

import re
import sqlite3
import time
from contextlib import closing
from dataclasses import dataclass
from pathlib import Path

from academic_core.errors import ValidationError

RECENT = 24 * 3600
_CHUNK = 1 << 20
_RUN = re.compile(rb"[0-9a-fA-F]{64,}")
_NAME = re.compile(r"[0-9a-f]{64}")


@dataclass(frozen=True)
class Spare:
    """Lo que sobra: huella y tamaño de cada contenido."""
    items: tuple[tuple[str, int], ...] = ()
    kept: int = 0                                           # los que se quedan
    used: int = 0                                           # bytes de los que se quedan

    @property
    def size(self) -> int:
        return sum(n for _h, n in self.items)


def said(size: int) -> str:
    """1536 → «1,5 kB»."""
    for unit, scale in (("GB", 1 << 30), ("MB", 1 << 20), ("kB", 1 << 10)):
        if size >= scale:
            return f"{size / scale:.1f}".removesuffix(".0").replace(".", ",") + f" {unit}"
    return f"{size} bytes"


def _marks(data: bytes, known: set[str]) -> set[str]:
    out = set()
    for m in _RUN.finditer(data):
        run = m[0].lower().decode()
        out |= {h for k in range(len(run) - 63) if (h := run[k:k + 64]) in known}
    return out


def _in_file(path: Path, known: set[str]) -> set[str]:
    out, tail = set(), b""
    with open(path, "rb") as f:
        while chunk := f.read(_CHUNK):
            out |= _marks(tail + chunk, known)
            tail = chunk[-63:] if len(chunk) >= 63 else (tail + chunk)[-63:]
    return out


def _in_database(path: Path, known: set[str]) -> set[str]:
    """Todas las columnas de todas las tablas, sin saber cuáles son."""
    out = set()
    with closing(sqlite3.connect(path, timeout=10.0)) as cx:
        cx.text_factory = bytes
        cx.execute("PRAGMA query_only=ON")
        cx.execute("BEGIN")
        for name, sql in cx.execute("SELECT name, sql FROM sqlite_master WHERE type='table'").fetchall():
            if (sql or b"").upper().startswith(b"CREATE VIRTUAL"):
                continue                                    # lo que tiene dentro está en sus propias tablas
            for row in cx.execute('SELECT * FROM "' + name.decode().replace('"', '""') + '"'):
                for v in row:
                    if isinstance(v, bytes) and len(v) >= 32:
                        out |= _marks(v, known) | ({v.hex()} & known if len(v) == 32 else set())
    return out


class DiskSpace:
    def __init__(self, db_path: str | Path, data: str | Path, cas: str | Path, now=time.time):
        self.db, self.data, self.cas, self.now = Path(db_path), Path(data), Path(cas), now

    def _stored(self) -> dict[str, Path]:
        """Solo lo que está donde lo pone el almacén, con su nombre."""
        return {p.name: p for p in self.cas.glob("??/??/*") if _NAME.fullmatch(p.name) and p.parent.name == p.name[2:4] and p.parent.parent.name == p.name[:2] and p.is_file() and not p.is_symlink()}

    def _old(self, path: Path) -> bool:
        return self.now() - path.stat().st_mtime > RECENT

    def _others(self) -> list[Path]:
        mine = {self.db.resolve(), *(Path(f"{self.db}{end}").resolve() for end in ("-wal", "-shm", "-journal"))}
        cas = self.cas.resolve()
        return [p for p in self.data.rglob("*") if p.is_file() and p.resolve() not in mine and cas not in p.resolve().parents]

    def spare(self) -> Spare:
        stored = self._stored()
        known = set(stored)
        try:
            live = _in_database(self.db, known)
            for p in self._others():
                with open(p, "rb") as f:
                    is_db = f.read(16) == b"SQLite format 3\x00"
                live |= _in_database(p, known) if is_db else _in_file(p, known)
            live |= {h for h, p in stored.items() if not self._old(p)}
            todo = list(live)
            while todo:                                     # las imágenes de un documento están escritas en su contenido
                new = _in_file(stored[todo.pop()], known) - live
                live |= new
                todo += new
            sizes = {h: p.stat().st_size for h, p in stored.items()}
        except (OSError, sqlite3.Error) as exc:
            raise ValidationError("No se ha podido leer todo, así que no se sabe qué sobra. No se ha borrado nada.") from exc
        return Spare(tuple(sorted((h, n) for h, n in sizes.items() if h not in live)), len(live), sum(sizes[h] for h in live))

    def free(self, asked: Spare) -> Spare:
        """Borra lo que se enseñó y sigue sobrando ahora."""
        stored, gone = self._stored(), []
        still = {h for h, _n in self.spare().items}
        for h, size in asked.items:
            if h in still and h in stored and self._old(stored[h]):
                try:
                    stored[h].unlink()
                except OSError:                             # en Windows, abierto en otro programa
                    continue
                gone.append((h, size))
        for p in (self.cas / "tmp").glob("ink-*"):          # lo que dejó a medias un cierre brusco
            try:
                if p.is_file() and self._old(p):
                    p.unlink()
            except OSError:
                continue
        return Spare(tuple(gone))


__all__ = ["RECENT", "DiskSpace", "Spare", "said"]
