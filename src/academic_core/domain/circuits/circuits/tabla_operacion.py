# SPDX-License-Identifier: MIT
"""Todo el circuito de una vez en continua: tensión de cada nodo y tensión, corriente y potencia de
cada elemento, con el balance de potencias.

Es la tabla que se escribe al acabar un ejercicio o al repasar un diseño. No resuelve por su cuenta:
usa el mismo camino que ``resolver`` (``resolver_dc`` exacto en una red lineal; Newton con diodos o
transistores) y lee de su solución. Condensadores abiertos y bobinas en cortocircuito.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal
from fractions import Fraction


@dataclass(frozen=True)
class FilaElemento:
    ref: str
    tipo: str
    nodos: tuple
    v: object            # del primer pin al segundo (V_CE en un BJT, V_DS en un FET)
    i: object            # del primer pin al segundo por dentro (I_C, I_D)
    p: object            # absorbida; negativa si entrega
    region: str = ""
    detalle: dict = field(default_factory=dict)      # Vbe, gm, rd…


@dataclass(frozen=True)
class TablaOperacion:
    tensiones: dict
    elementos: tuple
    absorbida: object    # suma de las potencias positivas
    entregada: object    # suma de las negativas, en positivo
    exacta: bool         # fracciones exactas (red lineal) o Newton

    def elemento(self, ref: str) -> FilaElemento | None:
        return next((e for e in self.elementos if e.ref.upper() == ref.upper()), None)

    @property
    def desequilibrio(self) -> float:
        total = max(abs(self.absorbida), abs(self.entregada))
        return float(abs(self.absorbida - self.entregada) / total) if total else 0.0


def _pines(c) -> tuple:
    t = c.type.upper()
    if t == "Q":
        return c.pins["C"], c.pins["B"], c.pins["E"]
    if t in ("M", "J"):
        return c.pins["D"], c.pins["G"], c.pins["S"]
    if t == "O":
        return c.pins["+"], c.pins["-"], c.pins["o"]
    return tuple(c.pins.values())


def _tabla(circuito, tensiones: dict, corrientes: dict, dispositivos: dict, regiones: dict,
           exacta: bool, nombres: dict | None = None) -> TablaOperacion:
    cero = Fraction(0) if exacta else Decimal(0)
    corr = {k.upper(): v for k, v in corrientes.items()}

    def v(n):
        return tensiones.get(n, cero)
    filas = []
    nombres = nombres or {}
    for c in circuito.components:
        t, ns = c.type.upper(), _pines(c)
        d = dispositivos.get(c.ref)
        if d is not None:
            va = v(ns[0]) - v(ns[1] if t == "D" else ns[2])
            i = d.get("Id") if t in ("D", "M", "J") else d["Ic"]
            detalle = {k: x for k, x in d.items() if isinstance(x, (Decimal, Fraction)) and k != "P"}
            filas.append(FilaElemento(nombres.get(c.ref, c.ref), t, ns, va, i, d["P"], regiones.get(c.ref) or d["region"], detalle))
            continue
        if t == "C":
            filas.append(FilaElemento(nombres.get(c.ref, c.ref), t, ns, v(ns[0]) - v(ns[1]), cero, cero))
            continue
        if t in ("T", "Z", "X"):
            continue
        i = corr.get(c.ref.upper())
        if i is None:
            continue
        va = v(ns[2]) if t == "O" else v(ns[0]) - v(ns[1])
        filas.append(FilaElemento(nombres.get(c.ref, c.ref), t, ns, va, i, va * i))
    return TablaOperacion(
        {n: v(n) for n in sorted(circuito.nets)}, tuple(filas),
        sum((f.p for f in filas if f.p > 0), cero), -sum((f.p for f in filas if f.p < 0), cero), exacta)


def tabla_operacion(circuito) -> TablaOperacion:
    """La tabla de continua de una netlist SPICE o de un ``Circuit``."""
    from academic_core.domain.circuits.circuits import resolutor as R
    c, _avisos, ren = R._circuito(circuito)
    nombres = {v: k for k, v in ren.items()}
    if R._no_lineal(c):
        q = R._punto_trabajo(c, R.Resolucion(), [])
        return _tabla(c, q["tensiones"], q["corrientes"], q["dispositivos"], dict(q["regiones"]), False,
                      nombres)
    from academic_core.domain.circuits.circuits.bobinas_en_continua import corrientes_de_bobinas
    from academic_core.domain.circuits.circuits.solver import resolver_dc
    c_dc, bobinas = R._equivalente_continua(R._con_permanente(c))
    s = resolver_dc(c_dc).solucion
    corr = dict(s.corrientes)
    if bobinas:
        corr.update(corrientes_de_bobinas(c, bobinas, corr))
    return _tabla(c, s.tensiones, corr, {}, {}, True, nombres)


__all__ = ["FilaElemento", "TablaOperacion", "tabla_operacion"]
