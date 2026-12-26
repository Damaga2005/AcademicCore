"""Repositories: explicit row <-> domain mapping. No ORM, no Qt."""

from __future__ import annotations

import json
import sqlite3
from datetime import date, datetime
from decimal import Decimal

from academic_core.domain import entities as E
from academic_core.domain import results as R_
from academic_core.domain.identity import IdAllocator
from academic_core.infrastructure.database import Database


class IntegrityError(ValueError):
    """Controlled integrity failure: guards, orphans, duplicates, bad refs."""


def _j(v) -> str:
    return json.dumps(v, ensure_ascii=False)


def _u(v, default):
    return json.loads(v) if v else default


SUBJECT_UPSERT = (
    "INSERT OR REPLACE INTO subjects(stable_id, code, name, acronym, description, credits,"
    " kind, course, term_id, state, final_grade, catalog_origin, scheme_rule, notes,"
    " notes_updated_at, virtual_classroom, extra) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)")


def subject_params(s: E.Subject) -> tuple:
    return (s.stable_id, s.code, s.name, s.acronym, s.description, s.credits, s.kind,
            s.course, s.term_id, s.state, s.final_grade, int(s.catalog_origin),
            s.scheme_rule, s.notes, s.notes_updated_at, s.virtual_classroom,
            json.dumps(s.extra, ensure_ascii=False, sort_keys=True))


