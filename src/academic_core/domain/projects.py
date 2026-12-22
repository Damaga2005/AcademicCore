# SPDX-License-Identifier: MIT
"""Proyecto de una asignatura: tareas, lista de entrega, archivos y aspecto (UI-14).

Amplía ``entities.Project`` (título, hitos, enlaces, estado, peso, nota y notas) sin cambiarlo.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date

TASK_STATES = ("todo", "doing", "done")
PRIORITIES = ("alta", "media", "baja")
TABS = ("tasks", "check", "files", "circuits", "items")  # las que se pueden esconder
LABS = ("circuits", "digital")
COLORS = 6
FILE_KINDS = ("img", "pdf", "code", "data", "other")
_EXTENSIONS = {
    "img": "png jpg jpeg gif svg webp bmp",
    "pdf": "pdf",
    "code": "vhd vhdl v sv py m c h cpp ino js cir sp net tex",
    "data": "csv txt json tsv dat md",
}


def file_kind(name: str) -> str:
    extension = name.rpartition(".")[2].lower() if "." in name else ""
    return next((k for k, known in _EXTENSIONS.items() if extension in known.split()), "other")


@dataclass(frozen=True)
class Check:
    text: str
    done: bool = False


@dataclass(frozen=True)
class Details:
    project_id: str
    short: str = ""
    icon: str = ""
    color: int = 0          # posición en los colores de serie del tema
    cover: int = 0          # id de un archivo de imagen; 0: sin portada
    members: tuple[str, ...] = ()
    hidden_tabs: tuple[str, ...] = ()
    checklist: tuple[Check, ...] = ()
    done_milestones: tuple[str, ...] = ()  # por su texto: los hitos no tienen id

    def __post_init__(self) -> None:
        if not 0 <= self.color < COLORS:
            raise ValueError(f"color must be 0..{COLORS - 1}")
        if set(self.hidden_tabs) - set(TABS):
            raise ValueError(f"hidden_tabs must be among {TABS}")


@dataclass(frozen=True)
class ProjectTask:
    id: int
    project_id: str
    title: str
    state: str = "todo"
    priority: str = "media"
    day: date | None = None
    who: str = ""

    def __post_init__(self) -> None:
        if self.state not in TASK_STATES:
            raise ValueError(f"state must be one of {TASK_STATES}")
        if self.priority not in PRIORITIES:
            raise ValueError(f"priority must be one of {PRIORITIES}")


@dataclass(frozen=True)
class ProjectFile:
    id: int
    project_id: str
    name: str
    kind: str
    size: int
    sha: str
    added: str              # ISO, UTC
    tags: tuple[str, ...] = ()
    caption: str = ""

    def __post_init__(self) -> None:
        if self.kind not in FILE_KINDS:
            raise ValueError(f"kind must be one of {FILE_KINDS}")
