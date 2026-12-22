# SPDX-License-Identifier: MIT
"""Almacén del cuaderno de errores (migración 040) y lectura de los fallos de F9 y Aeroespacial."""

from __future__ import annotations

import json
from datetime import datetime, timezone

from academic_core.infrastructure.academic_store import _Base


class ErrorNotebookRepository(_Base):
    @staticmethod
    def clock() -> datetime:
        return datetime.now(timezone.utc)

    # -- lo que se entrega en Circuitos y Lógica digital ---------------------------------------
    def record(self, lab: str, student_id: str, exercise: str, correction: str, source: dict, answer, result: dict,
               generated: bool, hint: int = 0) -> None:
        now = self.clock()
        with self._tx() as c:
            c.execute("INSERT OR IGNORE INTO exercise_answers(lab, student_id, exercise, correction, generated, hint,"
                      " source, answer, result, at, day) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                      (lab, student_id, exercise, correction, int(generated), int(hint),
                       json.dumps(source, ensure_ascii=False), json.dumps(answer, ensure_ascii=False),
                       json.dumps(result, ensure_ascii=False), now.isoformat(), now.astimezone().date().isoformat()))

    def answers(self, lab: str) -> list[dict]:
        """Del más antiguo al más nuevo."""
        with self._read() as cx:
            rows = [dict(r) for r in cx.execute("SELECT * FROM exercise_answers WHERE lab=? ORDER BY id", (lab,))]
        for r in rows:
            for name in ("source", "answer", "result"):
                r[name] = json.loads(r[name])
        return rows

    def without_answer(self) -> int:
        """Correcciones con fallos anteriores a la migración 040: consta el veredicto, no lo que se contestó."""
        with self._read() as cx:
            return cx.execute(
                "SELECT (SELECT COUNT(*) FROM circuit_exercise_attempts a WHERE a.veredicto<>'correcto' AND NOT EXISTS"
                " (SELECT 1 FROM exercise_answers e WHERE e.lab='circuits' AND e.exercise=a.digest"
                " AND e.correction=a.correccion_digest))"
                " + (SELECT COUNT(*) FROM digital_exercise_attempts a WHERE a.veredicto IN ('incorrecto','incumple')"
                " AND NOT EXISTS (SELECT 1 FROM exercise_answers e WHERE e.lab='digital' AND e.exercise=a.contenido"
                " AND e.correction=a.correccion))").fetchone()[0]

    # -- lo que ya guardaban otros --------------------------------------------------------------
    def practice(self) -> list[dict]:
        """Las respuestas corregidas de las preguntas que se han fallado alguna vez, de la más antigua a la más nueva."""
        with self._read() as cx:
            return [dict(r) for r in cx.execute(
                "SELECT e.question_id, e.item_id, e.qtype, e.is_correct, e.reason, e.evaluated_at, e.session_id,"
                " s.canonical_json, s.content_version, r.answer, a.title, a.subject_id, t.item_order_json,"
                " b.title AS bank"
                " FROM assessment_evidence e"
                " JOIN assessment_item_snapshots s ON s.session_id=e.session_id AND s.item_id=e.item_id"
                " JOIN assessment_sessions t ON t.stable_id=e.session_id"
                " JOIN assessments a ON a.stable_id=t.assessment_id"
                " LEFT JOIN assessment_responses r ON r.session_id=e.session_id AND r.item_id=e.item_id"
                " LEFT JOIN qbank_questions q ON q.question_id=e.question_id"
                " LEFT JOIN qbank_banks b ON b.bank_id=q.bank_id"
                " WHERE e.is_correct IS NOT NULL AND e.question_id IN"
                " (SELECT question_id FROM assessment_evidence WHERE is_correct=0)"
                " ORDER BY e.evaluated_at, e.rowid")]

    def aero(self) -> list[dict]:
        with self._read() as cx:
            return [dict(r) for r in cx.execute(
                "SELECT * FROM aero_exercise_attempts WHERE verificado=1 ORDER BY creado, rowid")]

    # -- lo que se hace en el cuaderno ----------------------------------------------------------
    def tries(self) -> dict[str, list[dict]]:
        out: dict[str, list[dict]] = {}
        with self._read() as cx:
            for r in cx.execute("SELECT * FROM mistake_tries ORDER BY id"):
                out.setdefault(r["mistake"], []).append(dict(r))
        return out

    def add_try(self, mistake: str, answer: str, correct: bool) -> None:
        with self._tx() as c:
            c.execute("INSERT INTO mistake_tries(mistake, kind, answer, correct, at) VALUES (?,'try',?,?,?)",
                      (mistake, answer, int(correct), self.clock().isoformat()))

    def mark_known(self, mistake: str) -> None:
        with self._tx() as c:
            c.execute("INSERT INTO mistake_tries(mistake, kind, at) VALUES (?,'known',?)", (mistake, self.clock().isoformat()))

    def unmark_known(self, mistake: str) -> None:
        with self._tx() as c:
            c.execute("DELETE FROM mistake_tries WHERE mistake=? AND kind='known'", (mistake,))
