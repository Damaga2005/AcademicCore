# SPDX-License-Identifier: MIT
"""UI-5 · Biblioteca: los archivos de cada asignatura, los exámenes por apartados y sus intentos.

Reúne lo que ya había (``CourseMaterialService``: copia, versiones y categoría; FTS: búsqueda) con los
datos de la migración 041. Un apartado se puede corregir aquí solo si la solución oficial es un número:
usa el mismo corrector que Practicar, y lo fallado sale en el cuaderno de errores.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Iterable
from dataclasses import dataclass, field, replace
from datetime import date
from decimal import Decimal
from pathlib import Path

from academic_core.application import subject_overview as so
from academic_core.application.correction import _question_from_snapshot
from academic_core.application.forms import FormError
from academic_core.application.ingest import check_zip
from academic_core.application.labs_catalog import BY_ID
from academic_core.domain import library as L
from academic_core.domain import statement as S
from academic_core.domain.correction import correct_answer
from academic_core.domain.entities import DomainError
from academic_core.errors import AcademicCoreError
from academic_core.resources.adapters import UnsupportedType

NEW, DUPLICATE, PAIRED, PENDING = "new", "duplicate", "paired", "pending"
MAX_FILES = 500  # de una carpeta
HEAD_PAGES = 1
HITS_PER_FILE = 3
SNAPSHOT = "question:biblioteca:q:00001"


@dataclass(frozen=True)
class Proposal:
    """Un archivo elegido para importar y lo que parece."""

    path: str
    name: str
    guess: L.Guess
    sha: str = ""
    error: str = ""  # no se puede importar, y por qué


@dataclass(frozen=True)
class Imported:
    added: int = 0
    paired: int = 0
    duplicates: int = 0
    failed: tuple[str, ...] = ()
    rest: tuple[Proposal, ...] = ()                         # si se para, los que no han entrado


@dataclass(frozen=True)
class Hit:
    file: L.File
    where: str  # título | página 3 | apartado 2
    snippet: str
    page: int = 0
    topic: str = ""


@dataclass(frozen=True)
class Next:
    """El próximo examen con fecha de la asignatura."""

    title: str
    day: date
    exam: str = ""
    files: tuple[L.File, ...] = field(default=())


def official_number(text: str) -> dict | None:
    """``{value, unit}`` si la solución oficial es un número con su unidad; si no, no se corrige sola."""
    from academic_core.domain.circuits.exercises.respuesta import RespuestaIlegible, lee
    try:
        r = lee(text)
    except (RespuestaIlegible, ValueError):
        return None
    unit = r.unidad.symbol if r.unidad else r.especial or ""
    return {"value": str(r.valor), "unit": unit}


def snapshot(f: L.File, q: L.Question) -> dict | None:
    """El apartado como pregunta numérica de F9, para el corrector y el cuaderno."""
    number = official_number(q.official)
    if number is None:
        return None
    spec = {"value": number["value"], "tolerance": format(abs(Decimal(number["value"])) * q.margin / 100, "f")}
    if number["unit"]:
        spec["unit"] = number["unit"]
    raw = {"question_id": SNAPSHOT, "qtype": "numeric", "statement": q.text or f"{f.label} · apartado {q.number}", "answer_spec": spec}
    return {"question_id": SNAPSHOT, "content_version": 1, "canonical_json": json.dumps(raw, ensure_ascii=False),
            "exam": f.label, "topic": q.topic, "by": f.meta.solution_by, "official": q.official}


class LibraryService:
    def __init__(self, repo, core):
        self.repo, self.core = repo, core

    # -- lectura ------------------------------------------------------------------------------
    def files(self, subject_id: str = "") -> list[L.File]:
        """Las soluciones enlazadas a un examen no salen sueltas."""
        found = self.repo.files(subject_id)
        used = {(f.subject_id, f.meta.solution) for f in found if f.meta.solution}
        return sorted((f for f in found if (f.subject_id, f.resource_id) not in used), key=lambda f: f.meta.position)

    def file(self, subject_id: str, resource_id: str) -> L.File:
        found = next((f for f in self.repo.files(subject_id) if f.resource_id == resource_id), None)
        if found is None:
            raise FormError("Ese archivo ya no está en la asignatura")
        return found

    def content(self, resource_id: str) -> bytes:
        return self.core.blobs.get_bytes(self.core.records.get(resource_id).current().content_hash)

    def pages(self, resource_id: str, kind: str = "pdf") -> list[tuple[int, str]]:
        """El texto por páginas; el de lo importado antes de la Biblioteca se saca la primera vez."""
        found = self.core.course_material.pages_of(resource_id)
        if found or kind != "pdf":
            return found
        from academic_core.pdf.engine import NativePDFBackend, PDFError
        try:
            found = list(enumerate(NativePDFBackend().extract_pages(self.content(resource_id)), 1))
        except (PDFError, Exception):  # noqa: BLE001 - PDF dañado: se guarda igual, sin texto
            return []
        self.core.course_material.set_pages(resource_id, found)
        return found

    # -- cambios ------------------------------------------------------------------------------
    def _save(self, *files: L.File) -> None:
        self.repo.save(*files)

    def change(self, subject_id: str, resource_id: str, **meta) -> None:
        f = self.file(subject_id, resource_id)
        try:
            self._save(L.with_meta(f, **meta))
        except DomainError as exc:
            raise FormError(str(exc)) from None

    def rename(self, subject_id: str, resource_id: str, title: str) -> None:
        if not title.strip():
            raise FormError("El nombre no puede quedar vacío")
        self.change(subject_id, resource_id, title=title.strip())

    def move(self, subject_id: str, resource_id: str, *, subject: str = "", tab: str = "", **meta) -> None:
        """A otra asignatura, categoría, tema… Cambiar de asignatura suelta el tema, que era de la otra."""
        f, target = self.file(subject_id, resource_id), subject or subject_id
        if target != subject_id:
            if any(x.resource_id == resource_id for x in self.repo.files(target)):
                raise FormError("Esa asignatura ya tiene este archivo")
            if f.meta.solution:
                raise FormError("Antes, desenlaza su solución")
        try:
            changed = L.with_meta(f, **meta)
        except DomainError as exc:
            raise FormError(str(exc)) from None
        if target != subject_id:
            topics = {t.stable_id for t in self.core.academic.topics_of(target)}
            changed = replace(changed, questions=tuple(replace(q, topic="") for q in f.questions))
            if changed.meta.topic not in topics:
                changed = L.with_meta(changed, topic="")
            self.core.material.move(resource_id, subject_id, target)
            self.repo.relocate(resource_id, subject_id, target)
        self._save(replace(changed, subject_id=target))
        if tab and tab != f.tab:
            self.repo.set_category(target, resource_id, L.CATEGORY[tab])

    def place(self, subject_id: str, resource_id: str, before: str) -> None:
        """Arrastrar un archivo delante de otro de su misma pestaña: toma también su tema."""
        files = self.files(subject_id)
        moved = self.file(subject_id, resource_id)
        target = next((f for f in files if f.resource_id == before), None)
        if target is None or target.tab != moved.tab or target.resource_id == resource_id:
            return
        order = L.renumber([f for f in files if f.tab == moved.tab], resource_id, before)
        by_id = {f.resource_id: f for f in files}
        self._save(*(L.with_meta(by_id[rid], position=n, **({"topic": target.meta.topic} if rid == resource_id else {}))
                     for rid, n in order.items()))

    def remove(self, subject_id: str, resource_id: str) -> None:
        """Lo quita de la asignatura. El contenido sigue en la carpeta de datos."""
        others = [L.with_meta(f, solution="") for f in self.repo.files(subject_id) if f.meta.solution == resource_id]
        self._save(*others)
        self.core.course_material.unlink(subject_id, resource_id)
        self.repo.forget(subject_id, resource_id)

    def solutions_for(self, subject_id: str, resource_id: str) -> list[L.File]:
        """Archivos que se pueden enlazar como solución."""
        return [f for f in self.files(subject_id) if f.resource_id != resource_id and f.tab == L.EXAMS and not f.meta.solution]

    def link_solution(self, subject_id: str, resource_id: str, solution: str, by: str = L.OFFICIAL) -> None:
        if solution and solution not in {f.resource_id for f in self.solutions_for(subject_id, resource_id)} | {
                self.file(subject_id, resource_id).meta.solution}:
            raise FormError("Ese archivo no puede ser la solución")
        self.change(subject_id, resource_id, solution=solution, solution_by=by)

    def add_erratum(self, subject_id: str, resource_id: str, text: str) -> None:
        if not text.strip():
            raise FormError("Escribe la errata")
        f = self.file(subject_id, resource_id)
        self._save(replace(f, errata=(*f.errata, L.Erratum(text.strip(), self.repo.clock().isoformat()))))

    def remove_erratum(self, subject_id: str, resource_id: str, index: int) -> None:
        f = self.file(subject_id, resource_id)
        self._save(replace(f, errata=tuple(e for n, e in enumerate(f.errata) if n != index)))

    # -- apartados ------------------------------------------------------------------------------
    def set_questions(self, subject_id: str, resource_id: str, questions: Iterable[L.Question]) -> None:
        questions = tuple(questions)
        numbers = [q.number.strip() for q in questions]
        if len(set(numbers)) != len(numbers):
            raise FormError("Hay dos apartados con el mismo número")
        if unknown := [q.tool for q in questions if q.tool and q.tool not in BY_ID]:
            raise FormError(f"Herramienta desconocida: {unknown[0]}")
        self._save(replace(self.file(subject_id, resource_id), questions=questions))

    def read_questions(self, resource_id: str) -> list[L.Question]:
        """Los apartados que parece tener el PDF o imagen, para revisarlos. Heurística (``domain/statement.py``) + respaldo OCR CPU."""
        from academic_core.pdf.engine import NativePDFBackend, PDFError
        raw = self.content(resource_id)
        is_image = raw[:4] in (b"\x89PNG", b"\xff\xd8\xff\xe0", b"\xff\xd8\xff\xe1", b"\xff\xd8\xff\xdb") or raw[:3] == b"\xff\xd8\xff" or (raw[:4] == b"RIFF" and raw[8:12] == b"WEBP")
        if is_image:
            pages = self._ocr_image_bytes(raw)
        else:
            try:
                pages = NativePDFBackend().extract_layout(raw)
            except PDFError:
                raise FormError("El PDF no se pudo leer: añade los apartados a mano") from None
            if not any(p.strip() for p in pages):
                # Respaldo OCR rápido en CPU (tessdata_fast) para exámenes PDF escaneados
                pages = self._ocr_pdf_pages(raw)
        if not any(p.strip() for p in pages):
            raise FormError("El PDF no tiene texto (parece escaneado): añade los apartados a mano")
        flat, out, seen = [L.words(p) for p in pages], [], set()
        for item in S.read("\f".join(pages)).items:
            if item.number in seen or item.kids or item.head:
                continue
            seen.add(item.number)
            start = L.words(item.text)[:25]
            page = item.page or next((n for n, p in enumerate(flat, 1) if start and start in p), 0)
            out.append(L.Question(item.number, item.text[:600], page=page))
        if not out:
            raise FormError("No he encontrado apartados numerados: añádelos a mano")
        return out

    @staticmethod
    def _ocr_image_bytes(raw: bytes) -> list[str]:
        """Extrae texto de una foto de examen (PNG/JPG/WEBP) en CPU vía Tesseract fast."""
        try:
            from academic_core.infrastructure import vision
            txt = vision.texto_documento(raw) or ""
            return [txt.strip()] if txt.strip() else []
        except Exception:  # noqa: BLE001
            return []

    @staticmethod
    def _ocr_pdf_pages(raw: bytes, max_pages: int = 8) -> list[str]:
        """Extrae texto de un PDF escaneado en CPU (PyMuPDF + Tesseract fast), fail-closed si falla o está vacío."""
        try:
            import fitz
            from academic_core.infrastructure import vision
        except Exception:  # noqa: BLE001
            return []
        out: list[str] = []
        try:
            with fitz.open(stream=raw, filetype="pdf") as doc:
                for page in doc[:max_pages]:
                    pix = page.get_pixmap(dpi=160, colorspace=fitz.csGRAY)
                    txt = vision.texto_documento(pix.tobytes("png")) or ""
                    out.append(txt.strip())
        except Exception:  # noqa: BLE001
            return []
        return out

    # -- intentos -------------------------------------------------------------------------------
    def grade(self, subject_id: str, resource_id: str, scores: dict[str, Decimal], minutes: int | None = None,
              seen: bool = False) -> Decimal:
        f = self.file(subject_id, resource_id)
        if not scores:
            raise FormError("Pon los puntos de algún apartado")
        try:
            total = L.total(f.questions, scores)
        except DomainError as exc:
            raise FormError(str(exc)[:1].upper() + str(exc)[1:]) from None
        self.repo.add_attempt(f, minutes, scores, total, seen)
        return total

    def answer(self, subject_id: str, resource_id: str, number: str, text: str):
        from academic_core.application import error_notebook as EN
        """Corrige una respuesta con la solución oficial del apartado y la apunta."""
        f = self.file(subject_id, resource_id)
        q = next((q for q in f.questions if q.number == number), None)
        source = snapshot(f, q) if q else None
        if source is None:
            return EN.Checked(None, "La solución oficial de este apartado no es un número: compárala tú.")
        if not text.strip():
            return EN.Checked(None, "Escribe una respuesta.")
        spec = json.loads(source["canonical_json"])["answer_spec"]
        payload = EN._read(text, spec.get("unit", ""))
        if isinstance(payload, str):
            return EN.Checked(None, payload)
        try:
            verdict = correct_answer(_question_from_snapshot(source), payload)
        except (AcademicCoreError, DomainError) as exc:
            return EN.Checked(None, f"No se ha podido corregir: {exc}")
        if verdict.is_correct is None:
            return EN.Checked(None, "El corrector no puede decidir si es correcta.")
        self.repo.add_answer(f, number, source, payload, verdict.is_correct, verdict.reason)
        if verdict.is_correct:
            return EN.Checked(True, f"Correcto (con un margen del {so.num(q.margin)} %).")
        return EN.Checked(False, "No coincide con la solución oficial. Lo tienes en el Cuaderno de errores.")

    # -- importar -------------------------------------------------------------------------------
    def _names(self) -> list[L.SubjectName]:
        return [L.SubjectName(s.stable_id, s.name, s.code, s.acronym) for s in self.core.academic.all_subjects()]

    @staticmethod
    def files_in(folder: str | Path) -> list[Path]:
        """Los de la carpeta y sus subcarpetas, sin los ocultos."""
        root = Path(folder)
        found = sorted(p for p in root.rglob("*") if p.is_file() and not any(x.startswith(".") for x in p.relative_to(root).parts))
        if len(found) > MAX_FILES:
            raise FormError(f"La carpeta tiene {len(found)} archivos; el máximo de una vez es {MAX_FILES}")
        return found

    def propose(self, paths: Iterable[str | Path], subject_id: str = "", tell=None) -> list[Proposal]:
        """Lee cada archivo y propone dónde va. No guarda nada. ``tell(hechos, de cuántos)`` antes de cada uno; si devuelve
        False, se queda con los ya leídos."""
        subjects, paths, out = self._names(), list(paths), []
        for p in paths:
            if tell is not None and not tell(len(out), len(paths)):
                break
            out.append(self._propose(Path(p), subjects, subject_id))
        return out

    def _propose(self, path: Path, subjects: list[L.SubjectName], subject_id: str) -> Proposal:
        from academic_core.resources.adapters import adapter_for, detect_kind
        try:
            if path.stat().st_size > self.core.ingest.max_bytes:
                return Proposal(str(path), path.name, L.Guess(), error=f"pasa de {self.core.ingest.max_bytes // 1024 ** 2} MB")
            raw = path.read_bytes()
        except OSError:
            return Proposal(str(path), path.name, L.Guess(), error="no se pudo leer")
        try:
            kind = detect_kind(path.name, raw[:8])
            if kind == "zip":
                check_zip(raw)
        except UnsupportedType:
            if path.suffix.lower() == ".zip":
                return Proposal(str(path), path.name, L.Guess(), error=".zip dañado o no seguro")
            return Proposal(str(path), path.name, L.Guess(), error="tipo de archivo no admitido")
        try:
            if kind == "pdf":
                from academic_core.pdf.engine import NativePDFBackend
                text = NativePDFBackend().extract_text(raw, list(range(HEAD_PAGES)))
            else:
                text = adapter_for(kind, path.name).extract(raw, path.name).text or ""
        except Exception:  # noqa: BLE001 - sin texto se clasifica solo por el nombre
            text = ""
        return Proposal(str(path), path.name, L.classify(path.name, text, subjects, subject_id), hashlib.sha256(raw).hexdigest())

    def _known(self, sha: str, subject_id: str) -> bool:
        ids = {rid for rid, _version in self.core.records.find_by_hash(sha)}
        return any(f.resource_id in ids for f in self.repo.files(subject_id))

    def status(self, proposals: list[Proposal]) -> list[str]:
        """Qué pasará con cada uno: new | duplicate | paired | pending."""
        out, seen = [], set()
        for p in proposals:
            g = p.guess
            if p.error or not g.subject_id or not g.category:
                out.append(PENDING)
            elif (p.sha, g.subject_id) in seen or self._known(p.sha, g.subject_id):
                out.append(DUPLICATE)
            else:
                partner = any(q is not p and not q.error and q.guess.subject_id == g.subject_id
                              and q.guess.meta.answers != g.meta.answers and L.same_exam(q.guess.meta, g.meta) for q in proposals)
                out.append(PAIRED if g.meta.answers and (partner or self._statement_of(g)) else NEW)
            seen.add((p.sha, g.subject_id))
        return out

    def _statement_of(self, g: L.Guess) -> L.File | None:
        return next((f for f in self.repo.files(g.subject_id) if not f.meta.answers and not f.meta.solution
                     and L.same_exam(f.meta, g.meta)), None)

    def _answers_of(self, g: L.Guess) -> L.File | None:
        return next((f for f in self.files(g.subject_id) if f.meta.answers and L.same_exam(f.meta, g.meta)), None)

    def take(self, proposals: list[Proposal], tell=None) -> Imported:
        """Importa los que tienen asignatura y categoría, los enunciados antes que sus soluciones. ``tell``, como en ``propose``."""
        states = self.status(proposals)
        ready = [p for p, s in zip(proposals, states) if s in (NEW, PAIRED)]
        added = paired = 0
        failed = []
        ready.sort(key=lambda p: p.guess.meta.answers)
        for k, p in enumerate(ready):
            if tell is not None and not tell(k, len(ready)):
                return Imported(added, paired, states.count(DUPLICATE), tuple(failed), tuple(ready[k:]))
            try:
                paired += self._take(p)
                added += 1
            except (AcademicCoreError, DomainError, OSError, ValueError) as exc:
                failed.append(f"{p.name}: {exc}")
        return Imported(added, paired, states.count(DUPLICATE), tuple(failed))

    def _take(self, p: Proposal) -> bool:
        g, sid = p.guess, p.guess.subject_id
        report = self.core.ingest.import_file(p.path, subject_id=sid)
        rid = report.stable_id
        if any(f.resource_id == rid for f in self.repo.files(sid)):  # versión nueva del mismo archivo
            if report.outcome == "new_version":
                self.core.course_material.set_pages(rid, [])
                self.pages(rid, report.kind)
            return False
        self.core.material.link(sid, rid, category=g.category, filename=p.name)
        self.pages(rid, report.kind)
        topics = so.topics(self.core, sid)
        meta = replace(g.meta, topic=g.meta.topic or (topics[g.topic - 1]["id"] if 0 < g.topic <= len(topics) else ""),
                       position=1 + max((f.meta.position for f in self.repo.files(sid)), default=0))
        partner = self._statement_of(g) if meta.answers else self._answers_of(g)
        mine = replace(self.file(sid, rid), meta=meta)
        self._save(mine)
        if partner is not None:  # la solución queda enlazada al enunciado, llegue antes o después
            self._save(L.with_meta(partner, solution=rid) if meta.answers else L.with_meta(mine, solution=partner.resource_id))
        return partner is not None

    # -- buscar -----------------------------------------------------------------------------------
    def search(self, query: str, subject_id: str = "", limit: int = 30) -> list[Hit]:
        """En los nombres, en los apartados y dentro de los documentos, por página."""
        q = L.fold(query.strip())
        if len(q) < 2:
            return []
        files = self.files(subject_id)
        out = [Hit(f, "nombre", f.label) for f in files if q in L.fold(f"{f.label} {f.filename}")]
        for f in files:
            out += [Hit(f, f"apartado {x.number}", _around(x.text, q), x.page, x.topic) for x in f.questions if q in L.fold(x.text)]
        inside = {d["stable_id"]: d["snippet"] for d in self.core.fts.search(query, subject=subject_id, limit=200)}
        stored = self.core.course_material.search_context([f.resource_id for f in files] + [f.meta.solution for f in files if f.meta.solution])
        for f in files:
            for rid, part in ((f.resource_id, ""), (f.meta.solution, "solución · ")):
                if not rid:
                    continue
                pages = stored[rid][1] or (self.pages(rid, "pdf" if part else f.kind) if rid in inside else [])
                hits = [Hit(f, f"{part}página {n}", _around(text, q), 0 if part else n) for n, text in pages
                        if q in L.fold(" ".join(text.split()))]
                out += hits[:HITS_PER_FILE] or ([Hit(f, f"{part}dentro del texto", inside[rid])] if rid in inside else [])
        return out[:limit]

    # -- preparar examen ---------------------------------------------------------------------------
    def next_exam(self, subject_id: str, today: date) -> Next | None:
        coming = [a for a in so.activities(self.core, subject_id) if a.family == "examen" and a.pending and a.day and a.day >= today]
        if not coming:
            return None
        a = min(coming, key=lambda a: a.day)
        exam = L._kind(L.words(a.title))[1] or L._kind(L.words(a.label))[1]
        mine = [f for f in self.files(subject_id) if f.tab == L.EXAMS and not f.meta.old and (not exam or f.meta.exam == exam)
                and not f.meta.answers]
        # sin hacer antes; entre esos, con solución antes; después, el más reciente
        mine.sort(key=lambda f: f.meta.year, reverse=True)
        mine.sort(key=lambda f: (f.mark is not None, not f.meta.solution))
        return Next(a.title, a.day, exam, tuple(mine))

    # -- anotaciones sobre PDF ---------------------------------------------------------------------
    def annotations(self, resource_id: str, page: int = 0) -> list[dict]:
        """Anotaciones guardadas sobre un PDF (todas o las de una página concreta)."""
        raw = self.core.personal.setting(f"library.annotations.{resource_id}", "[]")
        try:
            items = json.loads(raw)
        except json.JSONDecodeError:
            items = []
        if not isinstance(items, list):
            return []
        return [a for a in items if not page or int(a.get("page", 0)) == page]

    def add_annotation(self, resource_id: str, page: int, text: str) -> dict:
        """Añade una nota en la página ``page`` (>= 1) del PDF ``resource_id``."""
        clean = str(text or "").strip()
        if page < 1:
            raise FormError("La página de la anotación debe ser al menos 1")
        if not clean:
            raise FormError("Escribe la nota antes de guardarla")
        items = self.annotations(resource_id)
        ann_id = hashlib.sha256(f"{resource_id}|{page}|{clean}|{len(items)}".encode("utf-8")).hexdigest()[:12]
        entry = {"id": ann_id, "page": int(page), "text": clean}
        items.append(entry)
        self.core.personal.set_setting(f"library.annotations.{resource_id}", json.dumps(items, ensure_ascii=False))
        return entry

    def delete_annotation(self, resource_id: str, ann_id: str) -> bool:
        items = self.annotations(resource_id)
        kept = [a for a in items if a.get("id") != ann_id]
        if len(kept) == len(items):
            return False
        self.core.personal.set_setting(f"library.annotations.{resource_id}", json.dumps(kept, ensure_ascii=False))
        return True

    # -- llevar un apartado al laboratorio ---------------------------------------------------------
    @staticmethod
    def route_part_to_lab(text: str) -> dict:
        """Detecta qué laboratorio entiende el enunciado/datos de un apartado y devuelve su ruta y acción."""
        clean = " ".join(str(text or "").split())
        if not clean:
            return {}
        from academic_core.application.physics_networks import is_circuit
        from academic_core.application import physics_detect as PD
        from academic_core.application import math_detect as MD

        if is_circuit(clean):
            return {"lab": "Circuitos", "route": "engineering/circuits", "action": f"say|{clean}", "text": clean}
        if PD.detect(clean):
            return {"lab": "Física", "route": "learn/physics", "action": f"say|{clean}", "text": clean}
        if MD.detect(clean):
            return {"lab": "Matemáticas", "route": "learn/math", "action": f"say|{clean}", "text": clean}
        try:
            from academic_core.application.statement_labs import tell_lab

            told = tell_lab(clean)
            if told:
                return {"lab": told.get("lab", "Laboratorio"), "route": told.get("route", "labs"), "action": told.get("action", ""), "text": clean}
        except Exception:  # noqa: BLE001
            pass
        return {}


def _around(text: str, q: str, span: int = 60) -> str:
    """El trozo con lo buscado entre «» (``fold`` conserva las posiciones en el alfabeto latino)."""
    flat = " ".join(text.split())
    at = L.fold(flat).find(q)
    if at < 0 or len(L.fold(flat)) != len(flat):
        return flat[:2 * span]
    end = at + len(q)
    return ("…" if at > span else "") + flat[max(0, at - span):at] + "»" + flat[at:end] + "«" + flat[end:end + span] + ("…" if end + span < len(flat) else "")
