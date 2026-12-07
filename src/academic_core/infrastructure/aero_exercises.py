# SPDX-License-Identifier: MIT
"""AerospaceLab: persistencia del banco de ejercicios propios y de los intentos (036)."""

from __future__ import annotations

import json
from datetime import datetime, timezone


class AeroExercisesRepository:
    def __init__(self, db):
        self.db = db

    def guarda_propio(self, student_id: str, clave: str, enunciado: str, tipo: str, datos: tuple,
                      pregunta: str, unidad: str) -> bool:
        """``False`` si ese alumno ya tenía esa clave (no duplica ni sobrescribe)."""
        cx = self.db.connect()
        try:
            cur = cx.execute(
                "INSERT OR IGNORE INTO aero_exercises_own(student_id, clave, enunciado, tipo, datos,"
                " pregunta, unidad, creado) VALUES (?,?,?,?,?,?,?,?)",
                (student_id, clave, enunciado, tipo, json.dumps([list(p) for p in datos]),
                 pregunta, unidad, datetime.now(timezone.utc).isoformat()))
            cx.commit()
            return cur.rowcount == 1
        finally:
            cx.close()

    def propios(self, student_id: str) -> list:
        """Los más antiguos primero; ``datos`` vuelve como tupla de pares."""
        cx = self.db.connect()
        try:
            rows = cx.execute("SELECT * FROM aero_exercises_own WHERE student_id=?"
                              " ORDER BY creado, rowid", (student_id,)).fetchall()
            out = []
            for r in rows:
                d = dict(r)
                d["datos"] = tuple((str(k), str(v)) for k, v in json.loads(d["datos"]))
                out.append(d)
            return out
        finally:
            cx.close()

    def borra_propio(self, student_id: str, clave: str) -> bool:
        cx = self.db.connect()
        try:
            cur = cx.execute("DELETE FROM aero_exercises_own WHERE student_id=? AND clave=?",
                             (student_id, clave))
            cx.commit()
            return cur.rowcount == 1
        finally:
            cx.close()

    def registra_intento(self, student_id: str, clave: str, respuesta: str, correcta: bool,
                         valor_motor: str, error_relativo: str, verificado: bool) -> None:
        cx = self.db.connect()
        try:
            cx.execute(
                "INSERT INTO aero_exercise_attempts(student_id, clave, respuesta, correcta,"
                " valor_motor, error_relativo, verificado, creado) VALUES (?,?,?,?,?,?,?,?)",
                (student_id, clave, respuesta, int(bool(correcta)), valor_motor, error_relativo,
                 int(bool(verificado)), datetime.now(timezone.utc).isoformat()))
            cx.commit()
        finally:
            cx.close()

    def intentos(self, student_id: str, limite: int = 50) -> list:
        """Los más recientes primero."""
        cx = self.db.connect()
        try:
            rows = cx.execute("SELECT * FROM aero_exercise_attempts WHERE student_id=?"
                              " ORDER BY creado DESC, rowid DESC LIMIT ?",
                              (student_id, int(limite))).fetchall()
            return [dict(r) for r in rows]
        finally:
            cx.close()
