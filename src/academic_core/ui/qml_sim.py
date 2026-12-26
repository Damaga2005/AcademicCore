# SPDX-License-Identifier: MIT
"""UI-12: puente de «Simular y medir» (``qml/Sim*.qml``): el mismo circuito de Resolver, en el banco.

Guarda qué se mira y lo que se ha escrito en cada análisis; los números son de ``circuit_simulate``, que llama
al motor. Se calcula en otro hilo y solo mientras la pantalla está abierta."""

from __future__ import annotations

import json
from decimal import Decimal
from pathlib import Path

from PySide6.QtCore import Property, Signal, Slot
from PySide6.QtWidgets import QFileDialog

from academic_core.application import circuit_examples as X
from academic_core.application import circuit_rig as G
from academic_core.application import circuit_simulate as S
from academic_core.application import circuit_sketch as K
from academic_core.application.circuit_scene import G as STEP
from academic_core.application.circuit_scene import scene

from .save_file import save
from . import state_store
from .plot import Cursor, Curva, Ejes, Marcador, limites_redondos
from .qml_subjects import DataBridge

KEY = "circuits/sim"
KINDS = [k for k, _t in S.KINDS]
MEASURED = ("dc", "ac", "tr")                 # donde se puede poner encima lo medido en el laboratorio
_STYLES = ("continua", "discontinua", "punteada")


def _work(text: str, kind: str, probes: list[str], asked: dict) -> tuple[dict, S.Run]:
    try:
        r = G.rig(text)
    except (ValueError, ArithmeticError) as exc:
        return {"nodes": [], "meters": [], "usual": [], "kinds": []}, S.Run(kind, error=str(exc))
    return {"nodes": r.nodes, "meters": r.meters, "usual": G.default_probes(r), "kinds": [k for k, _t in S.kinds(text)]}, S.simulate(text, kind, probes, asked)


def _shape(text: str) -> list:
    """Qué piezas hay y cómo van unidas: si solo cambia un valor, lo elegido en la pantalla sigue valiendo."""
    return [[x.ref, *x.nodes] for x in K.read(text)[0]]


