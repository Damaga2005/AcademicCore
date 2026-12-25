# SPDX-License-Identifier: MIT
"""NX-6: «Al documento». Recoge lo que enseña una pantalla de laboratorio y lo escribe en un documento propio.

Cada pantalla tiene aquí su función, que solo copia los textos que ya se ven: ninguna cuenta se repite."""

from __future__ import annotations

from collections.abc import Callable

from PySide6.QtCore import Property, QObject, Signal, Slot

from academic_core.application import circuit_tools, logic_calcs, math_catalog, math_entry
from academic_core.application import physics_data as X
from academic_core.application import physics_desk as P
from academic_core.application.forms import FormError
from academic_core.application.lab_note import LabNote, Step, Table
from academic_core.application.math_text import pretty
from academic_core.errors import to_ui_error

from . import qml_notes_benches as benches
from . import qml_notes_circuits as circuits
from . import qml_notes_clocks as clocks
from . import qml_notes_faults as faults
from . import qml_notes_gates as gates
from . import qml_notes_lab as lab
from . import qml_notes_logic as logic
from . import qml_notes_machines as machines
from . import qml_notes_processors as processors
from . import qml_notes_recall as recall
from . import qml_notes_signals as signals
from .note_parts import LEVEL, ORBIT, pictures_of, table, tiles

# -- una por pantalla: el resultado, o nada si no hay --------------------------------------------------------------------
def _tool(b, _data) -> LabNote | None:
    v, r = b.view, b.result
    if not v["ready"] or r["error"]:
        return None
    logic = "headline" in r
    given = logic_calcs.given(v["tool"], b._written()) if logic else circuit_tools.given(v["tool"], b._written())
    seal = ((r["checked"] or None, ("Comprobado: " if r["checked"] else "Sin comprobar: ") + r["verdict"]),)
    sheets = tuple(table(s["title"], ["", *[""] * (max(len(x["cells"]) for x in s["rows"]) - 1), ""], [[x["label"], *(c["t"] for c in x["cells"])] for x in s["rows"]]) for s in r.get("sheets", []) if s["rows"])
    return LabNote(v["title"], f"calculadoras de {'Lógica digital' if logic else 'Circuitos'}", v["about"], data=tuple(given),
                   results=((("Resultado", r["headline"]),) if r.get("headline") else ()) + tiles(r["values"]), formula=r["formula"],
                   tables=(*sheets, *(table(t["title"] + (f" · {t['note']}" if t.get("note") else ""), t["heads"], t["rows"]) for t in r["tables"])),
                   steps=tuple(Step(s["title"], (s["why"],), (s["before"], s["after"])) for s in r["steps"]), checks=seal,
                   remarks=(*r.get("warnings", []), *([f"No se usa con los demás datos: {r['unused']}"] if r["unused"] else []), *([f"Sin valor con estos datos: {r['missing']}"] if r["missing"] else []),
                            *([f"Hipótesis: {' · '.join(r['assumptions'])}"] if r["assumptions"] else []), *([f"Vale para: {r['validity']}"] if r["validity"] else [])),
                   pictures=pictures_of((v["title"], b.figure, None)))


def _engine(b, _data) -> LabNote | None:
    v, r = b.view, b.result
    if not v["ready"] or r["error"]:
        return None
    return LabNote(v["title"], v["group"], v["about"], data=tuple((f["symbol"], f["value"]) for f in v["fields"] if f["value"]), results=((("Resultado", r["headline"]),) if r["headline"] else ()) + tiles(r["values"]),
                   tables=tuple(table(t["title"] + (f" · {t['note']}" if t["note"] else ""), t["heads"], t["rows"]) for t in r["tables"]), formula=r["formula"],
                   steps=tuple(Step(s["title"], (s["why"],), (s["before"], s["after"])) for s in r["steps"]), checks=((None, "Sin comprobar: " + r["verdict"]),), pictures=pictures_of((v["title"], b.figure, None)))


def _study(b, _data) -> LabNote | None:
    v, f = b._view(), b._found
    if not v["ready"] or v["error"]:
        return None
    said = {x["key"]: next((o["text"] for o in x["options"] if o["id"] == x["value"]), x["value"]) for x in v["fields"]}
    name = next(m["text"] for m in v["modes"] if m["id"] == v["mode"])
    shown = b._shown
    pictures = []
    try:
        for i, g in enumerate(f.figures):               # todas, no solo la que se ve
            b._shown = i
            pictures.append((g.title, b._plot(), b._marks()))
    finally:
        b._shown = shown
    return LabNote(f"{v['title']}: {name}", v["title"], data=tuple((x["label"], said[x["key"]]) for x in v["fields"]), results=tiles(v["kpi"]),
                   tables=(table(v["tableTitle"], v["heads"], v["table"]),) if v["table"] else (), steps=tuple(Step(s["title"], (s["text"],)) for s in v["steps"]),
                   checks=tuple((c["ok"], c["text"] + (f": {c['detail']}" if c["detail"] else "")) for c in v["checks"]), remarks=tuple(v["notes"]), pictures=pictures_of(*pictures))


