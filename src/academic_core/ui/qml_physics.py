# SPDX-License-Identifier: MIT
"""El puente de Física: el enunciado, los datos con sus unidades, el resultado y el catálogo. Las cuentas son del motor (``application.physics_desk``)."""

from __future__ import annotations

import json

from PySide6.QtCore import Property, QObject, Signal, Slot
from PySide6.QtGui import QGuiApplication

from academic_core.application import physics_catalog as K
from academic_core.application import physics_desk as P
from academic_core.application import physics_detect as D
from academic_core.application.physics_networks import is_circuit
from academic_core.application.statement_text import whole_amounts
from academic_core.application.statement_where import elsewhere
from academic_core.application.physics_asked_unit import asked_unit, in_unit
from academic_core.application.physics_charts import Chart
from academic_core.application.physics_terms import BY_TOPIC, term, unit_text
from academic_core.application.statement_parts import Part, parts
from academic_core.errors import UnsupportedError, ValidationError

from .plot import Curva, Ejes, Marcador, limites_redondos
from .qml_devices import _Saved
from .qml_math import _dec, pieces, window
from .qml_second_reading import SecondReading

_RECENT = 6
_START = ("calculadora_cinematica_mru_mrua_parabolico", "tiro_parabolico")
_FROM = {"taken": "del enunciado", "sample": "del ejemplo", "yours": "", "sought": "hallado", "assumed": "se supone"}


def first_case(op: str) -> str:
    rows = P.casos(op)
    return rows[0][0] if rows else ""


def axis(label: str) -> tuple[str, str]:
    """«t (s)» → («t», «s»), para que las marcas lleven su prefijo."""
    head, _, tail = label.rpartition(" (")
    return scaled(head, unit_text(tail[:-1])) if head and tail.endswith(")") else (label, "")


#: Las unidades que admiten prefijo en las marcas de un eje; las demás van en el rótulo (ni «kkg» ni «m°»).
_SCALES = frozenset("m s V A N J W Pa Hz F H T Ω C eV m/s V/m".split())


def scaled(name: str, unit: str) -> tuple[str, str]:
    return (name, unit) if unit in _SCALES or not unit else (f"{name} ({unit})", "")


