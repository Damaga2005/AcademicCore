# SPDX-License-Identifier: MIT
"""Recuperar una copia de seguridad (UI-17). Con la app abierta no se cambia la base de datos: la copia se comprueba y se deja preparada,
y el cambio se hace al abrir, antes de que nadie la use.

Lo que había no se borra: pasa a ``antes-de-recuperar-<fecha>`` dentro de la carpeta de datos, y de ahí se puede volver atrás.
Si el cambio se corta (se va la luz), al abrir otra vez sigue donde estaba: primero se aparta todo lo de antes, se deja escrito que
ya está apartado, y solo entonces se coloca lo nuevo."""

from __future__ import annotations

import re
import shutil
import sqlite3
import zipfile
from contextlib import closing
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from academic_core.application.backup import ArchiveRejected, BackupService
from academic_core.application.forms import FormError
from academic_core.infrastructure.database import newest_version

MAKING, READY = "recuperar-a-medias", "recuperar-al-abrir"
BEFORE = "antes-de-recuperar-"
_STASH, _MOVED, _WAS = "donde.txt", "apartado.txt", "era.txt"
#: lo que cambia; lo demás de la carpeta se queda
NAMES = ("autosave", "academic.db", "academic.db-wal", "academic.db-shm", "cas")


@dataclass(frozen=True)
class Found:
    """Lo que trae la copia."""
    made: str                                               # 2026-12-24
    subjects: int
    projects: int
    files: int


def _look(db: Path, files: int, made: str) -> Found:
    with closing(sqlite3.connect(db)) as cx:
        try:
            version = cx.execute("SELECT MAX(version) FROM schema_version").fetchone()[0]
            subjects, projects = (cx.execute(f"SELECT COUNT(*) FROM {t}").fetchone()[0] for t in ("subjects", "projects"))
        except sqlite3.Error as exc:
            raise FormError("Ese archivo no lleva los datos de AcademicCore.") from exc
    if (version or 0) > newest_version():
        raise FormError("La copia es de una versión más nueva de AcademicCore. Actualiza la app y vuelve a intentarlo.")
    return Found(made, subjects, projects, files)


class Restore:
    def __init__(self, data: str | Path, cas: str | Path | None = None, now=datetime.now):
        self.data, self.now = Path(data), now
        self._apart = cas is not None and Path(cas).resolve() != (self.data / "cas").resolve()

    @property
    def pending(self) -> bool:
        return (self.data / READY).is_dir()

    def prepare(self, archive: str | Path) -> Found:
        """Comprueba la copia y la saca a una carpeta aparte. Falta ``confirm``."""
        if self._apart:
            raise FormError("Los archivos están en otra carpeta (`cas_dir`): aquí no se puede recuperar una copia.")
        self.discard()
        making = self.data / MAKING
        try:
            done = BackupService.restore_zip(archive, making)
            with zipfile.ZipFile(archive) as z:
                made = "%04d-%02d-%02d" % z.getinfo("manifest.json").date_time[:3]
            found = _look(making / "academic.db", done["blobs"], made)
            (making / "cas").mkdir(exist_ok=True)           # sin archivos también sustituye a los de ahora
            return found
        except BaseException as exc:
            shutil.rmtree(making, ignore_errors=True)
            if isinstance(exc, ArchiveRejected):
                raise FormError("Ese archivo no es una copia de AcademicCore o está dañado. No se ha cambiado nada.") from exc
            if isinstance(exc, OSError):
                raise FormError("No se ha podido leer la copia o no cabe en el disco. No se ha cambiado nada.") from exc
            raise

    def confirm(self) -> None:
        making = self.data / MAKING
        if not making.is_dir():
            raise FormError("No hay ninguna copia preparada.")
        making.rename(self.data / READY)

    def discard(self) -> None:
        for name in (MAKING, READY):
            if (folder := self.data / name).is_dir():
                if (folder / _STASH).exists():
                    raise FormError("Hay una recuperación a medias. Cierra la app y vuelve a abrirla para que termine.")
                if (folder / _WAS).exists():                # son datos apartados, no una copia: no se borran
                    self.cancel()
                else:
                    shutil.rmtree(folder)

    def before(self) -> list[str]:
        """Lo que se apartó en otras recuperaciones, lo último primero."""
        return sorted((p.name for p in self.data.glob(f"{BEFORE}*") if (p / "academic.db").is_file()), reverse=True)

    def back(self, name: str) -> None:
        """Prepara volver a lo que se apartó: también se hace al abrir."""
        if name not in self.before():
            raise FormError("Esa carpeta ya no está.")
        self.discard()
        (self.data / name / _WAS).write_text(name, encoding="utf-8")
        (self.data / name).rename(self.data / READY)
        (self.data / READY / "cas").mkdir(exist_ok=True)

    def cancel(self) -> None:
        """Lo que venía de un .zip se borra. Lo apartado vuelve a su carpeta."""
        ready = self.data / READY
        if (ready / _STASH).exists():
            raise FormError("Hay una recuperación a medias. Cierra la app y vuelve a abrirla para que termine.")
        if (ready / _WAS).exists():
            name = (ready / _WAS).read_text(encoding="utf-8")
            ready.rename(self.data / name)
            (self.data / name / _WAS).unlink()
        else:
            self.discard()

    def apply(self) -> str:
        """Al abrir, antes que la base de datos: hace el cambio pendiente. Devuelve dónde ha quedado lo de antes, o «»."""
        if (self.data / MAKING).is_dir():                   # nadie llegó a confirmarla
            shutil.rmtree(self.data / MAKING, ignore_errors=True)
        ready = self.data / READY
        if not ready.is_dir():
            return ""
        where = ready / _STASH
        if not (ready / "academic.db").is_file() and not (ready / _MOVED).exists():
            return ""                                       # no es una copia: mejor no tocar nada
        if not where.exists() or not re.fullmatch(re.escape(BEFORE) + r"[\d-]+", where.read_text(encoding="utf-8")):
            where.write_text(self._free_name(), encoding="utf-8")
        stash = self.data / where.read_text(encoding="utf-8")
        if not (ready / _MOVED).exists():
            stash.mkdir(exist_ok=True)
            for name in NAMES:
                if (self.data / name).exists():
                    (self.data / name).rename(stash / name)
            (ready / _MOVED).write_text("", encoding="utf-8")
        for name in NAMES:
            if (ready / name).exists():
                (ready / name).rename(self.data / name)
        shutil.rmtree(ready, ignore_errors=True)
        return stash.name

    def _free_name(self) -> str:
        name = base = f"{BEFORE}{self.now():%Y-%m-%d-%H%M%S}"
        k = 1
        while (self.data / name).exists():
            k += 1
            name = f"{base}-{k}"
        return name


__all__ = ["BEFORE", "NAMES", "READY", "Found", "Restore"]