def _math(b, _data) -> LabNote | None:
    s = b._found
    if s is None:
        return None
    rows = [(pretty(str(r["label"])), r["tex"], r["text"]) for r in b.view["rows"]]
    return LabNote(math_catalog.name(b._op), "Matemáticas", statement=math_entry.statement(b._op, b._entry),
                   results=tuple((k or "Resultado", text) for k, tex, text in rows if not tex) + ((("Valor aproximado", s.approx),) if s.approx else ()),
                   formulas=tuple((k, tex) for k, tex, _text in rows if tex),
                   steps=tuple(Step(x["titleShow"], (x["whyShow"],), () if x["tex"] else (x["beforeShow"], x["afterShow"]), (x["tex"],)) for x in _every(b)),
                   checks=((LEVEL[s.seal["id"]], s.seal["name"] + (f": {s.seal['how']}" if s.seal["how"] else "")),),
                   remarks=(*s.notes, *(f"Se supone que {pretty(h['text'])}" + (f": {h['verdict']}" if h["verdict"] else "") for h in s.hypotheses)), pictures=pictures_of(("Gráfica", b.plot, b.marks)))


def _every(b) -> list[dict]:
    """Todos los pasos del nivel elegido, aunque se estén descubriendo uno a uno."""
    return [x | {"afterShow": pretty(x["after"]), "beforeShow": pretty(x["before"]), "titleShow": pretty(x["title"]), "whyShow": pretty(x["why"])} for x in b._rows()]


def _physics(b, _data) -> LabNote | None:
    s = b.found
    if s is None:
        return None
    case = dict(P.casos(s.op)).get(s.case, "")
    return LabNote(P.TITLES[s.op] + (f": {P._lower(case)}" if case else ""), "Física",
                   data=tuple((f"{f['label']} {f['symbol']}".strip(), P.with_unit(f["value"], f["unit"])) for f in P.fields(s.op, s.entry, s.case) if f["kind"] != "rows"),
                   results=tuple((f"{r.name} {r.symbol}".strip(), r.text if r.text == "no existe" else P.with_unit(r.text, r.unit)) for r in s.rows if not r.given),
                   steps=tuple(Step(x["title"], (x["why"], *([] if x["lines"] else (x["before"], x["after"])), *([f"Vale si {x['conditions']}"] if x["conditions"] else [])), tex=tuple(x["lines"])) for x in s.steps),
                   checks=((LEVEL[s.seal["id"]], f"{s.seal['name']}: {s.seal['method']}" + (f" ({s.seal['detail']})" if s.seal["detail"] else "")),),
                   remarks=(*s.warnings, *(f"Se supone: {h['text']}" + (f" ({h['said']})" if h["said"] else "") for h in s.hypotheses)), pictures=pictures_of(("Gráfica", b.plot, None)))


def _measured(b, _data) -> LabNote | None:
    s = b._found
    if s is None or s.fit is None:
        return None

    def head(name: str, unit: str) -> str:
        return f"{name} ({unit})" if unit else name
    law = X.LAWS[s.fit.ley][0]
    score = next((f["cells"][2] for f in b.view["fits"] if f["id"] == s.fit.ley), "")
    rows = [[f"{x:.6g}".replace(".", ","), f"{y:.6g}".replace(".", ",")] for x, y in s.points]
    return LabNote(s.meaning.title if s.meaning else f"Ajuste: {law[:1].lower() + law[1:]}", "Física, medidas de una práctica", s.meaning.note if s.meaning else "",
                   data=(("Medidas", str(len(s.points))), ("Ley ajustada", law), ("χ²/ν" if s.fit.con_errores else "R²", score)), tables=(table("Medidas", [head(s.x_name, s.x_unit), head(s.y_name, s.y_unit)], rows),),
                   results=tuple((p.label, X.said(p)) for p in (*s.params, *s.lines)), formulas=(("", s.formula),) if s.formula else (),
                   checks=tuple((LEVEL[level], text) for level, text in s.verdict), remarks=(*([f"Datos simulados, no medidos: {b.view['truth']}"] if b.view["truth"] else []), *([s.compared] if s.compared else []), "El ± es una incertidumbre típica (k = 1)."),
                   pictures=pictures_of(("Medidas y ley", b.plot, None), ("Lo que se separa cada medida de la ley", b.rest, None)))


