# SPDX-License-Identifier: MIT
"""DL-12 §15.1: almacén SQLite de proyectos digitales (migración 033), sin lógica de negocio.

Toda operación de varias sentencias va en una transacción (``BEGIN IMMEDIATE``): o se hace
entera o no se hace (la conexión está en modo autocommit, ``isolation_level=None``).
"""

from __future__ import annotations

from contextlib import contextmanager


class DigitalProjectsRepository:
    def __init__(self, db):
        self.db = db

    @contextmanager
    def _tx(self):
        cx = self.db.connect()
        try:
            cx.execute("BEGIN IMMEDIATE")
            yield cx
            cx.execute("COMMIT")
        except BaseException:
            cx.execute("ROLLBACK")
            raise
        finally:
            cx.close()

    def _uno(self, sql: str, args=()) -> dict | None:
        cx = self.db.connect()
        try:
            r = cx.execute(sql, args).fetchone()
            return dict(r) if r else None
        finally:
            cx.close()

    def _todos(self, sql: str, args=()) -> list[dict]:
        cx = self.db.connect()
        try:
            return [dict(r) for r in cx.execute(sql, args).fetchall()]
        finally:
            cx.close()

    # -- proyectos ------------------------------------------------------------------------
    def put_project(self, name, subject_id, topic_id, description, creado) -> None:
        with self._tx() as cx:
            cx.execute("INSERT INTO digital_projects(name, subject_id, topic_id, description,"
                       " creado) VALUES (?,?,?,?,?)",
                       (name, subject_id, topic_id, description, creado))

    def update_project(self, name, subject_id, topic_id, description) -> None:
        with self._tx() as cx:
            cx.execute("UPDATE digital_projects SET subject_id=?, topic_id=?, description=?"
                       " WHERE name=?", (subject_id, topic_id, description, name))

    def get_project(self, name) -> dict | None:
        return self._uno("SELECT * FROM digital_projects WHERE name=?", (name,))

    def projects(self) -> list[dict]:
        return self._todos("SELECT * FROM digital_projects ORDER BY name")

    def rename_project(self, old, new) -> None:
        with self._tx() as cx:
            cx.execute("UPDATE digital_projects SET name=? WHERE name=?", (new, old))
            for t in ("digital_designs", "digital_design_versions", "digital_project_items"):
                cx.execute(f"UPDATE {t} SET project=? WHERE project=?", (new, old))
            cx.execute("UPDATE OR REPLACE project_labs SET name=? WHERE lab='digital' AND name=?", (new, old))

    def delete_project(self, name) -> None:
        with self._tx() as cx:
            for t in ("digital_designs", "digital_design_versions", "digital_project_items"):
                cx.execute(f"DELETE FROM {t} WHERE project=?", (name,))
            cx.execute("DELETE FROM digital_projects WHERE name=?", (name,))
            cx.execute("DELETE FROM project_labs WHERE lab='digital' AND name=?", (name,))

    # -- diseños -------------------------------------------------------------------------
    def get_design(self, project, name) -> dict | None:
        return self._uno("SELECT * FROM digital_designs WHERE project=? AND name=?",
                         (project, name))

    def designs_of(self, project) -> list[str]:
        return [r["name"] for r in self._todos(
            "SELECT name FROM digital_designs WHERE project=? ORDER BY name", (project,))]

    def put_design(self, project, name, contenido, ejercicio, modificado,
                   version: dict | None = None) -> int | None:
        """Escribe el diseño y, si ``version`` (etiqueta, nota, sha, creado), una versión
        nueva en la misma transacción. Devuelve el número de versión o None."""
        with self._tx() as cx:
            cx.execute("INSERT OR REPLACE INTO digital_designs(project, name, contenido,"
                       " ejercicio, modificado) VALUES (?,?,?,?,?)",
                       (project, name, contenido, ejercicio, modificado))
            if version is None:
                return None
            return self._nueva_version(cx, project, name, contenido, **version)

    @staticmethod
    def _nueva_version(cx, project, name, contenido, *, sha, etiqueta, nota, creado) -> int:
        n = cx.execute("SELECT COALESCE(MAX(version), 0) FROM digital_design_versions"
                       " WHERE project=? AND name=?", (project, name)).fetchone()[0] + 1
        cx.execute("INSERT INTO digital_design_versions(project, name, version, contenido,"
                   " sha, etiqueta, nota, creado) VALUES (?,?,?,?,?,?,?,?)",
                   (project, name, n, contenido, sha, etiqueta, nota, creado))
        return n

    def add_version(self, project, name, contenido, **version) -> int:
        with self._tx() as cx:
            return self._nueva_version(cx, project, name, contenido, **version)

    def delete_design(self, project, name, contenido, **version) -> int:
        """Guarda la versión «antes de borrar» y borra el diseño, en una transacción."""
        with self._tx() as cx:
            n = self._nueva_version(cx, project, name, contenido, **version)
            cx.execute("DELETE FROM digital_designs WHERE project=? AND name=?",
                       (project, name))
            return n

    def versions(self, project, name) -> list[dict]:
        """La más nueva primero."""
        return self._todos("SELECT * FROM digital_design_versions WHERE project=? AND name=?"
                           " ORDER BY version DESC", (project, name))

    def version(self, project, name, n) -> dict | None:
        return self._uno("SELECT * FROM digital_design_versions WHERE project=? AND name=?"
                         " AND version=?", (project, name, n))

    def prune(self, project, name, etiqueta, keep) -> None:
        with self._tx() as cx:
            cx.execute("DELETE FROM digital_design_versions WHERE project=? AND name=? AND"
                       " etiqueta=? AND version NOT IN (SELECT version FROM"
                       " digital_design_versions WHERE project=? AND name=? AND etiqueta=?"
                       " ORDER BY version DESC LIMIT ?)",
                       (project, name, etiqueta, project, name, etiqueta, keep))

    def deleted_with_versions(self, project) -> list[str]:
        return [r["name"] for r in self._todos(
            "SELECT DISTINCT name FROM digital_design_versions WHERE project=? AND name NOT IN"
            " (SELECT name FROM digital_designs WHERE project=?) ORDER BY name",
            (project, project))]

    def relocate(self, project, name, to_project, new_name) -> None:
        """Renombrar o mover: el diseño y todas sus versiones, juntos."""
        with self._tx() as cx:
            for t in ("digital_designs", "digital_design_versions"):
                cx.execute(f"UPDATE {t} SET project=?, name=? WHERE project=? AND name=?",
                           (to_project, new_name, project, name))

    # -- otros contenidos (migración 035) -------------------------------------------------
    def put_item(self, project, tipo, name, contenido, sha, modificado) -> None:
        with self._tx() as cx:
            cx.execute("INSERT OR REPLACE INTO digital_project_items(project, tipo, name,"
                       " contenido, sha, modificado) VALUES (?,?,?,?,?,?)",
                       (project, tipo, name, contenido, sha, modificado))

    def get_item(self, project, tipo, name) -> dict | None:
        return self._uno("SELECT * FROM digital_project_items WHERE project=? AND tipo=? AND"
                         " name=?", (project, tipo, name))

    def items_of(self, project) -> list[dict]:
        return self._todos("SELECT tipo, name, sha, modificado FROM digital_project_items"
                           " WHERE project=? ORDER BY tipo, name", (project,))

    def delete_item(self, project, tipo, name) -> None:
        with self._tx() as cx:
            cx.execute("DELETE FROM digital_project_items WHERE project=? AND tipo=? AND"
                       " name=?", (project, tipo, name))


