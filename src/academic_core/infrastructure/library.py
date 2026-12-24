# SPDX-License-Identifier: MIT
"""Almacén de la Biblioteca (migración 041), junto a ``course_documents``."""

from __future__ import annotations

import json
from dataclasses import asdict
from datetime import datetime, timezone
from decimal import Decimal

from academic_core.domain import library as L
from academic_core.infrastructure.academic_store import _Base


def _dump(value) -> str:
    return json.dumps(value, ensure_ascii=False, default=str)


def _question(raw: dict) -> L.Question:
    return L.Question(**{**raw, "points": None if raw["points"] is None else Decimal(raw["points"]),
                         "margin": Decimal(raw["margin"])})


class LibraryRepository(_Base):
    @staticmethod
    def clock() -> datetime:
        return datetime.now(timezone.utc)

    # -- archivos ------------------------------------------------------------------------------
    def files(self, subject_id: str = "") -> list[L.File]:
        """Los de una asignatura, o todos."""
        with self._read() as cx:
            tries: dict[tuple[str, str], list[L.Attempt]] = {}
            for r in cx.execute("SELECT * FROM library_attempts WHERE ?='' OR subject_id=? ORDER BY at DESC, id DESC",
                                (subject_id, subject_id)):
                tries.setdefault((r["subject_id"], r["resource_id"]), []).append(L.Attempt(
                    r["id"], r["at"], r["minutes"], tuple((n, Decimal(v)) for n, v in json.loads(r["scores"])),
                    Decimal(r["total"]), bool(r["seen"])))
            return [L.File(r["subject_id"], r["resource_id"], r["category"], r["filename"] or r["title"], r["kind"],
                           r["size"], r["added_at"], L.Meta(**json.loads(r["meta"] or "{}")),
                           tuple(_question(q) for q in json.loads(r["questions"] or "[]")),
                           tuple(L.Erratum(*e) for e in json.loads(r["errata"] or "[]")),
                           tuple(tries.get((r["subject_id"], r["resource_id"]), ())))
                    for r in cx.execute(
                        "SELECT d.*, s.kind, s.title, v.size, f.meta, f.questions, f.errata FROM course_documents d"
                        " JOIN resources s ON s.stable_id=d.resource_id"
                        " JOIN resource_versions v ON v.stable_id=s.stable_id AND v.version=s.current_version"
                        " LEFT JOIN library_files f ON f.subject_id=d.subject_id AND f.resource_id=d.resource_id"
                        " WHERE ?='' OR d.subject_id=? ORDER BY d.added_at, d.resource_id", (subject_id, subject_id))]

    def save(self, *files: L.File) -> None:
        with self._tx() as c:
            c.executemany("INSERT OR REPLACE INTO library_files(subject_id, resource_id, meta, questions, errata)"
                          " VALUES (?,?,?,?,?)",
                          [(f.subject_id, f.resource_id, _dump(asdict(f.meta)), _dump([asdict(q) for q in f.questions]),
                            _dump([[e.text, e.at] for e in f.errata])) for f in files])

    def set_category(self, subject_id: str, resource_id: str, category: str) -> None:
        with self._tx() as c:  # el subgrupo es de la categoría anterior
            c.execute("UPDATE course_documents SET category=?, group_id='' WHERE subject_id=? AND resource_id=? AND category<>?",
                      (category, subject_id, resource_id, category))

    def relocate(self, resource_id: str, old: str, new: str) -> None:
        """A otra asignatura, con sus datos, intentos y respuestas."""
        with self._tx() as c:
            for table in ("library_files", "library_attempts", "library_answers"):
                c.execute(f"UPDATE {table} SET subject_id=? WHERE subject_id=? AND resource_id=?", (new, old, resource_id))

    def forget(self, subject_id: str, resource_id: str) -> None:
        """Las respuestas se quedan: el cuaderno de errores las sigue enseñando."""
        with self._tx() as c:
            for table in ("library_files", "library_attempts"):
                c.execute(f"DELETE FROM {table} WHERE subject_id=? AND resource_id=?", (subject_id, resource_id))

    # -- intentos ------------------------------------------------------------------------------
    def add_attempt(self, f: L.File, minutes: int | None, scores: dict[str, Decimal], total: Decimal, seen: bool) -> None:
        with self._tx() as c:
            c.execute("INSERT INTO library_attempts(subject_id, resource_id, at, minutes, scores, total, seen)"
                      " VALUES (?,?,?,?,?,?,?)", (f.subject_id, f.resource_id, self.clock().isoformat(), minutes,
                                                  _dump(list(scores.items())), str(total), int(seen)))

    def delete_attempt(self, attempt_id: int) -> None:
        with self._tx() as c:
            c.execute("DELETE FROM library_attempts WHERE id=?", (attempt_id,))

    def add_answer(self, f: L.File, number: str, source: dict, answer: dict, correct: bool, reason: str) -> None:
        with self._tx() as c:
            c.execute("INSERT INTO library_answers(subject_id, resource_id, number, at, source, answer, correct, reason)"
                      " VALUES (?,?,?,?,?,?,?,?)", (f.subject_id, f.resource_id, number, self.clock().isoformat(),
                                                    _dump(source), _dump(answer), int(correct), reason))

    def answers(self) -> list[dict]:
        """De la más antigua a la más nueva."""
        with self._read() as cx:
            return [dict(r) for r in cx.execute("SELECT * FROM library_answers ORDER BY id")]