class AcademicRepository:
    """Hierarchy + people + topics + stable-id counters."""

    def __init__(self, db: Database):
        self.db = db

    # -- universities / degrees / years / terms / subjects -----------------
    def add_university(self, u: E.University) -> None:
        cx = self.db.connect()
        cx.execute("INSERT OR REPLACE INTO universities VALUES (?,?)", (u.stable_id, u.name))
        cx.commit(); cx.close()

    def list_universities(self) -> list[E.University]:
        cx = self.db.connect()
        rows = cx.execute("SELECT * FROM universities ORDER BY name").fetchall(); cx.close()
        return [E.University(r["stable_id"], r["name"]) for r in rows]

    def add_degree(self, d: E.Degree) -> None:
        cx = self.db.connect()
        if not cx.execute("SELECT 1 FROM universities WHERE stable_id=?",
                          (d.university_id,)).fetchone():
            cx.close()
            raise IntegrityError(f"parent university does not exist: {d.university_id}")
        cx.execute("INSERT OR REPLACE INTO degrees VALUES (?,?,?)",
                   (d.stable_id, d.name, d.university_id))
        cx.commit(); cx.close()

    def degrees_of(self, university_id: str) -> list[E.Degree]:
        cx = self.db.connect()
        rows = cx.execute("SELECT * FROM degrees WHERE university_id=? ORDER BY name",
                          (university_id,)).fetchall(); cx.close()
        return [E.Degree(r["stable_id"], r["name"], r["university_id"]) for r in rows]

    def add_year(self, y: E.AcademicYear) -> None:
        cx = self.db.connect()
        if not cx.execute("SELECT 1 FROM degrees WHERE stable_id=?",
                          (y.degree_id,)).fetchone():
            cx.close()
            raise IntegrityError(f"parent degree does not exist: {y.degree_id}")
        cx.execute("INSERT OR REPLACE INTO academic_years VALUES (?,?,?,?)",
                   (y.stable_id, y.label, y.degree_id, y.state))
        cx.commit(); cx.close()

    def years_of(self, degree_id: str) -> list[E.AcademicYear]:
        cx = self.db.connect()
        rows = cx.execute("SELECT * FROM academic_years WHERE degree_id=? ORDER BY label",
                          (degree_id,)).fetchall(); cx.close()
        return [E.AcademicYear(r["stable_id"], r["label"], r["degree_id"],
                               r["state"] if "state" in r.keys() else "pendiente")
                for r in rows]

    def add_term(self, t: E.Term) -> None:
        cx = self.db.connect()
        if not cx.execute("SELECT 1 FROM academic_years WHERE stable_id=?",
                          (t.academic_year_id,)).fetchone():
            cx.close()
            raise IntegrityError(f"parent academic year does not exist: {t.academic_year_id}")
        cx.execute("INSERT OR REPLACE INTO terms VALUES (?,?,?,?,?,?,?,?)",
                   (t.stable_id, t.label, t.kind, t.index, t.academic_year_id,
                    t.start.isoformat() if t.start else None,
                    t.end.isoformat() if t.end else None, t.state))
        cx.commit(); cx.close()

    def terms_of(self, year_id: str) -> list[E.Term]:
        cx = self.db.connect()
        rows = cx.execute("SELECT * FROM terms WHERE academic_year_id=? ORDER BY idx",
                          (year_id,)).fetchall(); cx.close()
        out = []
        for r in rows:
            keys = r.keys()
            out.append(E.Term(
                r["stable_id"], r["label"], r["kind"], r["idx"], r["academic_year_id"],
                date.fromisoformat(r["start"]) if r["start"] else None,
                date.fromisoformat(r["end"]) if r["end"] else None,
                r["state"] if "state" in keys else "pendiente"))
        return out

    def add_subject(self, s: E.Subject) -> None:
        cx = self.db.connect()
        if s.term_id and not cx.execute("SELECT 1 FROM terms WHERE stable_id=?",
                          (s.term_id,)).fetchone():
            cx.close()
            raise IntegrityError(f"parent term does not exist: {s.term_id}")
        cx.execute(SUBJECT_UPSERT, subject_params(s))
        cx.commit(); cx.close()

    @staticmethod
    def _subject(r) -> E.Subject:
        return E.Subject(r["stable_id"], r["code"], r["name"], r["acronym"], r["description"],
                         r["credits"], r["kind"], r["course"], r["term_id"], r["state"],
                         r["final_grade"], bool(r["catalog_origin"]), r["scheme_rule"],
                         r["notes"], r["notes_updated_at"], r["virtual_classroom"],
                         _u(r["extra"], {}))

    def get_subject(self, stable_id: str) -> E.Subject | None:
        cx = self.db.connect()
        r = cx.execute("SELECT * FROM subjects WHERE stable_id=?", (stable_id,)).fetchone()
        cx.close()
        if not r:
            return None
        return self._subject(r)

    def subjects_of_term(self, term_id: str) -> list[E.Subject]:
        cx = self.db.connect()
        rows = cx.execute("SELECT * FROM subjects WHERE term_id=? ORDER BY name, stable_id",
                          (term_id,)).fetchall(); cx.close()
        return [self._subject(r) for r in rows]

    def all_subjects(self) -> list[E.Subject]:
        cx = self.db.connect()
        rows = cx.execute("SELECT * FROM subjects ORDER BY name, stable_id").fetchall(); cx.close()
        return [self._subject(r) for r in rows]

    def all_terms(self) -> list[E.Term]:
        cx = self.db.connect()
        rows = cx.execute("SELECT DISTINCT academic_year_id FROM terms"
                          " ORDER BY academic_year_id").fetchall(); cx.close()
        out: list[E.Term] = []
        for r in rows:
            out.extend(self.terms_of(r["academic_year_id"]))
        return out

    def get_professor(self, stable_id: str) -> E.Professor | None:
        cx = self.db.connect()
        r = cx.execute("SELECT * FROM professors WHERE stable_id=?", (stable_id,)).fetchone()
        cx.close()
        return (E.Professor(r["stable_id"], r["name"], r["email"], r["office"],
                            r["virtual_classroom"]) if r else None)

    def all_professors(self) -> list[E.Professor]:
        cx = self.db.connect()
        rows = cx.execute("SELECT * FROM professors ORDER BY name, stable_id").fetchall()
        cx.close()
        return [E.Professor(r["stable_id"], r["name"], r["email"], r["office"],
                            r["virtual_classroom"]) for r in rows]

    # -- people -------------------------------------------------------------
    def add_professor(self, p: E.Professor) -> None:
        cx = self.db.connect()
        cx.execute("INSERT OR REPLACE INTO professors(stable_id, name, email, office,"
                   " virtual_classroom) VALUES (?,?,?,?,?)",
                   (p.stable_id, p.name, p.email, p.office, p.virtual_classroom))
        cx.commit(); cx.close()

    def attach_staff(self, link: E.SubjectStaff) -> None:
        cx = self.db.connect()
        cx.execute("INSERT OR REPLACE INTO subject_staff(subject_id, professor_id, role,"
                   " groups, ord, email, office, virtual_url) VALUES (?,?,?,?,?,?,?,?)",
                   (link.subject_id, link.professor_id, link.role, link.groups,
                    link.order, link.email, link.office, link.virtual_url))
        cx.commit(); cx.close()

    def detach_staff(self, subject_id: str, professor_id: str) -> None:
        """Unlinks; the professor record stays (other subjects may share it)."""
        cx = self.db.connect()
        cx.execute("DELETE FROM subject_staff WHERE subject_id=? AND professor_id=?",
                   (subject_id, professor_id))
        cx.commit(); cx.close()

    def staff_of(self, subject_id: str) -> list[tuple[E.Professor, E.SubjectStaff]]:
        cx = self.db.connect()
        rows = cx.execute(
            "SELECT p.*, s.role, s.groups, s.ord, s.email AS link_email,"
            " s.office AS link_office, s.virtual_url FROM professors p JOIN subject_staff s"
            " ON s.professor_id=p.stable_id WHERE s.subject_id=?"
            " ORDER BY s.ord, p.name, p.stable_id", (subject_id,)).fetchall()
        cx.close()
        return [(E.Professor(r["stable_id"], r["name"], r["email"], r["office"],
                             r["virtual_classroom"]),
                 E.SubjectStaff(subject_id, r["stable_id"], r["role"], r["groups"],
                                r["ord"], r["link_email"], r["link_office"],
                                r["virtual_url"])) for r in rows]

    def subjects_of_professor(self, professor_id: str) -> list[str]:
        cx = self.db.connect()
        rows = cx.execute("SELECT subject_id FROM subject_staff WHERE professor_id=?"
                          " ORDER BY subject_id", (professor_id,)).fetchall()
        cx.close()
        return [r["subject_id"] for r in rows]

    # -- topics --------------------------------------------------------------
    def add_topic(self, t: E.Topic) -> None:
        cx = self.db.connect()
        cx.execute("INSERT OR REPLACE INTO topics VALUES (?,?,?,?,?)",
                   (t.stable_id, t.subject_id, t.index, t.title, t.description))
        cx.commit(); cx.close()

    def topics_of(self, subject_id: str) -> list[E.Topic]:
        cx = self.db.connect()
        rows = cx.execute("SELECT * FROM topics WHERE subject_id=? ORDER BY idx",
                          (subject_id,)).fetchall(); cx.close()
        return [E.Topic(r["stable_id"], r["subject_id"], r["idx"], r["title"],
                        r["description"] if "description" in r.keys() else "")
                for r in rows]

    def delete_topic(self, stable_id: str) -> None:
        cx = self.db.connect()
        cx.execute("DELETE FROM topics WHERE stable_id=?", (stable_id,))
        cx.commit(); cx.close()

    # -- prerequisites ---------------------------------------------------------
    def add_prerequisite(self, subject_id: str, requires_id: str) -> None:
        if subject_id == requires_id:
            raise IntegrityError("a subject cannot require itself")
        cx = self.db.connect()
        # The cycle check (BFS below) and the INSERT must be atomic w.r.t.
        # any other connection doing the same thing, or two concurrent
        # connections can each see "no cycle" before either commits and
        # together insert a pair of edges that form one. BEGIN IMMEDIATE
        # acquires SQLite's RESERVED lock up front (rather than lazily on
        # first write), so a second connection's own BEGIN IMMEDIATE blocks
        # until this transaction commits or rolls back instead of racing
        # past the check. connect() sets busy_timeout, so the blocked
        # connection waits for the lock rather than immediately raising
        # "database is locked" for ordinary contention.
        cx.execute("BEGIN IMMEDIATE")
        try:
            if not cx.execute("SELECT 1 FROM subjects WHERE stable_id=?",
                              (requires_id,)).fetchone():
                raise IntegrityError(f"unknown prerequisite: {requires_id}")
            # Cycle check: adding subject_id -> requires_id would close a cycle
            # if subject_id is already reachable from requires_id via existing
            # prerequisite edges (BFS over the small prerequisite graph).
            seen = {requires_id}
            queue = [requires_id]
            while queue:
                current = queue.pop()
                if current == subject_id:
                    raise IntegrityError(
                        f"cannot add prerequisite {subject_id} -> {requires_id}: "
                        f"would create a cycle in the prerequisite graph")
                rows = cx.execute("SELECT requires_id FROM prerequisites WHERE subject_id=?",
                                  (current,)).fetchall()
                for r in rows:
                    nxt = r["requires_id"]
                    if nxt not in seen:
                        seen.add(nxt)
                        queue.append(nxt)
            try:
                cx.execute("INSERT INTO prerequisites VALUES (?,?)", (subject_id, requires_id))
            except sqlite3.Error as e:
                raise IntegrityError(f"duplicate prerequisite: {e}")
        except BaseException:
            cx.execute("ROLLBACK")
            raise
        else:
            cx.execute("COMMIT")
        finally:
            cx.close()

    def prerequisites_of(self, subject_id: str) -> list[str]:
        cx = self.db.connect()
        rows = cx.execute("SELECT requires_id FROM prerequisites WHERE subject_id=?",
                          (subject_id,)).fetchall(); cx.close()
        return [r["requires_id"] for r in rows]

    # -- safe delete (children block parents; controlled IntegrityError) -------
    def _child_count(self, cx, table: str, column: str, value: str) -> int:
        return cx.execute(f"SELECT COUNT(*) FROM {table} WHERE {column}=?",
                          (value,)).fetchone()[0]

    def delete_subject(self, stable_id: str) -> None:
        cx = self.db.connect()
        blockers = []
        for table, col in (("topics", "subject_id"), ("assignments", "subject_id"),
                           ("exams", "subject_id"), ("projects", "subject_id"),
                           ("labs", "subject_id"), ("tasks", "subject_id"),
                           ("schedule_series", "subject_id"),
                           ("resource_refs", "subject_id"),
                           ("grade_schemes", "subject_id"), ("gradebook", "subject_id")):
            n = self._child_count(cx, table, col, stable_id)
            if n:
                blockers.append(f"{table}({n})")
        if blockers:
            cx.close()
            raise IntegrityError(f"cannot delete {stable_id}: {', '.join(blockers)}")
        cx.execute("DELETE FROM subject_staff WHERE subject_id=?", (stable_id,))
        cx.execute("DELETE FROM prerequisites WHERE subject_id=? OR requires_id=?",
                   (stable_id, stable_id))
        cx.execute("DELETE FROM subjects WHERE stable_id=?", (stable_id,))
        cx.commit(); cx.close()

    def delete_term(self, stable_id: str) -> None:
        cx = self.db.connect()
        n = self._child_count(cx, "subjects", "term_id", stable_id)
        if n:
            cx.close()
            raise IntegrityError(f"cannot delete {stable_id}: subjects({n})")
        cx.execute("DELETE FROM terms WHERE stable_id=?", (stable_id,))
        cx.commit(); cx.close()

    def delete_year(self, stable_id: str) -> None:
        cx = self.db.connect()
        n = self._child_count(cx, "terms", "academic_year_id", stable_id)
        if n:
            cx.close()
            raise IntegrityError(f"cannot delete {stable_id}: terms({n})")
        cx.execute("DELETE FROM academic_years WHERE stable_id=?", (stable_id,))
        cx.commit(); cx.close()

    def delete_degree(self, stable_id: str) -> None:
        cx = self.db.connect()
        n = self._child_count(cx, "academic_years", "degree_id", stable_id)
        if n:
            cx.close()
            raise IntegrityError(f"cannot delete {stable_id}: years({n})")
        cx.execute("DELETE FROM degrees WHERE stable_id=?", (stable_id,))
        cx.commit(); cx.close()

    def delete_university(self, stable_id: str) -> None:
        cx = self.db.connect()
        n = self._child_count(cx, "degrees", "university_id", stable_id)
        if n:
            cx.close()
            raise IntegrityError(f"cannot delete {stable_id}: degrees({n})")
        cx.execute("DELETE FROM universities WHERE stable_id=?", (stable_id,))
        cx.commit(); cx.close()

    # -- id counters ----------------------------------------------------------
    def load_counters(self) -> dict[str, int]:
        cx = self.db.connect()
        rows = cx.execute("SELECT kind, last_n FROM id_counters").fetchall(); cx.close()
        return {r["kind"]: r["last_n"] for r in rows}

    def save_counters(self, counters: dict[str, int]) -> None:
        cx = self.db.connect()
        for k, n in counters.items():
            cx.execute("INSERT OR REPLACE INTO id_counters VALUES (?,?)", (k, n))
        cx.commit(); cx.close()

    def allocator(self) -> IdAllocator:
        return IdAllocator(self.load_counters())


