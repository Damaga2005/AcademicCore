# SPDX-License-Identifier: MIT
"""El puente de «Máquinas de estados» (``states``): la tabla que se escribe, su diagrama, su circuito, su simulación y la práctica.

Las cuentas son de ``application.logic_states``."""

from __future__ import annotations

from PySide6.QtCore import Property, Signal, Slot
from PySide6.QtGui import QPainter

from academic_core.application import logic_asm as ASM
from academic_core.application import logic_states as L
from academic_core.application import logic_table as T
from academic_core.errors import AcademicCoreError

from . import asm_sheet, step_film
from .item_picture import made
from .qml_devices import _Saved
from .qml_state_item import StateItem
from .qml_wave_item import WaveItem

WAYS = (("table", "Una tabla"), ("detector", "Detector de secuencia"), ("counter", "Contador"), ("circuit", "Un circuito"), ("asm", "Una carta ASM"))
SECTIONS = (("reduce", "Quitar estados"), ("build", "Circuito"), ("run", "Simular"))
UNUSED = (("indiferente", "Dan igual"), ("inicial", "Van al inicial"))
_GIVEN = "J1 = X·Q0\nK1 = X'\nJ0 = X\nK0 = 1\nZ = Q1·Q0'"


class LogicStatesBridge(_Saved):
    changed = Signal()
    figured = Signal()
    said = Signal(str)
    KEY = "digital/states"
    FILM = "estados"

    def __init__(self, nav, place, table, draw, parent=None) -> None:
        self.place, self.table, self.draw = place, table, draw
        self._way, self._example = "table", 0
        self._sheet = L.sheet(L.EXAMPLES[0][1]())
        self._raw = False
        self._det = {"pattern": "1011", "kind": "moore", "overlap": True}
        self._cnt = {"values": "0 1 2 3 4 5", "direction": False, "enable": False}
        self._text = _GIVEN
        self._chart, self._face = "", "diagram"            # lo escrito de la carta, y qué dibujo se ve
        self._given: L.Given | None = None
        self._bits: tuple[str, ...] = ()
        self._opt = {"reduce": True, "code": "binario", "flip": "D", "unused": "indiferente"}
        self._section, self._wrong = "build", ""
        self._machine = None
        self._found: L.Study | None = None
        self._seq, self._seq_wrong, self._path, self._at = "", "", [], -1
        self._row = -1
        self._moved: dict[str, tuple[float, float]] = {}
        self._task_kind, self._seed = "detector", 0
        self._task: L.Task | None = None
        self._mine, self._verdict, self._shown = "", None, False
        super().__init__(nav, parent)

    # -- guardar
    def _load(self, d: dict) -> None:
        sheet = L.Sheet(d["sheet"]["kind"], *([str(x) for x in d["sheet"][k]] for k in ("inputs", "outputs")), str(d["sheet"]["start"]), [[str(e), [str(x) for x in n], [str(x) for x in o]] for e, n, o in d["sheet"]["rows"]])
        if sheet.kind not in ("moore", "mealy") or d["way"] not in dict(WAYS) or d["section"] not in dict(SECTIONS) or d["opt"]["code"] not in dict(L.CODES) or d["opt"]["flip"] not in L.FLIPS or d["opt"]["unused"] not in dict(UNUSED):
            return
        sheet.fit()
        self._sheet, self._way, self._section = sheet, d["way"], d["section"]
        self._opt = {k: type(v)(d["opt"][k]) for k, v in self._opt.items()}
        self._det = {k: type(v)(d["det"][k]) for k, v in self._det.items()}
        self._cnt = {k: type(v)(d["cnt"][k]) for k, v in self._cnt.items()}
        self._text, self._example, self._seq = str(d["text"]), int(d["example"]), str(d["seq"])
        self._bits = tuple(str(b) for b in d["bits"])
        self._chart, self._face = str(d.get("chart", "")), "asm" if d.get("face") == "asm" else "diagram"
        self._moved = {str(k): (float(x), float(y)) for k, (x, y) in d["moved"].items()}

    def _save(self) -> None:
        s = self._sheet
        self._keep({"sheet": {"kind": s.kind, "inputs": s.inputs, "outputs": s.outputs, "start": s.start, "rows": s.rows}, "way": self._way, "section": self._section, "opt": self._opt, "det": self._det, "cnt": self._cnt, "text": self._text, "example": self._example,
                    "seq": self._seq, "bits": list(self._bits), "chart": self._chart, "face": self._face, "moved": {k: list(v) for k, v in self._moved.items()}})

    # -- calcular
    def _job(self) -> tuple:
        o = self._opt
        args = (o["reduce"], o["code"], o["flip"], o["unused"], self._bits)
        return (self._sheet.text(), *args), L.study, self._machine, *args

    def _put(self, found: L.Study) -> None:
        self._found = found
        self._row = -1

    def _renew(self) -> None:
        """La tabla ha cambiado: se entiende otra vez y se vuelve a calcular."""
        self._wrong = ""
        try:
            self._machine = self._sheet.machine()
        except (AcademicCoreError, ValueError) as exc:
            self._machine, self._found, self._wrong = None, None, L.failure(exc)
            self._last, self._stale = (), self.busy         # si estaba calculando, lo que salga ya no vale
            self._save()
            self.changed.emit()
            self.figured.emit()
            return
        if self._opt["code"] == "own" and not L.own_codes(self._machine):
            self._opt["code"] = "binario"
        self._moved = {k: v for k, v in self._moved.items() if k in self._machine.estados}
        self._walk(fresh=True)
        self._save()
        self._again()
        self.figured.emit()

    def _again(self) -> None:
        if self._machine is None:                           # se rompió la tabla mientras calculaba
            self._stale = False
            self.changed.emit()
            return
        super()._again()

    def _failed(self, exc) -> None:
        super()._failed(exc)
        if self._message:
            self.clearError()
            self._message = L.failure(exc)
            self.changed.emit()

    @Slot()
    def start(self) -> None:
        self._open = True
        if self._machine is None or self._found is None:
            self._reload() if self._way == "circuit" else self._renew()

    def _reload(self) -> None:
        """Lo que va aparte de la tabla: las ecuaciones de estado siguiente del circuito dado."""
        try:
            self._given = L.equations(self._text)
        except (AcademicCoreError, ValueError):
            self._given = None
        self._renew()

    # -- de dónde sale
    def _take(self, machine, own: bool, reduce: bool, bits: tuple[str, ...] = ()) -> None:
        self._sheet, self._bits, self._moved, self._given = L.sheet(machine), bits, {}, None
        self._opt |= {"reduce": reduce, "code": "own" if own else "binario" if self._opt["code"] == "own" else self._opt["code"]}
        self._seq, self._raw = "", False
        self._renew()

    def _refuse(self, exc) -> None:
        self._wrong = L.failure(exc)
        self.changed.emit()

    @Slot(str)
    def way(self, way: str) -> None:
        if way in dict(WAYS) and way != self._way:
            self._way = way
            if way == "asm" and self._machine is not None:
                self._chart = ASM.written(self._machine)    # la de la máquina que se estaba viendo
            {"asm": self._charted, "table": self._renew, "detector": self._detect, "counter": self._count, "circuit": self._analyse}[way]()

    @Slot(int)
    def example(self, i: int) -> None:
        if 0 <= i < len(L.EXAMPLES):
            self._way, self._example = "table", i
            self._take(L.EXAMPLES[i][1](), False, True)

    def _detect(self) -> None:
        try:
            m = L.detector(self._det["pattern"], self._det["overlap"], self._det["kind"])
        except AcademicCoreError as exc:
            return self._refuse(exc)
        self._take(m, False, True)

    @Slot(str, "QVariant")
    def detect(self, key: str, value) -> None:
        if key in self._det:
            self._det[key] = type(self._det[key])(value)
            self._detect()

    def _count(self) -> None:
        try:
            m = L.counter(self._cnt["values"], "M" if self._cnt["direction"] else "", "E" if self._cnt["enable"] else "")
        except AcademicCoreError as exc:
            return self._refuse(exc)
        self._take(m, True, False)

    @Slot(str, "QVariant")
    def count(self, key: str, value) -> None:
        if key in self._cnt:
            self._cnt[key] = type(self._cnt[key])(value)
            self._count()

    def _analyse(self) -> None:
        try:
            given = L.equations(self._text)
        except (AcademicCoreError, ValueError) as exc:
            return self._refuse(exc)
        self._take(given.machine, True, False, given.bits)
        self._given = given
        kinds = {r.tipo for r in given.circuit.registros}
        if len(kinds) == 1 and self._opt["flip"] not in kinds:
            self.choose("flip", kinds.pop())
        self.changed.emit()

    @Slot(str)
    def write(self, text: str) -> None:
        """Las ecuaciones del circuito."""
        if text != self._text:
            self._text = text
            self._analyse()

    # -- la carta ASM
    def _charted(self) -> None:
        self._face = "asm"
        try:
            m = ASM.read(self._chart or ASM.EXAMPLES[0][1])
        except (AcademicCoreError, ValueError) as exc:
            return self._refuse(exc)
        self._take(m, False, False)

    @Slot(str)
    def writeChart(self, text: str) -> None:  # noqa: N802
        if text != self._chart:
            self._chart = text
            self._charted()

    def chart(self, text: str) -> None:
        """Una carta de otra pantalla."""
        self._way, self._chart = "asm", text
        self._charted()

    @Slot(int)
    def chartExample(self, i: int) -> None:  # noqa: N802
        if 0 <= i < len(ASM.EXAMPLES):
            self._way = "asm"
            self.writeChart(ASM.EXAMPLES[i][1])

    @Slot(str)
    def face(self, face: str) -> None:
        """El diagrama de círculos o la carta ASM."""
        if face in ("diagram", "asm"):
            self._face = face
            self._save()
            self.changed.emit()
            self.figured.emit()

    @Property("QVariant", notify=figured)
    def charts(self) -> list:
        return ASM.picture(self._machine) if self._machine is not None and self._face == "asm" else []

    def written(self) -> str:
        """La misma carta, en renglones."""
        return ASM.written(self._machine) if self._machine is not None else ""

    @Slot()
    def fromDrawing(self) -> None:  # noqa: N802
        """Lo que hace el circuito del logigrama."""
        self.run(self._drawn, L.from_design, self.draw.board.design)
        self.changed.emit()

    def _drawn(self, got: tuple) -> None:
        machine, bits = got
        self._way = "table"
        self._example = -1
        self._take(machine, True, False, bits)

    def take(self, text: str) -> None:
        """Una tabla de estados de otra pantalla."""
        self._way, self._example = "table", -1
        self._take(L.read(text), False, True)

    # -- la tabla, a mano
    def _touch(self) -> None:
        self._way, self._example, self._given, self._seq = "table", -1, None, ""
        self._sheet.fit()
        self._renew()

    @Slot(int, int, str)
    def cell(self, row: int, col: int, text: str) -> None:
        """Columna 0, el estado; luego los siguientes y las salidas."""
        if not 0 <= row < len(self._sheet.rows):
            return
        r, text, n = self._sheet.rows[row], "".join(text.split()), self._sheet.across
        if col == 0:
            if not text or text in (x[0] for x in self._sheet.rows):
                return
            old, r[0] = r[0], text
            for x in self._sheet.rows:                      # el nombre nuevo, en todas partes
                x[1] = [text if y == old else y for y in x[1]]
            self._sheet.start = text if self._sheet.start == old else self._sheet.start
            self._moved = {text if k == old else k: v for k, v in self._moved.items()}
        elif col <= n:
            r[1][col - 1] = text
        elif col - n <= len(r[2]):
            r[2][col - n - 1] = text
        self._touch()

    @Slot(str, str)
    def names(self, what: str, text: str) -> None:
        words = text.replace(",", " ").split()
        s = self._sheet
        if what == "inputs" and len(words) <= L.MAX_INPUTS:
            old, s.inputs = len(s.inputs), words
            if len(words) < old:
                for r in s.rows:                            # al quitar entradas, lo que pasaba con ellas a 0
                    k = 1 << old - len(words)
                    r[1] = r[1][::k]
                    r[2] = r[2][::k] if s.kind == "mealy" else r[2]
        elif what == "outputs" and len(words) <= 8:
            s.outputs = words
            for r in s.rows:
                r[2] = [(z.replace("-", "") + "0" * 8)[:len(words)] for z in r[2]]
        else:
            return
        self._touch()

    @Slot(str)
    def kind(self, kind: str) -> None:
        s = self._sheet
        if kind in ("moore", "mealy") and kind != s.kind:
            s.kind = kind
            self._touch()

    @Slot(str)
    def begin(self, state: str) -> None:
        self._sheet.start = state
        self._touch()

    @Slot()
    def more(self) -> None:
        s = self._sheet
        if len(s.rows) < L.MAX_STATES:
            have = {r[0] for r in s.rows}
            name = next(f"S{k}" for k in range(L.MAX_STATES + 1) if f"S{k}" not in have)
            s.rows.append([name, [""] * s.across, ["0" * len(s.outputs)] * (s.across if s.kind == "mealy" else 1)])
            s.start = s.start or name
            self._touch()

    @Slot(int)
    def less(self, row: int) -> None:
        s = self._sheet
        if 0 <= row < len(s.rows) and len(s.rows) > 1:
            gone = s.rows.pop(row)[0]
            for r in s.rows:
                r[1] = ["" if x == gone else x for x in r[1]]
            s.start = s.rows[0][0] if s.start == gone else s.start
            self._touch()

    @Slot(bool)
    def asText(self, on: bool) -> None:  # noqa: N802
        self._raw = on
        self.changed.emit()

    @Slot(str)
    def paste(self, text: str) -> None:
        try:
            machine = L.read(text)
        except (AcademicCoreError, ValueError) as exc:
            return self._refuse(exc)
        self._sheet = L.sheet(machine)
        self._touch()

    # -- cómo se mira y cómo se monta
    @Slot(str)
    def section(self, section: str) -> None:
        if section in dict(SECTIONS):
            self._section = section
            self._save()
            self.changed.emit()
            self.figured.emit()

    @Slot(str, "QVariant")
    def choose(self, key: str, value) -> None:
        if key in self._opt and self._opt[key] != value and self._machine is not None:
            self._opt[key] = type(self._opt[key])(value)
            self._walk()
            self._save()
            self._again()

    @Slot(str, str)
    def pick(self, code: str, flip: str) -> None:
        self._opt |= {"code": code, "flip": flip}
        self._save()
        self._again()

    @Slot(int)
    def look(self, row: int) -> None:
        self._row = -1 if row == self._row else row
        self.changed.emit()

    @Slot(str, float, float)
    def move(self, state: str, x: float, y: float) -> None:
        self._moved[state] = (x, y)
        self.figured.emit()

    @Slot()
    def dropped(self) -> None:
        self._save()

    @Slot()
    def tidy(self) -> None:
        self._moved = {}
        self._save()
        self.figured.emit()

    @property
    def _fits(self) -> bool:
        """Lo calculado es de la tabla que se ve, y no de la de antes."""
        return self._found is not None and self._found.machine is self._machine

    # -- simular
    def _walk(self, fresh: bool = False) -> None:
        """El recorrido se hace con la máquina del enunciado: los estados que se ven son los suyos."""
        m = self._machine
        if fresh:
            self._at = -1
            try:
                L.steps(m, self._seq)
            except AcademicCoreError:
                self._seq = ""
        if not self._seq:
            self._seq = L.written(m, L.tour(m)) if m.entradas else str(min(16, 2 * len(m.estados)))
        try:
            self._path, self._seq_wrong = L.steps(m, self._seq), ""
        except AcademicCoreError as exc:
            self._path, self._seq_wrong = [], L.failure(exc)
        self._at = min(self._at, len(self._path) - 1)

    @Slot(str)
    def feed(self, text: str) -> None:
        if self._machine is not None:
            self._seq, self._at = text.strip(), -1
            self._walk()
            self._save()
            self.changed.emit()
            self.figured.emit()

    @Slot()
    def tour(self) -> None:
        self.feed("")

    @Slot(int)
    def go(self, k: int) -> None:
        self._at = min(max(k, -1), len(self._path) - 1)
        self.changed.emit()
        self.figured.emit()

    @Property("QVariant", notify=figured)
    def plot(self) -> dict:
        m = self._machine
        if m is None:
            return {}
        out = L.picture(m, self._moved)
        if self._section == "reduce" and self._fits:
            same = [c for c in self._found.small.clases if len(c) > 1]
            for n in out["nodes"]:
                n["group"] = next((i for i, c in enumerate(same, 1) if n["name"] in c), 0)
        return out

    @Property("QVariant", notify=figured)
    def waves(self) -> dict:
        m, f = self._machine, self._found if self._fits else None
        if m is None or self._section != "run" or not self._path:
            return {}
        s = f.synth if f is not None else None
        codes = {e: s.codigos[f.small.representante[e] if f.used is not m else e] for e in m.estados} if s is not None else None
        w = L.waves(m, self._path, codes, s.bits if s is not None else ())
        if self._at >= 0:
            w["marks"] = [["", self._at + 0.5]]
        return w

    @Property("QVariant", notify=figured)
    def now(self) -> dict:
        return self._cycle(self._at)

    def _cycle(self, k: int) -> dict:
        m = self._machine
        if m is None or self._section != "run" or not self._path:
            return {}
        if k < 0:
            return {"at": m.inicial, "to": "", "comb": -1, "text": f"Empieza en {m.inicial}."}
        p = L.waves(m, self._path)["path"][k]
        seen = f" con {' '.join(m.entradas)} = {p['in']}" if m.entradas else ""
        gives = f" sale {' '.join(m.salidas)} = {p['out']} y" if m.salidas else ""
        return {"at": p["at"], "to": p["to"], "comb": self._path[k], "text": f"Ciclo {k + 1}: en {p['at']}{seen}{gives} {'se queda' if p['to'] == p['at'] else 'pasa a ' + p['to']}."}

    def _filmed(self) -> bool:
        return super()._filmed() and self._section == "run" and bool(self._path)

    def film(self) -> step_film.Film:
        """Cada ciclo: el diagrama con la flecha que se sigue, o la carta ASM del estado con su camino, y el cronograma con el ciclo marcado."""
        names, plot = self._machine.estados, {k: v for k, v in self.waves.items() if k != "marks"}
        chart = made(StateItem, self.plot, 760, min(520, max(260, 200 + 34 * len(names))))
        wave = made(WaveItem, plot, 920)

        def diagram(painter: QPainter, k: int) -> None:
            chart.now = self._cycle(k - 1)
            chart.paint(painter)

        def waves(painter: QPainter, k: int) -> None:
            wave.plot = plot | ({"marks": [[str(k), k - 0.5]]} if k else {})
            wave.paint(painter)
        many = len(self._path) + 1
        top = asm_sheet.step(plots, lambda k: self._cycle(k - 1)) if (plots := self.charts) else (760, chart.height(), 1.0, diagram)
        return step_film.stacked([top, (920, wave.height(), 1.0, waves)], lambda k: ("Al principio" if not k else f"Ciclo {k} de {many - 1}", self._cycle(k - 1)["text"].removeprefix(f"Ciclo {k}: ")), (1000,) * many, "Máquina de estados")

    # -- a otras pantallas
    @Slot(str)
    def toTable(self, name: str) -> None:  # noqa: N802
        s = self._found.synth if self._found is not None else None
        if s is not None and name in s.ecuaciones:
            self.table.write(L.as_table(s, name))
            self.table.go("study")
            self.place.go("table")

    @Slot()
    def toDraw(self) -> None:  # noqa: N802
        s = self._found.synth if self._fits else None
        if s is None:
            return
        try:
            design = L.draw(s)
        except (AcademicCoreError, ValueError) as exc:
            self.said.emit(L.failure(exc))
            return
        self.draw.take(design)
        self.place.go("draw")

    # -- practicar
    @Slot(str)
    def practise(self, kind: str) -> None:
        if kind in dict(L.TASKS):
            self._task_kind = kind
            self._deal()

    @Slot()
    def another(self) -> None:
        self._seed += 1
        self._deal()

    def _deal(self) -> None:
        self._task = L.task(self._task_kind, self._seed)
        self._mine, self._verdict, self._shown = "", None, False
        self.changed.emit()

    @Slot(str)
    def answer(self, text: str) -> None:
        self._mine, self._verdict = text, None
        self.changed.emit()

    @Slot()
    def judge(self) -> None:
        if self._task is None:
            return
        try:
            self._verdict = L.judge(self._mine, self._task.machine, self._task.kind == "reduce")
        except (AcademicCoreError, ValueError) as exc:
            self._verdict = {"good": False, "said": L.failure(exc), "path": []}
        self.changed.emit()

    @Slot()
    def reveal(self) -> None:
        self._shown = not self._shown
        self.changed.emit()

    @Slot()
    def study(self) -> None:
        """El ejercicio, arriba, con todo lo demás."""
        if self._task is not None:
            self._way, self._example = "table", -1
            count = self._task.kind in ("counter", "analyse")
            self._take(self._task.machine, count, not count)

    # -- lo que se ve
    @Property("QVariant", notify=changed)
    def ask(self) -> dict:
        s = self._sheet
        n = s.across
        many = len(s.inputs) > 1
        put = [f"{c:0{len(s.inputs)}b}" if many else f"{s.inputs[0]} = {c}" for c in range(n)] if s.inputs else [""]
        heads = ["Estado", *((f"con {x}" if many else x for x in put) if s.inputs else ["Siguiente"])]
        z = " ".join(s.outputs)
        heads += [] if not s.outputs else [z] if s.kind == "moore" else [f"{z}, {x}" if x else z for x in put]
        return {"ways": [{"id": i, "text": t} for i, t in WAYS], "way": self._way, "examples": [t for t, _f in L.EXAMPLES], "example": self._example if self._way == "table" else -1, "kind": s.kind, "inputs": " ".join(s.inputs), "outputs": " ".join(s.outputs), "start": s.start,
                "states": [r[0] for r in s.rows], "heads": heads, "rows": [[e, *nx, *(o if s.outputs else [])] for e, nx, o in s.rows], "order": f"Con {' '.join(s.inputs)} en ese orden." if many else "", "legend": self._legend(), "raw": self._raw, "text": s.text(), "wrong": self._wrong or self._message, "det": self._det, "cnt": self._cnt, "given": self._text, "chart": self._chart, "chartTries": [t for t, _x in ASM.EXAMPLES], "face": self._face, "steady": self._machine is not None and s.kind == "mealy" and bool(s.outputs) and ASM.steady(self._machine),
                "next": [f"{q} = {e}" for q, e in self._given.next] if self._given else [], "note": self._given.note if self._given else "", "sections": [{"id": i, "text": t} for i, t in SECTIONS], "section": self._section, "opt": self._opt,
                "codes": [{"id": i, "text": t} for i, t in L.CODES if i != "own" or self._machine is not None and L.own_codes(self._machine)], "flips": list(L.FLIPS), "unused": [{"id": i, "text": t} for i, t in UNUSED], "full": len(s.rows) >= L.MAX_STATES,
                "seq": self._seq, "seqWrong": self._seq_wrong, "unsaved": self._unsaved, "at": self._at, "last": len(self._path) - 1, "free": self._machine is not None and not self._machine.entradas}

    def _legend(self) -> str:
        s = self._sheet
        plain = s.kind == "moore" and (not s.outputs or all(r[2] == [r[0]] for r in s.rows))
        inside = "" if s.kind == "mealy" or plain else "En cada círculo, el estado y su salida. "
        arrow = "" if not s.inputs else f"En cada flecha, {' '.join(s.inputs)}{'/' + ' '.join(s.outputs) if s.kind == 'mealy' and s.outputs else ''}. " + ("El guion es «da igual». " if len(s.inputs) > 0 else "")
        return inside + arrow + "Los estados se mueven arrastrándolos, o con el teclado: espacio para elegir uno y las flechas para moverlo."

    @Property("QVariant", notify=changed)
    def view(self) -> dict:
        f = self._found
        if f is None or self._machine is None:
            return {"ready": False}
        m, small, s = f.machine, f.small, f.synth
        kept = len(small.reducida.estados)
        same = [c for c in small.clases if len(c) > 1]
        out = {"ready": True, "facts": [{"name": "Tipo", "value": m.tipo.capitalize(), "note": ""}, {"name": "Estados", "value": str(len(m.estados)), "note": f"bastan {kept}" if kept < len(m.estados) else "no sobra ninguno"}],
               "lonely": f"No se llega nunca a {', '.join(f.unreachable)}." if f.unreachable else "", "splits": L.splits(m, small), "same": [f"{', '.join(c[:-1])} y {c[-1]} hacen lo mismo: se queda {c[0]}." for c in same], "small": L.sheet(small.reducida).text() if same else "", "refused": f.refused, "synth": s is not None}
        if s is None:
            return out
        letters, terms = L.cost(s)
        out["facts"] += [{"name": "Biestables", "value": f"{len(s.bits)} {s.biestable}", "note": " ".join(s.bits)}, {"name": "Ecuaciones", "value": f"{letters} {'letra' if letters == 1 else 'letras'}", "note": f"en {terms} {'término' if terms == 1 else 'términos'}"}]
        pins = [n for n in s.ecuaciones if n not in m.salidas]
        rows = [[r.codigo, f.used.texto_comb(r.comb), r.siguiente, r.salida or "—", *("X" if r.excitacion[p] is None else str(r.excitacion[p]) for p in pins)] for r in s.filas]
        out |= {"codes": [f"{e} = {c}" for e, c in s.codigos.items()] if any(e != c for e, c in s.codigos.items()) else [], "heads": [" ".join(s.bits), " ".join(m.entradas) or "—", "Siguiente", " ".join(m.salidas) or "—", *pins], "rows": rows[:512], "row": self._row, "why": L.explain(s, self._row),
                "equations": [{"id": n, "text": f"{n} = {L.said(e)}", "map": len(s.variables[n]) <= T.MAX_VARS} for n, e in s.ecuaciones.items() if n not in s.bits], "checked": f.checked,
                "lost": _lost(f.lost), "stuck": any(r.sin_salida for r in f.lost),
                "rivals": [[f"{dict(L.CODES)[c]}, {t}", str(b), str(x), str(y)] for c, t, b, x, y in f.rivals], "rivalIds": [[c, t] for c, t, *_x in f.rivals], "rival": next((i for i, r in enumerate(f.rivals) if r[0] == self._opt["code"] and r[1] == self._opt["flip"]), -1)}
        return out

    @Property("QVariant", notify=changed)
    def hand(self) -> dict:
        t, v = self._task, self._verdict
        return {"kinds": [{"id": i, "text": n} for i, n in L.TASKS], "kind": self._task_kind if t else "", "text": t.text if t else "", "given": t.given if t else "", "charts": ASM.picture(t.machine) if t and t.kind == "asm" else [], "mine": self._mine, "said": v["said"] if v else "", "good": bool(v and v["good"]), "path": v["path"] if v else [],
                "solution": L.solution(t) if t and self._shown else "", "shown": self._shown, "how": _HOW.get(t.kind, "") if t else ""}


