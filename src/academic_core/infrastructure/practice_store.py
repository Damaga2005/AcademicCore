# SPDX-License-Identifier: MIT
"""Almacén de Practicar (migración 042) y lectura de los intentos corregidos en F9."""

from __future__ import annotations

import json
from datetime import datetime, timezone

from academic_core.infrastructure.academic_store import _Base


class PracticeStore(_Base):
    @staticmethod
    def clock() -> datetime:
        return datetime.now(timezone.utc)

    def _now(self) -> str:
        return self.clock().isoformat()

    # -- ejercicios generados --------------------------------------------------------------------
    def add_exercise(self, key: str, subject_id: str, lab: str, name: str, level: int, source: dict) -> None:
        with self._tx() as c:
            c.execute("INSERT OR IGNORE INTO practice_exercises(id, subject_id, lab, name, level, source, at)"
                      " VALUES (?,?,?,?,?,?,?)",
                      (key, subject_id, lab, name, level, json.dumps(source, ensure_ascii=False), self._now()))

    def exercises(self, subject_id: str) -> list[dict]:
        with self._read() as cx:
            return [{**dict(r), "source": json.loads(r["source"])} for r in cx.execute(
                "SELECT * FROM practice_exercises WHERE subject_id=? ORDER BY at, id", (subject_id,))]

    def exercise_ids(self) -> set[str]:
        with self._read() as cx:
            return {r["id"] for r in cx.execute("SELECT id FROM practice_exercises")}

    def remove_exercise(self, key: str) -> None:
        """Las respuestas se quedan: el cuaderno de errores las sigue enseñando."""
        with self._tx() as c:
            c.execute("DELETE FROM practice_exercises WHERE id=?", (key,))
            c.execute("DELETE FROM practice_tags WHERE exercise=?", (key,))

    # -- tema y concepto -------------------------------------------------------------------------
    def tags(self) -> dict[str, tuple[str, str]]:
        with self._read() as cx:
            return {r["exercise"]: (r["topic_id"], r["concept"]) for r in cx.execute("SELECT * FROM practice_tags")}

    def tag(self, key: str, topic_id: str, concept: str) -> None:
        with self._tx() as c:
            c.execute("INSERT OR REPLACE INTO practice_tags(exercise, topic_id, concept) VALUES (?,?,?)",
                      (key, topic_id, concept))

    # -- historia -------------------------------------------------------------------------------
    def log(self, key: str, kind: str, value: str = "") -> None:
        with self._tx() as c:
            c.execute("INSERT INTO practice_log(exercise, kind, value, at) VALUES (?,?,?,?)", (key, kind, value, self._now()))

    def logged(self) -> list[dict]:
        with self._read() as cx:
            return [dict(r) for r in cx.execute("SELECT * FROM practice_log ORDER BY id")]

    def bank_tries(self) -> list[dict]:
        """Las preguntas de banco corregidas en F9, con veredicto."""
        with self._read() as cx:
            return [dict(r) for r in cx.execute(
                "SELECT question_id, is_correct, evaluated_at FROM assessment_evidence WHERE is_correct IS NOT NULL")]

    # -- simulacros generados -------------------------------------------------------------------
    def add_mock(self, subject_id: str, title: str, minutes: int, items: list[dict], total: str) -> int:
        with self._tx() as c:
            return c.execute("INSERT INTO practice_mocks(subject_id, title, at, minutes, items, total) VALUES (?,?,?,?,?,?)",
                             (subject_id, title, self._now(), minutes, json.dumps(items, ensure_ascii=False), total)).lastrowid

    def mocks(self, subject_id: str) -> list[dict]:
        with self._read() as cx:
            return [{**dict(r), "items": json.loads(r["items"])} for r in cx.execute(
                "SELECT * FROM practice_mocks WHERE subject_id=? ORDER BY at, id", (subject_id,))]

    def remove_mock(self, mock_id: int) -> None:
        with self._tx() as c:
            c.execute("DELETE FROM practice_mocks WHERE id=?", (mock_id,))
