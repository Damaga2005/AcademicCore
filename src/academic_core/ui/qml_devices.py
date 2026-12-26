# SPDX-License-Identifier: MIT
"""UI-12: puentes de «Dispositivos»: el banco de curvas (``curves``) y las calculadoras del motor (``kit``).

``kit`` sirve para cualquier pantalla de calculadoras: ``start`` dice cuál. Los dos guardan lo escrito y calculan en
otro hilo; los números son de ``device_curves`` y ``circuit_tools``, que llaman al motor."""

from __future__ import annotations

import json
from decimal import Decimal

from PySide6.QtCore import Property, Signal, Slot
from PySide6.QtGui import QGuiApplication

from academic_core.application import circuit_tools as T
from academic_core.application import device_curves as D

from . import state_store, step_film
from .plot import Curva, Ejes, Marcador, limites_redondos
from .qml_subjects import DataBridge

_ROLES = {"here": ("series0", "continua"), "family": ("border_control", "continua"), "load": ("series1", "discontinua"), "signal": ("series4", "punteada"), "limit": ("series3", "discontinua"),
          "ec": ("series0", "continua"), "ev": ("series4", "continua"), "ei": ("tertiary", "discontinua"), "efn": ("series1", "continua"), "efp": ("series2", "discontinua")}


_RECENT = 12                                 # las que se recuerdan


def _dec(v: float) -> Decimal:
    return Decimal(repr(float(v)))


def _span(ys: list[float]) -> dict:
    lo, hi = limites_redondos([_dec(min(ys)), _dec(max(ys))])
    return {"y_min": lo, "y_max": hi}


class _Saved(DataBridge):
    """Lo escrito se guarda, y se calcula en otro hilo solo con la pantalla abierta. Si cambia mientras tanto, se repite.

    Cada puente declara sus señales ``changed`` y ``figured``: declaradas también aquí, Qt se cae al leerlas desde QML."""

    KEY = ""

    def __init__(self, nav, parent=None) -> None:
        super().__init__(nav.core, parent)
        self.nav = nav
        self._open = self._stale = False
        self._last: tuple = ()
        self._message = ""
        try:
            self._load(json.loads(str(state_store.shell_settings().value(self.KEY, ""))))
        except (ValueError, KeyError, TypeError, AttributeError):
            pass

    def _keep(self, state: dict) -> None:
        state_store.shell_settings().setValue(self.KEY, json.dumps(state, ensure_ascii=False))

    def refresh(self) -> None:
        self.changed.emit()

    @Slot()
    def leave(self) -> None:
        self._open = False

    # -- guardar el paso a paso (ui/step_film.py): quien lo tenga define ``film``, ``FILM`` y la señal ``said``
    FILM = ""
    _unsaved = ""

    def _filmed(self) -> bool:
        """Lo que se ve está calculado y se puede guardar."""
        return bool(self.FILM) and not self.busy and not self._stale

    @Slot(str)
    def export(self, kind: str) -> None:
        if self._filmed() and (path := step_film.ask(self.FILM, kind)):
            self.saveTo(path, kind)

    @Slot(str, str)
    def saveTo(self, path: str, kind: str) -> None:  # noqa: N802
        if not self._filmed():
            return
        said, self._unsaved = step_film.save_as(self.film, path, kind)
        if said:
            self.said.emit(said)
        self.changed.emit()

    def _again(self) -> None:
        self._unsaved = ""
        key, fn, *args = self._job()
        self._last = key
        self._stale = not self.run(lambda found: self._store(key, found), fn, *args)
        self.changed.emit()

    def _store(self, key: tuple, found) -> None:
        if self._stale or key != self._last:
            self._again()
            return
        self._message = ""
        self._put(found)
        self.changed.emit()
        self.figured.emit()

    def _failed(self, exc) -> None:
        super()._failed(exc)
        if self._stale:
            self._again()
            return
        self._message = f"{self.errorMessage} {self.errorAction}".strip()
        self.changed.emit()


