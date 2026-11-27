# SPDX-License-Identifier: MIT
"""CI-13 §15.3.6: persistencia de los ejercicios de circuitos entregados."""

from __future__ import annotations

import json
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

    # -- intentos corregidos (028) ---------------------------------------------
    def registra_intento(self, student_id: str, digest: str, correccion_digest: str,
                         plantilla: str, nivel: int, veredicto: str, puntos: str, total: str,
                         errores=(), pasos_fallados=()) -> bool:
        cx = self.db.connect()
        try:
            cur = cx.execute(
                "INSERT OR IGNORE INTO circuit_exercise_attempts(student_id, digest,"
                " correccion_digest, plantilla, nivel, veredicto, puntos, total, errores,"
                " pasos_fallados, creado) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                (student_id, digest, correccion_digest, plantilla, int(nivel), veredicto,
                 str(puntos), str(total), json.dumps(list(errores)), json.dumps(list(pasos_fallados)),
                 datetime.now(timezone.utc).isoformat()))
            cx.commit()
            return cur.rowcount == 1
        finally:
            cx.close()

    def intentos(self, student_id: str, limite: int = 50) -> list:
        """Los más recientes primero."""
        cx = self.db.connect()
        try:
            rows = cx.execute("SELECT * FROM circuit_exercise_attempts WHERE student_id=?"
                              " ORDER BY creado DESC, rowid DESC LIMIT ?",
                              (student_id, int(limite))).fetchall()
            out = []
            for r in rows:
                d = dict(r)
                d["errores"] = json.loads(d["errores"])
                d["pasos_fallados"] = json.loads(d["pasos_fallados"])
                out.append(d)
            return out
        finally:
            cx.close()

    def entrega(self, student_id: str, digest: str) -> dict | None:
        cx = self.db.connect()
        try:
            r = cx.execute("SELECT * FROM circuit_exercises_delivered WHERE student_id=? AND digest=?",
                           (student_id, digest)).fetchone()
            return dict(r) if r else None
        finally:
            cx.close()

    # -- ejercicios propios del alumno (032) -------------------------------------
    def guarda_propio(self, student_id: str, digest: str, ident: str, origen: str,
                      crudo: str) -> bool:
        """``False`` si ese alumno ya lo tenía (no duplica ni sobrescribe)."""
        cx = self.db.connect()
        try:
            cur = cx.execute(
                "INSERT OR IGNORE INTO circuit_exercises_own(student_id, digest, ident, origen,"
                " crudo, creado) VALUES (?,?,?,?,?,?)",
                (student_id, digest, ident, origen, crudo, datetime.now(timezone.utc).isoformat()))
            cx.commit()
            return cur.rowcount == 1
        finally:
            cx.close()

    def propios(self, student_id: str) -> list:
        """Los más antiguos primero (orden de guardado)."""
        cx = self.db.connect()
        try:
            rows = cx.execute("SELECT * FROM circuit_exercises_own WHERE student_id=?"
                              " ORDER BY creado, rowid", (student_id,)).fetchall()
            return [dict(r) for r in rows]
        finally:
            cx.close()

    def borra_propio(self, student_id: str, digest: str) -> bool:
        cx = self.db.connect()
        try:
            cur = cx.execute("DELETE FROM circuit_exercises_own WHERE student_id=? AND digest=?",
                             (student_id, digest))
            cx.commit()
            return cur.rowcount == 1
        finally:
            cx.close()