class PlanningRepository:
    def __init__(self, db: Database):
        self.db = db

    # assignments ------------------------------------------------------------
    def add_assignment(self, a: E.Assignment) -> None:
        cx = self.db.connect()
        cx.execute("INSERT OR REPLACE INTO assignments VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                   (a.stable_id, a.subject_id, a.title, a.requirements, _j(a.resources),
                    a.workspace, _j(a.files), a.report_ref, a.rubric, a.submission, a.status))
        cx.commit(); cx.close()

    def assignments_of(self, subject_id: str) -> list[E.Assignment]:
        cx = self.db.connect()
        rows = cx.execute("SELECT * FROM assignments WHERE subject_id=? ORDER BY title",
                          (subject_id,)).fetchall(); cx.close()
        return [E.Assignment(r["stable_id"], r["subject_id"], r["title"], r["requirements"],
                             _u(r["resources"], []), r["workspace"], _u(r["files"], []),
                             r["report_ref"], r["rubric"], r["submission"], r["status"]) for r in rows]

    def get_assignment(self, stable_id: str) -> E.Assignment | None:
        cx = self.db.connect()
        r = cx.execute("SELECT * FROM assignments WHERE stable_id=?", (stable_id,)).fetchone()
        cx.close()
        if not r:
            return None
        return E.Assignment(r["stable_id"], r["subject_id"], r["title"], r["requirements"],
                            _u(r["resources"], []), r["workspace"], _u(r["files"], []),
                            r["report_ref"], r["rubric"], r["submission"], r["status"])

    # exams / projects / labs --------------------------------------------------
    def add_exam(self, e: E.Exam) -> None:
        cx = self.db.connect()
        cx.execute("INSERT OR REPLACE INTO exams VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
                   (e.stable_id, e.subject_id, e.title, e.day.isoformat() if e.day else None,
                    e.duration_min, e.session, e.allowed_resources, e.result,
                    e.status, e.weight, e.score, e.notes))
        cx.commit(); cx.close()

    def _exam(self, r) -> E.Exam:
        keys = r.keys()
        return E.Exam(r["stable_id"], r["subject_id"], r["title"],
                      date.fromisoformat(r["day"]) if r["day"] else None,
                      r["duration_min"], r["session"], r["allowed_resources"], r["result"],
                      r["status"] if "status" in keys else "planned",
                      r["weight"] if "weight" in keys else None,
                      r["score"] if "score" in keys else None,
                      r["notes"] if "notes" in keys else "")

    def exams_of(self, subject_id: str) -> list[E.Exam]:
        cx = self.db.connect()
        rows = cx.execute("SELECT * FROM exams WHERE subject_id=? ORDER BY day",
                          (subject_id,)).fetchall(); cx.close()
        return [self._exam(r) for r in rows]

    def all_exams(self) -> list[E.Exam]:
        cx = self.db.connect()
        rows = cx.execute("SELECT * FROM exams ORDER BY day").fetchall(); cx.close()
        return [self._exam(r) for r in rows]

    def delete_exam(self, stable_id: str) -> None:
        cx = self.db.connect()
        cx.execute("DELETE FROM deadlines WHERE target_id=?", (stable_id,))
        cx.execute("DELETE FROM exams WHERE stable_id=?", (stable_id,))
        cx.commit(); cx.close()

    def add_project(self, p: E.Project) -> None:
        cx = self.db.connect()
        cx.execute("INSERT OR REPLACE INTO projects VALUES (?,?,?,?,?,?,?,?,?,?)",
                   (p.stable_id, p.subject_id, p.title, p.description,
                    _j(p.milestones), _j(p.links), p.status, p.weight, p.score, p.notes))
        cx.commit(); cx.close()

    def _project(self, r) -> E.Project:
        keys = r.keys()
        return E.Project(r["stable_id"], r["subject_id"], r["title"], r["description"],
                         _u(r["milestones"], []), _u(r["links"], []),
                         r["status"] if "status" in keys else "planned",
                         r["weight"] if "weight" in keys else None,
                         r["score"] if "score" in keys else None,
                         r["notes"] if "notes" in keys else "")

    def all_projects(self) -> list[E.Project]:
        cx = self.db.connect()
        rows = cx.execute("SELECT * FROM projects ORDER BY stable_id").fetchall()
        cx.close()
        return [self._project(r) for r in rows]

    def projects_of(self, subject_id: str) -> list[E.Project]:
        cx = self.db.connect()
        rows = cx.execute("SELECT * FROM projects WHERE subject_id=?", (subject_id,)).fetchall()
        cx.close()
        return [self._project(r) for r in rows]

    def delete_project(self, stable_id: str) -> None:
        cx = self.db.connect()
        cx.execute("DELETE FROM deadlines WHERE target_id=?", (stable_id,))
        cx.execute("DELETE FROM project_details WHERE project_id=?", (stable_id,))
        cx.execute("DELETE FROM project_tasks WHERE project_id=?", (stable_id,))
        cx.execute("DELETE FROM project_files WHERE project_id=?", (stable_id,))
        cx.execute("DELETE FROM project_labs WHERE project_id=?", (stable_id,))
        cx.execute("DELETE FROM project_reports WHERE project_id=?", (stable_id,))
        cx.execute("DELETE FROM projects WHERE stable_id=?", (stable_id,))
        cx.commit(); cx.close()

    def add_lab(self, lab: E.Lab) -> None:
        cx = self.db.connect()
        cx.execute("INSERT OR REPLACE INTO labs VALUES (?,?,?,?,?,?,?,?)",
                   (lab.stable_id, lab.subject_id, lab.title, lab.description,
                    lab.day.isoformat() if lab.day else None,
                    lab.status, lab.score, lab.notes))
        cx.commit(); cx.close()

    def _lab(self, r) -> E.Lab:
        keys = r.keys()
        return E.Lab(r["stable_id"], r["subject_id"], r["title"], r["description"],
                     date.fromisoformat(r["day"]) if r["day"] else None,
                     r["status"] if "status" in keys else "planned",
                     r["score"] if "score" in keys else None,
                     r["notes"] if "notes" in keys else "")

    def labs_of(self, subject_id: str) -> list[E.Lab]:
        cx = self.db.connect()
        rows = cx.execute("SELECT * FROM labs WHERE subject_id=? ORDER BY day",
                          (subject_id,)).fetchall(); cx.close()
        return [self._lab(r) for r in rows]

    def delete_lab(self, stable_id: str) -> None:
        cx = self.db.connect()
        cx.execute("DELETE FROM deadlines WHERE target_id=?", (stable_id,))
        cx.execute("DELETE FROM labs WHERE stable_id=?", (stable_id,))
        cx.commit(); cx.close()

    def delete_assignment(self, stable_id: str) -> None:
        cx = self.db.connect()
        cx.execute("DELETE FROM deadlines WHERE target_id=?", (stable_id,))
        cx.execute("DELETE FROM assignments WHERE stable_id=?", (stable_id,))
        cx.commit(); cx.close()

    # tasks / deadlines ---------------------------------------------------------
    def add_task(self, t: E.Task) -> None:
        cx = self.db.connect()
        cx.execute("INSERT OR REPLACE INTO tasks(stable_id, subject_id, title, kind, day,"
                   " start, end, priority, state, notes, description, location, link,"
                   " reminder_days, room, document_id)"
                   " VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                   (t.stable_id, t.subject_id, t.title, t.kind, t.day.isoformat() if t.day else None,
                    t.start, t.end, t.priority, t.state, t.notes,
                    t.description, t.location, t.link, t.reminder_days, t.room,
                    t.document_id))
        cx.commit(); cx.close()

    def _task(self, r) -> E.Task:
        keys = r.keys()
        return E.Task(r["stable_id"], r["subject_id"], r["title"], r["kind"],
                      date.fromisoformat(r["day"]) if r["day"] else None,
                      r["start"], r["end"], r["priority"], r["state"], r["notes"],
                      r["description"] if "description" in keys else "",
                      r["location"] if "location" in keys else "",
                      r["link"] if "link" in keys else "",
                      r["reminder_days"] if "reminder_days" in keys else None,
                      r["room"] if "room" in keys else "",
                      r["document_id"] if "document_id" in keys else "")

    def get_task(self, stable_id: str) -> E.Task | None:
        cx = self.db.connect()
        r = cx.execute("SELECT * FROM tasks WHERE stable_id=?", (stable_id,)).fetchone()
        cx.close()
        return self._task(r) if r else None

    def tasks_of(self, subject_id: str) -> list[E.Task]:
        cx = self.db.connect()
        rows = cx.execute("SELECT * FROM tasks WHERE subject_id=? ORDER BY day", (subject_id,)).fetchall()
        cx.close()
        return [self._task(r) for r in rows]

    def all_tasks(self) -> list[E.Task]:
        cx = self.db.connect()
        rows = cx.execute("SELECT * FROM tasks ORDER BY day, stable_id").fetchall(); cx.close()
        return [self._task(r) for r in rows]

    def subjects_with_activities(self) -> list[str]:
        """Subjects with exams, assignments, projects or labs (tasks apart: see ``all_tasks``)."""
        cx = self.db.connect()
        rows = cx.execute(" UNION ".join(f"SELECT subject_id FROM {t}" for t in
                                         ("exams", "assignments", "projects", "labs"))).fetchall()
        cx.close()
        return sorted(r[0] for r in rows if r[0])

    def delete_task(self, stable_id: str) -> None:
        cx = self.db.connect()
        if cx.execute("SELECT 1 FROM study_spaces WHERE exam_task_id=?",
                      (stable_id,)).fetchone():
            cx.close()
            raise IntegrityError(f"cannot delete {stable_id}: study space depends on it")
        cx.execute("DELETE FROM deadlines WHERE target_id=?", (stable_id,))
        cx.execute("DELETE FROM tasks WHERE stable_id=?", (stable_id,))
        cx.commit(); cx.close()

    def add_deadline(self, target_id: str, due: datetime, label: str = "") -> int:
        cx = self.db.connect()
        cur = cx.execute("INSERT INTO deadlines(target_id, due, label) VALUES (?,?,?)",
                         (target_id, due.isoformat(), label))
        cx.commit(); cx.close()
        return cur.lastrowid

    def all_deadlines(self) -> list[E.Deadline]:
        cx = self.db.connect()
        rows = cx.execute("SELECT * FROM deadlines ORDER BY due").fetchall(); cx.close()
        return [E.Deadline(r["target_id"], datetime.fromisoformat(r["due"]), r["label"]) for r in rows]

    def set_deadline(self, target_id: str, due: datetime | None) -> None:
        """The only one of that target; ``None`` removes it."""
        cx = self.db.connect()
        cx.execute("DELETE FROM deadlines WHERE target_id=?", (target_id,))
        if due is not None:
            cx.execute("INSERT INTO deadlines(target_id, due, label) VALUES (?,?,'')",
                       (target_id, due.isoformat()))
        cx.commit(); cx.close()

    def deadlines_of(self, target_id: str) -> list[E.Deadline]:
        cx = self.db.connect()
        rows = cx.execute("SELECT * FROM deadlines WHERE target_id=? ORDER BY due",
                          (target_id,)).fetchall(); cx.close()
        return [E.Deadline(r["target_id"], datetime.fromisoformat(r["due"]), r["label"]) for r in rows]

    # schedule series -------------------------------------------------------------
    def add_series(self, subject_id: str, kind: str, weekday: int, start: str, end: str,
                   first_day: date, last_day: date, interval_weeks: int = 1, room: str = "") -> int:
        cx = self.db.connect()
        cur = cx.execute(
            "INSERT INTO schedule_series(subject_id, kind, weekday, start, end,"
            " first_day, last_day, interval_weeks, room) VALUES (?,?,?,?,?,?,?,?,?)",
            (subject_id, kind, weekday, start, end, first_day.isoformat(),
             last_day.isoformat(), interval_weeks, room))
        cx.commit(); cx.close()
        return cur.lastrowid

    def series_of(self, subject_id: str) -> list[dict]:
        cx = self.db.connect()
        rows = cx.execute("SELECT * FROM schedule_series WHERE subject_id=? ORDER BY weekday, start",
                          (subject_id,)).fetchall(); cx.close()
        return [dict(r) for r in rows]

    def all_series(self) -> list[dict]:
        cx = self.db.connect()
        rows = cx.execute("SELECT * FROM schedule_series ORDER BY weekday, start").fetchall()
        cx.close()
        return [dict(r) for r in rows]

    # resource refs -----------------------------------------------------------------
    def add_ref(self, ref: E.ResourceReference) -> None:
        cx = self.db.connect()
        cx.execute("INSERT OR REPLACE INTO resource_refs VALUES (?,?,?,?,?)",
                   (ref.resource_id, ref.subject_id, ref.relationship, ref.title, ref.url))
        cx.commit(); cx.close()

    def refs_of(self, subject_id: str) -> list[E.ResourceReference]:
        cx = self.db.connect()
        rows = cx.execute("SELECT * FROM resource_refs WHERE subject_id=?", (subject_id,)).fetchall()
        cx.close()
        return [E.ResourceReference(r["resource_id"], r["subject_id"], r["relationship"],
                                    r["title"], r["url"]) for r in rows]


