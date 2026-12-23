# SPDX-License-Identifier: MIT
"""Dos cables que se tocan, dentro de «Averías» (``logicbridges``, UI-11). El circuito y lo medido son de ``logicfaults``; las cuentas, de ``application.logic_bridges``."""

from __future__ import annotations

from PySide6.QtCore import Property, Signal, Slot

from academic_core.application import logic_bridges as B
from academic_core.application import logic_faults as F
from academic_core.application.logic_states import failure

from .qml_devices import _Saved

LISTS = (("missed", "Se escapan"), ("seen", "Se descubren"), ("hidden", "No se ven"))
_MOST = 200                                                 # filas de la lista


class LogicBridgesBridge(_Saved):
    changed = Signal()
    figured = Signal()
    KEY = "digital/bridges"

    def __init__(self, nav, faults, parent=None) -> None:
        self.faults = faults
        self._model, self._list, self._only = "and", "seen", ""
        self._pick = 0
        self._found: B.Study | None = None
        self._wrong = ""
        super().__init__(nav, parent)
        faults.figured.connect(self._moved)
        faults.changed.connect(self.figured)                # lo medido

    def _load(self, d: dict) -> None:
        if d["model"] in dict(B.MODELS) and d["list"] in dict(LISTS):
            self._model, self._list = d["model"], d["list"]

    def _save(self) -> None:
        self._keep({"model": self._model, "list": self._list})

    def _job(self) -> tuple:
        s, model = self.faults.found, self._model
        return (id(s), model), lambda: B.study(s, model) if s is not None else None

    def _put(self, found) -> None:
        self._found, self._wrong, self._pick = found, "", 0
        if found is None or self._only not in B.nets(found.circuit):
            self._only = ""

    def _failed(self, exc) -> None:
        super()._failed(exc)
        if self._message:
            self.clearError()
            self._found, self._wrong, self._message = None, failure(exc), ""
            self.changed.emit()
            self.figured.emit()

    def _moved(self) -> None:
        if self.faults.found is None:
            self._found = None
        if self._open:
            self._again()

    @Slot()
    def start(self) -> None:
        self._open = True
        self._moved()

    @Slot(str)
    def model(self, model: str) -> None:
        if model in dict(B.MODELS) and model != self._model:
            self._model = model
            self._save()
            self._again()

    @Slot(str)
    def show(self, which: str) -> None:
        if which in dict(LISTS):
            self._list, self._pick = which, 0
            self._save()
            self.changed.emit()

    @Slot(str)
    def only(self, net: str) -> None:
        """Solo las parejas de ese cable; vacío, todas."""
        if self._found is not None and (not net or net in B.nets(self._found.circuit)):
            self._only, self._pick = net, 0
            self.changed.emit()

    @Slot(int)
    def pick(self, i: int) -> None:
        if 0 <= i < len(self._rows()):
            self._pick = i
            self.changed.emit()

    def _rows(self) -> list[B.Bridge]:
        s = self._found
        if s is None:
            return []
        missed = set(s.missed)
        rows = s.missed if self._list == "missed" else s.hidden if self._list == "hidden" else [b for b, e in s.effects.items() if e.seen and b not in missed]
        return [b for b in rows if not self._only or self._only in (b.a, b.b)]

    @Property("QVariant", notify=changed)
    def view(self) -> dict:
        s = self._found
        out = {"ready": s is not None, "wrong": self._wrong, "models": [{"id": i, "text": t} for i, t in B.MODELS], "model": self._model, "lists": [{"id": i, "text": t} for i, t in LISTS], "list": self._list, "only": self._only}
        if s is None:
            return out
        c, rows = s.circuit, self._rows()
        seen, missed = len(s.effects) - len(s.hidden), len(s.missed)
        spell = lambda ms: ", ".join(c.bits(m) for m in ms)  # noqa: E731

        def when(b: B.Bridge) -> str:
            e = s.effects[b]
            if e.seen:
                ms = F.rows_of(e.seen)
                return spell(ms[:4]) + (f" y {len(ms) - 4} más" if len(ms) > 4 else "")
            return "puede oscilar" if e.swings else "depende de antes" if e.keeps and e.current else "solo en la corriente" if e.current else "nunca: valen siempre lo mismo"
        b = rows[self._pick] if self._pick < len(rows) else None
        why = ""
        if b is not None:
            e = s.effects[b]
            mask = e.seen or e.swings or e.keeps & e.current or e.current
            why = B.told(c, b, F.rows_of(mask)[0]) if mask else f"{b.a} y {b.b} valen lo mismo con todas las entradas: da igual que se toquen."
        return out | {
            "facts": [{"name": "Parejas", "value": str(len(s.effects)), "note": ""}, {"name": "Se pueden ver", "value": str(seen), "note": ""}, {"name": "Las de arriba ven", "value": str(seen - missed), "note": ""}],
            "said": "Las mismas pruebas de arriba descubren también todos los cortocircuitos que se pueden ver." if not missed else f"A las pruebas de arriba se les {'escapa' if missed == 1 else 'escapan'} {missed}. {'Basta' if len(s.extra) == 1 else 'Bastan'} con añadir {spell(s.extra)}" + ("." if s.extra_least else ", o quizá menos."),
            "supply": (f"Midiendo la corriente en reposo {'basta' if len(s.supply) == 1 else 'bastan'} {len(s.supply)}{'' if s.supply_least else ' o menos'}: {spell(s.supply)}. No hace falta que el fallo llegue a una salida: con los dos cables a valores distintos, uno tira hacia arriba y otro hacia abajo.") if s.supply else "",
            "nets": [{"id": "", "text": "Todos"}, *({"id": x, "text": x} for x in B.nets(c))],
            "rows": [[str(b), when(b)] for b in rows[:_MOST]], "row": self._pick if rows else -1, "more": len(rows) - _MOST if len(rows) > _MOST else 0, "why": why,
            "empty": {"missed": "No se escapa ninguna.", "hidden": "Se pueden ver todas.", "seen": "Ninguna."}[self._list]}

    @Property("QVariant", notify=figured)
    def fits(self) -> dict:
        """Los cortocircuitos que encajan con lo que se ha medido arriba."""
        s = self._found
        reads = self.faults.reads
        if s is None or not reads or s.circuit is not getattr(self.faults.found, "circuit", None):
            return {"on": False}
        good = all("".join(str(o >> m & 1) for o in s.good) == r for m, r in reads.items())
        have = B.fitting(s, reads)
        return {"on": not good, "text": (f"Con lo que has medido arriba {'encaja' if len(have) == 1 else 'encajan'}: " + ", ".join(map(str, have[:12])) + (f" y {len(have) - 12} más." if len(have) > 12 else ".")) if have else "Con lo que has medido arriba no encaja ninguno de estos."}


__all__ = ["LogicBridgesBridge"]
