# SPDX-License-Identifier: MIT
"""UI-12: puente de «Laboratorio virtual» (``qml/Lab*.qml``): el circuito de Resolver, montado con piezas reales.

Guarda dónde están las puntas, los mandos y el registro; las lecturas son de ``circuit_instruments``, que llama al
motor. Se calcula en otro hilo, un aparato detrás de otro, y solo mientras la pantalla está abierta."""

from __future__ import annotations

import json
from collections.abc import Callable
from dataclasses import asdict, dataclass, field
from datetime import datetime
from pathlib import Path

from PySide6.QtCore import Property, Signal, Slot
from PySide6.QtWidgets import QFileDialog

from academic_core.application import circuit_breadboard as B
from academic_core.application import circuit_examples as X
from academic_core.application import circuit_instruments as I
from academic_core.application import circuit_notebook as N
from academic_core.application import circuit_real_opamp as A
from academic_core.application import circuit_rig as G
from academic_core.application import circuit_sketch as K
from academic_core.application.circuit_scene import G as STEP
from academic_core.application.circuit_scene import scene
from academic_core.domain.circuits.circuits.lectura_respuesta import magnitud

from .save_file import save
from . import state_store
from .qml_sim import _shape
from .qml_subjects import DataBridge

KEY = "circuits/lab"
MODES = [m for m, _s, _t in I.METER]
CURRENT = ("adc", "aac")
PASSIVE = ("ohm", "cont", "diode", "cap")
_LOOSE = {"ohm": "RL", "cont": "RL", "diode": "D", "cap": "C"}
_METER = {"mode": "vdc", "red": "", "black": "0", "part": "", "loose": ""}
_SCOPE = {"one": "", "two": "", "probe": "x10"}
_EMPTY = {"nodes": [], "parts": [], "signals": [], "suspects": [], "tolerance": {}, "error": "", "notes": []}


@dataclass
class _Job:
    """Un encargo del usuario: se hace cuando el hilo queda libre."""

    fn: Callable
    args: tuple
    done: Callable
    what: str = ""


@dataclass
class _Game:
    hidden: bool = False                                     # hay una avería y no se dice cuál
    tries: int = 0
    text: str = ""
    right: bool = False
    seed: int = 0
    start: int = field(default=0)                            # medidas que ya había al empezar


def _head(text: str, setup: B.Setup) -> dict:
    """Los nodos, las piezas y las señales; y si lo escrito en el montaje no vale, por qué."""
    try:
        r = G.rig(text)
        out = {"nodes": r.nodes, "parts": [{"id": x.ref, "kind": x.kind} for x in r.lines if x.ref not in r.names], "signals": [], "suspects": B.suspects(text),
               "usual": G.default_probes(r), "error": "", "notes": [*G.mega_notes(r.lines), *A.lab_notes(r)]}
    except (ValueError, ArithmeticError) as exc:
        return _EMPTY | {"usual": [], "error": str(exc)}
    try:
        out["signals"] = B.signals(text, B.Setup())
        out["signals"] = B.signals(text, setup)
        B.real_text(text, setup)
    except (ValueError, ArithmeticError) as exc:
        out["error"] = str(exc)
    return out


def _board(text: str, setup: B.Setup) -> dict:
    try:
        return {"hot": [], "supplies": [], "error": ""} | B.state(text, setup)
    except Exception as exc:  # noqa: BLE001 — el motor avisa con sus propias clases; las paradas siguen
        if type(exc).__name__ in ("SimulacionCancelada", "SimulacionTiempoAgotado"):
            raise
        return {"hot": [], "supplies": [], "error": I.S._say(exc)}