class CurvesBridge(_Saved):
    changed = Signal()
    figured = Signal()
    KEY = "circuits/devices"

    def __init__(self, nav, bench, parent=None) -> None:
        self.bench = bench
        self._mode, self._texts = D.MODES[0][0], {}
        self._found = D.Bench(self._mode)
        super().__init__(nav, parent)

    def _load(self, d: dict) -> None:
        texts = {m: {k: str(v) for k, v in t.items() if k in D.usual(m)} for m, t in d["texts"].items() if m in D.FIELDS}
        if d["mode"] in D.FIELDS:
            self._mode, self._texts = d["mode"], texts

    def _job(self) -> tuple:
        texts = dict(self._texts.get(self._mode, {}))
        return (self._mode, json.dumps(texts, sort_keys=True)), D.bench, self._mode, texts

    def _put(self, found: D.Bench) -> None:
        self._found = found

    @Slot()
    def start(self) -> None:
        self._open = True
        self._again()

    @Slot(str)
    def setMode(self, mode: str) -> None:  # noqa: N802
        if mode != self._mode and mode in D.FIELDS:
            self._mode = mode
            self._found = D.Bench(mode)
            self._save()
            self.figured.emit()

    @Slot(str, str)
    def put(self, name: str, text: str) -> None:
        self._texts.setdefault(self._mode, {})[name] = text.strip()
        self._save()

    @Slot()
    def reset(self) -> None:
        self._texts.pop(self._mode, None)
        self._save()

    def _save(self) -> None:
        self._keep({"mode": self._mode, "texts": self._texts})
        self._again()

    @Property("QVariant", constant=True)
    def modes(self) -> list[dict]:
        return [{"id": k, "text": t} for k, t in D.MODES]

    @Property("QVariant", notify=changed)
    def view(self) -> dict:
        texts, b = self._texts.get(self._mode, {}), self._found
        usual = D.usual(self._mode)
        return {"mode": self._mode, "about": D.ABOUT[self._mode], "kpi": b.kpi, "notes": b.notes, "checks": b.checks, "error": self._message or b.error, "ready": bool(b.lines),
                "touched": any(v != usual[k] for k, v in texts.items()), "circuit": D.netlist(self._mode, texts) != "" and not b.error,
                "fields": [{"name": n, "symbol": s, "unit": u, "note": w, "value": texts.get(n, v), "optional": not v} for n, s, u, w, v in D.FIELDS[self._mode]]}

    @Property("QVariant", notify=figured)
    def figure(self):
        b = self._found
        if not b.lines:
            return None
        x, unit_x, y, unit_y = b.axes
        family = [c for c in b.lines if c.role == "family"]
        curves = []
        for c in b.lines:
            color, style = _ROLES[c.role]
            name = "" if c.role == "family" else c.name
            if family and c is family[0]:                                        # una sola entrada en la leyenda para todas
                name = f"otras: de {c.name.partition(' = ')[2]} a {family[-1].name.partition(' = ')[2]}" if len(family) > 1 else c.name
            curves.append(Curva(name, tuple(zip(map(_dec, c.x), map(_dec, c.y), strict=True)), estilo=style, color=color))
        ys = [v for c in b.lines for v in c.y] if not b.top else [0, b.top]
        return (Ejes(x, y, unidad_x=unit_x, unidad_izq=unit_y, x_min=_dec(min(min(c.x) for c in b.lines)), x_max=_dec(max(max(c.x) for c in b.lines)), **_span(ys)),
                tuple(curves), (), tuple(Marcador(_dec(u), _dec(v), text) for u, v, text in b.marks))

    @Slot()
    def toBench(self) -> None:  # noqa: N802
        """El mismo circuito en Resolver, donde se puede deshacer."""
        text = D.netlist(self._mode, self._texts.get(self._mode, {}))
        if text:
            self.bench.setText(text)
            self.nav.go("engineering/circuits")


