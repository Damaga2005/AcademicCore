# SPDX-License-Identifier: MIT
"""UI-12: puente de «Resolver» (``qml/Bench*.qml``): el circuito que se dibuja o se escribe y lo que se le pregunta.

Aquí solo se guarda el estado de la pantalla. El dibujo es de ``circuit_sketch``, las respuestas de
``circuit_desk`` (que llama al motor) y los ficheros de ``circuit_files``."""

from __future__ import annotations

import json
import re
from decimal import Decimal
from pathlib import Path

from PySide6.QtCore import Property, QObject, Signal, Slot
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import QFileDialog

from academic_core.application import circuit_desk as D
from academic_core.application import circuit_examples as X
from academic_core.application import circuit_files as F
from academic_core.application import circuit_sketch as K
from academic_core.application.circuit_autolayout import draw
from academic_core.application.circuit_scene import G, scene, svg
from academic_core.application.circuit_values import fields, kind_name, new_tail, set_model
from academic_core.application.statement_where import elsewhere
from academic_core.domain.circuits.circuits.lectura_respuesta import magnitud

from .save_file import save
from . import state_store, theme
from .plot import Cursor, Curva, Ejes
from .qml_second_reading import ToolReader
from .qml_subjects import DataBridge

DRAFT_KEY = "circuits/draft"
TOOLS = (("sel", "↖", "Seleccionar", "S"), ("W", "╱", "Cable", "W"), ("R", "R", "Resistencia", "R"), ("C", "C", "Condensador", "C"),
         ("L", "L", "Bobina", "L"), ("V", "V", "Fuente de continua", "V"), ("VA", "V~", "Fuente de alterna", ""),
         ("I", "I", "Fuente de corriente", "I"), ("D", "D", "Diodo", "D"), ("Q", "Q", "Transistor NPN", "Q"),
         ("OA", "▷", "Amplificador operacional", "O"), ("G", "⏚", "Masa", "G"), ("N", "ab", "Nombre de nodo", ""), ("X", "⌫", "Borrar", ""))
MORE = (("QP", "Transistor PNP"), ("M", "MOSFET de canal N"), ("MP", "MOSFET de canal P"), ("S", "Interruptor que cambia en t = 0"),
        ("E", "Fuente de tensión controlada por tensión (E)"), ("GS", "Fuente de corriente controlada por tensión (G)"),
        ("H", "Fuente de tensión controlada por corriente (H)"), ("F", "Fuente de corriente controlada por corriente (F)"))
_SKETCH_TOOL = {"GS": "G"}              # «G» en la barra es la masa; en la netlist, la fuente controlada
HELP = {"sel": "Pulsa un nodo o un componente para calcular en ese punto; Mayús + clic en un segundo nodo para medir entre dos. "
               "Arrastra una pieza para moverla. Con el teclado: flechas para señalar e Intro para pulsar.",
        "W": "Cable: clic en el inicio y clic en el final (hace la esquina solo).",
        "X": "Borrar: pulsa un componente, un tramo de cable, una masa o un nombre.",
        "G": "Masa: pulsa el punto que es el nodo 0.", "N": "Escribe el nombre y pulsa el cable o el pin del nodo.",
        "Q": "Pulsa donde va la base.", "QP": "Pulsa donde va la base.", "M": "Pulsa donde va la puerta.",
        "MP": "Pulsa donde va la puerta.", "OA": "Pulsa donde va la entrada −.",
        "": "Componente: clic en un extremo y clic en el otro (horizontal o vertical). Con el teclado: flechas e Intro. Esc para soltar la herramienta."}
STATEMENT = ("En el circuito de la figura, V1 = 12 V, R1 = 2 kΩ, R2 = 4 kΩ y R3 = 1 kΩ. Calcula la corriente por R3 y la tensión V_b.",
             "V1 a 0\nR1 a b\nR2 b 0\nR3 b 0")
EXPORTS = (("spice", "Netlist SPICE (.cir)", "cir"), ("svg", "Dibujo (.svg)", "svg"), ("latex", "LaTeX, CircuiTikZ (.tex)", "tex"),
           ("bom", "Lista de materiales (.csv)", "csv"), ("table", "Tabla de valores en continua (.csv)", "csv"))
_DEVICE = {"Vbe": ("V_BE", "V"), "Ib": ("I_B", "A"), "gm": ("g_m", "S"), "rpi": ("r_π", "Ω"), "ro": ("r_o", "Ω"),
           "Vgs": ("V_GS", "V"), "Vth": ("V_T", "V"), "rd": ("r_d", "Ω")}


_PIN = {"c": "colector", "b": "base", "e": "emisor", "d": "drenador", "g": "puerta", "s": "fuente", "+": "entrada +", "−": "entrada −"}


def _solve(text: str, asks: list[str], method: str, letters: bool, known: dict) -> tuple[D.Facts, list[D.Answer], dict]:
    facts = known.get(("facts", text)) or D.study(text)
    answers, cache = [], {("facts", text): facts}
    for ask in asks:
        key = (text, ask, method, letters)
        answers.append(known.get(key) or D.answer(text, ask, method, letters))
        cache[key] = answers[-1]
    return facts, answers, cache


