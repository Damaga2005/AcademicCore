# SPDX-License-Identifier: MIT
"""Régimen permanente promediado de un convertidor conmutado, en forma literal (2026-11-30).

Se dan los circuitos de los dos estados del conmutador (``on`` durante D·T y ``off`` durante (1 − D)·T), con los
mismos condensadores y bobinas. En régimen permanente con rizado pequeño:

* cada condensador se sustituye por una fuente de tensión de valor simbólico ``v_<ref>`` y cada bobina por una
  fuente de corriente ``i_<ref>``; el MNA simbólico (`mna_simbolico.solucion_mna`) da, en cada estado, la tensión
  de cada bobina y la corriente de cada condensador como razones en esos símbolos;
* balance de voltios-segundo y de carga: D·v_L,on + (1 − D)·v_L,off = 0 y D·i_C,on + (1 − D)·i_C,off = 0;
* el sistema, lineal en los ``v_<ref>``/``i_<ref>``, se resuelve por Cramer exacto con D y los demás símbolos libres.

Segundo camino: con valores racionales de los símbolos libres, los estados hallados anulan cada balance (exacto).
Alcance: conmutadores ideales (corto/abierto en cada estado, los da quien transcribe la figura), conducción continua
(ningún estado intermedio), rizado despreciable. Fuera: DCM, pérdidas de conmutación, más de dos estados.
"""

from __future__ import annotations

from decimal import Decimal
from fractions import Fraction

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits import mna_simbolico as MS
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
from academic_core.domain.circuits.units import Quantity, parse_unit


def _sustituido(c: Circuit, simbolos: dict) -> tuple:
    """El circuito con C → V (``v_<ref>``) y L → I (``i_<ref>``); devuelve (circuito, símbolos, refs nuevas)."""
    usados = {x.ref.upper() for x in c.components}
    sim = dict(simbolos)
    nuevo = Circuit(f"{c.name}·prom")
    mapa = {}
    k = 9500
    for x in c.components:
        t = x.type.upper()
        if t not in ("C", "L"):
            nuevo.add(x)
            continue
        letra = "V" if t == "C" else "I"
        while f"{letra}{k}" in usados:
            k += 1
        ref = f"{letra}{k}"
        usados.add(ref)
        k += 1
        if t == "C":         # + en el pin 1: la corriente de + a − por dentro es la del C del pin 1 al 2
            nuevo.add(Component(ref, "V", Quantity(Decimal(1), parse_unit("V")),
                                {"+": x.pins["1"], "-": x.pins["2"]}))
            sim[ref] = f"v_{x.ref}"
        else:                # la fuente de corriente sale por «+»: + en el pin 2 ⇒ i del pin 1 al 2 por el elemento
            nuevo.add(Component(ref, "I", Quantity(Decimal(1), parse_unit("A")), {"+": x.pins["2"], "-": x.pins["1"]}))
            sim[ref] = f"i_{x.ref}"
        mapa[x.ref] = (t, ref, x.pins["1"], x.pins["2"])
    nuevo.nets.update(c.nets)
    return nuevo, sim, mapa


def _magnitudes(c: Circuit, simbolos: dict) -> dict:
    """{ref de L o C: Razon de v_L o i_C} en un estado."""
    cs, sim, mapa = _sustituido(c, simbolos)
    sol = MS.solucion_mna(cs, sim)
    if sol is None or sol.estado != "SOLVED":
        raise EntradaInvalida(f"el MNA simbólico no resuelve el estado {c.name!r}")
    cero = MS.Razon({}, MS._UNO)
    out = {}
    for ref, (t, nuevo, p1, p2) in mapa.items():
        if t == "L":
            a, b = sol.tensiones.get(p1, cero), sol.tensiones.get(p2, cero)
            out[ref] = MS.Razon(MS._suma(MS._prod(a.num, b.den), MS._neg(MS._prod(b.num, a.den))), MS._prod(a.den, b.den))
        else:
            out[ref] = sol.corrientes[nuevo]
    return out


def regimen_promediado(on: Circuit, off: Circuit, simbolos: dict | None = None, d: str = "D") -> dict:
    """{``v_<C>``/``i_<L>``: Razon} del régimen permanente promediado (ver el docstring del módulo)."""
    from academic_core.domain.circuits.circuits.sfg_discreto import _coef_en
    simbolos = dict(simbolos or {})
    m_on, m_off = _magnitudes(on, simbolos), _magnitudes(off, simbolos)
    if set(m_on) != set(m_off):
        raise EntradaInvalida("los dos estados deben tener los mismos condensadores y bobinas")
    D = {MS._mono([(d, 1)]): Fraction(1)}
    unoD = MS._suma(MS._UNO, MS._neg(D))
    incog = sorted((f"v_{r}" if r.upper().startswith("C") else f"i_{r}") for r in m_on)
    ecs = []
    for ref in sorted(m_on):
        a, b = m_on[ref], m_off[ref]
        ecs.append(MS._suma(MS._prod(MS._prod(D, a.num), b.den), MS._prod(MS._prod(unoD, b.num), a.den)))
    n = len(incog)
    A = [[{} for _ in range(n)] for _ in range(n)]
    z = [{} for _ in range(n)]
    for i, e in enumerate(ecs):
        resto = e
        for j, u in enumerate(incog):
            por = _coef_en(resto, u)
            if max(por, default=0) > 1:
                raise EntradaInvalida(f"{u} aparece no linealmente")
            A[i][j] = por.get(1, {})
            resto = por.get(0, {})
        z[i] = MS._neg(resto)
    out = {}
    for j, u in enumerate(incog):
        nums, den = MS._cramer(A, z, solo=j)
        if not den:
            raise EntradaInvalida("el balance promediado es singular (¿falta una carga o una fuente?)")
        out[u] = MS.Razon(nums[j], den)
    # segundo camino: los estados hallados anulan cada balance en puntos racionales
    libres = sorted({v for r in out.values() for p in (r.num, r.den) for m in p for v, _e in m} | {d})
    for semilla in (3, 7):
        vals = {v: Fraction(semilla + i, 11 + 2 * i) for i, v in enumerate(libres)}
        estado = {u: out[u].evalua(vals) for u in incog}
        for e in ecs:
            val = MS.Razon(e, MS._UNO).evalua({**vals, **estado})
            if val != 0:
                raise EntradaInvalida("el estado promediado no anula los balances: no se certifica")
    return out


__all__ = ["regimen_promediado"]