class SimBridge(DataBridge):
    changed = Signal()
    figured = Signal()

    def __init__(self, nav, bench, parent=None) -> None:
        super().__init__(nav.core, parent)
        self.nav, self.bench = nav, bench
        self._kind, self._probes, self._asked, self._for = "op", [], {}, None
        self._head: dict = {"nodes": [], "meters": [], "usual": [], "kinds": []}
        self._run, self._known = S.Run("op"), {}
        self._open = self._stale = False
        self._cursors = ["", ""]
        self._read: dict = {}
        self._measured: dict[str, list[S.Curve]] = {}
        self._found: dict = {}
        self._message = ""
        self._begin()
        bench.changed.connect(self._follow)

    # -- estado ---------------------------------------------------------------------------------
    def _begin(self) -> None:
        try:
            d = json.loads(str(state_store.shell_settings().value(KEY, "")))
            if d["kind"] in KINDS and isinstance(d["asked"], dict) and all(isinstance(v, dict) for v in d["asked"].values()):
                self._kind, self._probes, self._asked, self._for = d["kind"], [str(p) for p in d["probes"]], d["asked"], d["for"]
        except (ValueError, KeyError, TypeError):
            pass

    def _keep(self) -> None:
        state_store.shell_settings().setValue(KEY, json.dumps({"kind": self._kind, "probes": self._probes, "asked": self._asked, "for": self._for},
                                                              ensure_ascii=False))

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
        if self._open and self._key()[0] != getattr(self, "_last", (None,))[0]:
            self._again()

    def _key(self) -> tuple:
        return self.bench.text, self._kind, tuple(self._probes), json.dumps(self._asked, sort_keys=True)

    def _again(self) -> None:
        shape = _shape(self.bench.text)
        if shape != self._for:                                # otro circuito: ni las sondas ni los intervalos valen
            self._for, self._probes, self._asked, self._known = shape, [], {}, {}
            self._cursors, self._read, self._measured, self._found = ["", ""], {}, {}, {}
        self._keep()
        self._last = key = self._key()
        if key in self._known:
            self._stale = False
            self._put(self._known[key])
            return
        asked = dict(self._asked.get(self._kind, {}))
        if self._kind == "par":
            asked["scope"] = self._asked.get("tr", {})
        self._stale = not self.run(lambda found: self._store(key, found), _work, self.bench.text, self._kind, list(self._probes), asked)
        self.changed.emit()

    def _store(self, key: tuple, found: tuple) -> None:
        self._known = {**dict(list(self._known.items())[-11:]), key: found}
        if self._stale or key != self._last:
            self._again()
        else:
            self._put(found)

    def _put(self, found: tuple) -> None:
        self._head, self._run = found
        self._read = self._measure() if self._run.kind == "tr" and self._run.curves else {}
        self.changed.emit()
        self.figured.emit()

    def _failed(self, exc) -> None:
        super()._failed(exc)
        if self._stale:
            self._again()
        else:
            self._run = S.Run(self._kind, error=f"{self.errorMessage} {self.errorAction}".strip())
            self.changed.emit()
            self.figured.emit()

    # -- lo que se elige --------------------------------------------------------------------------
    def _shown(self) -> list[str]:
        there = [f"V({n})" for n in self._head["nodes"]] + [f"I({m})" for m in self._head["meters"]]
        return [p for p in self._probes if p in there] or self._head["usual"]

    @Slot(str)
    def setKind(self, kind: str) -> None:  # noqa: N802 — nombres vistos desde QML
        if kind in KINDS and kind != self._kind:
            self._kind, self._found, self._message = kind, {}, ""
            self._again()

    @Slot(str)
    def toggleProbe(self, probe: str) -> None:  # noqa: N802
        now = list(self._shown())
        if probe in now:
            if len(now) == 1:
                self.say("Deja al menos una sonda")
                return
            now.remove(probe)
        else:
            now = [*now, probe][-G.MAX_PROBES:]
        self._probes = now
        self._again()

    @Slot(str, str)
    def set(self, key: str, value: str) -> None:
        """Un campo del análisis que se ve; vacío vuelve a lo que elija el programa."""
        mine = self._asked.setdefault(self._kind, {})
        if key == "what" and mine.get("what") != value:       # otro elemento: su intervalo no vale
            for old in ("from", "to", "values"):
                if self._kind != "par" or old == "values":
                    mine.pop(old, None)
        if key == "amp":                                      # otro integrado: los datos del anterior no valen
            for old in ("vos", "ib", "ios", "top", "bottom", "a0", "gbw", "ro", "sr"):
                mine.pop(old, None)
        if key == "target":
            mine.pop("low", None)
            mine.pop("high", None)
        mine.pop(key, None)
        if value.strip():
            mine[key] = value.strip()
        self._found, self._message = {}, ""
        self._again()

    @Slot(str, str, str)
    def setSignal(self, ref: str, key: str, value: str) -> None:  # noqa: N802
        """La señal de una fuente en el transitorio. Cambiar de forma empieza con sus valores normales."""
        signals = self._asked.setdefault("tr", {}).setdefault("signals", {})
        mine = {} if key == "shape" else dict(signals.get(ref, {}))
        mine.pop(key, None)
        if value.strip():
            mine[key] = value.strip()
        signals[ref] = mine
        if key in ("shape", "freq"):
            self._asked["tr"].pop("end", None)
            self._cursors = ["", ""]
        self._again()

    @Slot()
    def usual(self) -> None:
        """Vuelve a los valores que propone el programa en este análisis."""
        self._asked.pop(self._kind, None)
        self._cursors, self._found, self._message = ["", ""], {}, ""
        self._again()

    @Slot()
    def another(self) -> None:
        mine = self._asked.setdefault("mc", {})
        mine["seed"] = str(int(mine.get("seed", "1")) + 1)
        self._again()

    def say(self, text: str) -> None:
        self._message = text
        self.changed.emit()

    # -- lo que se ve ---------------------------------------------------------------------------
    @Property("QVariantList", notify=changed)
    def kinds(self) -> list[dict]:
        return [{"id": k, "text": t} for k, t in S.KINDS if k != "gate" or k in self._head["kinds"] or self._kind == k]

    @Property("QVariant", notify=changed)
    def view(self) -> dict:
        shown, b, run = self._shown(), self.bench, self._run

        def chip(p: str) -> dict:
            return {"id": p, "on": p in shown, "index": shown.index(p) if p in shown else -1}
        example = b._example if b._example and b.text == X.example(b._example)[0] else ""
        name = X.TITLES.get(example, "") or b._saved[1] or "Circuito propio"
        ready = run.kind == self._kind
        return {"kind": self._kind, "ready": ready, "name": name, "nodes": [chip(f"V({n})") for n in self._head["nodes"]],
                "currents": [chip(f"I({m})") for m in self._head["meters"]], "error": run.error if ready else "", "notes": run.notes if ready else [],
                "checked": run.checked if ready and not run.error else "", "message": self._message,
                "asked": self._asked.get(self._kind, {}), "used": run.used if ready else {}, "touched": bool(self._asked.get(self._kind)),
                "measured": [c.name for c in self._measured.get(self._kind, [])], "canMeasure": self._kind in MEASURED}

    @Property("QVariant", notify=changed)
    def data(self) -> dict:
        """Lo propio de cada análisis, sin los números sueltos que solo usa el fichero."""
        return {"kind": self._run.kind, **{k: v for k, v in self._run.data.items() if k not in ("raw", "nodes") or k == "nodes" and self._run.kind == "ac"}}

    def _scene(self, values: dict) -> dict:
        return scene(self.bench.sketch or K.Sketch(), values=values, style=self.bench._style) | {"step": STEP, "drawn": self.bench.sketch is not None}

    @Property("QVariant", notify=changed)
    def drawing(self) -> dict:
        return self._scene({})

    @Property("QVariant", notify=changed)
    def sheet(self) -> dict:
        return self._scene(self._run.data.get("volts", {}) if self._run.kind == "op" else {})

    # -- gráficas -------------------------------------------------------------------------------
    def _curve(self, c: S.Curve, ys: list | None = None, eje: str = "izq", name: str = "") -> Curva:
        return Curva(name or c.name, tuple(zip(map(_dec, c.x), map(_dec, ys if ys is not None else c.y), strict=True)), eje=eje,
                     estilo=_STYLES[1] if eje == "der" else "continua", color=f"series{c.probe}")

    @staticmethod
    def _dashed(c: S.Curve) -> Curva:
        return Curva(c.name, tuple(zip(map(_dec, c.x), map(_dec, c.y), strict=True)), estilo=_STYLES[1], color=f"series{c.probe}")

    def _overlay(self, eje_of=lambda _c: "izq") -> list[Curva]:
        return [Curva(c.name, tuple(zip(c.x, c.y, strict=True)), eje=eje_of(c), estilo="punteada", color=f"series{5 - c.probe % 6}")
                for c in self._measured.get(self._kind, [])]

    @Property("QVariant", notify=figured)
    def figure(self):
        run = self._run
        if run.kind == "mc" and not run.error and run.data.get("cloud"):
            return self._cloud(run.data)
        if run.error or not run.curves:
            return None
        d = run.data
        if run.kind == "ac" or run.kind == "par" and d["view"] == "ac":
            cuts = d.get("cuts", [])
            lines = tuple(Cursor(_dec(f), text) for f, _db, text, _k in cuts) if len(cuts) <= 3 else ()  # más, y los rótulos se pisan
            return (Ejes("frecuencia", "módulo (dB)", x_log=True, unidad_x="Hz", **_span([c.y for c in (*run.curves, *run.model)])),
                    (*map(self._curve, run.curves), *map(self._dashed, run.model), *self._overlay()), lines, tuple(Marcador(_dec(f), _dec(db)) for f, db, _t, _k in cuts))
        amps = {c.unit for c in run.curves} == {"A"}
        both = {c.unit for c in run.curves} == {"V", "A"}
        axes = Ejes(d["ref"] if run.kind == "dc" else "t", "corriente" if amps else "tensión", "corriente" if both else "",
                    unidad_x=d["unit"] if run.kind == "dc" else "s", unidad_izq="A" if amps else "V", unidad_der="A" if both else "",
                    **_span([c.y for c in (*run.curves, *run.model) if c.unit == ("A" if amps else "V")]), **(_span([c.y for c in run.curves if c.unit == "A"], "y_der_") if both else {}))
        curves = tuple(self._curve(c, eje="der" if both and c.unit == "A" else "izq") for c in run.curves)
        cursors = (Cursor(_dec(d["now"][0]), d["now"][1]),) if run.kind == "dc" and "now" in d else \
            tuple(Cursor(_dec(self._read[k]), k.upper()) for k in "ab" if k in self._read) if run.kind == "tr" else ()
        return axes, (*curves, *map(self._dashed, run.model), *self._overlay()), cursors

    @staticmethod
    def _cloud(d: dict):
        """Las muestras frente al valor de una pieza, su recta y los límites que se admiten."""
        c, unit = d["cloud"], d["unit"]
        xs, ys = [x for x, _y in c["dots"]], [y for _x, y in c["dots"]]
        dots = tuple((_dec(x), _dec(y)) for x, y in c["dots"])
        ends = (min(xs), max(xs))
        edges = tuple(Curva("límite", tuple((_dec(x), _dec(v)) for x in ends), estilo="discontinua", color="tertiary") for v in d["limits"])
        seen = [*ys, *d["limits"]]
        air = (max(seen) - min(seen)) * 0.05
        return (Ejes(c["ref"], next(t["text"] for t in d["targets"] if t["id"] == d["target"]), unidad_x=c["unit"], unidad_izq=unit if unit != "dB" else "", x_min=_dec(ends[0]), x_max=_dec(ends[1]), y_min=_dec(min(seen) - air), y_max=_dec(max(seen) + air)),
                (Curva("Cada muestra", dots, estilo="puntos", color="series0"), *([Curva("Recta que mejor pasa", tuple((_dec(x), _dec(y)) for x, y in c["line"]), color="series1")] if c["line"] else []), *edges), ())

    @Property("QVariant", notify=figured)
    def phase(self):
        run = self._run
        if run.kind != "ac" or run.error or not any(c.phase for c in run.curves):
            return None
        return Ejes("frecuencia", "fase (°)", x_log=True, unidad_x="Hz", **_turns([c.phase for c in run.curves if c.phase])), tuple(self._curve(c, c.phase) for c in run.curves if c.phase)

    @Property("QVariant", notify=figured)
    def spectrum(self):
        rows = self._run.data.get("harmonics") if self._run.kind == "tr" else None
        if not rows:
            return None
        unit = rows[0]["unit"]                       # la otra magnitud, si la hay, va en el eje derecho
        other = next((h["unit"] for h in rows if h["unit"] != unit), "")
        right = {"etiqueta_der": "amplitud", "unidad_der": other, **_span([[0, *h["amplitudes"]] for h in rows if h["unit"] == other], "y_der_")} if other else {}
        return (Ejes("armónico", "amplitud", unidad_izq=unit, x_min=Decimal(0), x_max=Decimal(12), **_span([[0, *h["amplitudes"]] for h in rows if h["unit"] == unit]), **right),
                tuple(Curva(h["name"], tuple((Decimal(n + 1) + Decimal(h["probe"]) / 10, _dec(a)) for n, a in enumerate(h["amplitudes"])), eje="izq" if h["unit"] == unit else "der", estilo="puntos",
                            color=f"series{h['probe']}")
                      for h in rows if h["unit"] in (unit, other)))

    @Property("QVariant", notify=figured)
    def pair(self):
        """X-Y: la segunda sonda frente a la primera, como en el osciloscopio."""
        if self._run.kind != "tr" or len(self._run.curves) < 2:
            return None
        a, b = self._run.curves[:2]
        return Ejes(a.name, b.name, unidad_x=a.unit, unidad_izq=b.unit, **_span([b.y]), **_span([a.y], "x_")), (Curva(f"{b.name} frente a {a.name}", tuple(zip(map(_dec, a.y), map(_dec, b.y), strict=True)), color="series1"),)

    # -- cursores del osciloscopio ---------------------------------------------------------------
    def _measure(self) -> dict:
        """Sin escribir nada, A y B están a un tercio y a dos tercios de la pantalla."""
        xs = self._run.curves[0].x
        span = xs[-1] - xs[0]
        a, b = (self._cursors[k] or G.written(xs[0] + span * (k + 1) / 3) for k in (0, 1))
        return S.between(self._run, a, b) | {"textA": a, "textB": b}

    @Slot(int, str)
    def setCursor(self, which: int, text: str) -> None:  # noqa: N802
        old = self._cursors[which]
        self._cursors[which] = text.strip()
        try:
            self._read = self._measure()
            self._message = ""
        except ValueError as exc:
            self._cursors[which], self._message = old, str(exc)
        self.changed.emit()
        self.figured.emit()

    @Property("QVariant", notify=changed)
    def cursors(self) -> dict:
        return self._read or {"rows": [], "dt": "", "f": "", "textA": "", "textB": ""}

    # -- ¿qué valor necesito? ---------------------------------------------------------------------
    @Slot(str, str, str, str, str)
    def find(self, ref: str, target: str, goal: str, lo: str, hi: str) -> None:
        def store(found: dict) -> None:
            self._found = found
            self.changed.emit()
        if self.run(store, S.find_value, self.bench.text, list(self._shown()), ref, target, goal, lo, hi):
            self._found = {}
            self.changed.emit()

    @Property("QVariant", notify=changed)
    def found(self) -> dict:
        return {"value": "", "error": "", "near": [], "ref": "", "goal": "", "target": ""} | self._found

    @Slot(str, str)
    def putValue(self, ref: str, value: str) -> None:  # noqa: N802
        """Pone ese valor en el circuito (se puede deshacer en Resolver)."""
        if self.bench.put(ref, value):
            self._found = {}
            self.said.emit(f"{ref} = {value} en el circuito")
        else:
            self.say(f"No se ha podido cambiar {ref}: hazlo en Resolver")

    # -- ficheros -------------------------------------------------------------------------------
    @Slot()
    def bring(self) -> None:
        path, _filter = QFileDialog.getOpenFileName(None, "Medidas del laboratorio", "", "Tablas (*.csv *.txt *.tsv);;Todos (*)")
        if path:
            self.bringFile(path)

    @Slot(str)
    def bringFile(self, path: str) -> None:  # noqa: N802
        try:
            raw = Path(path).read_bytes()
            text = raw.decode("utf-8-sig") if raw[:2] not in (b"\xff\xfe", b"\xfe\xff") else raw.decode("utf-16")
        except UnicodeDecodeError:
            text = raw.decode("latin-1")
        except OSError as exc:
            self.say(f"No se ha podido leer ese fichero: {exc.strerror}")
            return
        try:
            self._measured[self._kind] = S.read_measurements(text)
            self._message = ""
        except ValueError as exc:
            self._message = f"No se ha podido leer «{Path(path).name}»: {exc}"
        self.changed.emit()
        self.figured.emit()

    @Slot()
    def dropMeasured(self) -> None:  # noqa: N802
        self._measured.pop(self._kind, None)
        self.changed.emit()
        self.figured.emit()

    @Slot()
    def export(self) -> None:
        title = dict(S.KINDS)[self._kind]
        path, _filter = QFileDialog.getSaveFileName(None, f"Guardar los datos: {title}", f"{self._kind}.csv", "Tabla (*.csv)")
        if path:
            self._try(lambda: save(path, S.to_csv(self._run)), "Datos guardados")


def _dec(v) -> Decimal:
    return v if isinstance(v, Decimal) else Decimal(repr(float(v)))


def _span(ys: list, axis: str = "y_") -> dict:
    lo, hi = limites_redondos([_dec(f(y)) for y in ys for f in (min, max)])
    return {f"{axis}min": lo, f"{axis}max": hi}


def _turns(ys: list) -> dict:
    """La fase, de 45 en 45° (o de 90 en 90, 180 en 180…)."""
    lo, hi = min(map(min, ys)), max(map(max, ys))
    for step in (45, 90, 180, 360, 720):
        low = (_dec(lo) + 1) // step * step - (step if _dec(lo) + 1 < 0 and (_dec(lo) + 1) % step else 0)
        if low + 4 * step >= hi - 1:
            break
    return {"y_min": Decimal(low), "y_max": Decimal(low + 4 * step)}


__all__ = ["KINDS", "SimBridge"]
