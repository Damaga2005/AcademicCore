# SPDX-License-Identifier: MIT
"""El puente de «Más cálculos» (``engine``), al pie de cada laboratorio: las funciones del motor que son suyas, con su formulario.

Se maneja como ``kit``, para usar las mismas piezas de pantalla. Los resultados guardados viven mientras la app está abierta: son
objetos del motor, no texto."""

from __future__ import annotations

import json

from PySide6.QtCore import Property, Signal, Slot
from PySide6.QtGui import QGuiApplication

from academic_core.application import engine_run as E

from .plot import Curva, Ejes, limites_redondos
from .qml_devices import _Saved

_MOST_SAVED = 30
_NEXT = 6


class EngineBridge(_Saved):
    changed = Signal()
    figured = Signal()
    KEY = "labs/engine"

    def __init__(self, nav, parent=None) -> None:
        self._area = next(iter(E.AREAS))[0]
        self._module = ""
        self._tools: dict[str, str] = {}                     # la última de cada pantalla
        self._texts: dict[str, dict[str, str]] = {}
        self._query, self._groups, self._count = "", [], 0
        self._result, self._for = E.Result(), ""
        self._kept: dict[int, tuple[str, object]] = {}
        self._last_kept = 0
        super().__init__(nav, parent)

    def _load(self, d: dict) -> None:
        self._tools = {str(a): str(t) for a, t in d.get("tools", {}).items()}
        self._texts = {str(t): {str(k): str(v) for k, v in x.items() if not str(v).startswith("#")} for t, x in d.get("texts", {}).items()}

    @property
    def _tool(self) -> str:
        return self._tools.get(self._area, "")

    # -- elegir ------------------------------------------------------------------------------
    @Slot(str)
    def start(self, area: str) -> None:
        if area not in E.areas():
            return
        self._open, self._area, self._query = True, area, ""
        self._tools = {a: t for a, t in self._tools.items() if E.entry(t) and E.area_of(t.partition(":")[0]) == a}
        self._texts = {t: x for t, x in self._texts.items() if E.entry(t)}
        self._stand()
        self._choose()

    def _stand(self, module: str = "") -> None:
        """La lista, donde está lo elegido; sin nada elegido, algo que ya dé un resultado."""
        if not module and self._tool:
            self._module = self._tool.partition(":")[0]
        else:
            self._module = module or E.first_module(self._area)
        self._list()
        if self._tool.partition(":")[0] != self._module:
            here = [t["id"] for g in self._groups for t in g["tools"]]
            self._tools[self._area] = next((t for t in here if E.example(t)), here[0])

    def _list(self) -> None:
        if self._query.strip():
            self._groups, self._count = E.search(self._query, self._area)
        else:
            self._groups = E.of_module(self._module)
            self._count = sum(len(g["tools"]) for g in self._groups)

    def _written(self) -> dict[str, str]:
        return self._texts.get(self._tool, E.example(self._tool))

    def _choose(self) -> None:
        self._keep({"tools": self._tools, "texts": self._texts})
        self._again()

    def _job(self) -> tuple:
        texts = dict(self._written())
        for f in self._fields():                        # lo elegido en un desplegable, aunque no se haya tocado
            if f["kind"] in ("switch", "choice") and f["value"]:
                texts.setdefault(f["name"], f["value"])
        return (self._tool, json.dumps(texts, sort_keys=True), self._last_kept), E.run, self._tool, texts, self._objects()

    def _put(self, found: E.Result) -> None:
        self._result, self._for = found, self._tool

    def _objects(self) -> dict[int, object]:
        return {n: x for n, (_from, x) in self._kept.items()}

    def _fields(self) -> list[dict]:
        e = E.entry(self._tool)
        return E.fields(e, self._written(), self._objects()) if e else []

    @Slot(str)
    def search(self, text: str) -> None:
        self._query = text
        self._list()
        self.changed.emit()

    @Slot(str)
    def enter(self, module: str) -> None:
        """Otra parte del motor dentro del mismo tema."""
        if module != self._module and module in {m["id"] for m in E.modules(self._area)}:
            self._query = ""
            self._stand(module)
            self._choose()

    @Slot(str)
    def pick(self, tool: str) -> None:
        if tool != self._tool and E.entry(tool):
            if (area := E.area_of(tool.partition(":")[0])) != self._area:      # es de otro laboratorio: se abre allí
                self.nav.go(f"engine:{tool}")
                return
            self._tools[area] = tool
            if not self._query.strip():
                self._stand()
            self._choose()

    @Slot(str, str)
    def put(self, name: str, text: str) -> None:
        self._texts.setdefault(self._tool, dict(self._written()))[name] = text.strip()
        self._choose()

    @Slot()
    def example(self) -> None:
        self._texts.pop(self._tool, None)
        self._choose()

    @Slot()
    def copy(self) -> None:
        if not self._result.error and self._for == self._tool:
            QGuiApplication.clipboard().setText(E.as_text(self._tool, self._written(), self._result))
            self.said.emit("Datos y resultado copiados")

    # -- guardar y seguir --------------------------------------------------------------------
    def _good(self) -> bool:
        return self._for == self._tool and not self._stale and not self._result.error and not self._message

    def _next(self) -> list[tuple[str, str]]:
        """(rótulo, qué hacer): crear lo que falta o seguir con lo que ha salido."""
        e = E.entry(self._tool)
        if e is None:
            return []
        if not self._good():
            return []
        already = any(x is self._result.found for _f, x in self._kept.values())
        keep = [] if already or self._result.found is None else [("Guardar el resultado", "keep")]
        return keep + [(E.name_of(u), f"use|{u}") for u in E.uses(self._result.found)[:_NEXT]]

    @Slot()
    def keep(self) -> int:
        if not self._good() or self._result.found is None:
            return 0
        n = next((n for n, (_f, x) in self._kept.items() if x is self._result.found), 0)
        if not n:
            self._last_kept += 1
            n = self._last_kept
            self._kept[n] = (self._tool, self._result.found)
            while len(self._kept) > _MOST_SAVED:
                self._kept.pop(next(iter(self._kept)))
            self.said.emit(f"Guardado como #{n}")
        self.changed.emit()
        return n

    @Slot(int)
    def forget(self, n: int) -> None:
        if self._kept.pop(n, None):
            self._choose()

    @Slot(int)
    def act(self, i: int) -> None:
        steps = self._next()
        if not 0 <= i < len(steps):
            return
        what, _, tool = steps[i][1].partition("|")
        n = self.keep()
        if what == "use" and n:
            need = next(p for p in E.entry(tool).params if p.kind == "object" and p.needed)
            self._texts[tool] = {**self._texts.get(tool, E.example(tool)), need.name: f"#{n}"}
            self._query = ""
            self.pick(tool)

    # -- lo que ve la pantalla -----------------------------------------------------------------
    @Property("QVariant", notify=changed)
    def catalog(self) -> dict:
        about = E.areas()[self._area]
        return {"groups": self._groups, "query": self._query, "count": about["count"], "found": self._count, "shown": min(self._count, E.SHOWN) if self._query.strip() else self._count, "title": "los cálculos de " + about["text"], "area": self._area}

    @Property("QVariant", notify=changed)
    def place(self) -> dict:
        return {"module": self._module, "modules": E.modules(self._area)}

    @Property("QVariantList", notify=changed)
    def saved(self) -> list[dict]:
        return [{"id": n, "text": f"#{n} · " + getattr(type(x), "__name__", "objeto"), "from": E.name_of(t)} for n, (t, x) in self._kept.items()]

    @Property("QVariantList", notify=changed)
    def missing(self) -> list[dict]:
        """Los objetos que hacen falta y no están guardados, con quién los da."""
        e = E.entry(self._tool)
        out = []
        for p, f in ((p, f) for p in (e.params if e else ()) if p.kind == "object" and p.needed and p.detail not in E.V.READERS for f in self._fields() if f["name"] == p.name and len(f["options"]) == 1):
            out.append({"name": f["symbol"], "kind": p.detail.rpartition(":")[2], "makers": [{"id": m, "text": E.name_of(m)} for m in E.makers(p.detail)]})
        return out

    @Property("QVariant", notify=changed)
    def view(self) -> dict:
        e = E.entry(self._tool)
        if e is None:
            return {"tool": "", "title": "", "about": "", "group": "", "screen": "", "touched": False, "fields": [], "ready": False, "actions": []}
        return {"tool": e.id, "title": E.name_of(e.id), "about": e.about, "group": f"{E.part(e.module)} · {E.KINDS[e.kind]} · {e.name}", "screen": "", "touched": self._tool in self._texts and self._texts[self._tool] != E.example(self._tool),
                "fields": self._fields(), "ready": self._for == self._tool, "actions": [t for t, _w in self._next()]}

    @Property("QVariant", notify=changed)
    def result(self) -> dict:
        r = self._result
        return {"headline": r.headline, "values": r.values, "tables": r.tables, "missing": "", "unused": "", "formula": r.text, "steps": r.steps, "assumptions": [], "validity": "", "convention": "", "checked": False,
                "verdict": "es lo que devuelve esta función del motor, sin otra cuenta que lo contraste", "error": self._message or r.error}

    @Property("QVariant", notify=figured)
    def figure(self):
        points = self._result.points
        if not points or self._result.error or min(p[1] for p in points) == max(p[1] for p in points) or len({p[0] for p in points}) < 2:
            return None
        xs, ys = zip(*points, strict=True)
        low, high = limites_redondos([min(ys), max(ys)])
        return Ejes("", self._result.of, unidad_x="", unidad_izq="", x_min=min(xs), x_max=max(xs), y_min=low, y_max=high), (Curva("", tuple(points), color="series0"),)


__all__ = ["EngineBridge"]
