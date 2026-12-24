# SPDX-License-Identifier: MIT
"""El puente del logigrama (``logicdraw``): el dibujo, lo elegido, lo que se prueba y lo que se dice del circuito.

El lienzo es ``qml_digital_canvas.Board``; las cuentas, de ``application.logic_drawing`` y del motor digital."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Property, QBuffer, QObject, QUrl, Signal, Slot
from PySide6.QtGui import QGuiApplication, QImage, QPainter
from PySide6.QtWidgets import QFileDialog

from academic_core.application import logic_drawing as D
from academic_core.application import logic_parts as P
from academic_core.application import logic_waves as W
from academic_core.application.digital_design import FLIPFLOPS, GATES, INPUT, JOIN, LABEL, NOTE, OUTPUT, SPLIT, DigitalDesign
from academic_core.application.digital_galeria import EJEMPLOS, ejemplo
from academic_core.application.digital_intercambio import blif_a_diseno, diseno_a_blif
from academic_core.application.digital_marca_imagen import incrustar_png, incrustar_svg
from academic_core.domain.digital import descripcion
from academic_core.domain.digital.esquema import MSI
from academic_core.errors import AcademicCoreError, ValidationError

from .save_file import save
from . import digital_geometria as G
from . import textos_digital as TX
from . import theme
from .digital_orden import ordenar
from .digital_svg import esquema_svg
from .qml_devices import _Saved
from .qml_digital_canvas import Board

_KEPT = 200_000                                             # un dibujo mayor no se guarda para la próxima vez
_FILE = 5_000_000
_WAVES = {"Contador síncrono", "Contador de rizado", "Registro de desplazamiento", "Detector de flanco", "JK con borrado", "Latch SR de NAND"}
_FULL = {"NOT": "Inversor", "BUFIF1": "Buffer de tres estados", "BUFIF0": "Buffer de tres estados", "LABEL": "Etiqueta de red", "NOTE": "Nota", "SPLIT": "Separador de bus", "JOIN": "Unión de bus", "PULLUP": "Resistencia de pull-up", "INPUT": "Entrada", "OUTPUT": "Salida"}
_VIEWS = (("sonda", "Su valor"), ("led", "LED"), ("barra", "Barra de LED"), ("7seg", "7 segmentos"), ("hex", "Cifra hexadecimal"), ("matriz", "Matriz de LED"))
_BASES = (("hex", "Hexadecimal"), ("dec", "Decimal"), ("bin", "Binario"), ("sdec", "Decimal con signo"))


def _examples() -> list[tuple[str, object]]:
    return [*((TX.mensaje(e.titulo) if not isinstance(e.titulo, str) else str(e.titulo), e.id) for e in EJEMPLOS), *((name, text) for name, text, *_x in W.EXAMPLES if name in _WAVES)]


def _work(text: str, known: tuple | None, moved: tuple | None) -> tuple:
    """Lo que es (si ha cambiado el dibujo) y lo que ha pasado al tocar una entrada."""
    design = DigitalDesign.from_json(text)
    if known is None:
        facts, states, refused = D.look(design), None, ""
        if facts.kind == "memory" and not facts.problem:
            try:
                states = D.states(design)
            except ValidationError as exc:
                refused = D._said(exc)
        known = (facts, states, refused)
    steps, risks = [], []
    if moved is not None:
        before, after, state = moved
        try:
            steps = D.spread(design, before, after, state)
        except ValidationError:
            steps = []                                      # tres estados o un lazo que no para: no hay pasos que contar
        try:
            risks = D.risks(design, before, after) if len(design.elements) <= 60 else []
        except ValidationError:
            risks = []
        except AcademicCoreError as exc:
            if "STATE_LIMIT" not in str(exc):
                raise
            risks = [("Carreras", False, "no se han mirado, porque cambian demasiadas puertas a la vez. Prueba a cambiar un solo bit.")]
    return known, steps, risks


class LogicDrawBridge(_Saved):
    changed = Signal()
    figured = Signal()
    said = Signal(str)
    pickedChanged = Signal()
    KEY = "digital/drawing"

    def __init__(self, nav, place, table, waves, parent=None) -> None:
        self.cycle = self.pace = self.loops = self.ripple = self.faults = None  # los pone quien monta la pantalla
        self.place, self.table, self.waves = place, table, waves
        self._board = Board()
        self._name, self._example = "", 0
        self._message_ = ""                                 # lo último que ha dicho el lienzo
        self._bad = False
        self._known: tuple | None = None
        self._moved: tuple | None = None
        self._steps: list[D.Step] = []
        self._risks: list = []
        self._at = -1                                       # el paso que se mira; -1, el final
        self._asked, self._verdict = "", None
        self._touched, self._previous = False, None         # el dibujo hecho a mano que ha quitado otro: (texto, ejemplo)
        self._fresh = True                                  # hay que encajarlo cuando se vea
        self._fitted: tuple | None = None                   # el ancho y la vista con que se encajó
        super().__init__(nav, parent)
        self._board.setParent(self)
        if not self._board.design.elements:
            self._open_design(ejemplo(EJEMPLOS[0].id))
        b = self._board
        b.changed.connect(self._edited)
        b.hint.connect(self._hint)
        b.selection_changed.connect(self._selected)
        b.toggled.connect(self._toggled)

    # -- guardar
    def _load(self, d: dict) -> None:
        design = DigitalDesign.from_json(str(d["design"]))
        self._open_design(design)
        self._example = int(d["example"])
        self._board.set_style("iec" if d["style"] == "iec" else "ansi")
        self._board.names = bool(d["names"])
        self._board.set_live(bool(d["live"]))
        self._asked = str(d["asked"])

    def _save(self) -> None:
        text = self._board.design.to_json()
        if len(text) <= _KEPT:
            self._keep({"design": text, "example": self._example, "style": self._board.style_id, "names": self._board.names, "live": self._board.live, "asked": self._asked})

    # -- calcular
    def _job(self) -> tuple:
        text = self._board.design.to_json()
        return (text, repr(self._moved)), _work, text, self._known, self._moved

    def _put(self, found: tuple) -> None:
        self._known, self._steps, self._risks = found

    @Slot()
    def start(self) -> None:
        self._open = True
        self._again()

    def _open_design(self, design: DigitalDesign, live: bool | None = None) -> None:
        on = self._board.live if live is None else live
        if self._touched and self._board.design.elements:
            self._previous = (self._board.design.to_json(), self._example)
        self._board.set_design(design)
        self._board.set_live(on)
        self._touched = False                               # el lienzo también avisa de este cambio
        self._forget()
        self._fresh = True

    def _forget(self) -> None:
        self._known, self._moved, self._steps, self._risks, self._at, self._verdict = None, None, [], [], -1, None
        self._message_, self._bad = "", False
        self._board.resaltar([])

    def _edited(self) -> None:
        self._touched = True
        self._forget()
        if self._board.live:                                # al deshacer mientras se prueba
            self._board.set_live(True)
        self._save()
        self._again()
        self.pickedChanged.emit()

    def _hint(self, text: str) -> None:
        self._message_, self._bad = text, False
        self.changed.emit()

    def _selected(self) -> None:
        self.pickedChanged.emit()

    def _toggled(self, before: dict, after: dict, state: dict) -> None:
        self._moved, self._at = (before, after, state), -1
        self._board.resaltar([])
        self._message_, self._bad = "", False
        self._again()

    def _refuse(self, exc) -> None:
        self._message_, self._bad = D._said(exc), True
        self.changed.emit()

    # -- lo que se ve
    @Property(QObject, constant=True)
    def board(self) -> QObject:
        return self._board

    @Property("QVariant", constant=True)
    def parts(self) -> dict:
        return {"quick": [{"id": k, "text": P.NAMES[k] if k not in ("DFF",) else "D"} for k in P.QUICK],
                "groups": [{"name": g, "rows": [{"id": k, "text": n} for k, n in rows]} for g, rows in P.GROUPS], "examples": [n for n, _x in _examples()]}

    @Property("QVariant", notify=changed)
    def ask(self) -> dict:
        b = self._board
        return {"now": self._example, "live": b.live, "iec": b.style_id == "iec", "names": b.names, "undo": b.history.undo_label or "", "redo": b.history.redo_label or "", "said": self._message_, "bad": self._bad, "empty": not b.design.elements, "asked": self._asked, "previous": self._previous is not None}

    @Property("QVariant", notify=pickedChanged)
    def picked(self) -> dict:
        """Lo elegido: su nombre, sus datos y a qué está conectado."""
        b = self._board
        ids = [k for k in b.design.elements if k in b.selection.ids]
        if len(ids) != 1:
            return {"many": len(ids), "id": "", "title": f"{len(ids)} elementos" if ids else "", "fields": [], "about": "", "note": ""}
        eid, e = ids[0], b.design.elements[ids[0]]
        t = e["type"]
        block = t == MSI
        title = P.NAMES.get("=" + e.get("componente", "")) if block else _FULL.get(t) or P.NAMES.get(t) or t
        if t in GATES and t != "NOT":
            title = f"Puerta {t}"
        f = [{"id": "name", "label": "Nombre", "kind": "text", "value": eid, "options": []}]
        number = lambda k, label, v: {"id": k, "label": label, "kind": "int", "value": str(v), "options": []}  # noqa: E731
        pick = lambda k, label, rows, v: {"id": k, "label": label, "kind": "choice", "value": v, "options": [{"id": a, "text": c} for a, c in rows]}  # noqa: E731
        if t in GATES and t != "NOT":
            f.append(number("n", "Entradas", e["n"]))
        elif t in FLIPFLOPS:
            f.append(pick("flanco", "Abierto con" if t == "DLATCH" else "Flanco", (("asc", "Habilitación a 1"), ("desc", "Habilitación a 0")) if t == "DLATCH" else (("asc", "De subida"), ("desc", "De bajada")), e.get("flanco", "asc")))
            f.append(pick("inicial", "Empieza en", (("0", "0"), ("1", "1"), ("X", "Sin definir")), str(e.get("inicial", 0))))
            f.append({"id": "asincronas", "label": "Borrado y puesta a 1 (actúan a 0)", "kind": "bool", "value": bool(e.get("asincronas")), "options": []})
        elif t in (INPUT, OUTPUT, SPLIT, JOIN):
            f.append(number("width", "Bits", e.get("width", 1)))
            if t == OUTPUT:
                f.append(pick("vista", "Se ve como", _VIEWS, e.get("vista", "sonda")))
                if e.get("vista", "sonda") == "sonda" and e.get("width", 1) > 1:
                    f.append(pick("base", "Base", _BASES, e.get("base", "hex")))
                if e.get("vista") == "matriz":
                    f.append(number("filas", "Filas", e.get("filas", 1)))
        elif t == LABEL:
            f.append({"id": "net", "label": "Red", "kind": "text", "value": e["net"], "options": []})
        elif t == NOTE:
            f.append({"id": "text", "label": "Texto", "kind": "text", "value": e.get("text", ""), "options": []})
        elif block:
            f += [{**x, "id": "p:" + x["id"], "options": [{"id": o, "text": o.capitalize()} for o in x["options"]]} for x in P.block_fields(e["componente"], e.get("params", {}))]
        if t in (NOTE, LABEL):
            f = f[1:]
        about = descripcion.describir({**b.design.elements}, b.design.wires)[list(b.design.elements).index(eid)]
        return {"many": 1, "id": eid, "title": title, "fields": f, "about": about, "note": TX.mensaje(_help(e["componente"])) if block else ""}

    def _findings(self) -> list[dict]:
        out = []
        for i, h in enumerate(self._board.findings):
            if h.regla == "DRC-04" and self._board.live:
                continue
            fix = TX.mensaje(h.arreglo) if h.arreglo else ""
            out.append({"at": i, "grave": h.gravedad, "where": h.elemento if h.elemento in self._board.design.elements else "", "text": f"{h.elemento}: {TX.mensaje(h.mensaje)}" if h.elemento != "*" else TX.mensaje(h.mensaje), "fix": fix, "can": self._board.design.arreglable(h)})
        return out

    @Property("QVariant", notify=changed)
    def view(self) -> dict:
        b, (facts, states, refused) = self._board, self._known or (D.Facts(problem=" "), None, "")
        ready = self._known is not None and bool(b.design.elements)
        out = {"ready": ready, "problem": facts.problem.strip() if ready else "", "kind": facts.kind, "findings": self._findings(), "inputs": self._inputs(), "steps": [], "risks": [], "table": {}, "states": {}, "facts": [], "path": [], "renamed": facts.renamed, "toTable": bool(facts.table), "refused": refused,
               "error": self._message, "at": self._at, "photo": b.photo is not None, "verdict": {"good": self._verdict[0], "text": self._verdict[1], "show": bool(self._verdict[2])} if self._verdict else {}}
        if not ready or facts.problem and facts.kind == "gates":
            return out
        name = lambda k: k.replace("_", "") if k.rsplit("_", 1)[-1].isdigit() else k  # noqa: E731
        if facts.rows:
            now = self._row(facts.inputs) if b.live else -1
            out["table"] = {"inputs": [name(k) for k in facts.inputs], "outs": [name(k) for k in facts.outs], "rows": [[*a, *z] for a, z in facts.rows], "now": now}
        if states is not None:
            now = "".join(str(b.live_value(b.design.source_of(k, 0) if b.design.elements.get(k, {}).get("type") == OUTPUT else k)) for k in states.flips) if b.live else ""
            out["states"] = {"flips": " ".join(name(k) for k in states.flips), "inputs": [name(k) for k in states.inputs], "outs": [name(k) for k in states.outs], "rows": [list(r) for r in states.rows], "now": now, "count": len({r[0] for r in states.rows})}
        gates = {k: n for k, n in facts.count.items() if k in GATES}
        flips = {k: n for k, n in facts.count.items() if k in FLIPFLOPS}
        if gates:
            out["facts"].append({"name": "Puertas", "value": str(sum(gates.values())), "note": ", ".join(f"{n} {k}" for k, n in gates.items())})
            out["facts"].append({"name": "Entradas de puerta", "value": str(facts.wires), "note": "los cables que les llegan"})
        if flips:
            out["facts"].append({"name": "Biestables", "value": str(sum(flips.values())), "note": ", ".join(f"{n} {P.NAMES[k].split()[-1]}" for k, n in flips.items())})
        if facts.levels is not None and facts.path:
            out["facts"].append({"name": "Camino más largo", "value": f"{facts.levels} puerta{'s' if facts.levels != 1 else ''}", "note": " → ".join(facts.path)})
            out["path"] = list(facts.path)
        if facts.transistors:
            out["facts"].append({"name": "Transistores CMOS", "value": f"≈ {facts.transistors}", "note": "NAND y NOR, 2 por entrada; AND y OR, 2 más; XOR, 12"})
        out["steps"] = [{"at": f"{s.at}", "text": f"{s.name}: {s.before} → {s.after}", "why": s.why} for s in self._steps]
        out["risks"] = [{"name": n, "good": good, "text": text} for n, good, text in self._risks]
        return out

    def _inputs(self) -> list[dict]:
        b = self._board
        return [{"id": k, "wide": e.get("width", 1) > 1, "value": f"{b.live_inputs.get(k, 0):X}", "most": (1 << e.get("width", 1)) - 1} for k, e in b.design.elements.items() if e["type"] == INPUT]

    def _row(self, inputs: tuple[str, ...]) -> int:
        values, els = self._board.live_inputs, self._board.design.elements
        m = 0
        for k in inputs:
            home, _s, bit = k.rpartition("_")
            v = values.get(k, 0) if k in els else values.get(home, 0) >> int(bit)
            m = m << 1 | v & 1
        return m

    # -- dibujar
    @Slot(result=bool)
    def settle(self) -> bool:
        """Encaja el dibujo la primera vez que se ve, y otra vez si el hueco cambia y nadie ha movido la vista; devuelve si lo ha hecho."""
        vp, wide = self._board.vp, self._board.width()
        moved = self._fitted is None or self._fitted[1:] != (vp.zoom, vp.pan_x, vp.pan_y)
        if wide > 50 and (self._fresh or not moved and self._fitted[0] != wide):
            self._fresh = False
            self._board.fit()
            if self._board.vp.zoom > 1.3:
                self._board.zoom(1.3 / self._board.vp.zoom)
            self._fitted = (wide, vp.zoom, vp.pan_x, vp.pan_y)
            return True
        return False

    @Slot(int)
    def example(self, i: int) -> None:
        name, what = _examples()[i]
        if any(what == e.id for e in EJEMPLOS):
            design = ejemplo(what)
        else:
            design = D.from_text(what)
            ordenar(design)
        self._open_design(design)
        self._example, self._name = i, name
        self._after()

    def _after(self) -> None:
        self.settle()
        self._save()
        self._again()
        self.pickedChanged.emit()

    @Slot()
    def previous(self) -> None:
        """El dibujo hecho a mano al que ha sustituido un ejemplo, un fichero u otra parte."""
        if self._previous is not None:
            text, example = self._previous
            self._previous = None
            self._open_design(DigitalDesign.from_json(text))
            self._example, self._touched = example, True
            self._after()

    @Slot()
    def new(self) -> None:
        self._open_design(DigitalDesign(), live=False)
        self._example, self._name = -1, ""
        self._after()

    @Slot(str)
    def add(self, kind: str) -> None:
        """A la derecha de lo elegido o, si no, en un hueco de lo que se ve."""
        b = self._board
        if kind not in P.NAMES:
            return
        if b.live:
            b.set_live(False)
        block = kind[1:] if kind.startswith("=") else ""
        w, h = G.tamano_local({"type": MSI, "componente": block, "params": P.M.PLANTILLAS.get(block, {})} if block else {"type": kind, "n": 2, "width": 4, "text": "nota"})
        chosen = next(iter(b.selection), None) if len(b.selection) == 1 else None
        view = b.vp.visible_grid_box(b.width(), b.height())
        if chosen and kind not in ("INPUT", "CONST0", "CONST1"):
            c = G.caja(b.design.elements[chosen])
            x, y = int(c.x1) + 4, round((c.y0 + c.y1 - h) / 2)
        elif chosen:
            c = G.caja(b.design.elements[chosen])
            x, y = int(c.x0), int(c.y1) + 2
        elif not b.design.elements:
            x, y = 4, 4
        else:
            x, y = max(1, round(view.x0 + (2 if kind == "INPUT" else max(2, (view.x1 - view.x0 - w) / 2)))), max(1, round(view.y0 + 2))
        for _ in range(200):
            box = G.Bounds(x - 0.9, y - 0.9, x + w + 0.9, y + h + 0.9)
            if not any(G.caja(e).intersects(box) for e in b.design.elements.values()):
                break
            y += 1
        eid = b.place_msi(block, P.M.PLANTILLAS.get(block, {}), x, y) if block else b.place(kind, x, y)
        if eid and not (view.x0 <= x and x + w <= view.x1 and view.y0 <= y and y + h <= view.y1):
            b.center_on(eid)

    @Slot(str)
    def act(self, what: str) -> None:
        b = self._board
        if what == "tidy":
            b._do("ordenar", ordenar, b.design)
            b.fit()
            return
        if what == "twice":
            ids = list(b.selection)
            if ids:
                got = b._do("duplicar", b.design.paste, b.design.fragment(ids))
                if got:
                    b.select(got)
            return
        if what.startswith("align:") and len(b.selection) > 1:
            b.align_selection(what[6:])
            return
        acts = {"undo": b.undo, "redo": b.redo, "delete": b.delete_selection, "rotate": b.rotate_selection, "flip": b.flip_selection, "copy": b.copy_selection, "paste": b.paste, "all": b.select_all, "fit": b.fit, "in": lambda: b.zoom(1.25), "out": lambda: b.zoom(0.8)}
        if what in acts:
            acts[what]()
            self.changed.emit()

    @Slot(str, str)
    def put(self, field: str, text: str) -> None:
        """Un dato de lo elegido."""
        b = self._board
        if len(b.selection) != 1:
            return
        eid = next(iter(b.selection))
        e, text = b.design.elements[eid], text.strip()

        def whole(low: int, high: int) -> int:
            if not text.isdigit() or not low <= int(text) <= high:
                raise ValidationError(f"Tiene que ser un número entero de {low} a {high}.")
            return int(text)

        def look(**new) -> None:
            now = {"vista": e.get("vista", "sonda"), "filas": e.get("filas"), "base": e.get("base"), **new}
            if now["vista"] == "7seg" and e.get("width", 1) not in (7, 8) or now["vista"] == "hex" and e.get("width", 1) != 4 or now["vista"] == "led" and e.get("width", 1) != 1:
                if b.design.source_of(eid, 0) is not None:
                    raise ValidationError({"7seg": "Un 7 segmentos necesita un bus de 7 u 8 bits.", "hex": "Una cifra hexadecimal necesita un bus de 4 bits.", "led": "Un LED es de un bit."}[now["vista"]])
                e["width"] = {"7seg": 7, "hex": 4, "led": 1}[now["vista"]]
                if e["width"] == 1:
                    e.pop("width")
            if now["vista"] == "matriz":
                now["filas"] = now["filas"] or 1
            else:
                now["filas"] = None
            if now["vista"] != "sonda":
                now["base"] = None
            b.design.set_vista(eid, **now)

        def make() -> None:
            d = b.design
            if field == "name":
                d.rename(eid, text)
            elif field == "n":
                d.set_arity(eid, whole(2, 8))
            elif field == "width":
                d.set_width(eid, whole(2 if e["type"] in (SPLIT, JOIN) else 1, 32))
            elif field in ("flanco", "inicial", "asincronas"):
                d.set_flipflop(eid, **{field: text == "1" if field == "asincronas" else int(text) if field == "inicial" and text != "X" else text})
            elif field == "vista":
                look(vista=text)
            elif field == "base":
                look(base=text)
            elif field == "filas":
                look(filas=whole(1, 32))
            elif field == "net":
                d.set_net(eid, text)
            elif field == "text":
                d.set_text(eid, text)
            elif field.startswith("p:"):
                key = field[2:]
                params = {**P.M.PLANTILLAS.get(e["componente"], {}), **e.get("params", {})}
                d.set_msi(eid, {**params, key: P.block_value(params[key], text)})
        done = b._do("cambiar", make)
        if done is None:
            self._bad = True
            self.changed.emit()
            self.pickedChanged.emit()
        elif field == "name" and text in b.design.elements:
            b.select([text])

    @Slot(int)
    def fix(self, i: int) -> None:
        found = self._board.findings
        if 0 <= i < len(found):
            self._board.fix(found[i])

    @Slot(str)
    def show(self, eid: str) -> None:
        self._board.select([eid])
        self._board.center_on(eid)

    @Slot("QVariantList")
    def light(self, ids: list) -> None:
        self._board.resaltar(ids)

    @Slot(bool)
    def symbols(self, iec: bool) -> None:
        self._board.set_style("iec" if iec else "ansi")
        self._save()
        self.changed.emit()

    @Slot(bool)
    def showNames(self, on: bool) -> None:  # noqa: N802
        self._board.names = on
        self._board.update()
        self._save()
        self.changed.emit()

    # -- probar
    @Slot(bool)
    def live(self, on: bool) -> None:
        if on == self._board.live:
            return
        self._moved, self._steps, self._risks, self._at, self._message_, self._bad = None, [], [], -1, "", False
        self._board._drop_wire()
        self._board.set_tool("select")
        self._message_ = ""
        self._board.resaltar([])
        self._board.set_live(on)
        self._message_ = ""
        self._save()
        self._again()
        self.pickedChanged.emit()

    @Slot(str, str)
    def give(self, eid: str, text: str) -> None:
        """El valor de una entrada: vacío la invierte; en un bus, en hexadecimal."""
        b = self._board
        e = b.design.elements.get(eid)
        if e is None or e["type"] != INPUT or not b.live:
            return
        if not text:
            b.toggle_input(eid)
            return
        try:
            v = int(text, 16)
        except ValueError:
            v = -1
        if not 0 <= v < 1 << e.get("width", 1):
            self._refuse(ValidationError(f"{eid} va de 0 a {(1 << e.get('width', 1)) - 1:X}, en hexadecimal."))
            return
        b.give({eid: v})

    @Slot(int)
    def row(self, m: int) -> None:
        """Las entradas de esa fila de la tabla."""
        facts = self._known[0] if self._known else None
        if facts is None or not facts.rows:
            return
        if not self._board.live:
            self.live(True)
        values: dict[str, int] = {}
        for k, bit in zip(facts.inputs, facts.rows[m][0]):
            home, _s, at = k.rpartition("_")
            if k in self._board.design.elements:
                values[k] = int(bit)
            else:
                values[home] = values.get(home, 0) | int(bit) << int(at)
        self._board.give(values)

    @Slot()
    def restart(self) -> None:
        """Los biestables, otra vez en su valor inicial."""
        self._moved, self._steps, self._risks, self._at = None, [], [], -1
        self._board.resaltar([])
        self._board.reiniciar_vivo()
        self._again()

    @Slot(int)
    def step(self, i: int) -> None:
        """El circuito tras ese paso: lo que ya ha cambiado y el camino por el que ha llegado; -1, el final."""
        b = self._board
        if not self._steps or self._moved is None:
            return
        self._at = i = i if 0 <= i < len(self._steps) else -1
        if i < 0:
            b._update_live()
            b.resaltar([])
        else:
            values = {k: str(v) for k, v in self._moved[2].items()}
            for s in self._steps[:i + 1]:
                values[s.net] = s.after
            for o, e in b.design.elements.items():
                if e["type"] == OUTPUT and (src := b.design.source_of(o, 0)) in values:
                    values[o] = values[src]
            b._live_values = values
            b.resaltar(self._steps[i].path)
        b.update()
        self.changed.emit()

    @Slot(str)
    def check(self, text: str) -> None:
        self._asked = text.strip()
        self._verdict = None
        if self._asked:
            try:
                self._verdict = D.compare(self._board.design, self._asked)
            except ValidationError as exc:
                self._verdict = (False, D._said(exc), {})
        self._save()
        self.changed.emit()

    @Slot()
    def showCase(self) -> None:  # noqa: N802
        """Pone en el dibujo las entradas en las que no coincide con la función."""
        if self._verdict and self._verdict[2]:
            verdict = self._verdict
            self.live(True)
            self._board.give(verdict[2])
            self._verdict = verdict
            self.changed.emit()

    # -- de aquí a otras partes
    @Slot(str)
    def write(self, text: str) -> None:
        """El circuito escrito, dibujado."""
        try:
            design = D.from_text(text)
            ordenar(design)
        except ValidationError as exc:
            self._refuse(exc)
            return
        self._open_design(design)
        self._example = -1
        self._after()

    @Slot()
    def toStates(self) -> None:  # noqa: N802
        self.cycle.fromDrawing()
        self.place.go("states")

    @Slot()
    def toTimes(self) -> None:  # noqa: N802
        self.pace.fromDrawing()
        self.place.go("times")

    @Slot()
    def toFaults(self) -> None:  # noqa: N802
        self.faults.fromDrawing()
        self.table.go("faults")
        self.place.go("table")

    @Slot()
    def toRipple(self) -> None:  # noqa: N802
        self.ripple.show(True)
        self.ripple.fromDrawing()
        self.place.go("async")

    @Slot()
    def toAsync(self) -> None:  # noqa: N802
        self.ripple.show(False)
        self.loops.fromDrawing()
        self.place.go("async")

    def take(self, design: DigitalDesign) -> None:
        """Un circuito ya hecho en otra parte."""
        self._open_design(design)
        self._example = -1
        self._after()

    @Slot(str)
    def block(self, kind: str) -> None:
        """La función de la tabla, con un multiplexor, un decodificador o una memoria."""
        try:
            design = self.table.block(kind)
            ordenar(design)
        except ValidationError as exc:
            self._refuse(exc)
        else:
            self.take(design)
        self.place.go("draw")

    # -- calcar una foto
    def trace(self, image: QImage) -> None:
        """La foto, de fondo en un dibujo nuevo."""
        self.new()
        self._board.lay(image)
        self._fresh = True
        self.live(False)
        self.changed.emit()

    @Slot(float)
    def tracing(self, times: float) -> None:
        """El tamaño de la foto respecto a las piezas; 0 la quita."""
        self._board.lay(None) if times <= 0 else self._board.stretch(times)
        self.changed.emit()

    @Slot(result=str)
    def text(self) -> str:
        try:
            return D.to_text(self._board.design)
        except ValidationError as exc:
            self._refuse(exc)
            return ""

    @Slot()
    def toWaves(self) -> None:  # noqa: N802
        text = self.text()
        if text:
            self.waves.bring(text)
            self.place.go("waves")

    @Slot()
    def toTable(self) -> None:  # noqa: N802
        facts = self._known[0] if self._known else None
        if facts is not None and facts.table:
            self.table.go("study")
            self.table.write(facts.table)
            self.place.go("table")

    # -- ficheros
    @Slot()
    def copyText(self) -> None:  # noqa: N802
        text = self.text()
        if text:
            QGuiApplication.clipboard().setText(text)
            self.said.emit("Circuito copiado, como texto")

    @Slot()
    def browse(self) -> None:
        path, _filter = QFileDialog.getOpenFileName(None, "Abrir un logigrama", "", "Logigramas (*.json *.blif);;Todos (*)")
        if path:
            self.open(path)

    @Slot(str)
    def open(self, path: str) -> None:
        file = Path(QUrl(path).toLocalFile() if path.startswith("file:") else path)
        try:
            if file.stat().st_size > _FILE:
                raise ValidationError("El fichero es demasiado grande.")
            raw = file.read_bytes()
            if file.suffix.lower() == ".blif":
                design = blif_a_diseno(raw.decode("utf-8")).diseno
                ordenar(design)
            else:
                design = DigitalDesign.from_json(raw)
        except OSError:
            self._refuse(ValidationError("No se ha podido leer el fichero."))
            return
        except UnicodeDecodeError:
            self._refuse(ValidationError("El fichero no es de texto."))
            return
        except ValidationError as exc:
            self._refuse(exc)
            return
        self._open_design(design)
        self._example, self._name = -1, file.stem
        self._after()

    @Slot(str)
    def export(self, kind: str) -> None:
        what = {"json": "Logigrama (*.json)", "svg": "Dibujo (*.svg)", "png": "Imagen (*.png)", "blif": "BLIF (*.blif)"}
        if kind in what:
            path, _filter = QFileDialog.getSaveFileName(None, "Guardar el logigrama", f"{self._name or 'logigrama'}.{kind}", what[kind])
            if path:
                self.saveTo(path, kind)

    @Slot(str, str)
    def saveTo(self, path: str, kind: str) -> None:  # noqa: N802
        b = self._board
        try:
            if kind == "png":
                box = QBuffer()
                box.open(QBuffer.OpenModeFlag.WriteOnly)
                self.picture().save(box, "PNG")
                save(path, incrustar_png(bytes(box.data()), b.design))      # con el circuito dentro: «Desde una foto» lo recupera
            else:
                text = b.design.to_json() if kind == "json" else incrustar_svg(esquema_svg(b.design, estilo=b.style_id), b.design) if kind == "svg" else diseno_a_blif(b.design)
                save(path, text)
        except OSError:
            self._refuse(ValidationError("No se ha podido guardar ahí."))
            return
        except (ValidationError, ValueError) as exc:
            self._refuse(exc)
            return
        self.said.emit("Logigrama guardado")

    def paper(self, most: float = 6000) -> Board:
        """Una copia del dibujo entero, en claro, sin rejilla ni nada elegido, con el tamaño que pide; ``most``, el ancho que no se pasa."""
        b = _Paper()
        b.set_design(DigitalDesign.from_json(self._board.design.to_json()))
        b.style_id, b.names, b.show_grid, b.show_minimap = self._board.style_id, self._board.names, False, False
        boxes = [G.caja(e) for e in b.design.elements.values()] or [G.Bounds(0, 0, 10, 10)]
        k = min(20.0, most / max(1.0, max(c.x1 for c in boxes) - min(c.x0 for c in boxes) + 6))
        b.resize(*(int(k * (max(getattr(c, a + "1") for c in boxes) - min(getattr(c, a + "0") for c in boxes) + 6)) for a in "xy"))
        b.fit()
        return b

    def picture(self, most: float = 6000) -> QImage:
        """``paper`` en una imagen, a doble resolución."""
        b = self.paper(most)
        image = QImage(2 * b.width(), 2 * b.height(), QImage.Format.Format_RGB32)
        painter = QPainter(image)
        try:
            painter.scale(2, 2)
            b.pintar(painter)
        finally:
            painter.end()
        b.deleteLater()
        return image


class _Paper(Board):
    """El dibujo para un papel: claro aunque la app esté en oscuro, y sin los puntos de aviso de la revisión."""

    def pintar(self, p: QPainter) -> None:
        self._findings = ()
        super().pintar(p)

    def tokens(self):
        return theme.LIGHT


def _help(kind: str):
    return P.M.ayuda_doc(kind)


__all__ = ["LogicDrawBridge"]
