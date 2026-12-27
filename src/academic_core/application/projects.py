# SPDX-License-Identifier: MIT
"""UI-14: los proyectos de las asignaturas, con lo que hay de ellos en los laboratorios.

Un proyecto reúne sus datos, tareas, lista de entrega y archivos, y uno o varios proyectos de
Circuitos o de Lógica digital: sus circuitos, versiones y adjuntos se leen de allí, no se copian.
"""

from __future__ import annotations

import io
import json
import re
import zipfile
from collections import Counter
from dataclasses import asdict, dataclass, replace
from datetime import date, datetime, time, timezone
from functools import lru_cache
from pathlib import Path

from academic_core.application import forms
from academic_core.application.app_settings import SETTINGS, AppSettings
from academic_core.application.forms import FormError
from academic_core.application.search import norm
from academic_core.domain import projects as P
from academic_core.domain.reports import Report, renumber

STATES = {"planned": "Planificado", "active": "En curso", "submitted": "Entregado", "graded": "Calificado",
          "cancelled": "Cancelado", "archived": "Archivado"}
CLOSED = ("cancelled", "archived")
ITEM_KINDS = {"cuaderno": "Cuaderno del tutor", "ejercicio": "Ejercicio corregido", "informe": "Informe",
              "banco_medida": "Banco de medida"}  # las clases que se pueden adjuntar aquí
OTHER_KINDS = {"expresion": "Expresión", "banco_pruebas": "Banco de pruebas", "fsm": "Máquina de estados",
               "calculadora": "Calculadora"}
MAX_MB = SETTINGS["max_mb"].default
TEXT_HEAD = 4000  # caracteres de muestra de un archivo de texto


@dataclass(frozen=True)
class Version:
    number: int
    label: str
    when: str
    size: int | None  # componentes; en digital no se cuentan


@dataclass(frozen=True)
class Circuit:
    lab: str            # circuits | digital
    lab_project: str
    name: str
    size: int
    versions: tuple[Version, ...]  # la más nueva primero
    unsaved: bool       # lo de ahora no es la última versión


@dataclass(frozen=True)
class Item:
    lab: str
    lab_project: str
    kind: str
    ref: str
    title: str
    sha: str
    created: str
    note: str = ""
    intact: bool = True


@dataclass(frozen=True)
class Card:
    project: object     # entities.Project
    details: P.Details
    due: datetime | None
    circuits: int
    items: Counter

    @property
    def done(self) -> int:
        return sum(m in self.details.done_milestones for m in self.project.milestones)


def priority_order(tasks: list[P.ProjectTask]) -> list[P.ProjectTask]:
    return sorted(tasks, key=lambda t: (P.PRIORITIES.index(t.priority), t.day or date.max, t.id))


