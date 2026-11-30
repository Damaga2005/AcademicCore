# SPDX-License-Identifier: MIT
"""La entrada de continua que da una salida pedida (2026-11-29).

Pregunta típica de examen de polarización: «¿qué V_GG hace V_OUT = 0?». El motor resuelve el
punto de trabajo (``solve_nonlinear_dc``) para cada valor de la fuente y busca por bisección el
valor que da la tensión pedida en el nodo. Exige un único cruce en el intervalo dado (muestreo de
41 puntos): si hay varios o ninguno, falla cerrado. Segundo camino: el punto de trabajo con la
entrada hallada se vuelve a resolver desde cero y debe dar la salida pedida a ``tol``.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
from academic_core.domain.circuits.units import Quantity, parse_unit


@dataclass(frozen=True)
class EntradaHallada:
    valor: Decimal              # V (o A) de la fuente
    salida: Decimal             # tensión del nodo con ese valor
    comprobacion: str


def _con(circuito: Circuit, ref: str, valor: Decimal) -> Circuit:
    nuevo = Circuit(circuito.name)
    for c in circuito.components:
        if c.ref == ref:
            nuevo.add(Component(c.ref, c.type, Quantity(valor, parse_unit(c.value.unit.base)),
                                dict(c.pins), dict(c.parameters or {})))
        else:
            nuevo.add(c)
    return nuevo


def tension_dc(circuito: Circuit, nodo: str) -> Decimal:
    """Tensión de continua de ``nodo`` (punto de trabajo con ``limit_junctions``)."""
    from academic_core.domain.circuits.mna.nonlinear import solve_nonlinear_dc
    r = solve_nonlinear_dc(circuito, limit_junctions=True)
    if r.status.name != "CONVERGED":
        raise EntradaInvalida(f"el punto de trabajo no converge: {r.status.name}")
    v = next((nv.voltage.value for nv in r.node_voltages if nv.node == nodo), None)
    if v is None:
        raise EntradaInvalida(f"no hay nodo {nodo}")
    return Decimal(v)


def entrada_para_salida(circuito: Circuit, fuente: str, nodo: str, objetivo, *, desde, hasta,
                        tol="1e-9") -> EntradaHallada:
    """Valor de la fuente ``fuente`` que pone ``nodo`` a ``objetivo`` (V), buscado en ``[desde, hasta]``."""
    if not any(c.ref == fuente and c.type.upper() in ("V", "I") for c in circuito.components):
        raise EntradaInvalida(f"no hay fuente independiente {fuente}")
    obj, a, b, t = (Decimal(str(x)) for x in (objetivo, desde, hasta, tol))
    if not a < b:
        raise EntradaInvalida("desde < hasta")
    f = lambda x: tension_dc(_con(circuito, fuente, x), nodo) - obj  # noqa: E731
    muestras = [a + (b - a) * k / 40 for k in range(41)]
    signos = [f(x) > 0 for x in muestras]
    cruces = sum(1 for p, q in zip(signos, signos[1:]) if p != q)
    if cruces != 1:
        raise EntradaInvalida(f"en [{a}, {b}] hay {cruces} cruces con {obj} V: da un intervalo con uno solo")
    i = next(k for k in range(40) if signos[k] != signos[k + 1])
    lo, hi, s_lo = muestras[i], muestras[i + 1], signos[i]
    for _ in range(80):
        m = (lo + hi) / 2
        if (f(m) > 0) == s_lo:
            lo = m
        else:
            hi = m
    x = (lo + hi) / 2
    salida = tension_dc(_con(circuito, fuente, x), nodo)
    if abs(salida - obj) > t * max(Decimal(1), abs(obj)):
        raise EntradaInvalida("la bisección no alcanzó la salida pedida")
    return EntradaHallada(x, salida, f"punto de trabajo con {fuente} = {x}: {nodo} = {salida} V; un único cruce en 41 muestras")


@dataclass(frozen=True)
class Excursion:
    """Excursión de salida en gran señal con los MOS en saturación (2026-11-30)."""

    v_min: Decimal              # salida en el límite inferior
    v_max: Decimal              # salida en el límite superior
    excursion: Decimal          # v_max − v_min
    entrada_min: Decimal        # valor de la fuente en cada límite
    entrada_max: Decimal
    limita_min: str             # MOS que sale de saturación en cada límite
    limita_max: str
    comprobacion: str


def _tensiones(circuito: Circuit) -> dict:
    from academic_core.domain.circuits.mna.nonlinear import solve_nonlinear_dc
    r = solve_nonlinear_dc(circuito, limit_junctions=True)
    if r.status.name != "CONVERGED":
        raise EntradaInvalida(f"el punto de trabajo no converge: {r.status.name}")
    v = {nv.node: Decimal(nv.voltage.value) for nv in r.node_voltages}
    v.setdefault("0", Decimal(0))
    return v


def _holgura_saturacion(comp: Component, v: dict) -> Decimal:
    """V_DS,ef − V_ov (con el signo de la polaridad; D y S intercambiados si V_DS < 0). ≥ 0: saturación;
    < 0: óhmica. Un MOS en corte devuelve +∞ (no limita por triodo)."""
    p = comp.parameters or {}
    pol = str(p.get("polarity", "NMOS")).upper()
    s = Decimal(1) if pol == "NMOS" else Decimal(-1)
    g = p.get("gamma")
    if g is not None and Decimal(g.value if hasattr(g, "value") else g) != 0:
        raise EntradaInvalida(f"{comp.ref}: con efecto cuerpo (γ ≠ 0) la excursión no está implementada")
    vt = Decimal(p["Vto"].value)
    V = lambda n: v.get(comp.pins[n], Decimal(0))   # noqa: E731
    vd, vg, vs = V("D"), V("G"), V("S")
    vds = s * (vd - vs)
    if vds < 0:
        vd, vs, vds = vs, vd, -vds
    vov = s * (vg - vs) - vt
    if vov <= 0:
        return Decimal("Infinity")
    return vds - vov


def excursion_salida(circuito: Circuit, fuente: str, nodo: str, transistores: list, *, desde, hasta,
                     muestras: int = 200) -> Excursion:
    """Hasta dónde puede moverse ``nodo`` variando ``fuente`` desde su valor de reposo sin que ninguno de
    ``transistores`` (MOS de nivel 1) salga de saturación; búsqueda en ``[desde, hasta]``.

    Gran señal: cada punto es el punto de trabajo completo (``solve_nonlinear_dc``), no una ganancia
    linealizada. En cada lado se muestrea y se biseca el primer punto en que la holgura V_DS − V_ov de
    algún transistor pasa a ser negativa. Si en el intervalo no se llega a salir de saturación, se rehúsa
    (amplía el intervalo). Segundo camino: en cada límite se recalcula el punto de trabajo y la holgura del
    transistor que limita debe ser ≈ 0 (a 1e-6 V)."""
    comp = {c.ref: c for c in circuito.components}
    fte = comp.get(fuente)
    if fte is None or fte.type.upper() not in ("V", "I"):
        raise EntradaInvalida(f"no hay fuente independiente {fuente}")
    for t in transistores:
        if t not in comp or comp[t].type.upper() != "M":
            raise EntradaInvalida(f"{t} no es un MOSFET del circuito")
    a, b = Decimal(str(desde)), Decimal(str(hasta))
    x0 = Decimal(fte.value.to_base())
    if not a < x0 < b:
        raise EntradaInvalida(f"el reposo {fuente} = {x0} debe quedar dentro de ({a}, {b})")

    def holguras(x):
        v = _tensiones(_con(circuito, fuente, x))
        return v, {t: _holgura_saturacion(comp[t], v) for t in transistores}

    _, h0 = holguras(x0)
    if min(h0.values()) < 0:
        raise EntradaInvalida(f"en reposo no están todos en saturación: {h0}")

    def limite(hacia: Decimal):
        prev = x0
        for k in range(1, muestras + 1):
            x = x0 + (hacia - x0) * k / muestras
            _, h = holguras(x)
            if min(h.values()) < 0:
                lo, hi = prev, x
                for _ in range(80):
                    m = (lo + hi) / 2
                    _, hm = holguras(m)
                    if min(hm.values()) < 0:
                        hi = m
                    else:
                        lo = m
                v, h = holguras(lo)
                quien = min(h, key=lambda r: h[r])
                return lo, v.get(nodo, Decimal(0)), quien, h[quien]
            prev = x
        raise EntradaInvalida(f"entre {x0} y {hacia} ningún transistor sale de saturación: amplía el intervalo")

    xa, va, qa, ha = limite(a)
    xb, vb, qb, hb = limite(b)
    if abs(ha) > Decimal("1e-6") or abs(hb) > Decimal("1e-6"):
        raise EntradaInvalida("la bisección no dejó al transistor limitante en el borde de saturación")
    vmin, vmax = min(va, vb), max(va, vb)
    lim_min, lim_max = (qa, qb) if va <= vb else (qb, qa)
    ent_min, ent_max = (xa, xb) if va <= vb else (xb, xa)
    return Excursion(vmin, vmax, vmax - vmin, ent_min, ent_max, lim_min, lim_max,
                     f"holgura V_DS − V_ov del limitante en cada borde: {ha} y {hb} V (≤ 1e-6)")


__all__ = ["EntradaHallada", "Excursion", "entrada_para_salida", "excursion_salida", "tension_dc"]