class PhysicsBridge(_Saved):
    changed = Signal()                                      # resultado, errores y sitio
    figured = Signal()                                      # la gráfica
    asked = Signal()                                        # la operación, su caso y sus campos
    wrote = Signal()                                        # lo que se está escribiendo
    guessed = Signal()                                      # lo leído del enunciado
    listed = Signal()                                       # el catálogo
    solved = Signal()                                       # hay otro resultado (lo oye «Jugar con los datos»)
    KEY = "learn/physics"

    def __init__(self, nav, parent=None) -> None:
        self._op, self._case = _START
        self._entry = P.datos(self._op, self._case)         # los datos puestos
        self._texts: dict[str, str] = {}                    # lo escrito y aún sin leer
        self._from: dict[str, str] = {}                     # de dónde sale cada dato
        self._found: P.Solved | None = None
        self._asked: dict | None = None                     # la entrada que se está calculando
        self._recent: list[dict] = []
        self._guesses: list[D.Reading] = []
        self._guess, self._typed = 0, ""
        self._wired, self._other_lab = False, {}
        self._unit = self._next_unit = ""                   # en la que se pide la respuesta, si se dice
        self._parts: tuple[Part, ...] = ()                  # los apartados, si el enunciado los trae
        self._part, self._parts_done = 0, set()
        self._parts_results: dict[int, list[str]] = {}      # resultados obtenidos en apartados previos para encadenar
        self._solving_part: int | None = None
        self._place, self._search, self._tab = "desk", "", "steps"
        super().__init__(nav, parent)
        self._second = SecondReading(nav.core, self)
        self._second.proposed.connect(self._proposed)
        self._second.chosen.connect(self._chosen)

    # -- lo que se guarda
    def _load(self, d: dict) -> None:
        good = [r for r in d.get("recent", []) if r["op"] in K.TITLES and self._knows(r["op"], r["case"])]
        self._recent = good[:_RECENT]
        if d["op"] in K.TITLES and self._knows(d["op"], d["case"]) and set(d["entry"]) == set(P.datos(d["op"], d["case"])):
            self._op, self._case, self._entry, self._from = d["op"], d["case"], d["entry"], {str(k): v for k, v in d["from"].items() if v in _FROM}

    @staticmethod
    def _knows(op: str, case: str) -> bool:
        return case in dict(P.casos(op)) or not case and not P.casos(op)

    def _save(self) -> None:
        self._keep({"op": self._op, "case": self._case, "entry": self._entry, "from": self._from, "recent": self._recent})

    # -- pedir
    def _job(self) -> tuple:
        return (self._op, self._case, json.dumps(self._asked, ensure_ascii=False, sort_keys=True)), P.solve, self._op, self._asked, self._case

    def _put(self, found: P.Solved) -> None:
        self._found = found
        if self._parts and self._solving_part is not None:
            self._parts_results[self._solving_part] = [
                f"{r.name} = {P.shown(r.value, 6)} {r.unit}".strip()
                for r in found.rows
                if r.value is not None and not r.given
            ][:6]
            self._solving_part = None
        new = {"op": found.op, "case": found.case, "entry": found.entry, "text": self._line(found), "result": "; ".join(f"{r.name} {in_unit(r, self._unit) or P.with_unit(r.text, r.unit)}" for r in found.kpis[:2])}
        self._recent = [new, *(r for r in self._recent if (r["op"], r["case"], r["entry"]) != (new["op"], new["case"], new["entry"]))][:_RECENT]
        self._save()
        self.solved.emit()

    @staticmethod
    def _line(s: P.Solved) -> str:
        return ", ".join(f"{f['symbol'] or f['label']} = {P.with_unit(f['value'], f['unit'])}" for f in P.fields(s.op, s.entry, s.case) if f["kind"] == "num" and f["value"] != "")

    def _set(self, op: str, case: str, entry: dict | None = None, origin: dict | None = None, reading: bool = False) -> None:
        self._op, self._case = op, case or first_case(op)
        self._entry = P.datos(self._op, self._case) if entry is None else entry
        self._texts, self._from, self._unit = {}, origin or {}, self._next_unit
        self._next_unit = ""
        self._found, self._message, self._place = None, "", "desk"
        if not reading:                                     # otro problema: lo que dijera la IA era del anterior
            self._second.forget()
        self.asked.emit()
        self.wrote.emit()
        self.figured.emit()
        self.solve()

    @Slot()
    def start(self) -> None:
        self._open = True
        if self._found is None:
            self.asked.emit()
            self.solve()

    @Slot()
    def solve(self) -> None:
        try:
            self._asked = self._entry = P.read(self._op, self._entry, self._texts)
        except ValidationError as exc:
            self._message = self._said(exc)
            self.changed.emit()
            return
        self._message = ""
        if self.busy:
            self.cancel()
        self._again()
        self.wrote.emit()

    @staticmethod
    def _said(exc: Exception) -> str:
        text = str(exc).split(": ", 1)[-1]
        return text[:1].upper() + text[1:] + ("" if text.endswith((".", "?")) else ".")

    def _failed(self, exc) -> None:
        super()._failed(exc)
        if not self._stale and not self.busy:
            self._found = None
            if isinstance(exc, (UnsupportedError, ValidationError)):
                self._message = self._said(exc)
            self.changed.emit()
            self.figured.emit()
            self.solved.emit()

    @Slot(str, str)
    def typed(self, path: str, text: str) -> None:
        self._texts[path] = text
        self._from[path] = "yours"
        self.wrote.emit()

    @Slot(str, str)
    def pick(self, path: str, value: str) -> None:
        """Una lista o un interruptor: no hace falta pulsar Calcular."""
        self.typed(path, value)
        self.solve()
        self.asked.emit()

    def _grow(self, path: str, by: int, i: int = -1) -> None:
        try:
            self._entry = P.grown(P.read(self._op, self._entry, self._texts), path, by, i)
        except ValidationError as exc:
            self._message = self._said(exc)
            self.changed.emit()
            return
        self._texts = {}
        self._from = {k: v for k, v in self._from.items() if not k.startswith(path + ".")}
        self.asked.emit()
        self.wrote.emit()

    @Slot(str)
    def more(self, path: str) -> None:
        self._grow(path, 1)

    @Slot(str, int)
    def fewer(self, path: str, i: int) -> None:
        self._grow(path, -1, i)

    def take(self, op: str, case: str, entry: dict) -> None:
        """Un problema que llega de otra pantalla."""
        self._set(op, case, entry, {})

    @Slot(str)
    def do(self, what: str) -> None:
        """Un enlace: la operación, el caso y la entrada, en JSON; o ``say|enunciado``, desde el buscador."""
        if what.startswith("say|"):
            self.detect(what[4:])
            if self._guesses and not self._guesses[0].missing and not self._guesses[0].spare:
                self.accept()
            return
        op, case, entry = json.loads(what)
        if op in K.TITLES and self._knows(op, case):
            self.take(op, case, entry)

    @Slot(str)
    def choose(self, op: str) -> None:
        if op in K.TITLES:
            self._set(op, "")

    @Slot(str)
    def pickCase(self, case: str) -> None:  # noqa: N802
        """Otro caso: los datos que comparte con el de ahora se quedan."""
        if case == self._case or not self._knows(self._op, case):
            return
        new = P.datos(self._op, case)
        try:
            old = P.read(self._op, self._entry, self._texts)
        except ValidationError:
            old = self._entry
        selector = P.VARIANTES[self._op][0]
        keep = {k: old[k] for k in new if k in old and k != selector and self._from.get(k) in ("yours", "taken", "sought") and type(old[k]) is type(new[k])}
        self._set(self._op, case, new | keep, {k: self._from[k] for k in keep})

    @Slot()
    def restore(self) -> None:
        self._set(self._op, self._case)

    @Slot(int)
    def again(self, i: int) -> None:
        if 0 <= i < len(self._recent):
            r = self._recent[i]
            self._set(r["op"], r["case"], r["entry"])

    # -- el enunciado
    @Slot(str)
    def detect(self, text: str) -> None:
        self._typed, self._parts, self._parts_done, self._parts_results, self._solving_part = text, parts(text), set(), {}, None
        self.part(0)

    @Slot()
    def fromPhoto(self) -> None:  # noqa: N802
        from PySide6.QtWidgets import QFileDialog

        path, _f = QFileDialog.getOpenFileName(
            None,
            "Leer enunciado desde foto o PDF",
            "",
            "Imágenes y PDF (*.png *.jpg *.jpeg *.bmp *.tif *.tiff *.pdf);;Todos (*)",
        )
        if path:
            self.fromPhotoFile(path)

    def _loadPhotoBytes(self, data: bytes, *, is_pdf: bool = False) -> None:  # noqa: N802
        from academic_core.application import physics_photo as PP
        from academic_core.application import statement_ocr as O

        try:
            res = O.leer_enunciado_pdf(data) if is_pdf else O.leer_enunciado_imagen(data, dominio="fisica")
            txt = " ".join(res.texto.split())
        except Exception as exc:  # noqa: BLE001 — frontera con la interfaz
            txt = ""
            if is_pdf:
                self._message = str(exc)
                self.changed.emit()
                return

        if txt:
            self.detect(txt)
            if self._guesses:
                return

        if not is_pdf:
            try:
                fig = PP.leer_figura_fisica(data)
            except Exception as exc:  # noqa: BLE001
                if not txt:
                    self._message = str(exc)
                    self.changed.emit()
                return
            case = str(fig.entry.get("tema", "")) if fig.op == "despeje_de_formulas" else ""
            self._typed, self._parts, self._parts_done, self._parts_results = fig.why, [], set(), {}
            self._part, self._guess = 0, 0
            self._guesses = [D.Reading(op=fig.op, case=case, why=fig.why, entry=dict(fig.entry))]
            self._wired, self._other_lab = False, {}
            self.guessed.emit()

    @Slot(str)
    def fromPhotoFile(self, path: str) -> None:  # noqa: N802
        from pathlib import Path

        try:
            data = Path(path).read_bytes()
        except OSError as exc:
            self._message = f"No se pudo abrir el archivo: {exc}"
            self.changed.emit()
            return
        self._loadPhotoBytes(data, is_pdf=path.lower().endswith(".pdf"))

    @Slot()
    def fromClipboard(self) -> None:  # noqa: N802
        from .qml_clipboard import clipboard_image_png

        data = clipboard_image_png()
        if not data:
            self._message = "No hay ninguna imagen en el portapapeles (captura con Win+Shift+S)."
            self.changed.emit()
            return
        self._loadPhotoBytes(data, is_pdf=False)

    def _chained_text(self, base: str) -> str:
        """Añade resultados de apartados ya resueltos cuando el apartado actual necesita encadenarse."""
        from academic_core.application.physics_parts import enrich_text

        prev = [item for idx, items in sorted(self._parts_results.items()) if idx != self._part for item in items]
        return enrich_text(base, prev)

    @Slot()
    def solveAllParts(self) -> None:  # noqa: N802
        """Resuelve en cadena todos los apartados a) -> b) -> c) propagando resultados verificados."""
        from academic_core.application.physics_parts import format_results, solve_chained_parts

        if not self._parts:
            return
        chain = solve_chained_parts(self._typed)
        last_solved: P.Solved | None = None
        for item in chain:
            if item.solved is not None:
                self._parts_done.add(item.index)
                self._parts_results[item.index] = format_results(item.solved)
                last_solved = item.solved
                self._part = item.index
        if last_solved is not None:
            self._op, self._case, self._entry = last_solved.op, last_solved.case, last_solved.entry
            self._put(last_solved)
            self.asked.emit()
            self.changed.emit()
            self.figured.emit()
        self.guessed.emit()

    @Slot(int)
    def part(self, i: int) -> None:
        """Lee un apartado; sin apartados, el enunciado entero. Si faltan datos, encadena resultados previos."""
        self._part, self._guess = max(0, min(i, len(self._parts) - 1)), 0
        raw_text = self._parts[self._part].text if self._parts else self._typed
        self._guesses = D.detect(raw_text)
        if self._parts and self._parts_results and (not self._guesses or (self._guesses[0].missing and not self._guesses[0].back)):
            chained = D.detect(self._chained_text(raw_text))
            if chained and (not self._guesses or not chained[0].missing or chained[0].back):
                self._guesses = chained
        self._wired = is_circuit(self._typed) if not self._parts else False
        self._other_lab = elsewhere(self._typed, "Física") if self._typed.strip() and not self._guesses and not self._wired and not self._parts else {}
        self.guessed.emit()
        first = self._guesses[0] if self._guesses else None
        if first and (first.missing and not first.back or first.spare) or self._wired or self._other_lab or not self._typed.strip():
            self._second.forget()                           # no hay nada que comparar, o es de otro laboratorio
        else:
            self._second.ask(self._parts[self._part].text if self._parts else self._typed, first)

    @Property(QObject, constant=True)
    def second(self) -> SecondReading:
        return self._second

    @Slot(object)
    def _proposed(self, reading: D.Reading) -> None:
        if not self._guesses:
            self._guesses, self._guess = [reading], 0
            self.guessed.emit()

    @Slot(object)
    def _chosen(self, reading: D.Reading) -> None:
        self._typed = self._typed or self._second.text
        self._guesses, self._guess = [reading, *self._guesses], 0
        self.guessed.emit()

    @Slot(int)
    def other(self, i: int) -> None:
        if 0 <= i < len(self._guesses):
            self._guess = i
            self.guessed.emit()

    @Slot()
    def accept(self) -> None:
        if self._guesses:
            g = self._guesses[self._guess]
            said, self._guesses = self._typed, []
            if self._parts:                                 # el enunciado se queda, para seguir con los otros
                self._parts_done.add(self._part)
                self._solving_part = self._part
            else:
                self._typed = ""
                self._solving_part = None
            self.guessed.emit()
            self._next_unit = asked_unit(self._parts[self._part].text if self._parts else said)
            self._set(g.op, g.case, g.entry, {t.path: "taken" if t.read or t.text in said or t.text in whole_amounts(said) else "assumed" for t in g.taken} | {k: "sample" for k in g.missing} | ({g.back.path: "sought"} if g.back else {}), reading=True)

    @Slot()
    def forget(self) -> None:
        self._second.forget()
        self._guesses, self._typed, self._parts, self._parts_results, self._solving_part = [], "", (), {}, None
        self.guessed.emit()

    @staticmethod
    def _title(op: str, case: str) -> str:
        name = dict(P.casos(op)).get(case, "")
        if op == BY_TOPIC and name:                         # el tema dice más que «fórmulas de un tema»
            return name
        return f"{K.TITLES[op]}: {name[:1].lower() + name[1:]}" if name else K.TITLES[op]

    @Property("QVariant", notify=guessed)
    def guess(self) -> dict:
        g = self._guesses[self._guess] if self._guesses else None
        out = {"typed": self._typed, "found": bool(g), "missed": bool(self._typed.strip()) and not g and self._part not in self._parts_done,
               "parts": [{"i": i, "label": p.label, "text": p.asks, "on": i == self._part, "done": i in self._parts_done} for i, p in enumerate(self._parts)], "examples": list(D.EXAMPLES), "name": "", "why": "", "taken": [], "missing": [], "spare": "", "others": [], "answer": "", "since": "", "leans": "", "elsewhere": self._other_lab if self._typed.strip() and not g else {}, "circuit": self._wired and bool(self._typed.strip())}
        if g:
            rows = {f["path"]: f for f in P.fields(g.op, g.entry, g.case)}

            def line(path: str) -> str:
                f = rows.get(path)
                return f"{f['label']} {f['symbol']}".strip() + f" = {P.with_unit(f['value'], f['unit'])}" if f and f["kind"] != "rows" else term(path, g.op).name
            if g.back:
                unit = term(g.back.path, g.op).unit
                more = " o bien ".join(P.with_unit(P.shown(x, 6), unit) for x in g.back.found)
                out |= {"answer": line(g.back.path).split(" = ")[0] + " = " + more, "since": f"Con ese valor, «{g.back.name}» sale {g.back.text}, como dice el enunciado. Está hallado probando con el motor",
                        "leans": "; ".join(line(k) for k in g.back.leans)}
            out |= {"name": self._title(g.op, g.case), "why": f"Por «{g.why}»" if g.why else "", "taken": [{"text": line(t.path), "from": t.text} for t in g.taken], "missing": [line(k) for k in g.missing], "spare": "; ".join(g.spare),
                    "others": [{"i": i, "text": self._title(o.op, o.case)} for i, o in enumerate(self._guesses) if i != self._guess]}
        return out

    # -- los datos
    @Property("QVariant", notify=asked)
    def ask(self) -> dict:
        groups: list[dict] = []
        rows = P.fields(self._op, self._entry, self._case)
        for f in rows:
            if f["kind"] == "rows":
                groups.append({"title": f["label"], "unit": f["unit"], "path": f["path"], "count": int(f["value"]), "remove": -1, "fields": []})
                continue
            head = next((g for g in groups if g["path"] and f["path"].startswith(g["path"] + ".")), None)
            if f["kind"] == "list" and head and f["path"].count(".") == head["path"].count(".") + 1:
                head["fields"].append(self._field(f) | {"remove": int(f["path"].rsplit(".", 1)[1]) if head["count"] > 1 else -1})
            elif head:
                i = int(f["path"][len(head["path"]) + 1:].split(".")[0])
                if not groups or groups[-1]["title"] != f["group"]:
                    groups.append({"title": f["group"], "unit": "", "path": "", "count": 0, "parent": head["path"], "remove": i if head["count"] > 1 else -1, "fields": []})
                groups[-1]["fields"].append(self._field(f) | {"remove": -1})
            else:
                if not groups or groups[-1]["path"] or groups[-1].get("parent") or groups[-1]["title"] != f["group"]:
                    groups.append({"title": f["group"], "unit": "", "path": "", "count": 0, "remove": -1, "fields": []})
                groups[-1]["fields"].append(self._field(f) | {"remove": -1})
        return {"op": self._op, "name": self._title(self._op, self._case) if self._op == BY_TOPIC else K.TITLES[self._op], "block": K.BLOCKS[K.block_of(self._op)], "case": self._case, "cases": [{"id": v, "text": n} for v, n in P.casos(self._op)], "groups": groups,
                "sampled": any(v in ("sample", "assumed") for v in self._from.values()), "blanks": self._op == BY_TOPIC}

    def _field(self, f: dict) -> dict:
        return f | {"value": self._texts.get(f["path"], f["value"]), "from": self._from.get(f["path"].split(".")[0], ""), "note": _FROM.get(self._from.get(f["path"].split(".")[0], ""), "")}

    @Property("QVariant", notify=wrote)
    def written(self) -> dict:
        try:
            entry = P.read(self._op, self._entry, self._texts)
        except ValidationError as exc:
            return {"stale": True, "bad": self._said(exc)}
        return {"stale": self._asked is not None and not P.same(entry, self._asked), "bad": ""}

    # -- el resultado
    @property
    def found(self) -> P.Solved | None:
        return self._found

    @Property("QVariant", notify=changed)
    def view(self) -> dict:
        s = self._found
        tabs = []
        out = {"place": self._place, "ready": s is not None, "error": self._message, "working": self.busy, "tab": self._tab}
        if s is not None:
            tabs = [("steps", "Desarrollo"), ("all", "Magnitudes"), ("assume", "Hipótesis"), *([("plot", "Gráfica")] if s.graph else []), ("report", "Informe")]
            out |= {"kpis": [{"name": r.name + (f" {r.symbol}" if r.symbol else ""), "value": in_unit(r, self._unit) or P.with_unit(r.text, r.unit), "note": P.with_unit(r.text, r.unit) if in_unit(r, self._unit) else ""} for r in s.kpis], "main": [self._row(r) for r in s.rows if not r.given and r.value is None][:4] if len(s.kpis) < 2 else [],
                    "rows": [self._row(r) for r in s.rows], "seal": s.seal, "warnings": list(s.warnings), "doubts": [h["text"] + (f": {h['said']}" if h["said"] else "") for h in s.hypotheses if h["level"] == "bad"], "hypotheses": list(s.hypotheses), "steps": list(s.steps), "report": P.report(s)}
            out["tab"] = self._tab if self._tab in dict(tabs) else "steps"
        return out | {"tabs": [{"id": i, "text": t} for i, t in tabs]}

    @staticmethod
    def _row(r: P.Row) -> dict:
        return {"name": r.name, "symbol": r.symbol, "text": r.text, "unit": r.unit, "given": r.given}

    @Slot(str)
    def show(self, tab: str) -> None:
        self._tab = tab
        self.changed.emit()

    @Property("QVariant", notify=changed)
    def recent(self) -> list:
        rows = [{"i": i, "name": self._title(r["op"], r["case"]), "text": r["text"], "result": r["result"]} for i, r in enumerate(self._recent)]
        return rows[1 if self._found else 0:]

    @Slot(result=bool)
    def copy(self) -> bool:
        if self._found:
            QGuiApplication.clipboard().setText(P.report(self._found))
        return self._found is not None

    # -- la gráfica del motor
    @Property("QVariant", notify=figured)
    def plot(self):
        g = self._found.graph if self._found else None
        if g is None or not g.series:
            return None
        rows = [(s.name, s.xs, s.ys, set(s.discontinuities)) for s in g.series if len(s.xs)]
        lo, hi = (min(y for _n, _x, c, _d in rows for y in c), max(y for _n, _x, c, _d in rows for y in c)) if isinstance(g, Chart) else window(rows)
        xs = [x for _n, c, _y, _d in rows for x in c]
        low, high = limites_redondos([_dec(lo), _dec(hi)])
        (x, xu), (y, yu) = axis(g.x_label), axis(g.y_label)
        axes = Ejes(x, y, x_min=_dec(min(xs)), x_max=_dec(max(xs) if max(xs) > min(xs) else min(xs) + 1), y_min=low, y_max=high, unidad_x=xu, unidad_izq=yu)
        out = [Curva(name if not k else "", tuple((_dec(a), _dec(b)) for a, b in run), estilo="continua" if len(run) > 1 else "puntos", color=f"series{i % 6}")
               for i, (name, cx, cy, cuts) in enumerate(rows) for k, run in enumerate(pieces(cx, cy, cuts, float(low), float(high)))]
        return axes, tuple(out), (), tuple(Marcador(_dec(a), _dec(b), t) for a, b, t in getattr(g, "marks", ()))

    @Property("QVariant", notify=figured)
    def sketch(self):
        return self._found.sketch if self._found else None

    @Property("QVariant", notify=figured)
    def space(self):
        if not self._found:
            return None
        from academic_core.application.physics_space3d import space3d

        vals = {r.key: r.value for r in self._found.rows if r.value is not None}
        return space3d(self._found.op, self._found.entry, vals)

    @Property("QVariant", notify=figured)
    def sketchNotes(self) -> list:  # noqa: N802
        return [f"{t}." for t in self._found.sketch.notes] if self._found and self._found.sketch else []

    @Property(str, notify=figured)
    def plotAbout(self) -> str:  # noqa: N802
        return self._found.graph.description if self._found and self._found.graph else ""

    # -- el catálogo
    @Slot(str)
    def go(self, place: str) -> None:
        self._place = place if place in ("desk", "all", "data", "drill", "more") else "desk"
        self._search = ""
        self.listed.emit()
        self.changed.emit()

    @Slot(str)
    def search(self, text: str) -> None:
        self._search = text
        self.listed.emit()

    @Slot()
    def first(self) -> None:
        found = K.search(self._search)
        if self._search.strip() and found:
            self.choose(found[0][1])

    @Property("QVariant", notify=listed)
    def catalog(self) -> dict:
        found = K.search(self._search)
        order = dict.fromkeys(i for i, _o in found)
        return {"search": self._search, "count": len(found), "total": len(K.TITLES), "blocks": list(K.BLOCKS), "groups": [{"id": b, "name": K.BLOCKS[b], "ops": [self._card(o) for i, o in found if i == b]} for b in order]}

    @staticmethod
    def _card(op: str) -> dict:
        more = [n for _v, n in P.casos(op)]
        return {"id": op, "name": K.TITLES[op], "more": ", ".join(more[:3]) + (f" y {len(more) - 3} más" if len(more) > 3 else "") if len(more) > 1 else ""}


__all__ = ["PhysicsBridge", "scaled"]