class ProjectService:
    def __init__(self, repo, planning, academic, svc, engineering, digital, blobs, personal):
        self.repo = repo
        self.planning = planning
        self.academic = academic
        self.svc = svc
        self.engineering = engineering
        self.digital = digital      # DigitalProjectsService
        self.blobs = blobs
        self.personal = personal
        self.settings = AppSettings(personal)

    # -- leer --------------------------------------------------------------------------------
    def get(self, project_id: str):
        found = next((p for p in self.planning.all_projects() if p.stable_id == project_id), None)
        if found is None:
            raise FormError("Ese proyecto ya no existe")
        return found

    def all(self) -> list:
        """Lo que está en marcha antes; dentro de cada estado, la entrega más cercana."""
        due = self._dues()
        order = list(STATES)
        order[:2] = ["active", "planned"]
        return sorted(self.planning.all_projects(),
                      key=lambda p: (order.index(p.status), due.get(p.stable_id, datetime.max), norm(p.title)))

    def _dues(self) -> dict[str, datetime]:
        out: dict[str, datetime] = {}
        for d in self.planning.all_deadlines():
            out.setdefault(d.target_id, d.due)
        return out

    def due(self, project_id: str) -> datetime | None:
        found = self.planning.deadlines_of(project_id)
        return found[0].due if found else None

    def cards(self) -> list[Card]:
        due, labs = self._dues(), self._labs()
        out = []
        for p in self.all():
            mine = labs.get(p.stable_id, [])
            out.append(Card(p, self.repo.details(p.stable_id), due.get(p.stable_id),
                            sum(len(self.names(*x)) for x in mine),
                            Counter(kind for x in mine for kind in self._item_kinds(*x))))
        return out

    # -- crear, cambiar y borrar -------------------------------------------------------------
    def _title(self, value: str, but: str = "") -> str:
        title = forms.text(value, "el título")
        if any(norm(p.title) == norm(title) for p in self.planning.all_projects() if p.stable_id != but):
            raise FormError("Ya hay un proyecto con ese título")
        return title

    def _subject(self, subject_id: str) -> str:
        if self.academic.get_subject(subject_id) is None:
            raise FormError("Elige una asignatura")
        return subject_id

    def create(self, title: str, subject_id: str, state: str = "planned"):
        """Con los del perfil como integrantes."""
        made = self.svc.create_project(self.planning, self._subject(subject_id), self._title(title), status=state)
        if members := self.settings.members():
            self.set_details(made.stable_id, members=members)
        return made

    def update(self, project_id: str, *, title: str, subject_id: str, state: str, short: str = "",
               description: str = "", due: str = "", weight: str = "", score: str = "", today: date) -> None:
        old = self.get(project_id)
        day = forms.day(due, today) if due.strip() else None
        percent = forms.number(weight.replace("%", ""), "peso", 0, 100, optional=True)
        mark = forms.number(score, "nota", 0, 10, optional=True)
        new = replace(old, title=self._title(title, but=project_id), subject_id=self._subject(subject_id),
                      status=state, description=description.strip(),
                      weight=None if percent is None else str(percent), score=None if mark is None else str(mark))
        details = replace(self.repo.details(project_id), short=" ".join(short.split()))
        before = self.due(project_id)
        self.planning.add_project(new)
        self.repo.save_details(details)
        if day != (before.date() if before else None):  # sin tocar la hora si el día es el mismo
            self.planning.set_deadline(project_id, datetime.combine(day, time()) if day else None)

    def set_state(self, project_id: str, state: str) -> None:
        self.planning.add_project(replace(self.get(project_id), status=state))

    def set_notes(self, project_id: str, notes: str) -> None:
        self.planning.add_project(replace(self.get(project_id), notes=notes))

    def delete(self, project_id: str) -> None:
        """Con sus tareas, su lista y sus archivos. Lo de los laboratorios sigue en ellos."""
        self.get(project_id)
        self.planning.delete_project(project_id)

    # -- aspecto -----------------------------------------------------------------------------
    def details(self, project_id: str) -> P.Details:
        return self.repo.details(project_id)

    def set_details(self, project_id: str, **changes) -> None:
        self.get(project_id)
        self.repo.save_details(replace(self.repo.details(project_id), **changes))

    def add_member(self, project_id: str, name: str) -> None:
        name, members = forms.text(name, "el nombre"), self.repo.details(project_id).members
        if name not in members:
            self.set_details(project_id, members=(*members, name))

    def remove_member(self, project_id: str, name: str) -> None:
        self.set_details(project_id, members=tuple(
            m for m in self.repo.details(project_id).members if m != name))

    def show_tab(self, project_id: str, tab: str, on: bool) -> None:
        hidden = set(self.repo.details(project_id).hidden_tabs) - {tab} | (set() if on else {tab})
        self.set_details(project_id, hidden_tabs=tuple(t for t in P.TABS if t in hidden))

    def set_cover(self, project_id: str, file_id: int) -> None:
        if file_id and self.file(project_id, file_id).kind != "img":
            raise FormError("La portada tiene que ser una imagen")
        self.set_details(project_id, cover=file_id)

    # -- hitos y enlaces ---------------------------------------------------------------------
    def add_milestone(self, project_id: str, title: str) -> None:
        p, title = self.get(project_id), forms.text(title, "el hito")
        if title in p.milestones:
            raise FormError("Ese hito ya está")
        self.planning.add_project(replace(p, milestones=[*p.milestones, title]))

    def finish_milestone(self, project_id: str, title: str, done: bool) -> None:
        now = self.repo.details(project_id).done_milestones
        self.set_details(project_id, done_milestones=tuple(m for m in now if m != title) + ((title,) if done else ()))

    def remove_milestone(self, project_id: str, title: str) -> None:
        p = self.get(project_id)
        self.finish_milestone(project_id, title, False)
        self.planning.add_project(replace(p, milestones=[m for m in p.milestones if m != title]))

    def add_link(self, project_id: str, url: str) -> None:
        p, url = self.get(project_id), forms.link(url)
        if url not in p.links:
            self.planning.add_project(replace(p, links=[*p.links, url]))

    def remove_link(self, project_id: str, ref: str) -> None:
        p = self.get(project_id)
        self.planning.add_project(replace(p, links=[x for x in p.links if x != ref]))

    # -- tareas ------------------------------------------------------------------------------
    def tasks(self, project_id: str = "") -> list[P.ProjectTask]:
        return self.repo.tasks(project_id)

    def task(self, task_id: int) -> P.ProjectTask:
        found = next((t for t in self.repo.tasks() if t.id == task_id), None)
        if found is None:
            raise FormError("Esa tarea ya no existe")
        return found

    def add_task(self, project_id: str, title: str, priority: str, day: str, who: str, today: date) -> int:
        self.get(project_id)
        return self.repo.add_task(P.ProjectTask(
            0, project_id, forms.text(title, "la tarea"), "todo", priority,
            forms.day(day, today) if day.strip() else None, who))

    def change_task(self, task_id: int, **changes) -> None:
        if "title" in changes:
            changes["title"] = forms.text(changes["title"], "la tarea")
        self.repo.save_task(replace(self.task(task_id), **changes))

    def delete_task(self, task_id: int) -> None:
        self.repo.delete_task(task_id)

    # -- lista de entrega --------------------------------------------------------------------
    def template(self) -> list[str]:
        return self.settings.get("template")

    def set_template(self, lines: str) -> None:
        self.settings.set("template", lines.splitlines())

    def add_check(self, project_id: str, text: str) -> None:
        now = self.repo.details(project_id).checklist
        self.set_details(project_id, checklist=(*now, P.Check(forms.text(text, "el punto"))))

    def apply_template(self, project_id: str) -> int:
        """Añade los puntos que falten; devuelve cuántos."""
        now = self.repo.details(project_id).checklist
        have = {norm(c.text) for c in now}
        new = tuple(P.Check(t) for t in self.template() if norm(t) not in have)
        self.set_details(project_id, checklist=now + new)
        return len(new)

    def edit_check(self, project_id: str, index: int, *, text: str | None = None, done: bool | None = None,
                   to: int | None = None, remove: bool = False) -> None:
        now = list(self.repo.details(project_id).checklist)
        if not 0 <= index < len(now):
            raise FormError("Ese punto ya no está")
        item = now.pop(index)
        if text is not None:
            item = replace(item, text=forms.text(text, "el punto"))
        if done is not None:
            item = replace(item, done=done)
        if not remove:
            now.insert(index if to is None else to, item)
        self.set_details(project_id, checklist=tuple(now))

    def uncheck_all(self, project_id: str) -> None:
        self.set_details(project_id, checklist=tuple(
            replace(c, done=False) for c in self.repo.details(project_id).checklist))

    def drop_checked(self, project_id: str) -> None:
        self.set_details(project_id, checklist=tuple(
            c for c in self.repo.details(project_id).checklist if not c.done))

    # -- archivos ----------------------------------------------------------------------------
    def max_mb(self) -> int:
        return self.settings.get("max_mb")

    def files(self, project_id: str = "") -> list[P.ProjectFile]:
        return self.repo.files(project_id)

    def file(self, project_id: str, file_id: int) -> P.ProjectFile:
        found = next((f for f in self.repo.files(project_id) if f.id == file_id), None)
        if found is None:
            raise FormError("Ese archivo ya no está")
        return found

    def add_file(self, project_id: str, path: str | Path) -> int:
        """Copia el archivo al almacén; el original no se toca y el contenido nunca se ejecuta."""
        from academic_core.infrastructure.cas import TooLarge
        self.get(project_id)
        path = Path(path)
        if not path.is_file():
            raise FormError(f"{path.name}: no es un archivo")
        kind = P.file_kind(path.name)
        if kind != "other" and kind not in self.settings.get("types"):
            raise FormError(f"{path.name}: tipo no admitido (Ajustes › Proyectos)")
        try:
            sha, size = self.blobs.put_file(path, self.max_mb() * 1024 * 1024)
        except TooLarge:
            raise FormError(f"{path.name}: pasa de {self.max_mb()} MB") from None
        except OSError:
            raise FormError(f"{path.name}: no se pudo leer") from None
        if any(f.sha == sha for f in self.repo.files(project_id)):
            raise FormError(f"{path.name}: ya estaba")
        return self.repo.add_file(P.ProjectFile(0, project_id, path.name, kind, size, sha, _now()))

    def edit_file(self, project_id: str, file_id: int, *, caption: str | None = None,
                  tags: tuple[str, ...] | None = None) -> None:
        f = self.file(project_id, file_id)
        self.repo.save_file(replace(f, caption=f.caption if caption is None else caption.strip(),
                                    tags=f.tags if tags is None else tags))

    def save_from_lab(self, project_id: str, lab: str, title: str, content: str, *, ext: str = ".md") -> int:
        """Guarda directamente un resultado/informe de cualquier laboratorio como archivo del proyecto."""
        self.get(project_id)
        clean_title = forms.text(title, "el título")
        raw = str(content or "").encode("utf-8")
        if not raw.strip():
            raise FormError("No hay contenido que guardar en el proyecto")
        slug = re.sub(r"[^a-zA-Z0-9_-]+", "_", clean_title).strip("_")[:60] or "resultado"
        suffix = ext if ext.startswith(".") else f".{ext}"
        filename = f"{slug}{suffix}"
        sha = self.blobs.put_bytes(raw)
        size = len(raw)
        if existing := next((f for f in self.repo.files(project_id) if f.sha == sha), None):
            return existing.id
        tag = re.sub(r"[^a-z0-9_-]+", "", norm(lab)) or "laboratorio"
        fid = self.repo.add_file(P.ProjectFile(0, project_id, filename, P.file_kind(filename), size, sha, _now()))
        self.edit_file(project_id, fid, caption=f"{lab}: {clean_title}", tags=(tag,))
        return fid

    def tag_file(self, project_id: str, file_id: int, tag: str, on: bool) -> None:
        tag = forms.text(tag, "la etiqueta").lower()
        now = self.file(project_id, file_id).tags
        self.edit_file(project_id, file_id,
                       tags=tuple(t for t in now if t != tag) + ((tag,) if on else ()))

    def delete_file(self, project_id: str, file_id: int) -> None:
        self.file(project_id, file_id)
        self.repo.delete_file(file_id)

    def content(self, f: P.ProjectFile) -> bytes:
        return self.blobs.get_bytes(f.sha)

    def text(self, f: P.ProjectFile) -> str:
        """El principio de un archivo de código o datos."""
        return self._text(f.sha)

    @lru_cache(maxsize=256)  # noqa: B019 - el servicio vive lo que la app; el sha no cambia de contenido
    def _text(self, sha: str) -> str:
        return self.blobs.get_bytes(sha)[:TEXT_HEAD * 4].decode("utf-8", "replace")[:TEXT_HEAD]

    def save_copy(self, f: P.ProjectFile, path: str | Path) -> None:
        from academic_core.application.circuits_archivos import escribe_fichero
        escribe_fichero(path, self.content(f), sobrescribir=True)  # el diálogo ya lo preguntó

    # -- proyectos de los laboratorios ---------------------------------------------------------
    def _known(self) -> list[tuple[str, str]]:
        return ([("circuits", p.name) for p in self.engineering.repo.list_projects()]
                + [("digital", p["name"]) for p in self.digital.proyectos()])

    def _labs(self) -> dict[str, list[tuple[str, str]]]:
        links, out = self.repo.labs(), {}
        for lab in self._known():
            if lab in links:
                out.setdefault(links[lab], []).append(lab)
        return out

    def labs_of(self, project_id: str) -> list[tuple[str, str]]:
        return self._labs().get(project_id, [])

    def free_labs(self) -> list[tuple[str, str]]:
        links = self.repo.labs()
        return [x for x in self._known() if x not in links]

    def link_lab(self, project_id: str, lab: str, name: str) -> None:
        self.get(project_id)
        if (lab, name) not in self.free_labs():
            raise FormError("Ese proyecto del laboratorio ya no está libre")
        self.repo.link_lab(project_id, lab, name)

    def unlink_lab(self, lab: str, name: str) -> None:
        self.repo.unlink_lab(lab, name)

    def names(self, lab: str, name: str) -> list[str]:
        return self.engineering.repo.circuits_of(name) if lab == "circuits" else self.digital.disenos(name)

    def _item_kinds(self, lab: str, name: str) -> list[str]:
        return ([a["kind"] for a in self.engineering.adjuntos(name)] if lab == "circuits"
                else [kind for kind, _name in self.digital.contenidos(name)])

    def circuits(self, project_id: str) -> list[Circuit]:
        return [self._circuit(lab, project, name) for lab, project in self.labs_of(project_id)
                for name in self.names(lab, project)]

    def _circuit(self, lab: str, project: str, name: str) -> Circuit:
        if lab == "circuits":
            versions = tuple(Version(v["version"], v["label"], v["timestamp"], v["componentes"])
                             for v in self.engineering.list_versions(project, name))
            size = len(self.engineering.repo.load_circuit(project, name).components)
            unsaved = not versions or bool(
                self.engineering.version_changes(project, name, versions[0].number, 0))
        else:
            versions = tuple(Version(v.version, v.nota or v.etiqueta, v.creado, None)
                             for v in self.digital.versiones(project, name))
            size = len(self.digital.abre(project, name).elements)
            unsaved = not versions or not self.digital.compara(project, name, versions[0].number).iguales
        return Circuit(lab, project, name, size, versions, unsaved)

    def changes(self, lab: str, project: str, name: str, a: int, b: int) -> list[tuple[str, str]]:
        """``[(op, texto)]`` de la versión ``a`` a la ``b``; 0 es lo que hay ahora."""
        if a == b:
            return []
        if lab == "circuits":
            return list(self.engineering.version_changes(project, name, a, b))
        from academic_core.application.digital_proyectos import compara_disenos
        old, new = ((self.digital.abre_version(project, name, n) if n else self.digital.abre(project, name))
                    for n in (a, b))
        c = compara_disenos(old, new)
        out = [("+", x) for x in c.elementos_anadidos] + [("-", x) for x in c.elementos_quitados]
        out += [("~", f"{x}: {', '.join(fields)}") for x, fields in c.elementos_cambiados]
        for op, wires in (("+", c.cables_anadidos), ("-", c.cables_quitados)):
            if wires:
                out.append((op, f"{len(wires)} cable{'' if len(wires) == 1 else 's'}"))
        if out:
            out.append(("~", {"equivalentes": "La función lógica es la misma",
                              "distintos": "La función lógica cambia",
                              "sin_verificar": f"No se ha podido comprobar si la función cambia: {c.motivo}"}[c.funcional]))
        return out

    def save_version(self, lab: str, project: str, name: str, label: str) -> None:
        if lab == "circuits":
            self.engineering.snapshot_circuit(project, name, label.strip())
        else:
            self.digital.anota(project, name, label.strip())

    def restore(self, lab: str, project: str, name: str, number: int) -> None:
        """Lo de ahora pasa a ser la versión ``number``, como versión nueva. No se pierde nada:
        si lo de ahora no estaba guardado, se guarda antes."""
        if self._circuit(lab, project, name).unsaved:
            self.save_version(lab, project, name, f"antes de volver a la v{number}")
        if lab == "circuits":
            self.engineering.restore_version(project, name, number)
            self.engineering.snapshot_circuit(project, name, f"como la v{number}")
        else:
            self.digital.restaura(project, name, number)

    # -- adjuntos ----------------------------------------------------------------------------
    def items(self, project_id: str) -> list[Item]:
        """El más nuevo primero."""
        out = []
        for lab, project in self.labs_of(project_id):
            if lab == "digital":
                out += [Item(lab, project, r["tipo"], r["name"], r["name"], r["sha"], r["modificado"])
                        for r in self.digital.repo.items_of(project)]
                continue
            state = self.engineering.verifica_adjuntos(project)
            for a in self.engineering.adjuntos(project):
                if a["kind"] == "dibujo":               # va con su circuito, no es un documento aparte
                    continue
                out.append(Item(lab, project, a["kind"], a["ref"], a["titulo"] or a["ref"], a["sha"], a["creado"],
                                _mistakes(a) if a["kind"] == "ejercicio" else "",
                                state[(a["kind"], a["ref"])] == "OK"))
        return sorted(out, key=lambda i: i.created, reverse=True)

    def item_text(self, item: Item) -> str:
        if item.lab == "digital":
            return self.digital.repo.get_item(item.lab_project, item.kind, item.ref)["contenido"]
        return next(a["contenido"] for a in self.engineering.adjuntos(item.lab_project, item.kind)
                    if a["ref"] == item.ref)

    def attach(self, project_id: str, kind: str, path: str | Path, title: str = "") -> None:
        """Copia un fichero de texto como adjunto; lo valida el lector de su clase."""
        from academic_core.domain.circuits.circuits.proyecto_items import MAX_CONTENIDO, sha_de
        path = Path(path)
        try:
            with open(path, "rb") as f:
                raw = f.read(MAX_CONTENIDO + 1)
            text = raw.decode("utf-8").replace("\r\n", "\n")
        except UnicodeDecodeError:
            raise FormError(f"{path.name}: no es un fichero de texto") from None
        except OSError:
            raise FormError(f"{path.name}: no se pudo leer") from None
        if len(raw) > MAX_CONTENIDO:
            raise FormError(f"{path.name}: pasa de {MAX_CONTENIDO // 1024 // 1024} MB")
        from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
        from academic_core.domain.circuits.circuits.proyecto_items import valida
        from academic_core.application.circuits_persistence import VALIDADORES_ADJUNTOS
        ref, title = sha_de(text)[:16], title.strip() or path.stem[:200]
        try:  # antes de crear nada
            valida(kind, ref, title, text, VALIDADORES_ADJUNTOS)
        except EntradaInvalida as exc:
            raise FormError(f"{path.name}: {exc}") from None
        self.engineering.adjunta(self._own_circuits(project_id), kind, ref, title, text)

    def _own_circuits(self, project_id: str) -> str:
        """El proyecto de Circuitos donde van sus adjuntos; si no tiene, se crea."""
        for lab, name in self.labs_of(project_id):
            if lab == "circuits":
                return name
        p = self.get(project_id)
        taken = {name for lab, name in self._known() if lab == "circuits"}
        name, n = p.title, 2
        while name in taken:
            name, n = f"{p.title} ({n})", n + 1
        self.engineering.create_project(name, p.subject_id)
        self.repo.link_lab(project_id, "circuits", name)
        return name

    def remove_item(self, item: Item) -> None:
        if item.lab == "digital":
            self.digital.repo.delete_item(item.lab_project, item.kind, item.ref)
        else:
            self.engineering.quita_adjunto(item.lab_project, item.kind, item.ref)

    # -- actividad y exportar ----------------------------------------------------------------
    def recent(self, project_id: str, circuits: list[Circuit], items: list[Item], limit: int = 6) -> list[tuple]:
        """``[(cuándo, texto)]``: versiones, adjuntos y archivos."""
        out = [(v.when, f"{c.name}: guardada la v{v.number}" + (f" — {v.label}" if v.label else ""))
               for c in circuits for v in c.versions]
        out += [(i.created, f"Adjunto: {i.title}") for i in items]
        out += [(f.added, f"Archivo: {f.name}") for f in self.repo.files(project_id)]
        return sorted(out, reverse=True)[:limit]

    def snapshot(self, project_id: str) -> dict:
        """Lo que añade UI-14, para exportar; los archivos van sin su contenido."""
        due = self.due(project_id)
        return {"details": asdict(self.repo.details(project_id)), "due": due.isoformat() if due else None,
                "tasks": [{**asdict(t), "day": t.day.isoformat() if t.day else None}
                          for t in self.repo.tasks(project_id)],
                "files": [asdict(f) for f in self.repo.files(project_id)],
                "labs": [list(x) for x in self.labs_of(project_id)],
                "report": self.repo.report(project_id)}

    def restore_snapshot(self, project_id: str, data: dict) -> list[str]:
        """Sustituye lo que haya. Devuelve los archivos cuyo contenido no está en este equipo."""
        d = dict(data["details"], project_id=project_id)
        details = P.Details(**{**d, "checklist": tuple(P.Check(**c) for c in d["checklist"]),
                               **{k: tuple(d[k]) for k in ("members", "hidden_tabs", "done_milestones")}})
        tasks = [P.ProjectTask(**{**t, "project_id": project_id,
                                  "day": date.fromisoformat(t["day"]) if t["day"] else None}) for t in data["tasks"]]
        files = [P.ProjectFile(**{**f, "project_id": project_id, "tags": tuple(f["tags"])}) for f in data["files"]]
        due = datetime.fromisoformat(data["due"]) if data["due"] else None
        report = Report.from_json(data["report"]) if data.get("report") else None  # las copias de antes no lo traen
        labs = [x for x in map(tuple, data["labs"]) if x in self.free_labs()]
        missing = [f for f in files if not self.blobs.exists(f.sha)]
        for t in self.repo.tasks(project_id):
            self.repo.delete_task(t.id)
        for f in self.repo.files(project_id):
            self.repo.delete_file(f.id)
        numbers = {t.id: self.repo.add_task(t) for t in tasks}
        ids = {f.id: self.repo.add_file(f) for f in reversed(files) if f not in missing}
        self.repo.save_details(replace(details, cover=ids.get(details.cover, 0)))
        self.planning.set_deadline(project_id, due)
        for lab, name in labs:
            self.repo.link_lab(project_id, lab, name)
        if report:
            renumber(report, ids, numbers)
            self.repo.save_report(project_id, report.to_json())
        return [f.name for f in missing]

    def export_zip(self, project_id: str, path: str | Path) -> None:
        """Datos, archivos y los proyectos de laboratorio con todas sus versiones y adjuntos."""
        from academic_core.application.circuits_archivos import escribe_fichero
        p = self.get(project_id)
        data = io.BytesIO()
        with zipfile.ZipFile(data, "w", zipfile.ZIP_DEFLATED) as z:
            z.writestr("proyecto.json", json.dumps({"schema": "academic-project/1", "project": asdict(p),
                                                    **self.snapshot(project_id)}, ensure_ascii=False, indent=1))
            for f in self.repo.files(project_id):
                z.writestr(f"archivos/{f.id}-{_safe(f.name)}", self.content(f))
            for n, (lab, name) in enumerate(self.labs_of(project_id), 1):
                if lab == "circuits":
                    z.writestr(f"circuitos/{n}-{_safe(name)}.json", self.engineering.exportar_proyecto(name))
                else:
                    z.writestr(f"digital/{n}-{_safe(name)}.json", json.dumps(self._digital(name), ensure_ascii=False,
                                                                            indent=1))
        escribe_fichero(path, data.getvalue(), sobrescribir=True)

    def _digital(self, name: str) -> dict:
        repo = self.digital.repo
        return {"project": repo.get_project(name),
                "designs": [{**repo.get_design(name, d),
                             "versions": [dict(v) for v in repo.versions(name, d)]} for d in repo.designs_of(name)],
                "items": [repo.get_item(name, i["tipo"], i["name"]) for i in repo.items_of(name)]}


def _mistakes(item: dict) -> str:
    """«1 error · paso fallado: Ecuación del diodo»"""
    try:
        d = json.loads(item["contenido"])
        wrong, steps = len(d["errores"]), d["pasos_fallados"]
    except (ValueError, KeyError, TypeError):
        return ""
    if not wrong and not steps:
        return ""
    text = f"{wrong} error{'' if wrong == 1 else 'es'}"
    return text + (f" · paso{'' if len(steps) == 1 else 's'} fallado{'' if len(steps) == 1 else 's'}: "
                   f"{', '.join(steps)}" if steps else "")


def _safe(name: str) -> str:
    return re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", name).strip(". ") or "sin nombre"


def _now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()