class LabBridge(DataBridge):
    changed = Signal()

    def __init__(self, nav, bench, parent=None) -> None:
        super().__init__(nav.core, parent)
        self.nav, self.bench = nav, bench
        self._for, self._setup = None, B.Setup()
        self._meter, self._scope, self._knobs = dict(_METER), dict(_SCOPE), {}
        self._entries: list[N.Entry] = []
        self._game = _Game()
        self._known: dict[tuple, object] = {}
        self._job: _Job | None = None
        self._doing = ""
        self._open = False
        self._message, self._why = "", {}
        self._text = None
        self._begin()
        bench.changed.connect(self._follow)

    # -- estado ---------------------------------------------------------------------------------
    def _begin(self) -> None:
        try:
            d = json.loads(str(state_store.shell_settings().value(KEY, "")))
            self._entries = [N.entry_of(e) for e in d["entries"]][:N.MOST]
            meter, scope, knobs, game = (d[k] for k in ("meter", "scope", "knobs", "game"))
            if not all(isinstance(v, str) for g in (meter, scope, knobs) for v in g.values()) or meter.get("mode") not in MODES:
                return
            self._game = _Game(**game)
            self._meter, self._scope, self._knobs = _METER | meter, _SCOPE | scope, knobs
            self._setup, self._for = B.Setup.of(d["setup"]), d["for"]
        except (ValueError, KeyError, TypeError, AttributeError):
            pass

    def _keep(self) -> None:
        state_store.shell_settings().setValue(KEY, json.dumps(
            {"for": self._for, "setup": asdict(self._setup), "meter": self._meter, "scope": self._scope, "knobs": self._knobs, "game": asdict(self._game),
             "entries": [asdict(e) for e in self._entries]}, ensure_ascii=False))

    def refresh(self) -> None:
        self.changed.emit()

    @Slot()
    def start(self) -> None:
        self._open = True
        self._again()

    @Slot()
    def leave(self) -> None:
        self._open = False

    def _follow(self) -> None:
        if self._open and self.bench.text != self._text:
            self._again()

    # -- lo que falta por medir ---------------------------------------------------------------------
    def _setup_key(self) -> str:
        return json.dumps(asdict(self._setup), sort_keys=True)

    def _found(self, what: str, default):
        return self._known.get(self._key(what), default)

    def _key(self, what: str) -> tuple:
        extra = tuple(self._asked_meter().values()) if what == "meter" else self._asked_scope() if what == "scope" else ()
        return what, self.bench.text, self._setup_key(), extra

    @property
    def _headed(self) -> dict:
        return self._found("head", None) or getattr(self, "_shown", _EMPTY | {"usual": []})

    def _asked_meter(self) -> dict:
        m, head = self._meter, self._headed
        part = m["part"] if m["mode"] in CURRENT else m["loose"] if m["mode"] in PASSIVE else ""
        nodes = [*head["nodes"], "0"]
        usual = next((p[2:-1] for p in reversed(head["usual"]) if p.startswith("V(")), nodes[0])
        refs = [p["id"] for p in head["parts"] if p["kind"] in ("RCLVID" if m["mode"] in CURRENT else _LOOSE.get(m["mode"], ""))]
        if part not in refs:
            part = next((r for r in refs if r[0].upper() not in "VI"), (refs or [""])[0]) if m["mode"] in CURRENT else ""
        return {"mode": m["mode"], "red": m["red"] if m["red"] in nodes else usual, "black": m["black"] if m["black"] in nodes else "0", "part": part}

    def _asked_scope(self) -> tuple:
        s, head = self._scope, self._headed
        nodes = head["nodes"]
        usual = [p[2:-1] for p in head["usual"] if p.startswith("V(")]
        one = s["one"] if s["one"] in nodes else (usual or nodes or [""])[0]
        two = "" if s["two"] == "-" else s["two"] if s["two"] in nodes else next((n for n in reversed(usual) if n != one), "")
        # con una señal que se repite, la base de tiempos solo cambia el dibujo; en un arranque, hasta cuándo se simula
        waved = any(x["freq"] or x["shape"] == "written" for x in head["signals"])
        return one, two, s["probe"], "" if waved else self._knobs.get("tdiv", "")

    def _again(self) -> None:
        text = self.bench.text
        shape = _shape(text)
        if shape != self._for:                                # otro circuito: ni las puntas ni la avería valen
            if self._for is not None:
                self._setup.signals, self._setup.fault = {}, {}
                self._meter, self._scope, self._knobs, self._game = dict(_METER, mode=self._meter["mode"]), dict(_SCOPE), {}, _Game()
            self._for, self._known = shape, {}
        if text != self._text:
            self._text, self._why = text, {}
        self._keep()
        self._next()
        self.changed.emit()

    def _next(self) -> None:
        """El siguiente cálculo que haga falta; los encargos van primero."""
        if self.busy or not self._open and self._job is None:
            return
        if self._job is not None:
            job, self._job = self._job, None
            self._doing = job.what
            self.run(lambda got: self._after(job.done, got), job.fn, *job.args)
            return
        text, setup = self.bench.text, B.Setup.of(asdict(self._setup))
        head = self._known.get(self._key("head"))
        if head is None:
            self._work("head", _head, text, setup)
        elif head["error"] or not head["nodes"]:
            self._doing = ""
        elif self._key("meter") not in self._known:
            m = self._asked_meter()
            self._work("meter", I.measure, text, setup, m["mode"], m["red"], m["black"], m["part"])
        elif self._key("scope") not in self._known:
            self._work("scope", I.capture, text, setup, *self._asked_scope())
        elif self._key("board") not in self._known:
            self._work("board", _board, text, setup)
        else:
            self._doing = ""

    def _work(self, what: str, fn, *args) -> None:
        self._doing, key = what, self._key(what)

        def store(got) -> None:
            self._known = {**dict(list(self._known.items())[-40:]), key: got}
            if what == "head":
                self._shown = got
        self._current = key
        self.run(lambda got: self._after(store, got), fn, *args)

    def _after(self, done, got) -> None:
        done(got)
        self._doing = ""
        self._next()
        self.changed.emit()

    def _failed(self, exc) -> None:
        super()._failed(exc)
        words = f"{self.errorMessage} {self.errorAction}".strip()
        what, bad = self._doing, {"meter": I.Reading(error=words), "scope": I.Capture(error=words), "board": {"hot": [], "supplies": [], "error": words},
                                  "head": _EMPTY | {"usual": [], "error": words}}
        if what in bad:                                       # se apunta como hecho: si no, se repetiría sin fin
            self._known[self._current] = bad[what]
        else:
            self._message = words
        self._doing = ""
        self._next()
        self.changed.emit()

    def _ask(self, what: str, done, fn, *args) -> None:
        if self._job is None:
            self._job = _Job(fn, args, done, what)
            self._next()
            self.changed.emit()

    def say(self, text: str) -> None:
        self._message = text
        self.changed.emit()

    # -- lo que se elige --------------------------------------------------------------------------
    @Slot(str)
    def example(self, key: str) -> None:
        self._message = ""
        self.bench.example(key)

    @Slot(str, str)
    def setMeter(self, key: str, value: str) -> None:  # noqa: N802 — nombres vistos desde QML
        if key in _METER and (key != "mode" or value in MODES):
            self._meter[key], self._message, self._why = value, "", {}
            self._again()

    @Slot()
    def swapTips(self) -> None:  # noqa: N802
        m = self._asked_meter()
        self._meter |= {"red": m["black"], "black": m["red"]}
        self._why = {}
        self._again()

    @Slot(str, str)
    def setScope(self, key: str, value: str) -> None:  # noqa: N802
        if key in _SCOPE:
            self._scope[key] = value
            self._again()

    @Slot(str, str)
    def setKnob(self, key: str, value: str) -> None:  # noqa: N802
        self._knobs.pop(key, None)
        if value.strip():
            self._knobs[key] = value.strip()
        self._again()

    @Slot(str, int)
    def turnKnob(self, key: str, way: int) -> None:  # noqa: N802
        """Un punto del mando 1-2-5 de la base de tiempos o de los voltios por división."""
        now = self._screen()["used"].get(key)
        if now:
            self._knobs[key] = G.written(I.turn(float(G.number(now)), way > 0))
            self._again()

    @Slot(str, int)
    def shift(self, key: str, way: int) -> None:
        now = float(self._screen()["used"].get(key) or 0) + way * 0.5
        self._knobs[key] = f"{max(-4.0, min(4.0, now)):g}"
        self._again()

    @Slot(str, float)
    def dragCursor(self, which: str, share: float) -> None:  # noqa: N802
        """El cursor A o B, arrastrado hasta esa parte del ancho de la pantalla."""
        window = self._screen()["window"]
        if window and which in ("a", "b"):
            self._knobs[which] = G.written(max(0.0, min(1.0, share)) * window)
            self._again()

    @Slot()
    def autoset(self) -> None:
        self._knobs = {k: v for k, v in self._knobs.items() if k.startswith("coupling") or k == "math"}
        self._again()

    @Slot(str, str, str)
    def setSignal(self, ref: str, key: str, value: str) -> None:  # noqa: N802
        """La señal de una fuente. Cambiar de forma empieza con sus valores normales."""
        mine = {} if key == "shape" else dict(self._setup.signals.get(ref, {}))
        mine.pop(key, None)
        if value.strip():
            mine[key] = value.strip()
        self._setup.signals[ref] = mine
        if key in ("shape", "freq"):
            for k in ("tdiv", "level"):
                self._knobs.pop(k, None)
        self._changed_setup()

    def _changed_setup(self) -> None:
        self._message, self._why = "", {}
        self._again()

    @Slot(str, str)
    def setSetup(self, key: str, value: str) -> None:  # noqa: N802
        s = self._setup
        if key in B.TOLERANCE:
            s.tolerance.pop(key, None)
            if value.strip():
                s.tolerance[key] = value.strip()
        elif key == "exact":
            s.parts = 0 if value else 1
        elif key in ("rout", "load"):
            setattr(s, key, bool(value))
        elif key == "watts":
            s.watts = value.strip()
        else:
            return
        self._changed_setup()

    @Slot()
    def another(self) -> None:
        """Otro juego de piezas de la misma caja."""
        self._setup.parts += 1
        self._changed_setup()

    # -- averías --------------------------------------------------------------------------------------
    @Slot()
    def hide(self) -> None:
        """Esconde una avería que se note y no dice cuál."""
        seed, text, setup = self._game.seed + 1, self.bench.text, B.Setup.of(asdict(self._setup))

        def done(got: dict) -> None:
            if got.get("error") or text != self.bench.text:
                self._message = got.get("error", "")
                return
            self._setup.fault, self._game, self._message, self._why = got, _Game(hidden=True, seed=seed, start=len(self._entries)), "", {}
            self._keep()

        def work() -> dict:
            try:
                return B.hide_fault(text, setup, seed)
            except (ValueError, ArithmeticError) as exc:
                return {"error": str(exc)}
        self._ask("hide", done, work)

    @Slot(str, str)
    def breakPart(self, ref: str, kind: str) -> None:  # noqa: N802
        """Una avería a la vista, para estudiar qué cambia."""
        if kind in dict(B.FAULTS):
            self._setup.fault, self._game = {"ref": ref, "kind": kind}, _Game(seed=self._game.seed)
            self._changed_setup()

    @Slot(str, str)
    def guess(self, ref: str, kind: str) -> None:
        if not self._game.hidden or kind not in dict(B.FAULTS):
            return

        def done(got: dict) -> None:
            g = self._game
            g.tries, g.text, g.right = g.tries + 1, got["text"], got["right"]
            if got["right"]:
                g.hidden = False
                n = len(self._entries) - g.start
                g.text += f" La has encontrado al {'primer' if g.tries == 1 else f'{g.tries}.º'} intento" + (f" con {n} medidas anotadas." if n > 1 else ".")
            self._keep()
        self._ask("guess", done, B.judge, self.bench.text, B.Setup.of(asdict(self._setup)), ref, kind)

    @Slot()
    def tell(self) -> None:
        if self._game.hidden:
            f = self._setup.fault
            self._game.hidden, self._game.text, self._game.right = False, f"Era {f['ref']}: {dict(B.FAULTS)[f['kind']].lower()}.", False
            self._keep()
            self.changed.emit()

    @Slot()
    def repair(self) -> None:
        self._setup.fault, self._game = {}, _Game(seed=self._game.seed)
        self._changed_setup()

    # -- registro ----------------------------------------------------------------------------------------
    def _write(self, got: list[I.Reading], how: dict) -> None:
        bad = next((r.error for r in got if r.error), "")
        try:
            self._entries = N.write_down(self._entries, got, self.bench.text, self._setup, how, datetime.now())
        except ValueError as exc:
            bad = str(exc)
        self._message, self._why = bad, {}
        self._keep()

    @Slot()
    def record(self) -> None:
        """Anota lo que marca ahora el multímetro."""
        got = self._found("meter", None)
        if got is not None:
            self._write([got], {"tool": "meter", **self._asked_meter()})
            self.changed.emit()

    @Slot()
    def recordScope(self) -> None:  # noqa: N802
        one, two, probe, _t = self._asked_scope()
        self._ask("record", lambda got: self._write(got, {"tool": "scope", "one": one, "two": two, "probe": probe}),
                  I.note_scope, self.bench.text, B.Setup.of(asdict(self._setup)), one, two, probe)

    @Slot()
    def repeat(self) -> None:
        """La última medida otra vez, en el circuito y el montaje de ahora."""
        if self._entries:
            last = self._entries[-1]
            how = {k: v for k, v in last.how.items() if k != "k"}

            def done(got: I.Reading) -> None:
                k = last.how.get("k", 0)
                self._write([got], how)
                if not got.error and "k" in last.how:
                    self._entries[-1].how["k"] = k
                    self._keep()
            self._ask("record", done, N.again, last, self.bench.text, B.Setup.of(asdict(self._setup)))

    def _entry(self, n: int) -> N.Entry | None:
        return next((e for e in self._entries if e.n == n), None)

    @Slot(int, str)
    def setMine(self, n: int, text: str) -> None:  # noqa: N802
        """Lo que salió en el laboratorio de verdad."""
        e = self._entry(n)
        if e is not None:
            try:
                N.set_mine(e, text)
                self._message = ""
            except ValueError as exc:
                self._message = str(exc)
            self._keep()
            self.changed.emit()

    @Slot(int, str)
    def setNote(self, n: int, text: str) -> None:  # noqa: N802
        e = self._entry(n)
        if e is not None:
            e.note = text.strip()[:300]
            self._keep()
            self.changed.emit()

    @Slot(int)
    def drop(self, n: int) -> None:
        e = self._entry(n)
        if e is not None:
            self._entries, self._dropped = [x for x in self._entries if x is not e], (list(self._entries), f"la n.º {n}")
            self._keep()
            self.changed.emit()

    @Slot()
    def clear(self) -> None:
        if self._entries:
            self._entries, self._dropped = [], (self._entries, "el registro")
            self._keep()
            self.changed.emit()

    _dropped: tuple = ()
    _stale = False                                           # aquí lo pendiente se encadena solo: nunca queda nada viejo a la vista

    @Slot()
    def undrop(self) -> None:
        if self._dropped:
            there = {e.n for e in self._dropped[0]}
            self._entries = [*self._dropped[0], *(e for e in self._entries if e.n not in there)]
            self._dropped = ()
            self._keep()
            self.changed.emit()

    @Slot(int)
    def explain(self, n: int) -> None:
        """De dónde sale la diferencia con el papel. Con ``n`` = 0, la lectura que se ve."""
        if n:
            e = self._entry(n)
            if e is None or e.how.get("tool") != "meter":
                self.say("Solo se explican las medidas del multímetro")
                return
            text, setup, h, title = e.text, B.Setup.of(e.setup), e.how, f"n.º {n} · {e.title}"
        else:
            got = self._found("meter", None)
            if got is None or got.error:
                return
            text, setup, h, title = self.bench.text, B.Setup.of(asdict(self._setup)), self._asked_meter(), got.title
        self._ask("explain", lambda rows: setattr(self, "_why", {"title": title, "rows": rows}), I.explain, text, setup, h["mode"], h["red"], h["black"], h["part"])

    # -- ficheros -------------------------------------------------------------------------------
    def _name(self) -> str:
        b = self.bench
        example = b._example if b._example and b.text == X.example(b._example)[0] else ""
        return X.TITLES.get(example, "") or b._saved[1] or "Circuito propio"

    @Slot()
    def save(self) -> None:
        path, _f = QFileDialog.getSaveFileName(None, "Guardar la sesión del laboratorio", "laboratorio.json", "Sesión del laboratorio (*.json)")
        if path:
            self._try(lambda: save(path, N.dumps(self._name(), self.bench.text, self._setup, self._entries)), "Sesión guardada")

    @Slot()
    def table(self) -> None:
        path, _f = QFileDialog.getSaveFileName(None, "Guardar las medidas", "medidas.csv", "Tabla (*.csv)")
        if path:
            self._try(lambda: save(path, N.to_csv(self._entries)), "Medidas guardadas")

    @Slot()
    def open(self) -> None:
        path, _f = QFileDialog.getOpenFileName(None, "Abrir una sesión del laboratorio", "", "Sesión del laboratorio (*.json);;Todos (*)")
        if path:
            self.openFile(path)

    @Slot(str)
    def openFile(self, path: str) -> None:  # noqa: N802
        def work():
            try:
                name, text, setup, entries, note = N.loads(Path(path).read_text(encoding="utf-8-sig"))
            except (ValueError, OSError, TypeError, KeyError) as exc:
                return f"No se ha podido abrir «{Path(path).name}»: {getattr(exc, 'strerror', None) or exc}"
            bad = N.check(entries)
            told = f"Al repetir las medidas, {'; '.join(bad[:3])}" + (f" y {len(bad) - 3} más" if len(bad) > 3 else "") if bad else \
                f"Repetidas las {len(entries)} medidas: salen igual" if len(entries) > 1 else ""
            return name, text, setup, entries, note or told

        def done(got) -> None:
            if isinstance(got, str):
                self._message = got
                return
            _name, text, setup, entries, note = got
            self._entries, self._setup, self._game, self._why = entries, setup, _Game(), {}
            self._meter, self._scope, self._knobs = dict(_METER), dict(_SCOPE), {}
            self._for = self._text = None                     # el montaje que se acaba de abrir es el que vale
            if text != self.bench.text:
                self.bench.setText(text)                      # se puede deshacer en Resolver
            self._again()
            self._message = note
        self._ask("open", done, work)

    @Slot()
    def solve(self) -> None:
        """La misma medida, resuelta paso a paso en Resolver."""
        got = self._found("meter", None)
        if got is not None and got.ask:
            self.bench.ask(got.ask)
            self.nav.go("engineering/circuits")

    # -- el dibujo -------------------------------------------------------------------------------------
    @Slot(float, float, str)
    def touch(self, x: float, y: float, tip: str) -> None:
        """Se ha pulsado en el esquema: la punta elegida va al nodo de debajo, o la pinza a la pieza."""
        sketch = self.bench.sketch
        if sketch is None:
            return
        gx, gy = x / STEP, y / STEP
        wants_part = tip in ("red", "black") and self._meter["mode"] in CURRENT
        nets = K.Nets(sketch)

        def far(a, b) -> float:
            (ax, ay), (bx, by) = a, b
            t = max(0.0, min(1.0, ((gx - ax) * (bx - ax) + (gy - ay) * (by - ay)) / (((bx - ax) ** 2 + (by - ay) ** 2) or 1)))
            return ((gx - ax - t * (bx - ax)) ** 2 + (gy - ay - t * (by - ay)) ** 2) ** 0.5
        if wants_part:
            near = [(far(*list(p.pins.values())[:2]), p.ref) for p in sketch.parts if p.two]
        else:
            near = [(far(a, b), nets.at(a)) for a, b in nets.segments] + [(far(q, q), nets.at(q)) for q in nets.points] + [(far(g, g), "0") for g in sketch.grounds]
        near = [n for n in near if n[1]]
        if not near or min(near)[0] > 1.5:
            return
        name = min(near)[1]
        if wants_part:
            self.setMeter("part", name)
        elif tip in ("red", "black"):
            self._meter["loose"] = ""
            self.setMeter(tip, name)
        elif name != "0":
            self.setScope(tip, name)
        else:
            self.say("La masa de la sonda ya está en masa: la punta va a otro nodo")

    # -- lo que se ve ---------------------------------------------------------------------------
    @Property("QVariantList", constant=True)
    def examples(self) -> list[dict]:
        return [{"id": k, "text": t} for k, t in X.TITLES.items()]

    @Property("QVariantList", constant=True)
    def modes(self) -> list[dict]:
        return [{"id": m, "text": s, "long": t} for m, s, t in I.METER]

    @Property("QVariant", notify=changed)
    def view(self) -> dict:
        b, head, g = self.bench, self._headed, self._game
        example = b._example if b._example and b.text == X.example(b._example)[0] else ""
        s, f = self._setup, self._setup.fault
        return {"example": example, "name": self._name(), "error": head["error"], "notes": head["notes"], "message": self._message, "doing": self._doing, "nodes": [*head["nodes"], "0"],
                "signals": head["signals"], "suspects": head["suspects"], "faults": [{"id": k, "text": t} for k, t in B.FAULTS],
                "tolerance": {k: s.tolerance.get(k, "") or v for k, v in B.TOLERANCE.items()}, "exact": s.parts == 0, "parts": s.parts, "rout": s.rout, "load": s.load,
                "watts": s.watts or B.WATTS, "kinds": sorted({p["kind"] for p in head["parts"]}),
                "game": asdict(g) | {"fault": "" if not f or g.hidden else f"{f['ref']}: {dict(B.FAULTS)[f['kind']].lower()}"}, "hasFault": bool(f)}

    @Property("QVariant", notify=changed)
    def meter(self) -> dict:
        got, asked = self._found("meter", None), self._asked_meter()
        kinds = "RCLVID" if asked["mode"] in CURRENT else _LOOSE.get(asked["mode"], "")
        return {**asdict(got or I.Reading()), **asked, "ready": got is not None, "long": dict((m, t) for m, _s, t in I.METER)[asked["mode"]],
                "current": asked["mode"] in CURRENT, "passive": asked["mode"] in PASSIVE, "parts": [p["id"] for p in self._headed["parts"] if p["kind"] in kinds]}

    def _screen(self) -> dict:
        got = self._found("scope", None)
        if got is None:
            return {"traces": [], "error": "", "used": {}, "window": 0.0}
        try:
            return I.screen(got, self._knobs)
        except (ValueError, ArithmeticError) as exc:
            return {"traces": [], "error": str(exc), "used": {k: v for k, v in self._knobs.items()}, "window": 0.0}

    @Property("QVariant", notify=changed)
    def scope(self) -> dict:
        got, shot = self._found("scope", None), self._screen()
        one, two, probe, _t = self._asked_scope()
        out = {"one": one, "two": two, "probe": probe, "ready": got is not None, "phase": got.phase if got else "", "measures": got.measures if got else [],
               "repeats": bool(got and got.period), "notes": [*(got.notes if got else []), *shot.get("notes", [])], "level": None, "time": "", "cursors": None,
               "coupling1": self._knobs.get("coupling1", "dc"), "coupling2": self._knobs.get("coupling2", "dc"), "math": self._knobs.get("math", ""),
               **{k: v for k, v in shot.items() if k not in ("curves", "notes")}}
        used = dict(out["used"])
        for k in ("vdiv1", "vdiv2", "tdiv", "level"):         # los mandos escriben la unidad ellos
            try:
                out[f"{k}Text"] = magnitud(G.number(used[k]), "s" if k == "tdiv" else "V") if used.get(k) else ""
            except ValueError:
                out[f"{k}Text"] = used[k]                     # lo mal escrito se ve tal cual, con su aviso en la pantalla
        if shot["traces"]:
            try:
                out["cursors"] = I.cursors(shot, self._knobs.get("a", ""), self._knobs.get("b", ""))
            except (ValueError, ArithmeticError) as exc:
                self._knobs.pop("a", None)
                self._knobs.pop("b", None)
                out["cursors"] = I.cursors(shot, "", "")
                out["notes"].append(f"Cursores: {exc}")
        return out

    @Property("QVariant", notify=changed)
    def board(self) -> dict:
        got = self._found("board", None)
        return {"ready": got is not None, **(got or {"hot": [], "supplies": [], "error": ""})}

    @Property("QVariant", notify=changed)
    def notebook(self) -> dict:
        return {"rows": list(reversed(N.rows(self._entries))), "count": len(self._entries), "why": self._why or None, "undo": self._dropped[1] if self._dropped else ""}

    @Property("QVariant", notify=changed)
    def drawing(self) -> dict:
        m, (one, two, _p, _t) = self._asked_meter(), self._asked_scope()
        tags: dict[str, str] = {}

        def put(node: str, word: str) -> None:
            if node and node != "0":
                tags[node] = f"{tags[node]} · {word}" if node in tags else word
        put(one, "CH1")
        put(two, "CH2")
        if not m["part"]:
            put(m["red"], "roja")
            put(m["black"], "negra")
        return scene(self.bench.sketch or K.Sketch(), m["part"], values=tags, style=self.bench._style) | {"step": STEP, "drawn": self.bench.sketch is not None}
