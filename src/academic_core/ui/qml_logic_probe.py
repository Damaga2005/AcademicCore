# SPDX-License-Identifier: MIT
"""Cadena de scan y autoprueba, dentro de «Averías» (``logicprobe``, UI-11). El circuito es el de ``logicfaults``; las cuentas, de ``application``."""

from __future__ import annotations

from decimal import Decimal

from PySide6.QtCore import Property, Signal, Slot

from academic_core.application import logic_scan as S
from academic_core.application import logic_selftest as B
from academic_core.application.logic_states import failure

from .plot import Curva, Ejes
from .qml_devices import _Saved

_FIRST = 64                                                 # ciclos de la autoprueba que se enseñan en la tabla


class LogicProbeBridge(_Saved):
    changed = Signal()
    figured = Signal()
    KEY = "digital/selftest"

    def __init__(self, nav, faults, play, parent=None) -> None:
        self.faults, self.play = faults, play
        self._own: dict[str, str] = {}                      # lo que se ha escrito; lo demás sale del circuito
        self._sign = 0
        self._for: tuple | None = None                      # el circuito al que pertenece lo escrito
        self._found: tuple | None = None                    # (estudio, ensayo, plan de la cadena o None)
        self._wrong = ""
        super().__init__(nav, parent)
        faults.figured.connect(self._moved)

    def _load(self, d: dict) -> None:
        self._own = {k: str(v) for k, v in d["own"].items() if k in ("poly", "seed", "cycles")}
        self._sign, self._for = int(d["sign"]), tuple(str(d["for"]).split(" "))

    def _save(self) -> None:
        self._keep({"own": self._own, "sign": self._sign, "for": " ".join(self._for or ())})

    def _given(self) -> dict:
        given = B.usual(self.faults.found)
        return given | self._own | ({"sign": self._sign} if self._sign >= len(self.faults.found.good) else {})

    def _job(self) -> tuple:
        s = self.faults.found
        if s is None:
            return ("",), lambda: None
        g = self._given()
        return (id(s), *g.values()), lambda: (s, B.run(s, g["poly"], g["seed"], g["cycles"], g["sign"]), S.plan(s) if s.circuit.flips else None)

    def _put(self, found) -> None:
        self._found, self._wrong = found, ""

    def _failed(self, exc) -> None:
        super()._failed(exc)
        if self._message:
            self.clearError()
            self._wrong, self._message = failure(exc), ""
            self.changed.emit()

    def _moved(self) -> None:
        """Otro circuito: lo escrito era para sus entradas."""
        s = self.faults.found
        if s is not None and self._for != s.circuit.inputs:
            self._own, self._sign, self._for = {}, 0, s.circuit.inputs
        if s is None:
            self._found = None
        if self._open:
            self._again()

    @Slot()
    def start(self) -> None:
        self._open = True
        self._moved()

    @Slot(str, str)
    def put(self, name: str, text: str) -> None:
        if self.faults.found is None or name not in ("poly", "seed", "cycles"):
            return
        if text.strip():
            self._own[name] = text.strip()
        else:
            self._own.pop(name, None)
        self._save()
        self._again()

    @Slot(int)
    def sign(self, bits: int) -> None:
        if bits in B.SIGNS and self.faults.found is not None:
            self._sign = bits
            self._save()
            self._again()

    @Slot()
    def showChain(self) -> None:  # noqa: N802
        """El circuito con su cadena y el ensayo entero, en el logigrama."""
        if self._found and self._found[2]:
            c = self._found[0].circuit
            self.play.show(S.with_chain(c), S.waves(c, self._found[2]), "El ensayo por la cadena")

    # -- lo que se ve
    @Property("QVariant", notify=changed)
    def chain(self) -> dict:
        if not self._found or self._found[2] is None:
            return {"on": False}
        s, _run, p = self._found
        n, t = len(p.chain), len(s.tests)
        rows = []
        for k, u in enumerate(p.turns, 1):
            rows.append([str(k), "vacía" if u.test < 0 else f"carga {u.test + 1}" if u.shift else f"captura {u.test + 1}", str(u.si) if u.shift else "–", u.pins or "–", u.state, str(u.so)])
        return {"on": True, "path": f"SI → {' → '.join(p.chain)} → SO", "facts": [{"name": "Pruebas", "value": str(t), "note": ""}, {"name": "Ciclos", "value": str(len(p.turns)), "note": f"{t}·({n} + 1) + {n}"}], "rows": rows,
                "pins": " ".join(s.circuit.pins) or "Entradas", "state": " ".join(p.chain), "text": S.with_chain(s.circuit), "can": len(p.turns) * 2 <= 256}

    @Property("QVariant", notify=changed)
    def view(self) -> dict:
        if self.faults.found is None:
            return {"ready": False}
        g = self._given()
        out = {"poly": g["poly"], "seed": g["seed"], "cycles": g["cycles"], "signs": [f"{x} bits" for x in B.SIGNS if x >= len(self.faults.found.good)], "sizes": [x for x in B.SIGNS if x >= len(self.faults.found.good)], "wrong": self._wrong, "ready": self._found is not None and not self._wrong}
        out["sign"] = out["sizes"].index(g["sign"]) if g["sign"] in out["sizes"] else -1
        if not out["ready"]:
            return out
        s, r, _plan = self._found
        c = s.circuit
        total = sum(len(x.faults) for x in s.groups)
        seen = r.seen()
        said = lambda gs: ", ".join(map(str, [f for x in gs for f in x.faults][:8])) + (" y más" if sum(len(x.faults) for x in gs) > 8 else "")  # noqa: E731
        most = (1 << r.width) - 1
        last = next((k for k, x in enumerate(seen, 1) if x == seen[-1]), 1)
        out |= {"facts": [{"name": "Descubre", "value": f"{seen[-1]} de {total}", "note": "de las que se pueden notar"}, {"name": "Firma buena", "value": f"{r.signature:0{r.sign // 4}X}", "note": f"en hexadecimal, {r.sign} bits"}, {"name": "Se repite cada", "value": str(r.period), "note": "el máximo" if r.period == most else f"el máximo sería {most}"}],
                "enough": f"Desde el ciclo {last} no se descubre ninguna más." if last < len(seen) else "",
                "missed": f"No llega a descubrir: {said(r.missed)}." + (" Hacen falta todas las entradas a 0, y el generador nunca pasa por ahí. Con un grado más, sí." if r.width == len(c.inputs) and all(x.seen == 1 for x in r.missed) else "") if r.missed else "",
                "masked": f"Cambian la salida, pero la firma acaba igual: {said(r.masked)}. Con más bits de firma es más raro que pase." if r.masked else "",
                "heads": ["Ciclo", "Generador", " ".join(c.inputs), "Sale", "Firma", "Nuevas"],
                "rows": [[str(k), f"{t.state:0{r.width}b}", c.bits(t.row), t.outs, f"{t.signature:0{r.sign // 4}X}", str(sum(len(x.faults) for x in t.new) or "–")] for k, t in enumerate(r.turns[:_FIRST], 1)],
                "more": f"Se ven los primeros {_FIRST} de {len(r.turns)} ciclos." if len(r.turns) > _FIRST else ""}
        return out

    @Property("QVariant", notify=figured)
    def figure(self):
        if not self._found:
            return Ejes("Ciclo", "Descubiertas (%)"), (), ()
        r, total = self._found[1], sum(len(x.faults) for x in self._found[0].groups) or 1
        share = lambda x: Decimal(round(1000 * x / total)) / 10  # noqa: E731
        points, old = [(Decimal(0), Decimal(0))], 0
        for k, x in enumerate(r.seen(), 1):
            if x != old or k == len(r.turns):
                points += [(Decimal(k), share(old)), (Decimal(k), share(x))]
                old = x
        return Ejes("Ciclo", "Descubiertas (%)", x_min=Decimal(0), x_max=Decimal(-(-len(r.turns) // 4) * 4), y_min=Decimal(0), y_max=Decimal(100)), (Curva("Descubiertas", tuple(points), estilo="continua", color="series0"),), ()


__all__ = ["LogicProbeBridge"]
