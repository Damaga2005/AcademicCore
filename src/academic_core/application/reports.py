# SPDX-License-Identifier: MIT
"""UI-15: el informe de cada proyecto, sus diseños y lo que pide el enunciado (NX-7, NX-11, NX-12).

El contenido sale del proyecto (secciones propias, archivos, tareas y lista de entrega) y del informe del
motor del circuito que se elija. Aquí no se pinta nada: ``document`` devuelve bloques ya numerados.
"""

from __future__ import annotations

import io
import json
import re
import secrets
from dataclasses import asdict, replace
from datetime import date, timedelta
from pathlib import Path

from academic_core.application import circuit_notebook, compare_table, forms
from academic_core.application.forms import FormError
from academic_core.application.search import norm
from academic_core.domain import reports as R
from academic_core.domain import statement as S
from academic_core.domain.projects import ProjectTask
from academic_core.domain.report_document import Source, build

SETTING_DESIGNS = "reports.designs"
MAX_CODE = 200_000   # caracteres de un archivo de código dentro del informe
MAX_IMPORT = 1_000_000
VARIANTS = ("ngspice", "ltspice", "pspice")
OPTIONS = {"scheme": "Esquema", "method": "Método", "conventions": "Convenciones", "stamps": "Sellos"}
ADDABLE = {"eng": "Informe del motor", "evid": "Evidencias", "ob": "Cuestiones abiertas", "bib": "Bibliografía"}


def _id() -> str:
    return secrets.token_hex(5)


