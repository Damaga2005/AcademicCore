# SPDX-License-Identifier: MIT
"""CI-14: persistencia del nivel de explicación por usuario y de los cuadernos (migración 029)."""

from __future__ import annotations

from datetime import datetime, timezone


class CircuitTutorRepository:
    def __init__(self, db):
        self.db = db

    def fija_nivel(self, student_id: str, nivel: str, clave: str = "") -> None:
        cx = self.db.connect()
        try:
            cx.execute("INSERT INTO circuit_tutor_levels(student_id, clave, nivel, actualizado)"
                       " VALUES (?,?,?,?) ON CONFLICT(student_id, clave) DO UPDATE SET"
                       " nivel=excluded.nivel, actualizado=excluded.actualizado",
                       (student_id, clave, nivel, datetime.now(timezone.utc).isoformat()))
            cx.commit()
        finally:
            cx.close()

    def nivel(self, student_id: str, clave: str = ""):
        cx = self.db.connect()
        try:
            r = cx.execute("SELECT nivel FROM circuit_tutor_levels WHERE student_id=? AND clave=?",
                           (student_id, clave)).fetchone()
            return r[0] if r else None
        finally:
            cx.close()

    def guarda_cuaderno(self, student_id: str, id_: str, titulo: str, contenido: str) -> bool:
        """``False`` si ese alumno ya tenía ese cuaderno (mismo digest): no duplica."""
        cx = self.db.connect()
        try:
            cur = cx.execute("INSERT OR IGNORE INTO circuit_notebooks(id, student_id, titulo,"
                             " contenido, creado) VALUES (?,?,?,?,?)",
                             (id_, student_id, titulo, contenido, datetime.now(timezone.utc).isoformat()))
            cx.commit()
            return cur.rowcount == 1
        finally:
            cx.close()

    def cuadernos(self, student_id: str) -> list:
        cx = self.db.connect()
        try:
            rows = cx.execute("SELECT id, titulo, creado FROM circuit_notebooks WHERE student_id=?"
                              " ORDER BY creado, id", (student_id,)).fetchall()
            return [dict(r) for r in rows]
        finally:
            cx.close()

    def cuaderno(self, student_id: str, id_: str):
        cx = self.db.connect()
        try:
            r = cx.execute("SELECT contenido FROM circuit_notebooks WHERE student_id=? AND id=?",
                           (student_id, id_)).fetchone()
            return r[0] if r else None
        finally:
            cx.close()

    def borra_cuaderno(self, student_id: str, id_: str) -> bool:
        cx = self.db.connect()
        try:
            cur = cx.execute("DELETE FROM circuit_notebooks WHERE student_id=? AND id=?",
                             (student_id, id_))
            cx.commit()
            return cur.rowcount == 1
        finally:
            cx.close()
