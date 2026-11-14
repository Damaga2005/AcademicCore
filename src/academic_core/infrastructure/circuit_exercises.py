# SPDX-License-Identifier: MIT
"""CI-13 §15.3.6: persistencia de los ejercicios de circuitos entregados."""

from __future__ import annotations

from datetime import datetime, timezone


class CircuitExercisesRepository:
    def __init__(self, db):
        self.db = db

    def registra(self, student_id: str, digest: str, plantilla: str, version: int,
                 semilla: str, nivel: int, trampas: tuple = ()) -> bool:
        """Guarda la entrega; ``False`` si ese alumno ya la tenía (no duplica)."""
        cx = self.db.connect()
        try:
            cur = cx.execute(
                "INSERT OR IGNORE INTO circuit_exercises_delivered(student_id, digest, plantilla,"
                " version, semilla, nivel, trampas, entregado) VALUES (?,?,?,?,?,?,?,?)",
                (student_id, digest, plantilla, int(version), str(semilla), int(nivel),
                 ",".join(trampas), datetime.now(timezone.utc).isoformat()))
            cx.commit()
            return cur.rowcount == 1
        finally:
            cx.close()

    def digests(self, student_id: str, plantilla: str | None = None) -> set:
        cx = self.db.connect()
        try:
            if plantilla is None:
                rows = cx.execute("SELECT digest FROM circuit_exercises_delivered"
                                  " WHERE student_id=?", (student_id,)).fetchall()
            else:
                rows = cx.execute("SELECT digest FROM circuit_exercises_delivered"
                                  " WHERE student_id=? AND plantilla=?",
                                  (student_id, plantilla)).fetchall()
            return {r[0] for r in rows}
        finally:
            cx.close()

    def entregas(self, student_id: str) -> list:
        cx = self.db.connect()
        try:
            rows = cx.execute("SELECT * FROM circuit_exercises_delivered WHERE student_id=?"
                              " ORDER BY entregado, digest", (student_id,)).fetchall()
            return [dict(r) for r in rows]
        finally:
            cx.close()
