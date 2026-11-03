# SPDX-License-Identifier: MIT
"""CI-4 §7.3: banco de caracterización de una pieza nueva (asistente de componente).

Antes de guardar una pieza en la biblioteca del proyecto, el asistente la
monta en un banco de medida y saca sus curvas de continua **con el mismo
motor que la simulará** (`solve_nonlinear_dc`):

=====  ==============================================================
Pieza  Banco
=====  ==============================================================
R      I(V) con una fuente de tensión, 0…5 V
D      I(V) directa, 0…0,8 V (corriente de la fuente que entra al ánodo)
Q      Ic(Vce) para tres Ib (fuente de corriente en la base), 0…5 V
M      Id(Vds) para tres Vgs = Vto + {0,5; 1; 1,5} V, 0…5 V, B = S
J      Id(Vds) para Vgs = {0; −Vp/3; −2Vp/3}, 0…2·Vp
=====  ==============================================================

En un PNP / PMOS / JFET P las tensiones y corrientes van con el signo
cambiado y se dan en **magnitud** (Vec, |Ic|; Vsd, |Id|). Cada punto se
resuelve aparte: uno que no converge sale como `None` y la caracterización
como «PARCIAL» (nunca se interpola ni se inventa). Las piezas sin curva de
continua (C, L, fuentes, op-amp, transformador, controladas) salen como
«SIN_BANCO» con su motivo. Si la pieza trae `Pmax`, se dice qué puntos lo
superan (el banco no se recorta: se ve dónde se rompería).

Qué **no** es: una medida de laboratorio ni una comparación con la hoja de
datos. Es la respuesta del modelo con esos parámetros; sirve para ver que la
pieza se comporta como se espera antes de usarla (la `Is` con un exponente
equivocado se ve aquí, no en mitad de una práctica).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
from academic_core.domain.circuits.units import Quantity, parse_unit


@dataclass(frozen=True)
class Curva:
    etiqueta: str
    x: str                    # nombre y unidad del eje x («Vce (V)»)
    y: str
    puntos: tuple             # ((x: Decimal, y: Decimal | None), ...)


@dataclass
class Caracterizacion:
    tipo: str
    estado: str               # "COMPLETA" | "PARCIAL" | "SIN_BANCO"
    curvas: list = field(default_factory=list)
    avisos: list = field(default_factory=list)

    def tabla(self) -> str:
        """Las curvas en texto (para el diálogo del asistente y el informe)."""
        if not self.curvas:
            return "; ".join(self.avisos) or self.estado
        out = []
        for c in self.curvas:
            out.append(f"{c.etiqueta} — {c.x} → {c.y}")
            for x, y in c.puntos:
                out.append(f"  {_fmt(x)}\t{'sin convergencia' if y is None else _fmt(y)}")
        if self.avisos:
            out.append("Avisos: " + " · ".join(self.avisos))
        return "\n".join(out)


def _fmt(v: Decimal) -> str:
    return f"{float(v):.6g}"


def _q(v, unidad: str) -> Quantity:
    return Quantity(Decimal(v), parse_unit(unidad))


def _rango(desde: str, hasta: str, paso: str) -> list[Decimal]:
    a, b, p = Decimal(desde), Decimal(hasta), Decimal(paso)
    out, x = [], a
    while x <= b + p / 1000:
        out.append(x)
        x += p
    return out


def _corriente(r, ref: str) -> Decimal | None:
    for b in r.branch_currents:
        if b.ref.upper() == ref:
            return b.current.to_base()
    return None


def _resuelve(circuito: Circuit, fuente: str, x_init=None):
    """(corriente que la fuente `fuente` entrega por su `+`, estado) o (None, None)."""
    from academic_core.domain.circuits.mna.nonlinear import solve_nonlinear_dc_state
    try:
        r, st = solve_nonlinear_dc_state(circuito, x_init=x_init)
    except Exception:  # noqa: BLE001 - un punto que el motor rechaza no es un número
        return None, None
    if r.status.name != "CONVERGED" or st is None:
        return None, None
    i = _corriente(r, fuente)
    return (None, None) if i is None else (-i, st.x)


def _barrido(construye, xs, arranque=None) -> tuple:
    """Los puntos de un barrido con arranque en caliente (como `_drive_points`).

    Cada punto parte de la solución del anterior si convergió; si no, de cero.
    `arranque` da un estado inicial para el primero (continuación en la
    corriente de base del BJT). Un punto que no converge sale como None: no
    se interpola.
    """
    pts, prev = [], arranque
    for x in xs:
        i, st = _resuelve(construye(x), "V1", prev)
        if i is None and prev is not None:
            i, st = _resuelve(construye(x), "V1", None)
        pts.append((x, i))
        prev = st
    return tuple(pts)


def _circuito(pieza: Component, otras: list) -> Circuit:
    c = Circuit("banco")
    c.add(pieza)
    for o in otras:
        c.add(o)
    return c


def _continuacion_base(params: dict, pnp: bool, ib: Decimal):
    """Estado de arranque del BJT con Ib en la base y Vce = 0 (continuación en Ib).

    Una fuente de corriente sola en una unión no converge desde cero (Newton
    sin limitar la unión diverge: comprobado). Se sube Ib por décadas desde
    1 pA, cada paso desde el anterior; el último estado arranca el barrido.
    Si algún paso no converge, se devuelve None (el barrido lo intentará en
    frío y lo que no converja saldrá como None).
    """
    prev = None
    escala = [Decimal(10) ** -k for k in range(12, 3, -1) if Decimal(10) ** -k < ib] + [ib]
    for corriente in escala:
        q1 = Component("Q1", "Q", None, {"C": "c", "B": "b", "E": "0"}, dict(params))
        fuente_b = Component("I1", "I", _q(corriente, "A"),
                             {"+": "0", "-": "b"} if pnp else {"+": "b", "-": "0"})
        vc = Component("V1", "V", _q(0, "V"), {"+": "c", "-": "0"})
        i, st = _resuelve(_circuito(q1, [fuente_b, vc]), "V1", prev)
        if i is None:
            return None
        prev = st
    return prev


def caracteriza(tipo: str, params: dict | None = None, valor: Quantity | None = None,
                limites: dict | None = None) -> Caracterizacion:
    """Las curvas de continua de la pieza `tipo` con sus parámetros del motor."""
    t = (tipo or "").upper()
    params = dict(params or {})
    pol = str(params.get("polarity", "")).upper()
    curvas: list[Curva] = []
    if t == "R":
        if valor is None:
            raise EntradaInvalida("una resistencia sin valor no se puede caracterizar")
        pts = _barrido(lambda v: _circuito(
            Component("R1", "R", valor, {"1": "a", "2": "0"}),
            [Component("V1", "V", _q(v, "V"), {"+": "a", "-": "0"})]), _rango("0", "5", "1"))
        curvas.append(Curva("I(V)", "V (V)", "I (A)", pts))
    elif t == "D":
        pts = _barrido(lambda v: _circuito(
            Component("D1", "D", None, {"A": "a", "K": "0"}, dict(params)),
            [Component("V1", "V", _q(v, "V"), {"+": "a", "-": "0"})]), _rango("0", "0.8", "0.05"))
        curvas.append(Curva("I(V) directa", "V (V)", "I (A)", pts))
    elif t == "Q":
        p = pol == "PNP"
        for ib in ("10e-6", "20e-6", "50e-6"):
            def banco(v, ib_=ib):
                q1 = Component("Q1", "Q", None, {"C": "c", "B": "b", "E": "0"}, dict(params))
                fuente_b = Component("I1", "I", _q(ib_, "A"),
                                     {"+": "0", "-": "b"} if p else {"+": "b", "-": "0"})
                vc = Component("V1", "V", _q(-v if p else v, "V"), {"+": "c", "-": "0"})
                return _circuito(q1, [fuente_b, vc])
            arranque = _continuacion_base(params, p, Decimal(ib))
            pts = tuple((x, None if i is None else (-i if p else i))
                        for x, i in _barrido(banco, _rango("0", "5", "0.25"), arranque))
            curvas.append(Curva(f"Ib = {_fmt(Decimal(ib) * 10**6)} µA",
                                "Vec (V)" if p else "Vce (V)", "|Ic| (A)" if p else "Ic (A)",
                                tuple(pts)))
    elif t == "M":
        p = pol == "PMOS"
        vto = params.get("Vto")
        if not isinstance(vto, Quantity):
            raise EntradaInvalida("un MOSFET sin Vto no se puede caracterizar")
        for vov in ("0.5", "1", "1.5"):
            vgs = vto.to_base() + Decimal(vov)
            def banco(v, vgs_=vgs):
                m1 = Component("M1", "M", None, {"D": "d", "G": "g", "S": "0", "B": "0"},
                               dict(params))
                vg = Component("V2", "V", _q(-vgs_ if p else vgs_, "V"), {"+": "g", "-": "0"})
                vd = Component("V1", "V", _q(-v if p else v, "V"), {"+": "d", "-": "0"})
                return _circuito(m1, [vg, vd])
            pts = tuple((x, None if i is None else (-i if p else i))
                        for x, i in _barrido(banco, _rango("0", "5", "0.25")))
            curvas.append(Curva(f"{'Vsg' if p else 'Vgs'} = {_fmt(vgs)} V",
                                "Vsd (V)" if p else "Vds (V)", "|Id| (A)" if p else "Id (A)",
                                tuple(pts)))
    elif t == "J":
        p = pol == "PCHAN"
        vp = params.get("Vp")
        if not isinstance(vp, Quantity):
            raise EntradaInvalida("un JFET sin Vp no se puede caracterizar")
        vpv = vp.to_base()
        for frac in (Decimal(0), Decimal(1) / 3, Decimal(2) / 3):
            vgs = -vpv * frac
            def banco(v, vgs_=vgs):
                j1 = Component("J1", "J", None, {"D": "d", "G": "g", "S": "0"}, dict(params))
                vg = Component("V2", "V", _q(-vgs_ if p else vgs_, "V"), {"+": "g", "-": "0"})
                vd = Component("V1", "V", _q(-v if p else v, "V"), {"+": "d", "-": "0"})
                return _circuito(j1, [vg, vd])
            pts = tuple((x, None if i is None else (-i if p else i))
                        for x, i in _barrido(banco, _rango("0", str(2 * vpv), str(vpv / 8))))
            curvas.append(Curva(f"{'Vsg' if p else 'Vgs'} = {_fmt(vgs)} V",
                                "Vsd (V)" if p else "Vds (V)", "|Id| (A)" if p else "Id (A)",
                                tuple(pts)))
    else:
        motivo = {"C": "en continua es un circuito abierto",
                  "L": "en continua es un cortocircuito",
                  "V": "es una fuente: su curva es su valor",
                  "I": "es una fuente: su curva es su valor",
                  "O": "el op-amp ideal no tiene curva propia (nulor)",
                  "T": "el transformador ideal no pasa la continua"}.get(
            t, "sin banco de continua para este tipo")
        return Caracterizacion(t, "SIN_BANCO", [], [f"{t}: {motivo}"])
    avisos = []
    fallidos = sum(1 for c in curvas for _x, y in c.puntos if y is None)
    if fallidos:
        avisos.append(f"{fallidos} punto(s) sin convergencia: no se dan (no se interpola)")
    pmax = (limites or {}).get("Pmax")
    if pmax:
        from academic_core.domain.circuits.units import parse_quantity
        tope = parse_quantity(str(pmax)).to_base()
        fuera = [(c.etiqueta, x) for c in curvas for x, y in c.puntos
                 if y is not None and abs(x * y) > tope]
        if fuera:
            avisos.append(f"{len(fuera)} punto(s) del banco superan Pmax = {pmax} "
                          f"(el primero: {fuera[0][0]}, x = {_fmt(fuera[0][1])})")
    return Caracterizacion(t, "PARCIAL" if fallidos else "COMPLETA", curvas, avisos)


def caracteriza_item(item) -> Caracterizacion:
    """El banco de una `LibItem` (validada antes: falla cerrado con sus motivos)."""
    from academic_core.domain.circuits.circuit import COMPONENT_PINS
    from academic_core.domain.circuits.circuits.biblioteca_componentes import (
        componente_de,
    )
    k = item.kind.upper()
    comp = componente_de(item, f"{k}1", {p: f"n{i}" for i, p in enumerate(COMPONENT_PINS[k])})
    return caracteriza(item.kind, comp.parameters, comp.value, item.limits)


__all__ = ["Caracterizacion", "Curva", "caracteriza", "caracteriza_item"]
