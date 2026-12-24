# SPDX-License-Identifier: MIT
"""El puente común de las pantallas hechas de estudios (``application.study_report``): varias herramientas con sus campos, y de cada una
los resultados, la tabla, los pasos, las comprobaciones y las gráficas. Las cuentas son de cada estudio."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from decimal import Decimal
from types import ModuleType

from PySide6.QtCore import Slot

from academic_core.application.study_report import Study

from .plot import Curva, Ejes, limites_redondos
from .qml_devices import _Saved

#: Por ``role``: color, trazo y marca.
_ROLES = {"wave": ("series0", "continua", ""), "trace": ("series0", "continua", ""), "steps": ("series1", "continua", ""), "envelope": ("series1", "discontinua", ""), "limit": ("series3", "discontinua", ""), "noise": ("series3", "continua", ""), "stems": ("series0", "puntos", "stem"),
          "cloud": ("series0", "puntos", ""), "points": ("series3", "puntos", "cross"), "before": ("series1", "puntos", "circle"), "after": ("series3", "puntos", "cross"),
          "other0": ("series1", "discontinua", ""), "other1": ("series2", "discontinua", ""), "other2": ("series4", "discontinua", ""), "other3": ("series5", "discontinua", "")}


@dataclass(frozen=True)
class Field:
    """Un campo. ``label`` puede depender de lo escrito en los demás."""

    key: str
    label: str | Callable[[dict], str]
    hint: str = ""
    options: tuple = ()                                     # (id, nombre): se elige en vez de escribir
    wide: bool = False


@dataclass(frozen=True)
class Tool:
    id: str
    name: str
    study: ModuleType
    about: str
    fields: tuple[Field, ...]
    row: str = ""                                           # el campo que cambia al pulsar una fila de la tabla
    shares: tuple = ()


def _dec(v: float) -> Decimal:
    return Decimal(repr(float(v)))


class StudyBridge(_Saved):
    """Cada pantalla pone ``TOOLS``, ``KEY`` y sus señales."""

    TITLE = ""
    TOOLS: tuple[Tool, ...] = ()

    def __init__(self, nav, parent=None) -> None:
        self._by = {t.id: t for t in self.TOOLS}
        self._mode, self._shown = self.TOOLS[0].id, 0
        self._texts = {t.id: dict(zip(t.study.FIELDS, t.study.EXAMPLES[0][2:], strict=True)) for t in self.TOOLS}
        self._found = Study()
        super().__init__(nav, parent)

    def _load(self, d: dict) -> None:
        texts = {t.id: {k: str(d["texts"][t.id][k]) for k in t.study.FIELDS} for t in self.TOOLS}
        if d["mode"] in self._by and all(texts[t.id][f.key] in dict(f.options) for t in self.TOOLS for f in t.fields if f.options):
            self._mode, self._texts = d["mode"], texts

    def _job(self) -> tuple:
        t = tuple(self._texts[self._mode].values())
        return (self._mode, *t), self._by[self._mode].study.study, *t

    def _put(self, found: Study) -> None:
        self._found = found
        self._shown = min(self._shown, max(0, len(found.figures) - 1))

    def _go(self) -> None:
        self._keep({"mode": self._mode, "texts": self._texts})
        self._again()

    def _also(self, name: str, text: str, now: dict) -> None:
        """Lo que hay que cambiar en los demás campos cuando ``name`` pasa a valer ``text``."""

    @Slot()
    def start(self) -> None:
        self._open = True
        self._again()

    @Slot(str)
    def choose(self, mode: str) -> None:
        if mode in self._by and mode != self._mode:
            self._mode, self._shown, self._found = mode, 0, Study()
            self._go()

    @Slot(str, str)
    def put(self, name: str, text: str) -> None:
        text, now = text.strip(), self._texts[self._mode]
        options = next((f.options for f in self._by[self._mode].fields if f.key == name), ())
        if name not in now or text == now[name] or options and text not in dict(options):
            return
        self._also(name, text, now)
        now[name] = text
        self._go()

    @Slot(int)
    def pickRow(self, i: int) -> None:  # noqa: N802
        """Una fila de la tabla que compara: la elige."""
        field = self._by[self._mode].row
        if field and 0 <= i < len(self._found.picks):
            self.put(field, self._found.picks[i])

    @Slot(str)
    def example(self, name: str) -> None:
        study = self._by[self._mode].study
        e = next((e for e in study.EXAMPLES if e[0] == name), None)
        if e is not None:
            self._texts[self._mode] = dict(zip(study.FIELDS, e[2:], strict=True))
            self._go()

    @Slot(str)
    def show(self, i: str) -> None:
        if i.isdecimal() and int(i) < len(self._found.figures):
            self._shown = int(i)
            self.changed.emit()
            self.figured.emit()

    def _view(self) -> dict:
        f, tool, t = self._found, self._by[self._mode], self._texts[self._mode]
        fields = [{"key": k.key, "label": k.label if isinstance(k.label, str) else k.label(t), "hint": k.hint, "value": t[k.key], "wide": k.wide, "options": [{"id": i, "text": n} for i, n in k.options]} for k in tool.fields]
        now = f.figures[self._shown] if f.figures else None
        return {"title": self.TITLE, "mode": tool.id, "modes": [{"id": m.id, "text": m.name} for m in self.TOOLS], "about": tool.about, "fields": fields, "error": self._message or f.error, "ready": bool(f.figures), "kpi": f.kpi,
                "tableTitle": f.table_title, "heads": f.heads, "table": f.table, "shares": list(tool.shares), "now": f.now, "choosable": bool(f.picks), "steps": f.steps, "notes": f.notes, "checks": f.checks, "passed": len([c for c in f.checks if c["ok"]]),
                "views": [{"id": str(i), "text": g.title} for i, g in enumerate(f.figures)], "shown": str(self._shown), "note": now.note if now else "", "square": bool(now and now.square),
                "example": next((e[0] for e in tool.study.EXAMPLES if tuple(t.values()) == tuple(e[2:])), ""), "examples": [{"id": e[0], "text": e[1]} for e in tool.study.EXAMPLES]}

    def _marks(self) -> dict:
        if not self._found.figures:
            return {}
        return {"marks": {i: _ROLES[c.role][2] for i, c in enumerate(self._found.figures[self._shown].lines) if _ROLES[c.role][2]}}

    def _plot(self):
        if not self._found.figures:
            return None
        g = self._found.figures[self._shown]
        xs = g.span or (min(min(c.x) for c in g.lines), max(max(c.x) for c in g.lines))
        lo, hi = map(_dec, g.limits) if g.limits else limites_redondos([_dec(f(f(c.y) for c in g.lines)) for f in (min, max)])
        ejes = Ejes(g.x, g.y, unidad_x=g.unit, y_log=g.log, x_min=_dec(xs[0]), x_max=_dec(xs[1]), y_min=lo, y_max=hi)
        return ejes, tuple(Curva(c.name, tuple((_dec(a), _dec(b)) for a, b in zip(c.x, c.y, strict=True)), estilo=_ROLES[c.role][1], color=_ROLES[c.role][0]) for c in g.lines), ()


__all__ = ["Field", "StudyBridge", "Tool"]
