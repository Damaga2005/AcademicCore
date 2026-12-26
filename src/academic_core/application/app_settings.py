# SPDX-License-Identifier: MIT
"""NX-10: ajustes del alumno (perfil, informes, proyectos, repaso y búsqueda). Sin Qt.

Se guardan en la base de datos, así que van en la copia de seguridad. El aspecto (tema, densidad…) es de cada
equipo y lo guarda la interfaz (``ui/theme.py``). Lo que se lee nunca falla: un valor que no vale cuenta como si
no estuviera.
"""

from __future__ import annotations

import json
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from academic_core.application.forms import FormError
from academic_core.domain import error_notebook as N
from academic_core.domain import practice as P
from academic_core.domain import reports as R

FORMAT = "academiccore-ajustes"
MAX_IMPORT = 1_000_000
MAX_LINES, MAX_LINE = 60, 200
SIZES_MB = (5, 20, 50, 200)  # los que se ofrecen; vale cualquiera hasta MAX_MB
MAX_MB = 1000
FILE_TYPES = {"img": "Imágenes", "pdf": "PDF", "code": "Código", "data": "Datos"}
TEMPLATE = ("Estudio previo hecho", "Montaje comprobado antes de alimentar", "Medidas guardadas en el banco",
            "Figuras con ejes y unidades", "Comparación teoría–medida", "Bibliografía", "Revisión ortográfica",
            "Entregado")
HITS = (1, 2, 3)
MAX_DAYS = 365


# -- qué vale en cada uno: del formulario, de la base de datos o de un fichero ----------------------
def _line(limit: int) -> Callable:
    def parse(value) -> str:
        if not isinstance(value, str):
            raise FormError("tiene que ser un texto")
        return " ".join(value.split())[:limit].strip()
    return parse


def _flag(value) -> bool:
    if value in (True, "1"):
        return True
    if value in (False, "0"):
        return False
    raise FormError("tiene que ser sí o no")


def _whole(value) -> int:
    try:
        if isinstance(value, (bool, float)):
            raise ValueError
        return int(value)
    except (TypeError, ValueError):
        raise FormError("tiene que ser un número entero") from None


def _one_of(options: tuple) -> Callable:
    def parse(value):
        value = _whole(value) if isinstance(options[0], int) else value
        if value not in options:
            raise FormError("no es una de las opciones")
        return value
    return parse


def _megabytes(value) -> int:
    value = _whole(value)
    if not 1 <= value <= MAX_MB:
        raise FormError(f"tiene que estar entre 1 y {MAX_MB} MB")
    return value


def _items(value, separator: str) -> list:
    """Una lista, su JSON o el texto que se escribe en el campo."""
    if isinstance(value, str):
        if value.startswith("["):
            try:
                value = json.loads(value)
            except (ValueError, RecursionError):
                raise FormError("no es una lista") from None
        else:
            value = value.split(separator)
    if not isinstance(value, (list, tuple)):
        raise FormError("no es una lista")
    return list(value)


def _texts(separator: str, limit: int) -> Callable:
    def parse(value) -> list[str]:
        clean = (_line(limit)(x) for x in _items(value, separator))
        return list(dict.fromkeys(x for x in clean if x))[:MAX_LINES]
    return parse


def _types(value) -> list[str]:
    got = [str(x).strip() for x in _items(value, ",") if str(x).strip()]
    if not set(got) <= set(FILE_TYPES):
        raise FormError("hay un tipo que no existe")
    return [t for t in FILE_TYPES if t in got]


def _days(count: int = 0) -> Callable:
    def parse(value) -> list[int]:
        try:
            got = [_whole(x) for x in _items(value, ",") if str(x).strip()]
        except FormError:
            got = []
        if not got or len(got) > 10 or count and len(got) != count or not all(1 <= n <= MAX_DAYS for n in got):
            what = f"escribe {count} números" if count else "escribe números"
            raise FormError(f"{what} de días entre 1 y {MAX_DAYS}, separados por comas")
        return got
    return parse


@dataclass(frozen=True)
class Setting:
    key: str        # en la base de datos
    default: object
    parse: Callable
    title: str
    group: str