class DigitalExercisesRepository:
    """Entregados e intentos de ejercicios digitales (migración 034)."""

    def __init__(self, db):
        self.db = db

    def contenidos(self, student_id: str) -> set[str]:
        cx = self.db.connect()
        try:
            return {r[0] for r in cx.execute(
                "SELECT contenido FROM digital_exercises_delivered WHERE student_id=?",
                (student_id,))}
        finally:
            cx.close()

    def entrega(self, student_id: str, contenido: str) -> dict | None:
        cx = self.db.connect()
        try:
            r = cx.execute("SELECT * FROM digital_exercises_delivered WHERE student_id=? AND"
                           " contenido=?", (student_id, contenido)).fetchone()
            return dict(r) if r else None
        finally:
            cx.close()

    def registra(self, student_id, contenido, plantilla, nivel, semilla, entregado) -> bool:
        cx = self.db.connect()
        try:
            n = cx.execute("INSERT OR IGNORE INTO digital_exercises_delivered VALUES"
                           " (?,?,?,?,?,?)", (student_id, contenido, plantilla, nivel,
                                              str(semilla), entregado)).rowcount
            return n == 1
        finally:
            cx.close()

    def registra_intento(self, student_id, contenido, correccion, plantilla, nivel,
                         veredicto, pista, creado) -> bool:
        cx = self.db.connect()
        try:
            n = cx.execute("INSERT OR IGNORE INTO digital_exercise_attempts VALUES"
                           " (?,?,?,?,?,?,?,?)", (student_id, contenido, correccion, plantilla,
                                                  nivel, veredicto, pista, creado)).rowcount
            return n == 1
        finally:
            cx.close()

    def intentos(self, student_id: str) -> list[dict]:
        """En orden de creación (el más antiguo primero)."""
        cx = self.db.connect()
        try:
            return [dict(r) for r in cx.execute(
                "SELECT * FROM digital_exercise_attempts WHERE student_id=?"
                " ORDER BY creado, rowid", (student_id,))]
        finally:
            cx.close()