class ToolsBridge(_Saved):
    changed = Signal()
    figured = Signal()
    KEY = "circuits/tools"

    def __init__(self, nav, parent=None) -> None:
        self._area = next(iter(T.AREAS))
        self._tools: dict[str, str] = {}
        self._texts: dict[str, dict[str, str]] = {}
        self._query = ""
        self._shelf, self._recent = "", []            # solo en la pantalla que las tiene todas
        self._groups: list[dict] = []
        self._fields: list[dict] = []
        self._result, self._for = T.Result(), ""
        super().__init__(nav, parent)

    def _load(self, d: dict) -> None:
        known = {t for a in T.AREAS.values() for t in a.examples}
        tools = {a: t for a, t in d["tools"].items() if a in T.AREAS and (t in T.AREAS[a].examples or a == T.EVERY and t in known)}
        self._recent = [t for t in d.get("recent", []) if t in known][:_RECENT]
        shelf = d.get("shelf", "")
        self._shelf = shelf if shelf in {s["id"] for s in T.shelves(self._recent)} else ""
        self._texts = {t: {str(k): str(v) for k, v in x.items()} for t, x in d["texts"].items() if t in known}
        self._tools = tools

    @property
    def tool(self) -> str:
        return self._tools.get(self._area) or T.AREAS[self._area].groups[0][1][0]

    def _written(self) -> dict[str, str]:
        texts = self._texts.get(self.tool, {})
        return {f["name"]: texts.get(f["name"], f["example"]) for f in self._fields}

    def _job(self) -> tuple:
        texts = self._written()
        return (self.tool, json.dumps(texts, sort_keys=True)), T.run, self.tool, texts

    def _put(self, found: T.Result) -> None:
        self._result, self._for = found, self.tool

    @Slot(str)
    def start(self, area: str) -> None:
        self._open, self._area, self._query = True, area, ""
        self._list()
        self._choose()

    def _list(self) -> None:
        self._groups = T.everywhere(self._query, self._shelf, self._recent) if self._area == T.EVERY else T.groups(self._area, self._query)

    def _choose(self) -> None:
        self._fields = T.form(T.home(self.tool), self.tool, self._texts.get(self.tool))
        self._keep({"tools": self._tools, "texts": self._texts, "recent": self._recent, "shelf": self._shelf})
        self._again()

    @Slot(str)
    def search(self, text: str) -> None:
        self._query = text
        self._list()
        self.changed.emit()

    @Slot(str)
    def show(self, shelf: str) -> None:
        """Otro filtro en la pantalla que las tiene todas. La calculadora abierta sigue abierta."""
        if shelf in {s["id"] for s in T.shelves(self._recent)}:
            self._shelf = shelf
            self._list()
            self._choose()

    @Slot(str)
    def pick(self, tool: str) -> None:
        if tool != self.tool and (tool in T.AREAS[self._area].examples or self._area == T.EVERY and T.home(tool)):
            self._tools[self._area] = tool
            self._used(tool)
            self._list()
            self._choose()

    def _used(self, tool: str) -> None:
        """La última, la primera; en «Recientes» el orden no baila mientras se elige."""
        self._recent = [tool, *(t for t in self._recent if t != tool)][:_RECENT] if self._shelf != "recent" or tool not in self._recent else self._recent

    @Slot(str, str)
    def put(self, name: str, text: str) -> None:
        self._texts.setdefault(self.tool, {})[name] = text.strip()
        self._used(self.tool)
        self._choose()

    @Slot(str, str)
    def fill(self, tool: str, values: str) -> None:
        """Una calculadora con sus casillas ya puestas, desde un enunciado del buscador."""
        if not (area := T.home(tool)):
            return
        self._texts[tool] = {str(k): str(v) for k, v in json.loads(values).items()}
        self._tools[area] = tool
        self._used(tool)
        self.start(area)

    @Slot()
    def example(self) -> None:
        self._texts.pop(self.tool, None)
        self._choose()

    @Slot()
    def copy(self) -> None:
        if not self._result.error and self._for == self.tool:
            QGuiApplication.clipboard().setText(T.as_text(self.tool, self._written(), self._result))
            self.said.emit("Datos y resultado copiados")

    @Property("QVariant", notify=changed)
    def catalog(self) -> dict:
        every = self._area == T.EVERY
        shelves = T.shelves(self._recent) if every else []
        return {"groups": self._groups, "query": self._query, "count": shelves[0]["count"] if every else len(T.AREAS[self._area].examples),
                "title": "Calculadoras" if every else T.AREAS[self._area].title, "shelves": shelves, "shelf": self._shelf}

    @Property("QVariant", notify=changed)
    def view(self) -> dict:
        if not self._fields:
            return {"tool": "", "title": "", "about": "", "group": "", "screen": "", "touched": False, "fields": [], "ready": False}
        texts, now = self._texts.get(self.tool, {}), self._written()
        home = T.home(self.tool)
        title, long = T.title_of(home, self.tool), T.full_title(self.tool)
        return {"tool": self.tool, "title": title, "about": "" if long == title else long, "group": next(g for g, tools in T.AREAS[home].groups if self.tool in tools), "screen": T.AREAS[home].title if home != self._area else "",
                "touched": any(texts.get(f["name"], f["example"]) != f["example"] for f in self._fields), "ready": self._for == self.tool,
                "fields": [f | {"value": now[f["name"]]} for f in self._fields]}

    @Property("QVariant", notify=changed)
    def result(self) -> dict:
        r = self._result
        return {"values": r.values, "tables": [{k: t[k] for k in ("title", "note", "heads", "rows")} for t in r.tables], "missing": r.missing, "unused": ", ".join(r.unused), "formula": r.formula, "steps": r.steps,
                "assumptions": r.assumptions, "validity": r.validity, "convention": r.convention, "checked": r.checked, "verdict": r.verdict, "error": self._message or r.error}

    @Property("QVariant", notify=figured)
    def figure(self):
        """La primera tabla de números de dos columnas, dibujada."""
        for t in self._result.tables:
            if t["points"]:
                xs, ys = zip(*t["points"], strict=True)
                (nx, ny), (ux, uy) = t["names"], t["units"]
                return (Ejes(nx, ny, unidad_x=ux, unidad_izq=uy, x_min=_dec(min(xs)), x_max=_dec(max(xs)), **_span(list(ys))),
                        (Curva(t["title"], tuple(zip(map(_dec, xs), map(_dec, ys), strict=True)), color="series0"),
                         Curva("", tuple(zip(map(_dec, xs), map(_dec, ys), strict=True)), estilo="puntos", color="series0")))
        return None


__all__ = ["CurvesBridge", "ToolsBridge"]