def _air(air: dict) -> tuple[Table, ...]:
    return tuple(table(f"Atmósfera. {leg['title']}", ("Pérdida", "Valor"), leg["rows"]) for leg in air.get("legs", []))


def _aero(title: str, pictures: Callable) -> Callable:
    def make(b, data) -> LabNote | None:
        r = b._result
        if not r.get("cards"):
            return None
        air = r.get("air") or {}
        return LabNote(title, "Aeroespacial", data=tuple((str(k), str(v)) for k, v in data), results=(*tiles(r["cards"]), *((k, v) for k, v in r.get("rows", []))),
                       tables=_air(air), steps=tuple(Step(s["title"], (s["text"],), (s.get("formula", ""),)) for s in r.get("steps", [])),
                       remarks=(air["note"],) if air.get("note") else (), pictures=pictures_of(*pictures(b)))
    return make


class NotesBridge(QObject):
    changed = Signal()

    SOURCES: dict[str, Callable] = {
        "kit": _tool, "logickit": _tool, "engine": _engine, "comms": _study, "samples": _study, "maths": _math, "physics": _physics, "physdata": _measured,
        "orbit": _aero("Órbita", lambda b: (("La órbita en su plano", b.orbitFigure, ORBIT), ("Altitud y velocidad", b.seriesFigure, None))),
        "maneuver": _aero("Maniobra orbital", lambda b: (("La maniobra", b.figure, ORBIT),)),
        "coverage": _aero("Cobertura y visibilidad", lambda b: (("Distancia según la elevación", b.figure, None), ("Traza en tierra", b.track, None))),
        "link": _aero("Balance de enlace", lambda b: ()),
        **signals.SOURCES, **circuits.SOURCES, **benches.SOURCES, **logic.SOURCES, **machines.SOURCES, **processors.SOURCES, **recall.SOURCES, **clocks.SOURCES, **gates.SOURCES, **faults.SOURCES, **lab.SOURCES,
    }

    def __init__(self, nav, desk, sources: dict, parent=None) -> None:
        super().__init__(parent)
        self.nav, self.desk, self._sources = nav, desk, sources
        self._error, self._note, self._last = "", None, ""

    @Slot(str, "QVariant", result=bool)
    def ask(self, source: str, data) -> bool:
        """Recoge lo que hay ahora en la pantalla, antes de elegir dónde va."""
        if hasattr(data, "toVariant"):
            data = data.toVariant()
        self._error, self._note = "", None
        try:
            if getattr(self._sources[source], "busy", False):          # las que calculan al momento no lo tienen
                raise FormError("Espera a que termine de calcular")
            self._note = self.SOURCES[source](self._sources[source], data or [])
            if self._note is None:
                raise FormError("Aún no hay ningún resultado que llevar")
            self.desk.refresh()
        except FormError as exc:
            self.nav.message.emit(str(exc))
        except Exception as exc:  # frontera con la interfaz
            self.nav.message.emit(to_ui_error(exc).safe_message)
        self.changed.emit()
        return self._note is not None

    @Property("QVariant", notify=changed)
    def view(self) -> dict:
        rows = [{"id": "", "name": "Documento nuevo"}, *({"id": i.id, "name": i.title} for i in self.desk._items)]
        return {"title": self._note.title if self._note else "", "places": rows, "place": self._last if any(r["id"] == self._last for r in rows) else "", "subjects": self.desk.subjects, "error": self._error}

    @Slot(str, str, str, bool, result=bool)
    def put(self, doc_id: str, title: str, subject_id: str, go: bool) -> bool:
        if self._note is None:
            return False
        self._error = ""
        try:
            made = self.desk.write_down(self._note, doc_id, title, subject_id)
        except FormError as exc:
            self._error = str(exc)
        except Exception as exc:  # frontera con la interfaz
            self._error = to_ui_error(exc).safe_message
        else:
            self._last, self._note = made, None
            name = next((i.title for i in self.desk._items if i.id == made), "")
            if go:
                self.nav.go(f"do:learn/documents|{made}")
            else:
                self.nav.message.emit(f"Añadido al final de «{name}»" if doc_id else f"Creado «{name}», en Biblioteca › Documentos")
        self.changed.emit()
        return self._error == ""


__all__ = ["NotesBridge"]
