# SPDX-License-Identifier: MIT
"""El puente de «Asíncronos» (``logicasync``): analizar un circuito que se realimenta o diseñarlo desde su tabla de flujo, recorrerlo y practicar.

Las cuentas son de ``application.logic_async``."""

from __future__ import annotations

from PySide6.QtCore import Property, Signal, Slot

from academic_core.application import logic_async as L
from academic_core.application.logic_drawing import from_text
from academic_core.domain.digital.seq import fundamental as F
from academic_core.errors import AcademicCoreError

from .digital_orden import ordenar
from .qml_devices import _Saved

WAYS = (("circuit", "Analizar un circuito"), ("table", "Diseñar desde una tabla"))
SECTIONS = (("merge", "Juntar filas"), ("codes", "Códigos"), ("build", "Circuito"))
_TONES = (("critica", "Carreras críticas"), ("oscila", "Oscilaciones"), ("no_critica", "Carreras sin peligro"))


def _study(way: str, given: object, opt: dict) -> tuple:
    """Lo que se calcula aparte: (de qué, circuito, su análisis, el diseño)."""
    if way == "circuit":
        c = L.circuit(given)
        return given, c.ex, F.analizar(c.ex), c
    d = L.design(given, opt["reduce"], opt["trim"], opt["codes"], opt["clean"], opt["latch"])
    return given, d.ex, F.analizar(d.ex) if d.ex else None, d