def _lost(lost) -> str:
    """Los códigos sin estado, juntos por lo que les pasa."""
    out = []
    for stuck, one, more in ((True, "puede quedarse fuera para siempre", "pueden quedarse fuera para siempre"), (False, "acaba volviendo a un estado de la tabla", "acaban volviendo a un estado de la tabla")):
        codes = [r.codigo for r in lost if r.sin_salida == stuck]
        if codes:
            out.append(f"{', '.join(codes[:-1])} y {codes[-1]} {more}." if len(codes) > 1 else f"{codes[0]} {one}.")
    return " ".join(out)


_HOW = {"asm": "Una fila por estado: S0 | siguientes | salidas, una de cada por cada valor de las entradas. Con X Y, en el orden 00 01 10 11: S0 | S0 S1 S1 S1 | 10 00 00 00.",
        "chart": "El estado en una línea, con sus salidas: S0 / P. Debajo, un camino por línea: X = 1, Y = 0 → S1 / R. La flecha también vale como ->.",
        "detector": "Escribe la tabla, una fila por estado: S0 | S0 S1 | 0. En Mealy van dos salidas: S0 | S0 S1 | 0 0. También valen las ecuaciones: D0 = X…", "counter": "Escribe las ecuaciones: D2 = …, D1 = …, D0 = …. Valen también T, JK y SR.",
        "reduce": "Una fila por estado: A | B C | 0. La primera es el estado inicial.", "analyse": "Una fila por estado: 00 | 01 10 | 0. Con salida de tipo Mealy: 00 | 01 10 | 0 1."}

__all__ = ["LogicStatesBridge"]