class GradingRepository:
    def __init__(self, db: Database):
        self.db = db
    def save_scheme(self, subject_id: str, scheme: str,
                    components: list[E.GradeComponent], final: str | None = None,
                    blocks: dict[str, str] | None = None) -> None:
        """blocks: {component_name: block_name} membership for block aggregation."""
        cx = self.db.connect()
        cx.execute("INSERT OR REPLACE INTO grade_schemes VALUES (?,?,?)", (subject_id, scheme, final))
        cx.execute("DELETE FROM grade_components WHERE subject_id=? AND scheme=?", (subject_id, scheme))
        for c in components:
            cx.execute(
                "INSERT INTO grade_components(subject_id, scheme, name, kind, weight, score, block)"
                " VALUES (?,?,?,?,?,?,?)",
                (subject_id, scheme, c.name, c.kind, c.weight, c.score,
                 (blocks or {}).get(c.name)))
        cx.commit(); cx.close()

    def load_schemes(self, subject_id: str) -> dict[str, tuple[list[E.GradeComponent], str | None, dict]]:
        cx = self.db.connect()
        schemes = cx.execute("SELECT scheme, final FROM grade_schemes WHERE subject_id=?",
                             (subject_id,)).fetchall()
        out = {}
        for s in schemes:
            rows = cx.execute(
                "SELECT name, kind, weight, score, block FROM grade_components"
                " WHERE subject_id=? AND scheme=? ORDER BY id", (subject_id, s["scheme"])).fetchall()
            comps = [E.GradeComponent(r["name"], r["kind"], r["weight"], r["score"]) for r in rows]
            blocks = {r["name"]: r["block"] for r in rows if r["block"]}
            out[s["scheme"]] = (comps, s["final"], blocks)
        cx.close()
        return out