SETTINGS = {
    "name": Setting("profile.name", "", _line(40), "Nombre", "profile"),
    "school": Setting("profile.school", "", _line(80), "Escuela", "profile"),
    "degree": Setting("profile.degree", "", _line(120), "Grado", "profile"),
    "course": Setting("profile.course", "", _line(20), "Curso", "profile"),
    "group": Setting("profile.group", "", _line(20), "Grupo de laboratorio", "profile"),
    "partners": Setting("profile.partners", [], _texts(",", 60), "Compañeros habituales", "profile"),
    "design": Setting("reports.design", "lliurament", _line(40), "Diseño por defecto", "reports"),
    "lang": Setting("reports.lang", "", _one_of(("", *R.LANGS)), "Idioma de títulos y leyendas", "reports"),
    "cover": Setting("reports.cover", True, _flag, "Portada", "reports"),
    "toc": Setting("reports.toc", True, _flag, "Índice", "reports"),
    "auto_date": Setting("reports.auto_date", True, _flag, "Fecha de hoy en la portada", "reports"),
    "template": Setting("projects.checklist_template", list(TEMPLATE), _texts("\n", MAX_LINE),
                        "Checklist de entrega por defecto", "projects"),
    "as_list": Setting("projects.tasks_as_list", False, _flag, "Tareas en lista", "projects"),
    "max_mb": Setting("projects.max_mb", 20, _megabytes, "Tamaño máximo por archivo", "projects"),
    "types": Setting("projects.file_types", list(FILE_TYPES), _types, "Tipos que acepta el banco", "projects"),
    "hits": Setting("review.hits", N.Rule().hits, _one_of(HITS), "Aciertos seguidos para superar", "review"),
    "gaps": Setting("review.gaps", list(N.Rule().gaps), _days(), "Días entre repasos", "review"),
    "notify": Setting("review.notify", True, _flag, "Avisar en Inicio", "review"),
    "practice_gaps": Setting("practice.gaps", list(P.GAPS.values()), _days(len(P.GAPS)),
                             "Días hasta repetir un ejercicio", "review"),
    "recents": Setting("search.recents", True, _flag, "Recordar búsquedas recientes", "search"),
    "ai_read": Setting("statements.ai_read", True, _flag, "Segunda lectura con la IA de este equipo", "statements"),
    "search_projects": Setting("search.projects", True, _flag, "Buscar en proyectos y sus archivos", "search"),
}


class AppSettings:
    """Lee y guarda sobre el almacén de ajustes (``PersonalRepository``)."""

    def __init__(self, personal):
        self.personal = personal

    def get(self, name: str):
        s = SETTINGS[name]
        saved = self.personal.setting(s.key)
        if saved is not None:
            try:
                return s.parse(saved)
            except FormError:
                pass
        return list(s.default) if isinstance(s.default, list) else s.default

    @staticmethod
    def _parse(name: str, value):
        s = SETTINGS[name]
        try:
            return s.parse(value)
        except FormError as exc:
            raise FormError(f"{s.title}: {exc}") from None

    def set(self, name: str, value) -> None:
        self._write({name: self._parse(name, value)})

    def _write(self, values: dict) -> None:
        for name, value in values.items():
            text = value if isinstance(value, str) else str(int(value)) if isinstance(value, (bool, int)) else \
                json.dumps(value, ensure_ascii=False)
            self.personal.set_setting(SETTINGS[name].key, text)

    def reset(self) -> None:
        """Todo menos el perfil, que no tiene valor de fábrica."""
        self._write({k: s.default for k, s in SETTINGS.items() if s.group != "profile"})

    # -- a un fichero y de vuelta --------------------------------------------------------------------
    def export(self, look: dict | None = None) -> str:
        """``look``: el aspecto, que es de la interfaz."""
        return json.dumps({"formato": FORMAT, "version": 1, "ajustes": {k: self.get(k) for k in SETTINGS},
                           "aspecto": look or {}}, ensure_ascii=False, indent=2)

    def load(self, text: str) -> tuple[dict, list[str]]:
        """Pone los que valen. Devuelve el aspecto y los nombres de los que venían mal, que se quedan como estaban."""
        try:
            data = json.loads(text)
        except (ValueError, RecursionError):
            raise FormError("no es un fichero JSON") from None
        if not isinstance(data, dict) or data.get("formato") != FORMAT or not isinstance(data.get("ajustes"), dict):
            raise FormError("no son ajustes de AcademicCore")
        good, bad = {}, []
        for name, value in data["ajustes"].items():
            if name not in SETTINGS:  # de otra versión
                continue
            try:
                good[name] = SETTINGS[name].parse(value)
            except FormError:
                bad.append(SETTINGS[name].title)
        self._write(good)
        look = data.get("aspecto")
        return look if isinstance(look, dict) else {}, bad

    # -- lo que usan los servicios ---------------------------------------------------------------------
    def members(self) -> tuple[str, ...]:
        """Quién hace un proyecto nuevo; vacío si no hay perfil."""
        return tuple(dict.fromkeys(x for x in (self.get("name"), *self.get("partners")) if x))

    def rule(self) -> N.Rule:
        return N.Rule(self.get("hits"), tuple(self.get("gaps")))

    def practice_gaps(self) -> dict[str, int]:
        return dict(zip(P.GAPS, self.get("practice_gaps")))


def read_file(path: str | Path) -> str:
    path = Path(path)
    try:
        with open(path, "rb") as f:
            raw = f.read(MAX_IMPORT + 1)
        if len(raw) > MAX_IMPORT:
            raise FormError(f"{path.name}: es demasiado grande")
        return raw.decode("utf-8-sig")
    except (OSError, UnicodeDecodeError):
        raise FormError(f"{path.name}: no se pudo leer") from None


__all__ = ["AppSettings", "FILE_TYPES", "HITS", "SETTINGS", "SIZES_MB", "TEMPLATE", "read_file"]