class LogicAsyncBridge(_Saved):
    changed = Signal()
    figured = Signal()
    said = Signal(str)
    KEY = "digital/async"

    def __init__(self, nav, place, draw, parent=None) -> None:
        self.place, self.draw = place, draw
        self._way, self._section = "circuit", "merge"
        self._text, self._one, self._two = L.CIRCUITS[0][1], 0, 0
        self._sheet = L.read(L.TABLES[0][1])
        self._raw = False
        self._opt = {"reduce": True, "trim": False, "codes": "", "clean": True, "latch": False}
        self._given: object = None
        self._found: tuple | None = None
        self._walk: L.Walk | None = None
        self._wrong = ""
        self._kind, self._seed = "", 0
        self._task: L.Task | None = None
        self._mine, self._verdict, self._shown = "", None, False
        super().__init__(nav, parent)

    # -- guardar
    def _load(self, d: dict) -> None:
        sheet = L.read(d["sheet"])
        if d["way"] in dict(WAYS) and d["section"] in dict(SECTIONS):
            self._sheet, self._way, self._section, self._text = sheet, d["way"], d["section"], str(d["text"])
            self._one, self._two = int(d["one"]), int(d["two"])
            self._opt = {k: type(v)(d["opt"][k]) for k, v in self._opt.items()}

    def _save(self) -> None:
        self._keep({"way": self._way, "section": self._section, "text": self._text, "sheet": self._sheet.text(), "one": self._one, "two": self._two, "opt": self._opt})

    # -- calcular
    def _job(self) -> tuple:
        opt = dict(self._opt)
        return (self._way, self._text if self._way == "circuit" else self._sheet.text(), *(opt.items() if self._way == "table" else ())), _study, self._way, self._given, opt

    def _put(self, found: tuple) -> None:
        self._found = found
        ex, a, d = found[1:]
        names = {v: e for e, v in d.given.codigos.items()} if self._way == "table" and d.given else {}
        self._walk = L.Walk(ex, names).begin(self._start(a, d)) if ex else None

    def _start(self, a: F.Analisis, d) -> tuple[int, int] | None:
        if self._way == "circuit":
            return L.first(a)
        t = d.used                                          # el primer estado de la tabla, donde está quieto
        return next(((d.given.codigos[e], c) for e in t.estados for c in t.columnas if t.estable(e, c)), None)

    def _renew(self) -> None:
        self._wrong = ""
        try:
            self._given = self._text if self._way == "circuit" else self._sheet.table()
            if self._way == "circuit":
                L.circuit(self._text)
        except (AcademicCoreError, ValueError) as exc:
            self._given, self._found, self._walk, self._wrong = None, None, None, L.failure(exc)
            self._last, self._stale = (), self.busy
            self._save()
            self.changed.emit()
            self.figured.emit()
            return
        self._save()
        self._again()

    def _again(self) -> None:
        if self._given is None:                             # se rompió mientras calculaba
            self._stale = False
            self.changed.emit()
            return
        super()._again()

    def _failed(self, exc) -> None:
        super()._failed(exc)
        if self._message:
            self.clearError()
            self._message, self._found, self._walk = L.failure(exc), None, None
            self.changed.emit()
            self.figured.emit()

    @property
    def _fits(self) -> bool:
        return self._found is not None and self._given is not None and self._found[0] == self._given

    @Slot()
    def start(self) -> None:
        self._open = True
        if self._found is None:
            self._renew()

    # -- qué se mira
    @Slot(str)
    def way(self, way: str) -> None:
        if way in dict(WAYS) and way != self._way:
            self._way, self._found, self._walk = way, None, None
            self._renew()

    @Slot(int)
    def example(self, i: int) -> None:
        some = L.CIRCUITS if self._way == "circuit" else L.TABLES
        if 0 <= i < len(some):
            if self._way == "circuit":
                self._one, self._text = i, some[i][1]
            else:
                self._two, self._sheet, self._raw = i, L.read(some[i][1]), False
                self._opt["codes"] = ""
            self._renew()

    @Slot(str)
    def write(self, text: str) -> None:
        if text != self._text:
            self._text, self._one = text, -1
            self._renew()

    @Slot()
    def fromDrawing(self) -> None:  # noqa: N802
        self.run(self._drawn, L.from_design, self.draw.board.design)
        self.changed.emit()

    def _drawn(self, text: str) -> None:
        self._way, self._text, self._one = "circuit", text, -1
        self._renew()

    @Slot()
    def analyse(self) -> None:
        """El circuito que ha salido del diseño, como si lo dieran."""
        if self._fits and self._way == "table" and self._found[1] is not None:
            self._way, self._text, self._one = "circuit", L.text_of(self._found[1]), -1
            self._renew()

    @Slot()
    def toDraw(self) -> None:  # noqa: N802
        if not self._fits or self._found[1] is None:
            return
        try:
            design = from_text(L.drawn(self._text) if self._way == "circuit" else L.drawing(self._found[3]))
            ordenar(design)
        except (AcademicCoreError, ValueError) as exc:
            self.said.emit(L.failure(exc))
            return
        self.draw.take(design)
        self.place.go("draw")

    # -- la tabla, a mano
    def _touch(self) -> None:
        self._two, self._opt["codes"] = -1, ""
        self._sheet.fit()
        self._renew()

    @Slot(int, int, str)
    def cell(self, row: int, col: int, text: str) -> None:
        """Columna 0, el estado; luego las casillas y, si va aparte, la salida."""
        if not 0 <= row < len(self._sheet.rows):
            return
        r, text = self._sheet.rows[row], "".join(text.split())
        if col == 0:
            if not text or text in (x[0] for x in self._sheet.rows):
                return
            old, r[0] = r[0], text
            for x in self._sheet.rows:
                x[1] = [",".join([text, *c.split(",")[1:]]) if c.split(",")[0] == old else c for c in x[1]]
        elif col <= len(r[1]):
            r[1][col - 1] = text or "-"
        else:
            r[2] = text
        self._touch()

    @Slot(str, str)
    def names(self, what: str, text: str) -> None:
        words, s = text.replace(",", " ").split(), self._sheet
        if what == "inputs" and 1 <= len(words) <= L.MAX_INPUTS:
            old, s.inputs = s.heads(), words
            k = len(old[0])                                 # lo que pasaba con las entradas que quedan; las nuevas, a 0
            for r in s.rows:
                was = dict(zip(old, r[1], strict=True))
                r[1] = [was[(h + "0" * k)[:k]] if len(words) <= k else was[h[:k]] if set(h[k:]) <= {"0"} else "-" for h in s.heads()]
        elif what == "outputs" and len(words) <= 4:
            s.outputs = words
            if not s.moore:
                for r in s.rows:
                    r[1] = [c.split(",")[0] + ("," + ((c.split(",")[1:] or ["-"])[0] + "-" * 4)[:len(words)] if words else "") for c in r[1]]
        else:
            return
        self._touch()

    @Slot(bool)
    def apart(self, moore: bool) -> None:
        """La salida, una por estado o en cada casilla."""
        s = self._sheet
        if moore != s.moore:
            for r in s.rows:
                if moore:
                    r[2] = next((c.split(",")[1] for c in r[1] if c.split(",")[0] == r[0] and "," in c), "0" * len(s.outputs))
                r[1] = [c.split(",")[0] if moore else f"{c},{r[2] if c == r[0] else '-' * len(s.outputs)}" for c in r[1]]
            s.moore = moore
            self._touch()

    @Slot()
    def more(self) -> None:
        s = self._sheet
        if len(s.rows) < L.MAX_STATES:
            have = {r[0] for r in s.rows}
            name = next(x for x in "abcdefghijklmnopqrstuvwxyz" if x not in have)
            s.rows.append([name, [name + ("" if s.moore or not s.outputs else "," + "0" * len(s.outputs)), *["-"] * (len(s.heads()) - 1)], "0" * len(s.outputs) if s.moore else ""])
            self._touch()

    @Slot(int)
    def less(self, row: int) -> None:
        s = self._sheet
        if 0 <= row < len(s.rows) and len(s.rows) > 1:
            gone = s.rows.pop(row)[0]
            for r in s.rows:
                r[1] = ["-" if c.split(",")[0] == gone else c for c in r[1]]
            self._touch()

    @Slot(bool)
    def asText(self, on: bool) -> None:  # noqa: N802
        self._raw = on
        self.changed.emit()

    @Slot(str)
    def paste(self, text: str) -> None:
        try:
            self._sheet = L.read(text)
        except (AcademicCoreError, ValueError) as exc:
            self._wrong = L.failure(exc)
            self.changed.emit()
            return
        self._touch()

    # -- cómo se diseña
    @Slot(str)
    def section(self, section: str) -> None:
        if section in dict(SECTIONS):
            self._section = section
            self._save()
            self.changed.emit()

    @Slot(str, "QVariant")
    def choose(self, key: str, value) -> None:
        if key in self._opt and self._opt[key] != value:
            self._opt[key] = type(self._opt[key])(value)
            if key in ("reduce", "trim"):
                self._opt["codes"] = ""                     # las filas pueden ser otras
            self._renew()

    # -- recorrerlo
    def _moved(self) -> None:
        self.figured.emit()

    @Slot(int)
    def flip(self, i: int) -> None:
        if self._walk is not None and self._fits:
            self._walk.flip(i)
            self._moved()

    @Slot(int)
    def win(self, i: int) -> None:
        if self._walk is not None:
            self._walk.choose(i)
            self._moved()

    @Slot()
    def back(self) -> None:
        if self._walk is not None:
            self._walk.back()
            self._moved()

    @Slot(int, int)
    def stand(self, row: int, col: int) -> None:
        """Empezar en una casilla de la tabla, si allí se queda quieto."""
        if self._walk is not None and self._fits:
            y, c = L.gray(len(self._walk.ex.variables))[row], L.gray(len(self._walk.ex.entradas))[col]
            if self._walk.ex.siguiente(y, c) == y:
                self._walk.begin((y, c))
            else:
                self._walk.text = "Ahí no se queda quieto. Pulsa una casilla rodeada."
            self._moved()

    @Slot(int)
    def trouble(self, i: int) -> None:
        """Uno de los cambios con problemas: se pone justo antes y se hace."""
        if self._fits and self._way == "circuit":
            some = L.troubles(self._found[1], self._found[2])
            if 0 <= i < len(some):
                self._walk.begin(some[i]["at"]).flip(some[i]["input"])
                self._moved()

    @Property("QVariant", notify=figured)
    def walk(self) -> dict:
        w = self._walk if self._fits else None
        if w is None:
            return {"on": False}
        ex, k, n = w.ex, len(w.ex.variables), len(w.ex.entradas)
        y, c = w.here or (-1, -1)
        g = L.grid(ex, self._found[2])
        return {"on": True, "grid": g, "row": L.gray(k).index(y) if y >= 0 else -1, "col": L.gray(n).index(c) if c >= 0 else -1, "text": w.text, "free": w.free, "choices": w.choices(), "undo": len(w.calm) > 1 or w.fork is not None,
                "inputs": [{"name": x, "value": L.bits(c, n)[i] if c >= 0 else "", "next": "1" if c >= 0 and L.bits(c, n)[i] == "0" else "0"} for i, x in enumerate(ex.entradas)]}

    @Property("QVariant", notify=figured)
    def waves(self) -> dict:
        w = self._walk if self._fits else None
        return L.waves(w.ex, w.path) if w is not None and len(w.path) > 1 else {}

    # -- practicar
    @Slot(str)
    def practise(self, kind: str) -> None:
        if kind in dict(L.TASKS):
            self._kind = kind
            self._deal()

    @Slot()
    def another(self) -> None:
        self._seed += 1
        self._deal()

    def _deal(self) -> None:
        self._task = L.task(self._kind, self._seed)
        self._mine, self._verdict, self._shown = "", None, False
        self.changed.emit()

    @Slot(str)
    def answer(self, text: str) -> None:
        self._mine, self._verdict = text, None
        self.changed.emit()

    @Slot()
    def judge(self) -> None:
        if self._task is not None:
            try:
                self._verdict = L.judge(self._mine, self._task)
            except (AcademicCoreError, ValueError) as exc:
                self._verdict = (False, L.failure(exc))
            self.changed.emit()

    @Slot()
    def reveal(self) -> None:
        self._shown = not self._shown
        self.changed.emit()

    @Slot()
    def study(self) -> None:
        t = self._task
        if t is None:
            return
        if t.ex is not None:
            self._way, self._text, self._one = "circuit", t.given, -1
        else:
            self._way, self._sheet, self._two, self._raw = "table", L.read(t.given), -1, False
            self._opt["codes"] = ""
        self._renew()

    # -- lo que se ve
    @Property("QVariant", notify=changed)
    def ask(self) -> dict:
        s, circuit = self._sheet, self._way == "circuit"
        return {"ways": [{"id": i, "text": t} for i, t in WAYS], "way": self._way, "examples": [n for n, _t in (L.CIRCUITS if circuit else L.TABLES)], "example": self._one if circuit else self._two, "circuit": self._text,
                "inputs": " ".join(s.inputs), "outputs": " ".join(s.outputs), "moore": s.moore, "heads": ["Estado", *s.heads(), *([" ".join(s.outputs)] if s.moore and s.outputs else [])], "rows": [[e, *cells, *([z] if s.moore and s.outputs else [])] for e, cells, z in s.rows], "text": s.text(), "raw": self._raw, "full": len(s.rows) >= L.MAX_STATES,
                "wrong": self._wrong or self._message, "sections": [{"id": i, "text": t} for i, t in SECTIONS], "section": self._section, "opt": dict(self._opt)}

    @Property("QVariant", notify=changed)
    def view(self) -> dict:
        if not self._fits:
            return {"ready": False}
        _given, ex, a, d = self._found
        return {"ready": True, **(self._analysis(ex, a, d) if self._way == "circuit" else self._design(ex, d))}

    def _analysis(self, ex, a, c) -> dict:
        some = L.troubles(ex, a)
        k, n = len(ex.variables), len(ex.entradas)
        out = {"facts": [{"name": "Variables de estado", "value": " ".join(ex.variables), "note": f"entradas {' '.join(ex.entradas)}"}, {"name": "Estados quietos", "value": str(len(a.estables)), "note": f"de {1 << k + n}"},
                         *({"name": name, "value": str(m := sum(t["kind"] == key for t in some)), "note": "" if m else "ninguna"} for key, name in _TONES)],
               "troubles": [[t["from"], t["ins"], t["to"], {"critica": "Carrera crítica", "oscila": "Oscila", "no_critica": "Carrera sin peligro", "ciclo": "Da un rodeo"}[t["kind"]]] for t in some], "heads": [f"Desde {L.together(ex.variables)}", L.together(ex.entradas), "Puede acabar en", "Qué pasa"],
               "next": [f"{y} = {L.said(e)}" for y, e in zip(ex.variables, ex.ecuaciones, strict=True)] if c.latches else [],
               "empty": f"Con {L.together(ex.entradas)} = {', '.join(L.bits(x, n) for x in a.columnas_sin_estable)} no hay ningún estado quieto." if a.columnas_sin_estable else ""}
        bad = [f"{p.variable} con {L.together(ex.variables)} = {L.bits(p.codigo, k)} y {L.together(ex.entradas)} = {L.bits(p.comb, n)}" for p in c.forbidden]
        out["forbidden"] = "" if not c.latches else "S y R nunca se activan a la vez." if not bad else "S y R se activan a la vez en " + "; ".join(bad[:4]) + (f" y {len(bad) - 4} más." if len(bad) > 4 else ".")
        out["clash"] = bool(bad)
        return out

    def _design(self, ex, d) -> dict:
        r, t = d.small, d.table
        n = len(t.entradas)
        kept, was = len(r.clases), len(t.estados)
        out = {"facts": [{"name": "Filas", "value": f"{was} → {kept}" if kept < was else str(was), "note": "" if kept < was else "no se puede juntar ninguna"}],
               "stairs": L.stairs(t, r), "most": "Grupos lo más grandes posible: " + ", ".join(f"({' '.join(m)})" for m in r.maximos) + ".", "groups": "Se quedan: " + ", ".join(f"({' '.join(c)})" for c in r.clases) + ".",
               "others": len(r.cubiertas) - 1, "sure": r.certificada, "small": L.flow_grid(d.used, d.given.codigos if d.given else None, d.given.bits if d.given else 0), "used": self._opt["reduce"],
               "gone": "Casillas a las que no se puede llegar cambiando una entrada cada vez: " + ", ".join(f"{e} con {L.bits(c, n)}" for e, c in d.gone) + "." if d.gone else "",
               "merged": [f"{e} junta {', '.join(g)}" for e, g in d.names.items() if len(g) > 1], "refused": d.refused, "built": d.given is not None, "order": " ".join(d.used.estados)}
        out["hazards"] = [f"Desde {h.estado} con {L.bits(h.comb, n)}, cambiando {h.entrada}: una vez lleva a {h.una}; tres, a {h.tres}." for h in d.hazards]
        out["unsure"] = d.unsure
        if d.given is None:
            return out
        k = d.given.bits
        eqs = [f"{y} = {L.said(e)}" for y, e in zip(ex.variables, ex.ecuaciones, strict=True)]
        latches = [x for q in d.latches for x in (f"S{q.variable[1:]} = {L.said(q.s.expr)}", f"R{q.variable[1:]} = {L.said(q.r.expr)}")]
        out["facts"] += [{"name": "Variables de estado", "value": str(k), "note": " ".join(ex.variables)}, {"name": "Rodeos", "value": str(d.given.ciclos), "note": "cambios que pasan por otro código" if d.given.ciclos else "todos los cambios van directos"}, {"name": "Riesgos esenciales", "value": str(len(d.hazards)), "note": ""}]
        out |= {"codes": "    ".join(f"{e} = {L.bits(v, k)}" for e, v in d.given.codigos.items()), "coded": L.code_grid(d.given), "vars": L.together(ex.variables), "best": d.given.busqueda_completa,
                "equations": [*(latches or eqs), *(f"{f.nombre} = {L.said(f.expr)}" for f in d.eqs.salidas)], "works": d.works, "spare": any(q.conflictos for q in d.latches), "late": self._late(d)}
        return out

    def _late(self, d) -> dict:
        if d.latches:
            return {"text": "", "tone": ""}
        if d.late is None:
            return {"text": "No se ha podido comprobar qué pasa con cualquier retardo en las puertas: hay demasiadas cambiando a la vez.", "tone": "warn"}
        n = len(d.used.entradas)
        bad = [x for x in d.late if not x.solo_oscila]
        if not d.late:
            return {"text": "✓ Aguanta cualquier retardo en las puertas: siempre acaba donde debe.", "tone": "good"}
        some = [f"{x.estado} → {x.esperado} con {L.together(d.used.entradas)} {L.bits(x.comb, n)} → {L.bits(x.nueva, n)}" for x in (bad or d.late)]
        tail = "; ".join(some[:4]) + (f" y {len(some) - 4} más" if len(some) > 4 else "") + "."
        if bad:
            return {"text": "Con algunos retardos en las puertas puede acabar mal: " + tail + " Se arregla retrasando el lazo de las variables de estado.", "tone": "bad"}
        return {"text": "Con algunos retardos en las puertas puede oscilar: " + tail, "tone": "warn"}

    @Property("QVariant", notify=changed)
    def hand(self) -> dict:
        t, v = self._task, self._verdict
        return {"kinds": [{"id": i, "text": n} for i, n in L.TASKS], "kind": self._kind if t else "", "text": t.text if t else "", "given": t.given if t else "", "mine": self._mine, "said": v[1] if v else "", "good": bool(v and v[0]),
                "solution": t.answer if t and self._shown else "", "shown": self._shown, "tall": bool(t) and t.kind == "build"}


__all__ = ["LogicAsyncBridge"]