class StudyRepository:
    def __init__(self, db: Database):
        self.db = db

    def add_tag(self, t: E.Tag) -> None:
        cx = self.db.connect()
        cx.execute("INSERT OR REPLACE INTO tags VALUES (?,?)", (t.stable_id, t.label))
        cx.commit(); cx.close()

    def add_bookmark(self, b: E.Bookmark) -> int:
        cx = self.db.connect()
        cur = cx.execute("INSERT INTO bookmarks(target_id, title, locator) VALUES (?,?,?)",
                         (b.target_id, b.title, b.locator))
        cx.commit(); cx.close()
        return cur.lastrowid

    def add_annotation(self, a: E.Annotation) -> int:
        cx = self.db.connect()
        cur = cx.execute(
            "INSERT INTO annotations(target_id, body, color, locator, created) VALUES (?,?,?,?,?)",
            (a.target_id, a.body, a.color, a.locator,
             a.created.isoformat() if a.created else None))
        cx.commit(); cx.close()
        return cur.lastrowid

    def annotations_of(self, target_id: str) -> list[E.Annotation]:
        cx = self.db.connect()
        rows = cx.execute("SELECT * FROM annotations WHERE target_id=? ORDER BY id",
                          (target_id,)).fetchall(); cx.close()
        return [E.Annotation(r["target_id"], r["body"], r["color"], r["locator"],
                             datetime.fromisoformat(r["created"]) if r["created"] else None) for r in rows]

    def ensure_study_space(self, space: E.StudySpace) -> int:
        """Spaces are referenced, never copied: one row per (subject, exam task)."""
        cx = self.db.connect()
        row = cx.execute("SELECT id FROM study_spaces WHERE subject_id=? AND exam_task_id=?",
                         (space.subject_id, space.exam_task_id)).fetchone()
        if row:
            cx.close()
            return row["id"]
        cur = cx.execute(
            "INSERT INTO study_spaces(subject_id, exam_task_id, title, refs) VALUES (?,?,?,?)",
            (space.subject_id, space.exam_task_id, space.title, _j(space.refs)))
        cx.commit(); cx.close()
        return cur.lastrowid

    def add_session(self, s: E.StudySession) -> int:
        cx = self.db.connect()
        cur = cx.execute("INSERT INTO study_sessions(subject_id, day, minutes, notes) VALUES (?,?,?,?)",
                         (s.subject_id, s.day.isoformat(), s.minutes, s.notes))
        cx.commit(); cx.close()
        return cur.lastrowid

    def streak(self, today: date) -> int:
        """Consecutive active days ending today (any session or completed task
        counts — caller records sessions; pure count over stored days)."""
        cx = self.db.connect()
        days = {r[0] for r in cx.execute("SELECT DISTINCT day FROM study_sessions")}
        cx.close()
        n, d = 0, today
        while d.isoformat() in days:
            n += 1
            d = date.fromordinal(d.toordinal() - 1)
        return n

    def notify(self, n: E.Notification) -> int:
        cx = self.db.connect()
        cur = cx.execute("INSERT INTO notifications(title, body, due, read) VALUES (?,?,?,?)",
                         (n.title, n.body, n.due.isoformat() if n.due else None, int(n.read)))
        cx.commit(); cx.close()
        return cur.lastrowid

    def pending_notifications(self) -> list[E.Notification]:
        cx = self.db.connect()
        rows = cx.execute("SELECT * FROM notifications WHERE read=0 ORDER BY id").fetchall()
        cx.close()
        return [E.Notification(r["title"], r["body"],
                               datetime.fromisoformat(r["due"]) if r["due"] else None,
                               bool(r["read"])) for r in rows]