class BenchBridge(DataBridge):
    changed = Signal()
    drawn = Signal()

    def __init__(self, nav, parent=None) -> None:
        super().__init__(nav.core, parent)
        self.nav = nav
        self._second = ToolReader(nav.core, self)
        self._second.opened.connect(nav.go)
        self.text, self.sketch, self.problem = "", None, ""
        self.asks: list[str] = []
        self._undo: list[tuple] = []
        self._redo: list[tuple] = []
        self._example, self._saved = "", ("", "")
        self._facts, self._answers, self._known = D.Facts(), [], {}
        self._stale = False
        self._tab, self._tool, self._label = 0, "sel", ""
        self._pend = self._base = self._from = None
        self._sel, self._net, self._net2 = "", "", ""
        self._message, self._values, self._letters, self._method = "", False, False, ""
        self._first, self._stepped, self._shown = False, False, 1
        self._seen: set[str] = set()
        self._tries: dict[str, dict] = {}
        self._at = 0
        self._comparison, self._spread, self._percent = [], {}, "5"
        self._statement = {"text": STATEMENT[0], "wiring": STATEMENT[1], "read": [], "netlist": "", "error": "", "elsewhere": {}, "preview": ""}
        style = state_store.schematic_style()
        self._style = style if style in ("iec", "ansi") else "ansi"
        self._begin()

    @Property(QObject, constant=True)
    def second(self) -> ToolReader:
        return self._second

    # -- estado ---------------------------------------------------------------------------------
    def _begin(self) -> None:
        """Lo último que se tenía a medias o, la primera vez, el circuito de la maqueta."""
        try:
            text, self.sketch, self.asks = F.read_drawing(str(state_store.shell_settings().value(DRAFT_KEY, "")))
            self.text = text
        except (ValueError, KeyError, TypeError, IndexError, AttributeError):
            self._load("puente")

    def _load(self, key: str) -> None:
        self.text, self.sketch, asks = X.example(key)
        self.asks, self._example, self.problem = D.split(asks), key, ""

    @Slot()
    def start(self) -> None:
        """Al entrar en la pantalla: se calcula entonces, no al abrir la app."""
        if not self._facts.kind and not self._facts.error:
            self._ask_again()

    def refresh(self) -> None:
        self.changed.emit()

    def _snap(self) -> tuple:
        return self.text, self.sketch.copy() if self.sketch else None, list(self.asks), self._example, self._saved

    def _edit(self, fn, said: str = "") -> bool:
        """Un cambio del circuito que se puede deshacer."""
        before = self._snap()
        try:
            fn()
        except ValueError as exc:
            self._restore(before)
            self._message = str(exc)
            self.changed.emit()
            return False
        self._undo = [*self._undo[-99:], before]
        self._redo = []
        self._message = said
        self._after()
        return True

    def _restore(self, state: tuple) -> None:
        self.text, sketch, asks, self._example, self._saved = state
        self.sketch, self.asks = sketch, list(asks)

    def _after(self) -> None:
        self.problem = "; ".join(K.read(self.text)[2])
        refs = {p.ref for p in self.sketch.parts} if self.sketch else set()
        if self._sel not in refs:
            self._sel = ""
        if self.sketch and (self._net or self._net2):
            names = set(self._nets_of().values())
            self._net, self._net2 = (n if n in names else "" for n in (self._net, self._net2))
        self._comparison, self._spread = [], {}
        self._save_draft()
        self.drawn.emit()
        self._ask_again()

    def _save_draft(self) -> None:
        value = "" if self.sketch is None else json.dumps(
            {"version": 1, "text": self.text, "sketch": self.sketch.to_dict(), "asks": self.asks}, ensure_ascii=False)
        state_store.shell_settings().setValue(DRAFT_KEY, value)
        refs = [x.ref for x in self.sketch.lines()] if self.sketch else []
        name = self._saved[1] or X.TITLES.get(self._example, "") or ", ".join(refs[:4]) + ("…" if len(refs) > 4 else "")
        state_store.set_work(" · ".join(x for x in (name, ", ".join(self.asks[:2])) if x) if refs else "")

    def _ask_again(self) -> None:
        """Recalcula en otro hilo; si ya hay un cálculo, al acabar se repite con lo último."""
        self._stale = not self.run(self._store, _solve, self.text, list(self.asks), self._method, self._letters, dict(self._known))
        self.changed.emit()

    def _store(self, found: tuple) -> None:
        if self._stale:
            self._known |= found[2]
            self._ask_again()
            return
        self._facts, self._answers, self._known = found
        self._at = min(self._at, max(0, len(self._answers) - 1))
        self.drawn.emit()
        self.changed.emit()

    def _failed(self, exc) -> None:
        super()._failed(exc)
        if self._stale:
            self._ask_again()

    def _nets_of(self) -> dict:
        nets = K.Nets(self.sketch)
        return {p: nets.at(p) for p in nets.points}

    # -- circuitos típicos, deshacer, abrir -----------------------------------------------------
    @Property("QVariantList", constant=True)
    def groups(self) -> list[dict]:
        """El rótulo de cada grupo (sin ``key``) y, detrás, sus circuitos."""
        return [row for n, (g, items) in enumerate(X.GROUPS)
                for row in ({"key": "", "text": g, "first": n == 0}, *({"key": k, "text": t, "first": False} for k, t in items))]

    @Slot(str)
    def example(self, key: str) -> None:
        def go() -> None:
            self._load(key)
            self._saved = ("", "")
        self._reset()
        self._edit(go)

    @Slot()
    def original(self) -> None:
        if self._example:
            self.example(self._example)

    @Slot()
    def blank(self) -> None:
        def go() -> None:
            self.text, self.sketch, self.asks, self._example, self._saved = "", K.Sketch(), [], "", ("", "")
        self._reset()
        self._tab, self._tool = 0, "R"
        self._edit(go)

    def _reset(self) -> None:
        self._sel = self._net = self._net2 = ""
        self._pend, self._tool, self._at, self._shown = None, "sel", 0, 1
        self._tries, self._seen = {}, set()
        self._method, self._letters = "", False

    @Slot()
    def undo(self) -> None:
        self._swap(self._undo, self._redo)

    @Slot()
    def redo(self) -> None:
        self._swap(self._redo, self._undo)

    def _swap(self, take: list, keep: list) -> None:
        if take:
            keep.append(self._snap())
            self._restore(take.pop())
            self._pend, self._message = None, ""
            self._after()

    @Slot(str)
    def do(self, what: str) -> None:
        """Lo que piden la paleta, un proyecto o un enlace: ``blank``, ``example|rc``, ``open|proyecto|circuito`` o
        ``netlist|pedido|texto`` (un fallo del cuaderno); o ``say|enunciado``, desde el buscador."""
        kind, _bar, rest = what.partition("|")
        if kind == "blank":
            self.blank()
        elif kind == "example" and rest in X.TITLES:
            self.example(rest)
        elif kind == "say":
            self.interpret(rest, "")
        elif kind == "open":
            project, _bar, name = rest.partition("|")
            self.openSaved(project, name)
        elif kind == "netlist":
            ask, _bar, text = rest.partition("|")
            self._reset()

            def go() -> None:
                self.text, self.sketch, self.asks, self._example, self._saved = text, F.sketch_of(text), D.split(ask), "", ("", "")
            self._edit(go)

    # -- lo que se ve ---------------------------------------------------------------------------
    @Property("QVariant", notify=changed)
    def circuit(self) -> dict:
        s = self.sketch
        edited = bool(self._example) and self.text != X.example(self._example)[0]
        return {"tab": self._tab, "text": self.text, "tool": self._tool, "label": self._label, "drawn": s is not None,
                "moreOn": next((t for i, t in MORE if i == self._tool), ""),
                "help": HELP.get(self._tool, HELP[""]), "message": self._message,
                "problem": self.problem or (self._facts.error if self.text and not self.busy else ""),
                "warnings": s.warnings() if s and s.parts else [], "notes": self._facts.notes, "example": "" if edited else self._example,
                "canReset": edited, "values": self._values, "iec": self._style == "iec", "canUndo": bool(self._undo),
                "canRedo": bool(self._redo), "saved": " · ".join(self._saved) if self._saved[1] else "", "empty": not (s and s.parts)}

    @Property("QVariantList", constant=True)
    def tools(self) -> list[dict]:
        return [{"id": i, "text": t, "name": n + (f" ({k})" if k else "")} for i, t, n, k in TOOLS]

    @Property("QVariantList", constant=True)
    def more(self) -> list[dict]:
        return [{"id": i, "text": t} for i, t in MORE]

    @Property("QVariant", notify=drawn)
    def drawing(self) -> dict:
        values = {}
        if self._values and self._facts.table is not None:
            values = {n: magnitud(v, "V") for n, v in self._facts.table.tensiones.items()}
        out = scene(self.sketch or K.Sketch(), self._sel, tuple(n for n in (self._net, self._net2) if n), values, grid=True, style=self._style)
        return out | {"step": G}

    @Slot(int)
    def setTab(self, tab: int) -> None:  # noqa: N802 — nombres vistos desde QML
        self._tab = tab
        self.changed.emit()

    @Slot(str)
    def setTool(self, tool: str) -> None:  # noqa: N802
        self._tool, self._pend, self._message = tool, None, ""
        self.changed.emit()
        self.drawn.emit()

    @Slot(str)
    def setLabel(self, text: str) -> None:  # noqa: N802
        self._label = text

    @Slot(bool)
    def showValues(self, on: bool) -> None:  # noqa: N802
        self._values = on
        self.drawn.emit()
        self.changed.emit()

    @Slot(bool)
    def setIec(self, on: bool) -> None:  # noqa: N802
        self._style = "iec" if on else "ansi"
        state_store.set_schematic_style(self._style)
        self.drawn.emit()
        self.changed.emit()

    # -- ratón y teclado sobre el dibujo (en pasos de rejilla) ------------------------------------
    @Slot(float, float, result=bool)
    def press(self, x: float, y: float) -> bool:
        part = self.sketch.hit_part((x, y)) if self.sketch and self._tool == "sel" else None
        self._from = (x, y, part.ref) if part else None
        self._base = self.sketch.copy() if part else None
        return part is not None

    @Slot(float, float)
    def drag(self, x: float, y: float) -> None:
        if self._from is None:
            return
        dx, dy = float(round(x - self._from[0])), float(round(y - self._from[1]))
        self.sketch = self._base.copy()
        self.sketch.move(self._from[2], dx, dy)
        self.drawn.emit()

    @Slot(result=bool)
    def drop(self) -> bool:
        """``True`` si se ha movido algo; si no, era un clic."""
        base, self._base, moved = self._base, None, self.sketch
        self._from = None
        if base is None or moved.to_dict() == base.to_dict():
            return False

        def go() -> None:
            self.sketch = moved
            self.text = moved.text()
        self.sketch = base
        self._edit(go)
        return True

    @Slot(float, float, bool)
    def click(self, x: float, y: float, second: bool = False) -> None:
        if self.sketch is None:
            return
        raw, p, tool = (x, y), (float(round(x)), float(round(y))), self._tool
        if tool == "sel":
            self._select(raw, second)
        elif tool == "X":
            self._sketch_edit(lambda s: s.erase(raw))
        elif tool == "G":
            self._sketch_edit(lambda s: s.grounds.append(p))
        elif tool == "N":
            name = self._label.strip()
            if not re.fullmatch(r"\w[\w.+-]*", name):
                self._message = "Escribe primero el nombre del nodo, sin espacios"
            elif not self.sketch.hit_net(raw):
                self._message = "Pulsa sobre un cable o un pin"
            else:
                self._label = ""
                self._sketch_edit(lambda s: s.label(name, p))
                return
            self.changed.emit()
        elif tool in ("Q", "QP", "M", "MP", "OA"):
            self._put(tool, p)
        elif self._pend is None:
            self._pend = p
            self.changed.emit()
        else:
            a, self._pend = self._pend, None
            if tool == "W":
                self._sketch_edit(lambda s: s.wire(a, p))
            else:
                self._put(_SKETCH_TOOL.get(tool, tool), a, p)

    def _put(self, tool: str, a: tuple, b: tuple | None = None) -> None:
        def go(s: K.Sketch) -> None:
            self._sel, self._net, self._net2 = s.add(tool, a, b), "", ""
        self._sketch_edit(go)

    def _sketch_edit(self, fn) -> bool:
        def go() -> None:
            fn(self.sketch)
            self.text = self.sketch.text()
        return self._edit(go)

    def _select(self, raw: tuple, second: bool) -> None:
        part = self.sketch.hit_part(raw)
        net = "" if part else self.sketch.hit_net(raw)
        if net and second and self._net and self._net != net:
            self._net2, self._sel = net, ""
        else:
            self._sel, self._net, self._net2 = part.ref if part else "", net, ""
        self.drawn.emit()
        self.changed.emit()

    @Slot(str, str)
    def pick(self, ref: str, net: str) -> None:
        """Elegir una pieza o un nodo desde la tabla."""
        self._sel, self._net, self._net2 = ref, net, ""
        self.drawn.emit()
        self.changed.emit()

    @Slot(float, float, result="QVariant")
    def hover(self, x: float, y: float) -> dict:
        """Lo que hay debajo del ratón: el valor, o por dónde irá la pieza que se está poniendo."""
        p = (float(round(x)), float(round(y)))
        if self.sketch is None:
            return {"tip": "", "line": []}
        if self._tool != "sel":
            line = []
            if self._pend is not None:
                c = K.corner(self._pend, p)
                line = [self._pend, c, p] if self._tool == "W" else [self._pend, c]
            return {"tip": "", "line": [list(q) for q in line], "at": list(p)}
        part, table = self.sketch.hit_part((x, y)), self._facts.table
        if part is not None:
            row = self._row(part.ref)
            return {"tip": f"{part.ref} · V = {magnitud(row.v, 'V')} · I = {magnitud(row.i, 'A')}" if row else part.ref, "line": []}
        net = self.sketch.hit_net((x, y))
        if not net:
            return {"tip": "", "line": []}
        if net == "0":
            return {"tip": "masa · 0 V", "line": []}
        v = table.tensiones.get(net) if table is not None else None
        return {"tip": f"nodo {net}" + (f" · V = {magnitud(v, 'V')}" if v is not None else ""), "line": []}

    @Slot(str, result=bool)
    def key(self, key: str) -> bool:
        """Teclas sobre el dibujo; ``False`` si no es ninguna."""
        moves = {"left": (-1.0, 0.0), "right": (1.0, 0.0), "up": (0.0, -1.0), "down": (0.0, 1.0)}
        tool = next((i for i, _t, _n, k in TOOLS if k and k.lower() == key), "")
        if tool:
            self.setTool(tool)
        elif key == "esc":
            if self._tool == "sel" and self._pend is None:
                self.pick("", "")
            self.setTool("sel")
        elif key in moves and self._sel:
            self._sketch_edit(lambda s: s.move(self._sel, *moves[key]))
        elif key == "del" and self._sel:
            self.remove()
        elif key == "turn" and self._sel:
            self.turn()
        elif key == "copy" and self._sel:
            self.duplicate()
        else:
            return False
        return True

    # -- la pieza elegida -----------------------------------------------------------------------
    @Slot()
    def remove(self) -> None:
        ref = self._sel
        self._sketch_edit(lambda s: s.remove(ref))

    @Slot()
    def turn(self) -> None:
        ref = self._sel
        self._sketch_edit(lambda s: s.turn(ref))

    @Slot()
    def flip(self) -> None:
        ref = self._sel
        self._sketch_edit(lambda s: s.flip(ref))

    @Slot()
    def duplicate(self) -> None:
        def go(s: K.Sketch) -> None:
            self._sel = s.duplicate(self._sel)
        self._sketch_edit(go)

    @Slot(str, result=bool)
    def rename(self, new: str) -> bool:
        def go(s: K.Sketch) -> None:
            s.rename(self._sel, new.strip())
            self._sel = new.strip()
        return self._sketch_edit(go)

    @Slot(str, str, result=bool)
    def setField(self, key: str, value: str) -> bool:  # noqa: N802
        ref, value = self._sel, " ".join(value.split())

        def go(s: K.Sketch) -> None:
            part = s.part(ref)
            if key == "model":
                set_model(s, part, value)
            elif part.kind == "O":                      # sin ganancia es el ideal; con ella, una fuente E de SPICE
                letter = "E" if value else "O"
                if part.ref[0].upper() != letter:
                    part.ref = self._sel = s.next_ref(letter)
                part.tail = value
            else:
                part.tail = new_tail(part, key, value)
            lines, _extra, problems = K.read(s.text())
            if problems:
                raise ValueError("; ".join(problems))
            line = next(x for x in lines if x.ref == part.ref)
            if part.kind in "RCLVI" and not any(ch in part.tail for ch in "(={"):
                F.circuit_of("\n".join([K.Line("Rprueba_", "R", ["a", "0"], "1").text(), K.Line(line.ref, line.kind, ["a", "0"], line.tail).text()]))
        return self._sketch_edit(go)

    def put(self, ref: str, value: str) -> bool:
        """Cambia el valor de una R, C o L (o la continua de una fuente) desde otra pantalla."""
        self._sel = ref if self.sketch is not None else ""
        return self.sketch is not None and self.setField("dc" if ref[0].upper() in "VI" else "value", value)

    def _row(self, ref: str):
        table = self._facts.table
        if table is None:
            return None
        name = next((k for k, v in self._facts.names.items() if v == ref), ref)
        return next((e for e in table.elementos if e.ref.upper() == name.upper()), None)

    @Property("QVariant", notify=changed)
    def here(self) -> dict:
        """«En este punto»: la pieza, el nodo o los dos nodos elegidos."""
        if self.sketch is None:
            return {"what": ""}
        if self._sel:
            return self._here_part(self.sketch.part(self._sel))
        if not self._net:
            return {"what": ""}
        a, b, table = self._net, self._net2, self._facts.table
        lines = self.sketch.lines()
        volts = {**table.tensiones, "0": Decimal(0)} if table is not None else {}
        sources = sum(x.kind in "VI" for x in lines)
        if b:
            v = volts[a] - volts[b] if a in volts and b in volts else None
            return {"what": "pair", "head": "Entre dos nodos", "title": f"{a} → {b}", "note": "", "chips": self._chips(D.here_net(self._facts, a, b, sources)),
                    "big": [_big(f"V({a},{b})", v, "V")], "hint": "Mayús + clic en otro nodo cambia el segundo.", "fields": []}
        joined = ", ".join(x.ref for x in lines if a in x.nodes)
        return {"what": "net", "head": "En este punto", "title": f"Nodo {a}" + (" (masa)" if a == "0" else ""), "note": f"Conecta {joined or '—'}",
                "big": [_big("Tensión", volts.get(a), "V")], "chips": self._chips(D.here_net(self._facts, a, "", sources)), "fields": [],
                "hint": "Mayús + clic en otro nodo: tensión y equivalente entre los dos."}

    def _chips(self, asks: list[str]) -> list[dict]:
        return [{"ask": a, "on": a in self.asks} for a in asks]

    def _here_part(self, part: K.Part) -> dict:
        line = next(x for x in self.sketch.lines() if x.ref == part.ref)
        row, storage = self._row(part.ref), self._facts.storage
        if part.two:
            between = f"Entre {line.nodes[0]} y {line.nodes[1]}"
        else:
            between = " · ".join(f"{_PIN.get(n, n)} en {x}" for n, x in zip(K.PINS.get(part.kind, part.pins), line.nodes, strict=True))
            between = between[:1].upper() + between[1:]
        v, i = {"Q": ("V_CE", "I_C"), "M": ("V_DS", "I_D"), "J": ("V_DS", "I_D"), "O": ("V de salida", "I de salida")}.get(part.kind, ("Tensión", "Corriente"))
        big, more = [], []
        if row is not None:
            big = [_big(v, row.v, "V"), _big(i, row.i, "A"), _big("Potencia", row.p, "W")]
            if row.p < 0 and abs(row.p) > Decimal("1e-15"):
                big[2]["label"] = "Potencia (entrega)"
            more = ([row.region.capitalize()] if row.region else []) + [
                f"{_DEVICE[k][0]} = {magnitud(x, _DEVICE[k][1])}" for k, x in row.detalle.items() if k in _DEVICE]
        return {"what": "part", "head": "En este punto", "title": f"{part.ref} · {kind_name(part, self.sketch)}", "ref": part.ref,
                "note": between + (" · en continua (C abierto, L en corto)" if storage else " · en continua") if row else between,
                "big": big, "more": " · ".join(more), "fields": fields(part, self.sketch), "two": part.two,
                "chips": self._chips(D.here(self._facts, line)), "hint": ""}

    @Property("QVariant", notify=changed)
    def about(self) -> dict:
        f = self._facts
        if self.sketch is None or not self.sketch.parts:
            return {"kind": "Circuito vacío", "note": "Elige una herramienta y dibuja: los componentes con dos clics, los cables y la masa."}
        lines = self.sketch.lines()
        nodes = sorted({n for x in lines for n in x.nodes if n != "0"})
        count: dict[str, int] = {}
        for x in lines:
            count[x.kind] = count.get(x.kind, 0) + 1
        note = (f"{len(nodes)} nodo{'' if len(nodes) == 1 else 's'} además de masa ({', '.join(nodes[:12])}{'…' if len(nodes) > 12 else ''}) · "
                + ", ".join(f"{n} {k}" for k, n in count.items()))
        if f.entry and f.exit:
            note += f" · entrada {f.entry}, salida probable {f.exit}"
        return {"kind": f.kind[:1].upper() + f.kind[1:] if f.kind else "Sin resolver", "note": note}

    @Property("QVariant", notify=changed)
    def table(self) -> dict:
        """La tabla de valores en continua, con el balance de potencias."""
        t, back = self._facts.table, self._facts.names
        if t is None or not self.text:
            return {"nodes": [], "parts": [], "balance": "", "error": self._facts.table_error}
        parts = [{"ref": back.get(e.ref, e.ref), "nodes": "–".join(e.nodos), "v": magnitud(e.v, "V"), "i": magnitud(e.i, "A"), "p": magnitud(e.p, "W"),
                  "state": e.region} for e in t.elementos]
        return {"nodes": [{"name": n, "v": magnitud(v, "V")} for n, v in t.tensiones.items() if n != "0"], "parts": parts, "error": "",
                "balance": f"Las fuentes entregan {magnitud(t.entregada, 'W')} y se absorben {magnitud(t.absorbida, 'W')}: "
                           + ("cuadra exacto." if t.desequilibrio == 0 else f"diferencia de {magnitud(t.desequilibrio, 'W')} por el cálculo numérico.")}

    # -- netlist --------------------------------------------------------------------------------
    @Slot(str)
    def setText(self, text: str) -> None:  # noqa: N802
        if text == self.text:
            return

        def go() -> None:
            old = K.read(self.text)
            lines, extra, problems = K.read(text)
            self.text = text
            if problems:
                return                                  # el dibujo se queda como estaba hasta que se entienda
            if self.sketch is not None and not old[2] and K.same_wiring(lines, old[0]):
                for x in lines:                         # solo cambian valores: el dibujo se conserva
                    self.sketch.part(x.ref).tail = x.tail
                self.sketch.extra = extra
            else:
                self.sketch = draw(lines, extra)
        self._edit(go)

    # -- preguntar ------------------------------------------------------------------------------
    @Property("QVariantList", notify=changed)
    def options(self) -> list[dict]:
        out: list[dict] = []
        for group, title, ask in self._facts.options:
            if not out or out[-1]["title"] != group:
                out.append({"title": group, "items": []})
            out[-1]["items"].append({"ask": ask, "note": title, "on": ask in self.asks})
        return out

    @Property("QVariant", notify=changed)
    def asking(self) -> dict:
        letters = any(D._head(a) in ("V", "I", "H") and "@" not in a for a in self.asks)
        return {"text": ", ".join(self.asks), "letters": self._letters, "canLetters": letters and not self._facts.nonlinear,
                "first": self._first, "stepped": self._stepped,
                "methods": [{"id": "", "text": "Método automático"}] + [{"id": c, "text": n} for c, n, ok, _w in self._facts.methods if ok],
                "method": self._method, "canMethod": any(D._head(a) in ("V", "I", "P") and "@" not in a for a in self.asks)}

    @Slot(str)
    def ask(self, text: str) -> None:
        self.asks = D.split(text)
        self._at = 0
        self._new_ask()

    @Slot(str)
    def toggle(self, ask: str) -> None:
        if ask in self.asks:
            self.asks.remove(ask)
        else:
            self.asks.append(ask)
            self._at = len(self.asks) - 1
        self._new_ask()

    @Slot(str)
    def wants(self, ask: str) -> None:
        """Desde «En este punto»: la añade si no estaba y la enseña."""
        if ask not in self.asks:
            self.asks.append(ask)
        self._at = self.asks.index(ask)
        self._new_ask()

    def _new_ask(self) -> None:
        self._shown, self._comparison, self._spread = 1, [], {}
        self._save_draft()
        self._ask_again()

    @Slot(bool)
    def setLetters(self, on: bool) -> None:  # noqa: N802
        self._letters = on
        self._new_ask()

    @Slot(str)
    def setMethod(self, code: str) -> None:  # noqa: N802
        self._method = code
        self._new_ask()

    @Slot(bool)
    def setFirst(self, on: bool) -> None:  # noqa: N802
        """«Primero lo intento yo»: las respuestas se tapan hasta acertarlas o pedirlas."""
        self._first, self._seen = on, set()
        self.changed.emit()

    @Slot(bool)
    def setStepped(self, on: bool) -> None:  # noqa: N802
        self._stepped, self._shown = on, 1
        self.changed.emit()

    @Slot()
    def nextStep(self) -> None:  # noqa: N802
        self._shown += 1
        self.changed.emit()

    # -- respuestas -----------------------------------------------------------------------------
    def _hidden(self, a: D.Answer) -> bool:
        return self._first and not a.error and a.ask not in self._seen

    @Property("QVariantList", notify=changed)
    def answers(self) -> list[dict]:
        return [{"ask": a.ask, "text": "" if self._hidden(a) else a.text, "error": a.error, "method": a.method, "checked": a.checked and not self._hidden(a),
                 "hidden": self._hidden(a), "on": n == self._at} for n, a in enumerate(self._answers)]

    def _now(self) -> D.Answer | None:
        return self._answers[self._at] if self._at < len(self._answers) else None

    @Property("QVariant", notify=changed)
    def answer(self) -> dict:
        a = self._now()
        if a is None:
            return {"ask": "", "error": "", "notes": [], "steps": [], "left": 0, "theory": [], "hidden": False, "canTry": False, "attempt": {}, "unit": "",
                    "canSpread": False, "canCompare": False, "index": -1}
        hidden = self._hidden(a)
        steps = [] if hidden else a.steps[:self._shown] if self._stepped else a.steps
        single = a.value is not None and "@" not in a.ask and D._head(a.ask) in ("V", "I", "P")
        return {"ask": a.ask, "error": a.error, "notes": a.notes, "steps": steps, "left": 0 if hidden else len(a.steps) - len(steps), "hidden": hidden,
                "theory": [{"title": t, "text": x[:520] + ("…" if len(x) > 520 else "")} for t, x in a.theory[:2]], "canTry": a.value is not None,
                "attempt": self._tries.get(a.ask, {}), "unit": a.unit, "canSpread": a.value is not None and not self._letters, "index": self._at,
                "canCompare": single and len(self._facts.methods) > 1}

    @Slot(int)
    def show(self, index: int) -> None:
        self._at, self._shown, self._comparison, self._spread = index, 1, [], {}
        self.changed.emit()

    @Slot()
    def reveal(self) -> None:
        self._seen.add(self._now().ask)
        self.changed.emit()

    @Slot(str)
    def attempt(self, given: str) -> None:
        """Comprueba lo que ha calculado el estudiante."""
        a = self._now()
        try:
            found = D.check(a.value, given, a.unit)
        except ValueError as exc:                    # no se ha entendido: ni acierto ni fallo
            found = {"ok": False, "text": str(exc)[:1].upper() + str(exc)[1:]}
        else:
            if self.core is not None:
                self.core.error_notebook.note_solver(self.text, a.ask, given, a.value, a.unit, found["ok"], found["text"])
                if not found["ok"]:
                    found["text"] += " Queda apuntado en el Cuaderno de errores."
        self._tries[a.ask] = found | {"given": given}
        if found["ok"]:
            self._seen.add(a.ask)
        self.changed.emit()

    @Property("QVariant", notify=changed)
    def figure(self):
        a = self._now()
        if a is None or not a.curves or self._hidden(a):
            return None
        c = a.curves[0]
        xs = [Decimal(repr(float(x))) for x in c["x"]]

        def curve(name: str, ys, **more) -> Curva:
            return Curva(name, tuple(zip(xs, (Decimal(repr(round(float(y), 9))) for y in ys), strict=True)), **more)
        if c["kind"] == "bode":
            axes = Ejes("frecuencia", "módulo (dB)", "fase (°)", x_log=True, unidad_x="Hz")
            return (axes, (curve("Módulo", c["y"]), curve("Fase", c["phase"], eje="der", estilo="discontinua")),
                    tuple(Cursor(Decimal(repr(float(f))), f"f_c = {magnitud(f, 'Hz')}") for f in c["marks"]))
        cursors = (Cursor(Decimal(repr(c["tau"])), f"τ = {magnitud(c['tau'], 's')}"),) if c["tau"] else ()
        what = "v" if c["unit"] == "V" else "i"
        ref = a.ask[2:].split(",")[0].strip(" )")
        return Ejes("t", f"{what}_{ref}", unidad_x="s", unidad_izq=c["unit"]), (curve(f"{what}_{ref}", c["y"]),), cursors

    # -- comparar métodos y tolerancias -----------------------------------------------------------
    @Slot()
    def compare(self) -> None:
        def store(rows: list[dict]) -> None:
            self._comparison = rows
            self.changed.emit()
        self.run(store, D.compare, self.text, self._now().ask)

    @Property("QVariantList", notify=changed)
    def comparison(self) -> list[dict]:
        return self._comparison

    @Slot(str)
    def spread(self, percent: str) -> None:
        def store(found: dict) -> None:
            self._spread = found
            self.changed.emit()
        self._percent = percent.strip()
        try:
            value = float(self._percent.replace(",", ".").rstrip("% "))
            if not 0 < value < 100:
                raise ValueError
        except ValueError:
            self._spread = {"error": "La tolerancia es un número entre 0 y 100"}
            self.changed.emit()
            return
        self.run(store, D.tolerances, self.text, self._now().ask, value)

    @Property("QVariant", notify=changed)
    def tolerance(self) -> dict:
        return {"percent": self._percent, "rows": [], "error": ""} | self._spread

    # -- desde el enunciado -----------------------------------------------------------------------
    @Property("QVariant", notify=changed)
    def statement(self) -> dict:
        return self._statement

    @Slot(str, str)
    def interpret(self, text: str, wiring: str) -> None:
        if wiring.strip() == STATEMENT[1] and text.strip() != STATEMENT[0]:       # las conexiones del ejemplo no son las de otro enunciado
            wiring = ""
        self._statement = {"text": text, "wiring": wiring, "read": [], "netlist": "", "error": "", "elsewhere": {}}
        try:
            found = D.from_statement(text, wiring)
        except Exception as exc:  # noqa: BLE001 — frontera: se enseña lo que no se ha entendido
            self._statement |= {"error": D.pretty(str(exc)), "elsewhere": (place := elsewhere(text, "Circuitos"))}
            if place or wiring.strip():
                self._second.forget()
            else:
                self._second.ask(text)
            self.changed.emit()
            return
        self._second.forget()
        self._statement |= {"read": found["read"], "netlist": found["text"]}

        def go() -> None:
            lines, extra, problems = K.read(found["text"])
            if problems:
                raise ValueError("; ".join(problems))
            self.text, self.sketch, self.asks = found["text"], draw(lines, extra), found["asks"]
            self._example, self._saved = "", ("", "")
        self._reset()
        self._edit(go)

    @Slot(str)
    def loadPhoto(self, text: str) -> None:  # noqa: N802
        path, _filter = QFileDialog.getOpenFileName(None, "Foto del esquema", "", "Imágenes (*.png *.jpg *.jpeg *.bmp *.tif *.tiff);;Todos (*)")
        if path:
            self.loadPhotoFile(path, text)

    @Slot(str)
    def pastePhoto(self, text: str = "") -> None:  # noqa: N802
        """Pega una captura del portapapeles (esquema o captura completa texto+esquema) y la resuelve."""
        from .qml_clipboard import clipboard_image_png

        data = clipboard_image_png()
        if not data:
            self._statement = {"text": text, "wiring": self._statement.get("wiring", ""), "read": [], "netlist": "", "error": "No hay ninguna imagen en el portapapeles (captura con Win+Shift+S).", "elsewhere": {}}
            self.changed.emit()
            return
        self._loadPhotoBytes(data, text)

    @Slot(str, str)
    def loadPhotoFile(self, path: str, text: str = "") -> None:  # noqa: N802
        """Lee la foto del esquema, rellena las conexiones y, si hay enunciado, interpreta y resuelve."""
        try:
            data = Path(path).read_bytes()
        except Exception as exc:  # noqa: BLE001 — frontera con la interfaz
            self._statement = {"text": text, "wiring": self._statement.get("wiring", ""), "read": [], "netlist": "", "error": D.pretty(str(exc)), "elsewhere": {}}
            self.changed.emit()
            return
        self._loadPhotoBytes(data, text)

    def _loadPhotoBytes(self, data: bytes, text: str = "") -> None:  # noqa: N802
        from academic_core.application import circuit_photo as P

        try:
            res = P.resolver_foto_y_enunciado(data, text) if text.strip() else P.resolver_captura_examen(data)
        except Exception as exc:  # noqa: BLE001 — frontera con la interfaz
            self._statement = {"text": text, "wiring": self._statement.get("wiring", ""), "read": [], "netlist": "", "error": D.pretty(str(exc)), "elsewhere": {}}
            self.changed.emit()
            return
        import base64

        self._second.forget()
        wiring_photo = res.esquema.netlist
        preview_uri = ""
        try:
            annotated = P.anotar_esquema_png(data, res.esquema)
            preview_uri = "data:image/png;base64," + base64.b64encode(annotated).decode("ascii")
        except Exception:  # noqa: BLE001
            preview_uri = ""
        self._statement = {
            "text": text,
            "wiring": wiring_photo,
            "read": [*res.lectura, *res.avisos],
            "netlist": res.netlist,
            "error": "",
            "elsewhere": {},
            "preview": preview_uri,
        }

        def go() -> None:
            lines, extra, problems = K.read(res.netlist)
            if problems:
                raise ValueError("; ".join(problems))
            self.text, self.sketch, self.asks = res.netlist, draw(lines, extra), list(res.preguntas)
            self._example, self._saved = "", ("", "")
        self._reset()
        self._edit(go)

    # -- ficheros -------------------------------------------------------------------------------
    @Slot()
    def bring(self) -> None:
        path, _filter = QFileDialog.getOpenFileName(None, "Abrir un circuito", "", "Circuitos (*.cir *.net *.sp *.spice *.txt *.asc *.kicad_sch);;Todos (*)")
        if path:
            self.bringFile(path)

    @Slot(str)
    def bringFile(self, path: str) -> None:  # noqa: N802
        name = Path(path).name

        def go() -> None:
            try:
                text, notes = F.bring(self.core.engineering if self.core else None, name, Path(path).read_bytes())
            except Exception as exc:  # noqa: BLE001 — cualquier lector: se dice qué no se ha entendido
                raise ValueError(f"No se ha podido leer «{name}»: {exc}") from exc
            lines, extra, problems = K.read(text)
            if problems:
                raise ValueError(f"«{name}»: " + "; ".join(problems))
            self.text, self.sketch, self._example, self._saved = text, draw(lines, extra), "", ("", "")
            self.asks = []
            nodes = {n for x in lines for n in x.nodes if not K.is_ground(n)}
            self._note = (f"«{name}»: {len(lines)} elementos y {len(nodes)} nodos. El dibujo se ha hecho de nuevo a partir de las conexiones"
                          + ". " * bool(notes) + "; ".join(notes))
        self._note = ""
        self._reset()
        self._tab = 0
        if self._edit(go):
            self._message = self._note
            self.changed.emit()

    @Property("QVariantList", constant=True)
    def exports(self) -> list[dict]:
        return [{"id": i, "text": t} for i, t, _e in EXPORTS]

    def content(self, kind: str) -> str:
        name = self._saved[1] or X.TITLES.get(self._example, "circuito")
        if kind == "svg":
            colors = {k: getattr(theme.LIGHT, k) for k in ("ink", "secondary", "accent", "accent_soft", "card", "info_bg", "info_ink", "border_control",
                                                          "success_bg", "success_ink")}
            return svg(scene(self.sketch, style=self._style), colors)
        if kind == "table":
            found = D.study(self.text)                  # el de ahora: el de la pantalla puede ir un cambio por detrás
            if found.table is None:
                raise ValueError(found.error or found.table_error or "este circuito no tiene valores en continua")
            return F.table_csv(found.table)
        return {"spice": F.spice, "latex": F.latex, "bom": F.materials}[kind](self.text, name)

    @Slot(str)
    def export(self, kind: str) -> None:
        title, end = next((t, e) for i, t, e in EXPORTS if i == kind)
        try:
            text = self.content(kind)
        except Exception as exc:  # noqa: BLE001 — frontera: un circuito a medias no siempre se puede exportar
            self._message = f"No se ha podido exportar: {D.pretty(str(exc))}"
            self.changed.emit()
            return
        path, _filter = QFileDialog.getSaveFileName(None, title, f"{self._saved[1] or 'circuito'}.{end}")
        if path:
            self._try(lambda: save(path, text), "Exportado")

    @Slot()
    def copyText(self) -> None:  # noqa: N802
        QGuiApplication.clipboard().setText(self.text)
        self.said.emit("Netlist copiada")

    # -- guardar en un proyecto -------------------------------------------------------------------
    @Property("QVariant", notify=changed)
    def store(self) -> dict:
        try:
            found = F.groups(self.core.engineering) if self.core else []
        except Exception:  # noqa: BLE001 — sin base de datos la pantalla funciona igual, sin guardar
            found = []
        return {"projects": [p for p, _n in found], "project": self._saved[0], "name": self._saved[1], "can": self.core is not None,
                "circuits": [{"project": p, "name": n} for p, names in found for n in names]}

    @Slot(str, str, result=bool)
    def exists(self, project: str, name: str) -> bool:
        """Guardar ahí reemplaza un circuito que no es el que está abierto."""
        project, name = project.strip(), name.strip()
        return (project, name) != self._saved and any(c["project"] == project and c["name"] == name for c in self.store["circuits"])

    @Slot(str, str, str, result=bool)
    def save(self, project: str, name: str, label: str) -> bool:
        project, name = project.strip(), name.strip()

        def go() -> None:
            try:
                F.save(self.core.engineering, project, name, self.text, self.sketch if not self.problem else None, self.asks)
            except ValueError as exc:
                from academic_core.application.forms import FormError
                raise FormError(D.pretty(str(exc))) from exc
            if label.strip():
                self.core.engineering.snapshot_circuit(project, name, label.strip())
            self._saved = (project, name)
        return self._try(go, f"Guardado en {project}")

    @Slot(str, str, result=bool)
    def openSaved(self, project: str, name: str) -> bool:  # noqa: N802
        def go() -> None:
            self.text, self.sketch, asks, notes = F.open_saved(self.core.engineering, project, name)
            self.asks, self._example, self._saved = asks, "", (project, name)
            self._note = "; ".join(notes)
        self._note = ""
        self._reset()
        self._tab = 0
        if not self._edit(go):
            return False
        self._message = self._note
        self.changed.emit()
        return True


def _big(label: str, value, unit: str) -> dict:
    return {"label": label, "value": "—" if value is None else magnitud(value, unit)}


__all__ = ["BenchBridge", "EXPORTS", "TOOLS"]
