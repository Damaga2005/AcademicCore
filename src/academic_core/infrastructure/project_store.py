# SPDX-License-Identifier: MIT
"""Almacén de lo que añade UI-14 a los proyectos (migración 038) y UI-15 (039)."""

from __future__ import annotations

import json
from datetime import date

from academic_core.domain.projects import Check, Details, ProjectFile, ProjectTask
from academic_core.infrastructure.academic_store import _Base


def _dump(value) -> str:
    return json.dumps(value, ensure_ascii=False)


class ProjectWorkspaceRepository(_Base):
    # -- datos propios -----------------------------------------------------------------------
    @staticmethod
    def _details(r) -> Details:
        return Details(r["project_id"], r["short"], r["icon"], r["color"], r["cover"],
                       tuple(json.loads(r["members"])), tuple(json.loads(r["hidden_tabs"])),
                       tuple(Check(t, bool(d)) for t, d in json.loads(r["checklist"])),
                       tuple(json.loads(r["done_milestones"])))

    def details(self, project_id: str) -> Details:
        with self._read() as cx:
            r = cx.execute("SELECT * FROM project_details WHERE project_id=?", (project_id,)).fetchone()
        return self._details(r) if r else Details(project_id)

    def save_details(self, d: Details) -> None:
        with self._tx() as c:
            c.execute("INSERT OR REPLACE INTO project_details(project_id, short, icon, color, cover, members,"
                      " hidden_tabs, checklist, done_milestones) VALUES (?,?,?,?,?,?,?,?,?)",
                      (d.project_id, d.short, d.icon, d.color, d.cover, _dump(d.members), _dump(d.hidden_tabs),
                       _dump([[x.text, x.done] for x in d.checklist]), _dump(d.done_milestones)))

    # -- tareas ------------------------------------------------------------------------------
    def tasks(self, project_id: str = "") -> list[ProjectTask]:
        """Las de un proyecto, o todas; por orden de alta."""
        with self._read() as cx:
            return [ProjectTask(r["id"], r["project_id"], r["title"], r["state"], r["priority"],
                                date.fromisoformat(r["day"]) if r["day"] else None, r["who"])
                    for r in cx.execute("SELECT * FROM project_tasks WHERE ?='' OR project_id=? ORDER BY id",
                                        (project_id, project_id))]

    def add_task(self, t: ProjectTask) -> int:
        with self._tx() as c:
            return c.execute("INSERT INTO project_tasks(project_id, title, state, priority, day, who)"
                             " VALUES (?,?,?,?,?,?)",
                             (t.project_id, t.title, t.state, t.priority,
                              t.day.isoformat() if t.day else None, t.who)).lastrowid

    def save_task(self, t: ProjectTask) -> None:
        with self._tx() as c:
            c.execute("UPDATE project_tasks SET title=?, state=?, priority=?, day=?, who=? WHERE id=?",
                      (t.title, t.state, t.priority, t.day.isoformat() if t.day else None, t.who, t.id))

    def delete_task(self, task_id: int) -> None:
        with self._tx() as c:
            c.execute("DELETE FROM project_tasks WHERE id=?", (task_id,))

    # -- archivos ----------------------------------------------------------------------------
    def files(self, project_id: str = "") -> list[ProjectFile]:
        """El más nuevo primero."""
        with self._read() as cx:
            return [ProjectFile(r["id"], r["project_id"], r["name"], r["kind"], r["size"], r["sha"], r["added"],
                                tuple(json.loads(r["tags"])), r["caption"])
                    for r in cx.execute("SELECT * FROM project_files WHERE ?='' OR project_id=? ORDER BY id DESC",
                                        (project_id, project_id))]

    def add_file(self, f: ProjectFile) -> int:
        with self._tx() as c:
            return c.execute("INSERT INTO project_files(project_id, name, kind, size, sha, added, tags, caption)"
                             " VALUES (?,?,?,?,?,?,?,?)",
                             (f.project_id, f.name, f.kind, f.size, f.sha, f.added, _dump(f.tags),
                              f.caption)).lastrowid

    def save_file(self, f: ProjectFile) -> None:
        """El contenido no cambia: solo etiquetas y descripción."""
        with self._tx() as c:
            c.execute("UPDATE project_files SET tags=?, caption=? WHERE id=?", (_dump(f.tags), f.caption, f.id))

    def delete_file(self, file_id: int) -> None:
        with self._tx() as c:
            c.execute("DELETE FROM project_files WHERE id=?", (file_id,))
            c.execute("UPDATE project_details SET cover=0 WHERE cover=?", (file_id,))

    # -- proyectos de los laboratorios ---------------------------------------------------------
    def labs(self) -> dict[tuple[str, str], str]:
        """``{(laboratorio, nombre): proyecto}``"""
        with self._read() as cx:
            return {(r["lab"], r["name"]): r["project_id"]
                    for r in cx.execute("SELECT * FROM project_labs ORDER BY lab, name")}

    def link_lab(self, project_id: str, lab: str, name: str) -> None:
        with self._tx() as c:
            c.execute("INSERT OR REPLACE INTO project_labs(lab, name, project_id) VALUES (?,?,?)",
                      (lab, name, project_id))

    def unlink_lab(self, lab: str, name: str) -> None:
        with self._tx() as c:
            c.execute("DELETE FROM project_labs WHERE lab=? AND name=?", (lab, name))

    # -- informe -----------------------------------------------------------------------------
    def report(self, project_id: str) -> str:
        """JSON, o vacío si no se ha tocado."""
        with self._read() as cx:
            r = cx.execute("SELECT data FROM project_reports WHERE project_id=?", (project_id,)).fetchone()
        return r["data"] if r else ""

    def save_report(self, project_id: str, data: str) -> None:
        with self._tx() as c:
            c.execute("INSERT OR REPLACE INTO project_reports(project_id, data) VALUES (?,?)", (project_id, data))
