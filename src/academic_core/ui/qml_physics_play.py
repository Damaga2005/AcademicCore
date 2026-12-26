# SPDX-License-Identifier: MIT
"""«Jugar con los datos» de Física: mover un dato y ver la curva, hallar el que da un resultado, y propagar los errores de medida."""

from __future__ import annotations

import json
import math
from dataclasses import dataclass, field

from PySide6.QtCore import Property, Signal, Slot

from academic_core.application import physics_desk as P
from academic_core.errors import UnsupportedError, ValidationError

from .plot import Curva, Ejes, Marcador, limites_redondos
from .qml_devices import _Saved
from .qml_math import _dec
from .qml_physics import scaled

MODES = (("sweep", "Mover un dato"), ("seek", "Hallar un dato"), ("spread", "Con sus errores"))
#: Operaciones que tardan cerca de un segundo: menos puntos.
_SLOW = {"simulacion_calor_2d_explicita", "navier_stokes_canal_2d", "simulacion_calor_1d_explicita"}


@dataclass(frozen=True)
class Played:
    mode: str
    sweep: P.Sweep | None = None
    goal: P.Goal | None = None
    spread: dict = field(default_factory=dict, hash=False)


def play(mode: str, op: str, entry: dict, path: str, lo: float, hi: float, result: str, target: float, errors: dict) -> Played:
    if mode == "sweep":
        return Played(mode, sweep=P.sweep(op, entry, path, lo, hi, 13 if op in _SLOW else 81))
    if mode == "seek":
        return Played(mode, goal=P.seek(op, entry, path, result, target, 21 if op in _SLOW else 161))
    return Played(mode, spread=P.spread(op, entry, errors))