class GradebookRepository:
    """Generic gradebook (Phase 4): Decimal values as TEXT + scale payload."""

    def __init__(self, db: Database):
        self.db = db

    def record(self, subject_id: str, grade: R_.Grade) -> None:
        scale = grade.scale
        letters = json.dumps(list(scale.letters), ensure_ascii=False)
        cx = self.db.connect()
        cx.execute("INSERT OR REPLACE INTO gradebook(subject_id, key, value, scale_kind,"
                   " scale_low, scale_high, letters, weight, optional, date, notes)"
                   " VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                   (subject_id, grade.key, grade.value, scale.kind, str(scale.low),
                    str(scale.high), letters, str(grade.weight), int(grade.optional),
                    grade.date, grade.notes))
        cx.commit(); cx.close()

    def grades_of(self, subject_id: str) -> list[R_.Grade]:
        cx = self.db.connect()
        rows = cx.execute("SELECT * FROM gradebook WHERE subject_id=? ORDER BY key",
                          (subject_id,)).fetchall(); cx.close()
        out = []
        for r in rows:
            scale = R_.Scale(r["scale_kind"], Decimal(r["scale_low"]),
                             Decimal(r["scale_high"]), tuple(json.loads(r["letters"])))
            out.append(R_.Grade(r["key"], r["value"], scale, Decimal(r["weight"]),
                                bool(r["optional"]), r["date"], r["notes"]))
        return out

    def clear_subject(self, subject_id: str) -> None:
        cx = self.db.connect()
        cx.execute("DELETE FROM gradebook WHERE subject_id=?", (subject_id,))
        cx.commit(); cx.close()