class ReportService:
    def __init__(self, projects):
        self.projects = projects
        self._engine: dict = {}  # informes del motor ya calculados

    def forget(self) -> None:
        """Al entrar en la pantalla: los circuitos pueden haber cambiado."""
        self._engine.clear()

    # -- leer y guardar ------------------------------------------------------------------------
    def get(self, project_id: str, today: date) -> R.Report:
        saved = self.projects.repo.report(project_id)
        return R.Report.from_json(saved) if saved else self._default(project_id, today)

    def save(self, project_id: str, report: R.Report) -> None:
        self.projects.repo.save_report(project_id, report.to_json())

    def _default(self, project_id: str, today: date) -> R.Report:
        p, d = self.projects.get(project_id), self.projects.details(project_id)
        subject, year, degree = self._course(p.subject_id)
        s = self.projects.settings
        designs = self.designs()
        design = designs.get(s.get("design")) or R.DESIGNS["lliurament"]
        lang = s.get("lang") or design.lang
        circuits = self.circuits(project_id)
        title, _dot, sub = p.title.partition(" · ")
        text = R.TEXTS[lang]
        group = s.get("group")
        top = (subject, s.get("course"), year, s.get("degree") or degree, s.get("school"))
        sections = [R.Section("cus", _id(), text["goal"], parts=[R.Part("p", _id(), p.description)])]
        if circuits:
            sections.append(R.Section("eng", _id()))
        return R.Report(
            design.id, dict(design.style), lang, circuit=list(circuits[0]) if circuits else [],
            meta={"title": title, "sub": sub, "top": " · ".join(x for x in top if x), "itl": "",
                  "phase": "", "authors": ", ".join(d.members) or s.get("name"), "group": group, "version": "v1.0",
                  "date": R.long_date(today, lang) if s.get("auto_date") else "", "rev": "",
                  "header": " · ".join(x for x in (p.title, subject, f"{text['grup']} {group}" if group else "") if x), "footTitle": ""},
            sections=[*sections, R.Section("ob", _id()), R.Section("bib", _id())], cover=s.get("cover"), toc=s.get("toc"))

    def _course(self, subject_id: str) -> tuple[str, str, str]:
        academic = self.projects.academic
        subject = academic.get_subject(subject_id)
        if subject is None:
            return "", "", ""
        term = next((t for t in academic.all_terms() if t.stable_id == subject.term_id), None)
        for uni in academic.list_universities() if term else ():
            for degree in academic.degrees_of(uni.stable_id):
                for year in academic.years_of(degree.stable_id):
                    if year.stable_id == term.academic_year_id:
                        return subject.name, year.label, degree.name
        return subject.name, "", ""

    # -- lo del proyecto -------------------------------------------------------------------------
    def circuits(self, project_id: str) -> list[tuple[str, str, str]]:
        """``[(laboratorio, proyecto, nombre)]``"""
        s = self.projects
        return [(lab, name, c) for lab, name in s.labs_of(project_id) for c in s.names(lab, name)]

    def source(self, project_id: str, report: R.Report) -> Source:
        s = self.projects
        files = s.files(project_id)
        wanted = {p.file for sec in report.sections if sec.on for p in sec.parts if p.kind == "code"}
        out = Source(files, s.tasks(project_id), s.details(project_id).checklist, {
            f.id: s.content(f)[:MAX_CODE * 4].decode("utf-8", "replace")[:MAX_CODE]
            for f in files if f.id in wanted and f.kind in ("code", "data")})
        chosen = tuple(report.circuit)
        if any(sec.on and sec.kind == "eng" for sec in report.sections) and chosen in self.circuits(project_id):
            out.engine, out.circuit_name = self._engine_document(chosen, report.engine), chosen[2]
        return out

    def _engine_document(self, circuit: tuple[str, str, str], options: dict):
        lab, project, name = circuit
        flags = tuple(bool(options.get(k)) for k in ("method", "conventions", "stamps"))
        key = (circuit, flags)
        if key not in self._engine:
            if lab == "circuits":
                doc = self.projects.engineering.documento_practica(
                    project, name, metodo=flags[0], convenciones=flags[1], sellos=flags[2])
                # el circuito no tiene enunciado: el motor pone «…» en su lugar
                doc = replace(doc, children=tuple(c for c in doc.children if c.attrs.get("title") != "Enunciado"))
            else:
                from academic_core.application.digital_informe import informe
                from academic_core.documents.html_parser import parse_html
                doc = parse_html(informe(self.projects.digital.abre(project, name), "html"))
            self._engine[key] = doc
        return self._engine[key]

    def document(self, project_id: str, report: R.Report) -> tuple[list, list]:
        return build(report, self.source(project_id, report))

    def file_name(self, project_id: str, report: R.Report) -> str:
        short = self.projects.details(project_id).short or self.projects.get(project_id).title
        return R.file_name(report, short)

    # -- diseños ---------------------------------------------------------------------------------
    def designs(self) -> dict[str, R.Design]:
        saved = json.loads(self.projects.personal.setting(SETTING_DESIGNS) or "[]")
        own = [R.Design(**{**d, "style": R.clean_style(d["style"])[0], "own": True}) for d in saved]
        return {**R.DESIGNS, **{d.id: d for d in own}}

    def _save_own(self, designs: dict[str, R.Design]) -> None:
        self.projects.personal.set_setting(SETTING_DESIGNS, json.dumps(
            [asdict(d) for d in designs.values() if d.own], ensure_ascii=False))

    def use_design(self, report: R.Report, design_id: str) -> None:
        design = self.designs().get(design_id)
        if design is None:
            raise FormError("Ese diseño ya no existe")
        report.design, report.style = design.id, dict(design.style)
        self.set_lang(report, design.lang)

    def changed_style(self, report: R.Report) -> bool:
        """¿Tiene cambios que no están en su diseño?"""
        design = self.designs().get(report.design)
        return design is None or design.style != report.style

    def set_style(self, report: R.Report, **values) -> None:
        try:
            report.style.update({k: R.style_value(k, v) for k, v in values.items()})
        except ValueError as exc:
            raise FormError(str(exc)) from None

    @staticmethod
    def set_lang(report: R.Report, lang: str) -> None:
        """Traduce los títulos de siempre; lo escrito por el alumno se queda como está."""
        if lang not in R.LANGS or lang == report.lang:
            return
        report.lang = lang
        for s in report.sections:
            pair = next((x for x in R.SWAPS if s.title in x), None)
            if s.kind == "cus" and pair:
                s.title = pair[lang == "es"]

    def save_design(self, report: R.Report, name: str, origin: str = "", note: str = "") -> str:
        name = forms.text(name, "el nombre del diseño")[:40]
        designs = self.designs()
        if any(norm(d.name) == norm(name) for d in designs.values()):
            raise FormError("Ya hay un diseño con ese nombre")
        base = designs.get(report.design)
        new = R.Design("u" + _id(), name, origin or f"A partir de «{base.name}»" if base else origin or "Diseño propio",
                       report.lang, note or "Diseño tuyo. Se guarda en este equipo; expórtalo para llevarlo a otro.",
                       dict(report.style), own=True)
        self._save_own({**designs, new.id: new})
        report.design = new.id
        return new.id

    def delete_design(self, design_id: str) -> None:
        """Los informes que lo usan conservan sus valores."""
        self._save_own({k: d for k, d in self.designs().items() if k != design_id})

    def export_design(self, report: R.Report, path: str | Path) -> None:
        design = self.designs().get(report.design)
        self._write(path, R.design_json(design.name if design else "Diseño", report.lang, report.style).encode())

    def import_design(self, report: R.Report, path: str | Path) -> list[str]:
        """Lo añade y lo pone en el informe. Devuelve los valores que venían mal y se han dejado como en la base."""
        path = Path(path)
        try:
            with open(path, "rb") as f:
                text = f.read(MAX_IMPORT + 1).decode("utf-8-sig")
            name, lang, style, bad = R.read_design(text)
        except (OSError, UnicodeDecodeError):
            raise FormError(f"{path.name}: no se pudo leer") from None
        except ValueError as exc:
            raise FormError(f"{path.name}: {exc}") from None
        taken, base, n = {norm(d.name) for d in self.designs().values()}, name, 2
        while norm(name) in taken:
            name, n = f"{base[:34]} ({n})", n + 1
        self.set_lang(report, lang)
        report.style = style
        self.save_design(report, name, f"Importado de {path.name}", "Diseño importado.")
        return bad

    @staticmethod
    def _write(path: str | Path, data: bytes) -> None:
        from academic_core.application.circuits_archivos import escribe_fichero
        escribe_fichero(path, data, sobrescribir=True)  # el diálogo ya lo preguntó

    # -- contenido ---------------------------------------------------------------------------------
    @staticmethod
    def move(rows: list, index: int, step: int) -> int:
        to = index + step
        if 0 <= index < len(rows) and 0 <= to < len(rows):
            rows.insert(to, rows.pop(index))
            return to
        return index

    @staticmethod
    def _before_engine(report: R.Report) -> int:
        return next((i for i, s in enumerate(report.sections) if s.kind != "cus"), len(report.sections))

    def add_section(self, report: R.Report, kind: str = "cus") -> int:
        if kind != "cus":
            if any(s.kind == kind for s in report.sections):
                raise FormError("Esa sección ya está")
            report.sections.append(R.Section(kind, _id()))
            return len(report.sections) - 1
        # detrás del motor, delante de evidencias, cuestiones y bibliografía
        at = next((i for i, s in enumerate(report.sections) if s.kind in ("evid", "ob", "bib")), len(report.sections))
        report.sections.insert(at, R.Section("cus", _id(), R.TEXTS[report.lang]["new"], parts=[R.Part("p", _id())]))
        return at

    def add_part(self, project_id: str, report: R.Report, index: int, kind: str) -> None:
        part = R.Part(kind, _id())
        if kind in ("fig", "code"):
            wanted = ("img",) if kind == "fig" else ("code", "data")
            part.file = next((f.id for f in self.projects.files(project_id) if f.kind in wanted), 0)
            if not part.file:
                raise FormError("Sube primero " + ("una imagen" if kind == "fig" else "un fichero de código o datos")
                                + " a los archivos del proyecto")
        elif kind == "tbl":
            part.head, part.rows = [["", ""], ["", ""]], ["", ""]
        report.sections[index].parts.append(part)

    # -- teoría, simulación y medida -------------------------------------------------------------------
    def lab_files(self, project_id: str) -> list:
        """Los archivos del proyecto que son una sesión del Laboratorio virtual."""
        mark = circuit_notebook.FORMAT.encode()
        return [f for f in self.projects.files(project_id) if f.name.lower().endswith(".json") and mark in self.projects.content(f)[:400]]

    def lab_rows(self, project_id: str, file_id: int) -> list[compare_table.Row]:
        f = self.projects.file(project_id, file_id)
        try:
            entries = circuit_notebook.loads(self.projects.content(f).decode("utf-8-sig"))[3]
        except (ValueError, TypeError, KeyError) as exc:
            raise FormError(f"No se ha podido leer «{f.name}»: {exc}") from None
        return compare_table.of_session(entries)

    def compare(self, report: R.Report, index: int, part_id: str, rows: list[compare_table.Row]) -> tuple[int, int]:
        """Una tabla nueva con esas filas o, si se da la de antes, puesta al día: ``(nuevas, actualizadas)``."""
        if not rows:
            raise FormError("Marca al menos una magnitud")
        parts = report.sections[index].parts
        part = next((p for p in parts if p.id == part_id), None)
        if part is None:
            part = R.Part("tbl", _id())
            parts.append(part)
        elif not compare_table.intact(part):
            raise FormError("A esa tabla le faltan columnas: añade una nueva")
        return compare_table.fill(part, rows, report.lang)

    def use_file(self, project_id: str, report: R.Report, file_id: int) -> str:
        """Pone el archivo en el informe: en la primera figura pendiente que lo pida; si no, en una sección propia.
        Devuelve dónde."""
        f = self.projects.file(project_id, file_id)
        if f.kind == "img":
            for s in report.sections:
                for p in s.parts:
                    if p.kind == "fig" and p.need and not p.file and p.origin and p.origin in f.tags:
                        p.file = f.id
                        return s.title
        elif f.kind not in ("code", "data"):
            raise FormError("Al informe solo van imágenes, código y datos")
        own = [s for s in report.sections if s.kind == "cus"]
        section = own[-1] if own else report.sections[self.add_section(report)]
        section.parts.append(R.Part("fig" if f.kind == "img" else "code", _id(), file=f.id, caption=f.caption))
        return section.title

    def fill_box(self, project_id: str, report: R.Report) -> None:
        """El recuadro de la portada, con las tareas y la lista de entrega."""
        tasks, text = self.projects.tasks(project_id), R.TEXTS[report.lang]
        done = [t.title for t in tasks if t.state == "done"]
        left = [t.title for t in tasks if t.state != "done"]
        left += [c.text for c in self.projects.details(project_id).checklist if not c.done]
        report.box = " ".join(f"{text[key]}: {'; '.join(rows)}." for key, rows in (("done", done), ("pend", left)) if rows)

    # -- lo que piden --------------------------------------------------------------------------------
    def read_statement(self, project_id: str, report: R.Report, file_id: int) -> S.Reading:
        from academic_core.pdf.engine import NativePDFBackend, PDFError
        f = self.projects.file(project_id, file_id)
        try:
            # por posición en la página: así las columnas y los renglones salen como se ven
            pages = NativePDFBackend().extract_layout(self.projects.content(f))
        except PDFError:
            raise FormError(f"{f.name}: no se pudo leer. Prueba «Pegar texto»") from None
        if not any(p.strip() for p in pages):
            raise FormError(f"{f.name}: no tiene texto (parece escaneado). Prueba «Pegar texto»")
        return self.set_statement(report, f.name, "\f".join(pages), f.id)

    def add_statement(self, project_id: str, report: R.Report, path: str | Path) -> S.Reading:
        """Un PDF de fuera: se guarda en los archivos del proyecto y se lee."""
        path = Path(path)
        if path.suffix.lower() != ".pdf":
            raise FormError(f"{path.name}: el enunciado tiene que ser un PDF. Si no lo es, usa «Pegar texto»")
        before = {f.id for f in self.projects.files(project_id)}
        try:
            file_id = self.projects.add_file(project_id, path)
        except FormError:  # quizá ya estaba
            from hashlib import sha256
            sha = sha256(path.read_bytes()).hexdigest() if path.is_file() else ""
            file_id = next((f.id for f in self.projects.files(project_id) if f.sha == sha), 0)
            if not file_id:
                raise
        if file_id not in before:
            self.projects.edit_file(project_id, file_id, caption="Enunciado", tags=("enunciado",))
        return self.read_statement(project_id, report, file_id)

    def set_statement(self, report: R.Report, source: str, text: str, file_id: int = 0) -> S.Reading:
        reading = S.read(text)
        if not reading.items:
            raise FormError("No he encontrado apartados numerados (1, 1.1, a)…) ni preguntas etiquetadas (C1), P2.1)…). "
                            "Revisa el texto o monta las secciones a mano")
        report.statement = R.Statement(source, reading, file_id)
        return reading

    def drop_statement(self, report: R.Report) -> None:
        """Las secciones creadas se quedan."""
        report.statement, report.like_statement = None, False

    def _files_of(self, project_id: str) -> tuple[set[int], set[int]]:
        files = self.projects.files(project_id)
        return ({f.id for f in files if f.kind == "img"}, {f.id for f in files if f.kind in ("code", "data")})

    def coverage(self, project_id: str, report: R.Report) -> list[tuple[S.Item, str, str]]:
        """``[(apartado, estado, por qué)]``"""
        images, texts = self._files_of(project_id)
        return [(i, *R.coverage(report, i, images, texts)) for i in report.statement.reading.items]

    def link(self, report: R.Report, item_id: str, section_id: str, part_id: str = "") -> None:
        report.statement.links[item_id] = [section_id, part_id]

    def build_from_statement(self, project_id: str, report: R.Report) -> tuple[int, int, int]:
        """Añade lo que no esté enlazado; no borra nada. ``(secciones, subapartados, puntos en la lista de entrega)``"""
        st = report.statement
        reading, first = st.reading, not any(s.from_statement for s in report.sections)
        sections = parts = 0
        for item in reading.top():
            link = st.links.get(item.id)
            section = report.section(link[0]) if link else None
            if section is None:
                section = R.Section("cus", _id(), S.short_title(item), origin=item.number, from_statement=True)
                report.sections.insert(self._before_engine(report), section)
                st.links[item.id] = [section.id, ""]
                sections += 1
                if not item.kids:
                    section.parts.append(R.Part("p", _id(), ask=item.text))
            for kid in reading.children(item):
                if kid.id in st.links and report.block(st.links[kid.id]) is not None:
                    continue
                head = R.Part("h2", _id(), S.short_title(kid), origin=kid.number)
                section.parts += [head, R.Part("p", _id(), ask=kid.text, refs=list(kid.refs),
                                               equations=list(kid.equations)), *self._asked_parts(kid, reading.mode)]
                st.links[kid.id] = [section.id, head.id]
                parts += 1
                for deep in reading.children(kid):
                    section.parts.append(R.Part("p", _id(), ask=f"{deep.number}) {deep.text}"))
                    st.links[deep.id] = [section.id, head.id]
        checks = self._checks(project_id, reading)
        if reading.mode == "etiquetas":
            self._tasks(project_id, report)
        if any("bibliograf" in S.fold(x) for x in reading.include) and not any(s.kind == "bib" for s in report.sections):
            report.sections.append(R.Section("bib", _id()))
        if first:
            report.like_statement = True
        return sections, parts, checks

    @staticmethod
    def _asked_parts(item: S.Item, mode: str) -> list[R.Part]:
        """Con preguntas etiquetadas: la tabla vacía y los huecos de las figuras que piden."""
        out = []
        if mode != "etiquetas":
            return out
        if "tabla" in item.kinds:
            t = item.table or {"head": [["", ""], ["", ""]], "rows": ["", ""], "ok": "none"}
            out.append(R.Part("tbl", _id(), origin=item.number, head=[list(h) for h in t["head"]], rows=list(t["rows"]),
                              read=t["ok"], caption=f"Medidas de {item.number}" if item.table else f"Tabla de {item.number}"))
        if "figura" in item.kinds:
            out.append(R.Part("fig", _id(), origin=item.number, need="gráfica", caption=S.plot_caption(item)))
        if "foto" in item.kinds:
            video = R.is_video(item)
            out.append(R.Part("fig", _id(), origin=item.number, need="vídeo" if video else "foto",
                              caption=f"{'Fotograma' if video else 'Foto'} del montaje · {item.number}"))
        return out

    def _checks(self, project_id: str, reading: S.Reading) -> int:
        """Las condiciones de entrega, a la lista de entrega del proyecto."""
        new = []
        if reading.format:
            new.append(f"Un único {reading.format}" + (f" con el nombre {reading.file}" if reading.file else ""))
        if reading.max_pages:
            new.append(f"Máximo {reading.max_pages} páginas")
        if reading.due:
            new.append(f"Entregar antes del {reading.due}" + (f" en {reading.where}" if reading.where else ""))
        new += [f"Incluir: {x}" for x in reading.include]
        for group in reading.top():
            if span := self.span(reading, group):
                if "antes de la sesión" in group.tags:
                    session = next((t for t in group.tags if t.startswith("sesión")), "sesión")
                    new.append(f"Estudio previo {span} hecho antes de la {session}")
                if "opcional" in group.tags:
                    new.append(f"Decidir si se hace la parte opcional ({span})")
        new += [f"{i.number} se puede terminar en casa: traer los datos medidos" for i in reading.items if i.home]
        have = {norm(c.text) for c in self.projects.details(project_id).checklist}
        new = [x for x in dict.fromkeys(new) if norm(x) not in have]
        for x in new:
            self.projects.add_check(project_id, x)
        return len(new)

    @staticmethod
    def span(reading: S.Reading, group: S.Item) -> str:
        numbers = [k.number for k in reading.children(group)]
        return f"{numbers[0]}–{numbers[-1]}" if len(numbers) > 1 else "".join(numbers)

    # -- preparar la sesión --------------------------------------------------------------------------
    def sessions(self, reading: S.Reading) -> list[str]:
        return list(dict.fromkeys(S.session_of(reading, g) for g in reading.top()))

    def set_session(self, project_id: str, report: R.Report, session: str, day: str, today: date) -> None:
        """Pone fecha a sus tareas: el estudio previo, el día antes; fotos y vídeos, el mismo día."""
        when = forms.day(day, today) if day.strip() else None
        report.statement.sessions[session] = when.isoformat() if when else ""
        self._tasks(project_id, report)

    def _tasks(self, project_id: str, report: R.Report) -> None:
        st, have = report.statement, {t.id for t in self.projects.tasks(project_id)}
        for group in st.reading.top():
            session = S.session_of(st.reading, group)
            wanted = []
            if "antes de la sesión" in group.tags and (span := self.span(st.reading, group)):
                wanted.append((f"prev:{group.id}", f"Estudio previo {span}", -1))
            wanted += [(f"foto:{k.id}", f"{'Grabar vídeo' if R.is_video(k) else 'Hacer foto'} del montaje ({k.number})", 0)
                       for k in st.reading.children(group) if "foto" in k.kinds]
            for key, title, offset in wanted:
                raw = st.sessions.get(session)
                day = date.fromisoformat(raw) + timedelta(days=offset) if raw else None
                if key not in st.tasks:
                    st.tasks[key] = [self.projects.repo.add_task(ProjectTask(
                        0, project_id, title, "todo", "alta", day)), session, offset]
                elif st.tasks[key][0] in have:  # borrada por el alumno: no se vuelve a crear
                    self.projects.change_task(st.tasks[key][0], day=day)

    # -- hoja de medidas -------------------------------------------------------------------------------
    @staticmethod
    def tables(report: R.Report) -> list[R.Part]:
        return [p for s in report.sections for p in s.parts if p.kind == "tbl"]

    def save_measures(self, report: R.Report, path: str | Path) -> None:
        """Las tablas del informe en un CSV con «;», que es lo que abre Excel en español."""
        import csv

        from academic_core.domain.circuits.circuits.sim_csv import celda_segura
        out = io.StringIO()
        write = csv.writer(out, delimiter=";", lineterminator="\r\n")

        def row(*cells):
            # un número negativo no es una fórmula: se deja tal cual para que Excel lo lea
            write.writerow([c if re.fullmatch(r"[-+]?[\d.,]+", c) else celda_segura(c) for c in map(str, cells)])
        for t in self.tables(report):
            row(t.caption or t.origin)
            row(*(name + (f" ({unit})" if unit else "") for name, unit in t.head))
            for r, first in enumerate(t.rows):
                row(first, *(t.cells.get(f"{r},{c}", "") for c in range(1, len(t.head))))
            write.writerow([])
        self._write(path, ("\ufeff" + out.getvalue()).encode())

    # -- netlist y materiales --------------------------------------------------------------------------
    def netlist(self, circuit: tuple[str, str, str], variant: str) -> tuple[str, list[str]]:
        """``(texto, avisos)``: lo que el netlist no reproduce va también dentro del propio texto."""
        text = self.projects.engineering.spice_netlist(circuit[1], circuit[2], variant)
        return text, [x[len("* AVISO: "):] for x in text.split("\n") if x.startswith("* AVISO: ")]

    def materials(self, circuit: tuple[str, str, str]) -> list:
        return self.projects.engineering.bom(circuit[1], circuit[2])

    def save_netlist(self, circuit: tuple[str, str, str], variant: str, path: str | Path) -> None:
        self._write(path, self.netlist(circuit, variant)[0].encode())

    def save_materials(self, circuit: tuple[str, str, str], path: str | Path) -> None:
        self._write(path, self.projects.engineering.bom_csv(circuit[1], circuit[2]).encode("utf-8-sig"))