class PhysicsPlayBridge(_Saved):
    changed = Signal()
    figured = Signal()
    KEY = "learn/physics/play"

    def __init__(self, nav, desk, parent=None) -> None:
        self.desk = desk
        self._mode, self._path, self._result = "sweep", "", ""
        self._texts: dict[str, str] = {}                    # tramo, valor pedido y errores
        self._found: Played | None = None
        self._ready: tuple = ()
        super().__init__(nav, parent)
        desk.solved.connect(self._moved)

    def _load(self, d: dict) -> None:
        self._mode = d["mode"] if d["mode"] in dict(MODES) else "sweep"

    def _save(self) -> None:
        self._keep({"mode": self._mode})

    @property
    def _base(self) -> P.Solved | None:
        return self.desk.found

    def _moved(self) -> None:
        """Otro resultado en la mesa: lo de aquí ya no vale."""
        s = self._base
        if s and (self._ready[:2] != (s.op, s.case)):
            self._path = self._result = ""
            self._texts = {}
        elif s and self._path:                              # el mismo problema con otros números
            self._texts = {k: v for k, v in self._texts.items() if k not in ("lo", "hi")}
        self._ready = (s.op, s.case) if s else ()
        self._found, self._message = None, ""
        self._aim()
        self.changed.emit()
        self.figured.emit()
        if self._open and s:
            self.run_()

    def _movers(self) -> list[dict]:
        s = self._base
        return P.movable(s.op, s.entry, s.case) if s else []

    def _results(self) -> list[P.Row]:
        s = self._base
        return [r for r in s.rows if r.value is not None and not r.given] if s else []

    def _aim(self) -> None:
        """Un dato y un resultado con los que empezar."""
        movers, results = [f["path"] for f in self._movers()], [r.key for r in self._results()]
        if self._path not in movers:
            self._path = next((p for p in movers if float(P.at(self._base.entry, p)) and p.split("_")[0] not in ("g", "gravedad", "G")), movers[0] if movers else "")
        if self._result not in results:
            self._result = next((r.key for r in self._base.kpis if r.key in results), results[0] if results else "") if self._base else ""

    @Slot(bool)
    def open(self, on: bool) -> None:
        self._open = on
        if on and self._base and self._found is None:
            self._aim()
            self.run_()

    def _unit(self, path: str) -> str:
        return next((f["unit"] for f in self._movers() if f["path"] == path), "")

    def _edges(self) -> tuple[float, float]:
        lo, hi = P.span(self._base.op, self._path, float(P.at(self._base.entry, self._path)))
        unit = self._unit(self._path)
        return (P.quantity(self._texts["lo"], unit, "el principio del tramo", self._path) if self._texts.get("lo") else lo, P.quantity(self._texts["hi"], unit, "el final del tramo", self._path) if self._texts.get("hi") else hi)

    def _errors(self) -> dict[str, float]:
        out = {}
        for f in self._movers():
            text = self._texts.get("±" + f["path"], "").strip()
            if text:
                x = float(P.at(self._base.entry, f["path"]))
                rel = text.endswith("%") and f["unit"] != "%"
                u = P.quantity(text.rstrip("% ") if rel else text, "" if rel else f["unit"], f"el error de «{f['label']}»", "delta_T" if f["unit"] in ("K", "°C") else "")
                out[f["path"]] = abs(x) * u / 100 if rel else abs(u)
        return out

    def _args(self) -> tuple:
        lo, hi = self._edges() if self._path else (0.0, 1.0)
        row = next((r for r in self._results() if r.key == self._result), None)
        target = P.quantity(self._texts["target"], row.unit, f"«{row.name}»") if row and self._texts.get("target") else row.value if row else 0.0
        return self._mode, self._base.op, self._base.entry, self._path, lo, hi, self._result, target, self._errors()

    def _job(self) -> tuple:
        args = self._wanted
        return (json.dumps(args, ensure_ascii=False, sort_keys=True),), play, *args

    def run_(self) -> None:
        if not self._base or not self._path or self._mode == "seek" and not self._texts.get("target") or self._mode == "spread" and not any(k[0] == "±" and v.strip() for k, v in self._texts.items()):
            self._found = None
            self.changed.emit()
            self.figured.emit()
            return
        try:
            self._wanted = self._args()
        except ValidationError as exc:
            self._message = self.desk._said(exc)
            self.changed.emit()
            return
        self._message = ""
        if self.busy:
            self.cancel()
        self._again()

    def _put(self, found: Played) -> None:
        self._found = found
        if found.sweep:
            keys = P.moving(found.sweep)
            if self._result not in keys and keys:
                best = [r.key for r in self._base.kpis if r.key in keys]
                self._result = (best or [r.key for r in self._results() if r.key in keys] or [self._result])[0]
        self._save()

    def _failed(self, exc) -> None:
        super()._failed(exc)
        if not self._stale and not self.busy:
            self._found = None
            if isinstance(exc, (UnsupportedError, ValidationError)):
                self._message = self.desk._said(exc)
            self.changed.emit()
            self.figured.emit()

    @Slot(str)
    def pick(self, mode: str) -> None:
        if mode in dict(MODES) and mode != self._mode:
            self._mode, self._found = mode, None
            self._save()
            self.figured.emit()
            self.run_()

    @Slot(str)
    def pickPath(self, path: str) -> None:  # noqa: N802
        if path != self._path and path in {f["path"] for f in self._movers()}:
            self._path = path
            self._texts = {k: v for k, v in self._texts.items() if k not in ("lo", "hi")}
            self.run_()

    @Slot(str)
    def pickResult(self, key: str) -> None:  # noqa: N802
        if key != self._result and key in {r.key for r in self._results()}:
            self._result = key
            if self._mode == "sweep":
                self.changed.emit()
                self.figured.emit()
            else:
                self._texts.pop("target", None)
                self.run_()

    @Slot(str, str)
    def write(self, key: str, text: str) -> None:
        if self._texts.get(key, "") != text:
            self._texts[key] = text
            self.run_()

    @Slot(int)
    def use(self, i: int) -> None:
        """Llevar a los datos el valor hallado."""
        if self._found and self._found.goal and 0 <= i < len(self._found.goal.found):
            self.desk.pick(self._path, P.shown(self._found.goal.found[i], 12))

    def _name(self, r: P.Row) -> str:
        return r.name + (f" {r.symbol}" if r.symbol else "")

    @Property("QVariant", notify=changed)
    def view(self) -> dict:
        s = self._base
        if s is None:
            return {"ready": False, "modes": [], "mode": self._mode, "movers": [], "results": [], "error": "", "working": False}
        movers = self._movers()
        rows = self._results()
        found = self._found
        changing = P.moving(found.sweep) if found and found.sweep else None
        shown = [r for r in rows if changing is None or r.key in changing]
        now = next((r for r in rows if r.key == self._result), None)
        unit = self._unit(self._path)
        out = {"ready": bool(movers), "mode": self._mode, "modes": [{"id": i, "text": t} for i, t in MODES], "path": self._path, "unit": unit, "movers": [{"id": f["path"], "text": f"{f['group']}: {f['label'][:1].lower() + f['label'][1:]}" if f["group"] else f["label"] + (f" {f['symbol']}" if f["symbol"] else "")} for f in movers],
               "result": self._result, "results": [{"id": r.key, "text": self._name(r)} for r in shown], "resultUnit": now.unit if now else "", "target": self._texts.get("target", ""), "now": P.with_unit(now.text, now.unit) if now else "", "working": self.busy, "error": self._message,
               "still": changing == [], "note": "", "answers": [], "table": [], "errors": []}
        if self._path:
            try:
                lo, hi = self._edges()
                out |= {"lo": self._texts.get("lo") or P.shown(lo, 5), "hi": self._texts.get("hi") or P.shown(hi, 5)}
            except ValidationError:
                out |= {"lo": self._texts.get("lo", ""), "hi": self._texts.get("hi", "")}
        name = next((m["text"] for m in out["movers"] if m["id"] == self._path), "")
        if found and found.sweep:
            out["note"] = self._extremes(found.sweep, now, unit)
        if found and found.goal:
            g = found.goal
            out["answers"] = [{"i": i, "text": f"{name} = {P.with_unit(P.shown(x, 6), unit)}"} for i, x in enumerate(g.found)]
            asked = f"{self._name(now)} = {self._texts['target']}" + (f" {now.unit}" if now.unit and self._texts["target"].strip()[-1:].isdigit() else "") if now else ""
            out["note"] = f"Con eso, {asked}. Buscado entre {P.shown(g.lo, 3)} y {P.with_unit(P.shown(g.hi, 3), unit)}" + ", sin tocar los demás datos." if g.found else f"Entre {P.shown(g.lo, 3)} y {P.with_unit(P.shown(g.hi, 3), unit)}" + f" no hay ningún valor con el que {asked}, si los demás datos no cambian."
        if self._mode == "spread":
            out["errors"] = [{"path": "±" + f["path"], "text": m["text"], "value": P.with_unit(f["value"], f["unit"]), "error": self._texts.get("±" + f["path"], "")} for f, m in zip(movers, out["movers"], strict=True)]
            if found:
                out["table"] = self._spread(found.spread, rows, {m["id"]: m["text"] for m in out["movers"]})
        return out

    @staticmethod
    def _spread(found: dict, rows: list, names: dict) -> list:
        out = []
        for r in rows:
            u = found.get(r.key)
            if u and u.total > 0:
                a, b = P.rounded(u.value, u.total)
                squares = sum(p * p for _n, p in u.parts)
                who = ", ".join(f"{names.get(n, n)} {100 * p * p / squares:.0f} %" for n, p in u.parts[:3]) if len(u.parts) > 1 else names.get(u.parts[0][0], "")
                out.append([r.name + (f" {r.symbol}" if r.symbol else ""), P.with_unit(f"{a} ± {b}", r.unit), f"{P.shown(100 * u.total / abs(u.value), 2)} %" if u.value else "", who])
        return out

    def _extremes(self, s: P.Sweep, now, unit: str) -> str:
        if now is None or now.key not in s.curves:
            return ""
        pairs = [(x, y) for x, y in zip(s.xs, s.curves[now.key], strict=True) if math.isfinite(y)]
        gone = len(s.xs) - len(pairs)
        top, low = max(pairs, key=lambda p: p[1]), min(pairs, key=lambda p: p[1])
        tail = f" En {gone} de los {len(s.xs)} valores el motor no da resultado." if gone else ""

        def say(p: tuple) -> str:
            return f"{P.with_unit(P.shown(p[1], 4), now.unit)} (con {P.with_unit(P.shown(p[0], 4), unit)})"
        return f"En este tramo, lo más alto es {say(top)} y lo más bajo, {say(low)}." + tail

    @Property("QVariant", notify=figured)
    def plot(self):
        s = self._found.sweep if self._found else None
        now = next((r for r in self._results() if r.key == self._result), None)
        if s is None or now is None or now.key not in s.curves or not P.moving(s):
            return None
        runs, run = [], []
        for x, y in zip(s.xs, s.curves[now.key], strict=True):
            if math.isfinite(y):
                run.append((_dec(x), _dec(y)))
            elif run:
                runs.append(run)
                run = []
        runs += [run] if run else []
        ys = [y for r in runs for _x, y in r]
        low, high = limites_redondos([min(ys), max(ys)])
        name = next((m["text"] for m in self.view["movers"] if m["id"] == self._path), "")
        (nx, ux), (ny, uy) = scaled(name, self._unit(self._path)), scaled(self._name(now), now.unit)
        axes = Ejes(nx, ny, x_min=_dec(s.xs[0]), x_max=_dec(s.xs[-1]), y_min=low, y_max=high, unidad_x=ux, unidad_izq=uy)
        x = float(P.at(self._base.entry, self._path))
        marks = (Marcador(_dec(x), _dec(now.value), "ahora"),) if s.xs[0] <= x <= s.xs[-1] and low <= _dec(now.value) <= high else ()
        return axes, tuple(Curva(self._name(now) if not i else "", tuple(r), estilo="continua" if len(r) > 1 else "puntos", color="series0") for i, r in enumerate(runs)), (), marks


__all__ = ["MODES", "PhysicsPlayBridge", "Played", "play"]
