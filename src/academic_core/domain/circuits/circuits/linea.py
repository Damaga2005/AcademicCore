# SPDX-License-Identifier: MIT
"""L15 (2026-11-09): un modelo de línea de distribución en baja tensión.

Antes el capítulo 15 solo podía modelar la línea como una red resistiva a mano. Aquí:

* ``resistencia``: R = L/(γ·S) de **un** conductor (L en m, S en mm², γ en
  m/(Ω·mm²)); la reactancia, ``x`` en Ω/km, la da el usuario (0 por defecto).
* ``caida_momentos``: la caída por el método de los momentos con cargas de potencia
  P (W) y cos φ a una distancia del origen, línea de sección constante:
  monofásica ``ΔU = (2/U)·Σ P_i·(R_i + X_i·tg φ_i)``, trifásica
  ``ΔU = (1/U)·Σ P_i·(R_i + X_i·tg φ_i)`` (U de línea), con R_i, X_i los de un
  conductor hasta la carga i. Es la aproximación de siempre: tensión nominal en las
  cargas y ángulo entre tensiones despreciado.
* ``seccion_por_caida``: la sección mínima para no pasar de ``e_max`` (%) y la
  primera normalizada (IEC 60228) que lo cumple.
* ``caida_circuito``: la misma línea como red en escalera (un conductor por tramo y
  su retorno en la monofásica; en la trifásica equilibrada, el equivalente por fase)
  con cada carga como la impedancia que consume P y Q a la tensión nominal,
  resuelta con `fasores.solve_fasorial` a la frecuencia dada. Es el contraste
  de la aproximación (con cargas de impedancia constante, no de potencia constante).

**Fuera**: las tablas del REBT (ITC-BT-06, 07, 19: intensidades admisibles, factores
de corrección, caídas máximas) y los valores de γ por material y temperatura no se
incluyen: son datos normativos que no se escriben de memoria; γ y e_max los da
quien llama. Tampoco el criterio térmico ni el de cortocircuito.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal
from fractions import Fraction

from academic_core.domain.circuits.circuits.contrato import EntradaInvalida, con_precision
from academic_core.domain.circuits.circuits.pasos import Traza

#: secciones normalizadas de conductores, mm² (IEC 60228)
SECCIONES_IEC = (Fraction(3, 2), Fraction(5, 2), 4, 6, 10, 16, 25, 35, 50, 70, 95, 120,
                 150, 185, 240, 300, 400, 500, 630)
SECCIONES_IEC = tuple(Fraction(s) for s in SECCIONES_IEC)


def _f(x, nombre: str, positivo: bool = True, cero: bool = False) -> Fraction:
    if isinstance(x, (bool, float)):
        raise EntradaInvalida(f"{nombre}: float/bool no se admite ({x!r}); da Fraction, Decimal, int o texto")
    try:
        v = Fraction(Decimal(x)) if isinstance(x, (str, Decimal)) else Fraction(x)
    except Exception as exc:  # noqa: BLE001
        raise EntradaInvalida(f"{nombre} no es un número: {x!r}") from exc
    if positivo and (v < 0 or (v == 0 and not cero)):
        raise EntradaInvalida(f"{nombre} = {v}: tiene que ser {'≥' if cero else '>'} 0")
    return v


def _sistema(s: str) -> str:
    s = str(s).lower()
    if s not in ("monofasica", "trifasica"):
        raise EntradaInvalida(f"sistema {s!r}: 'monofasica' o 'trifasica'")
    return s


def resistencia(longitud_m, seccion_mm2, gamma) -> Fraction:
    """R = L/(γ·S) de un conductor, exacta."""
    return _f(longitud_m, "L") / (_f(gamma, "γ") * _f(seccion_mm2, "S"))


@dataclass(frozen=True)
class Carga:
    potencia_w: Fraction
    cos_phi: Fraction
    distancia_m: Fraction
    inductiva: bool = True      # tg φ > 0 (retrasada); False: capacitiva

    @staticmethod
    def de(p, cos_phi, d, inductiva: bool = True) -> "Carga":
        c = _f(cos_phi, "cos φ")
        if c > 1:
            raise EntradaInvalida(f"cos φ = {c} > 1")
        return Carga(_f(p, "P", cero=True), c, _f(d, "distancia"), inductiva)


def _tg(c: Carga) -> Decimal:
    with con_precision():
        cd = Decimal(c.cos_phi.numerator) / Decimal(c.cos_phi.denominator)
        t = (1 - cd * cd).sqrt() / cd
    return t if c.inductiva else -t


@dataclass
class Caida:
    sistema: str
    tension_v: Fraction
    caida_v: Decimal
    caida_pct: Decimal
    traza: Traza = field(default_factory=Traza)


def caida_momentos(sistema, tension_v, cargas, seccion_mm2, gamma, x_ohm_km=0,
                   traza: Traza | None = None) -> Caida:
    """ΔU por momentos (ver el módulo); `cargas`: iterable de `Carga` o (P, cos φ, d)."""
    sistema = _sistema(sistema)
    u = _f(tension_v, "U")
    s, g, x = _f(seccion_mm2, "S"), _f(gamma, "γ"), _f(x_ohm_km, "x", cero=True)
    cs = [c if isinstance(c, Carga) else Carga.de(*c) for c in cargas]
    if not cs:
        raise EntradaInvalida("sin cargas no hay caída")
    k = 2 if sistema == "monofasica" else 1
    traza = Traza() if traza is None else traza
    with con_precision():
        total = Decimal(0)
        for c in cs:
            r = c.distancia_m / (g * s)
            xi = x * c.distancia_m / 1000
            term = (Decimal(c.potencia_w.numerator) / Decimal(c.potencia_w.denominator)) * (
                Decimal(r.numerator) / Decimal(r.denominator)
                + Decimal(xi.numerator) / Decimal(xi.denominator) * _tg(c))
            total += term
        ud = Decimal(u.numerator) / Decimal(u.denominator)
        dv = k * total / ud
        pct = 100 * dv / ud
    traza.anade("FORMULATE", "LINEA", f"momentos, {sistema}",
                despues=f"ΔU = {dv:.6g} V ({pct:.4g} %)",
                motivo=f"ΔU = ({k}/U)·Σ P·(R + X·tg φ); tensión nominal en las cargas")
    return Caida(sistema, u, +dv, +pct, traza)


@dataclass
class Seccion:
    calculada_mm2: Decimal
    normalizada_mm2: Fraction | None
    caida: Caida | None


def seccion_por_caida(sistema, tension_v, cargas, gamma, e_max_pct, x_ohm_km=0) -> Seccion:
    """La S mínima para ΔU ≤ e_max·U/100 y la primera normalizada que lo cumple
    (comprobada recalculando la caída). Con reactancia, la parte de X no depende de
    S: si ya sola pasa del límite, no hay sección que valga (se rehúsa)."""
    sistema = _sistema(sistema)
    u, g, e = _f(tension_v, "U"), _f(gamma, "γ"), _f(e_max_pct, "e_max")
    cs = [c if isinstance(c, Carga) else Carga.de(*c) for c in cargas]
    k = 2 if sistema == "monofasica" else 1
    with con_precision():
        ud = Decimal(u.numerator) / Decimal(u.denominator)
        lim = Decimal(e.numerator) / Decimal(e.denominator) * ud / 100
        mom_r = sum((Decimal(c.potencia_w.numerator) / Decimal(c.potencia_w.denominator))
                    * Decimal(c.distancia_m.numerator) / Decimal(c.distancia_m.denominator)
                    for c in cs)
        xr = _f(x_ohm_km, "x", cero=True)
        mom_x = sum((Decimal(c.potencia_w.numerator) / Decimal(c.potencia_w.denominator))
                    * (Decimal(xr.numerator) / Decimal(xr.denominator))
                    * Decimal(c.distancia_m.numerator) / Decimal(c.distancia_m.denominator) / 1000
                    * _tg(c) for c in cs)
        resto = lim - k * mom_x / ud
        if resto <= 0:
            raise EntradaInvalida(
                f"la reactancia sola da {k * mom_x / ud:.4g} V ≥ {lim:.4g} V: "
                "ninguna sección cumple la caída")
        s_calc = k * mom_r / (Decimal(g.numerator) / Decimal(g.denominator) * ud * resto)
    for sn in SECCIONES_IEC:
        if Decimal(sn.numerator) / Decimal(sn.denominator) >= s_calc:
            cd = caida_momentos(sistema, u, cs, sn, g, xr)
            if cd.caida_v <= lim:
                return Seccion(+s_calc, sn, cd)
    return Seccion(+s_calc, None, None)


@dataclass
class CaidaCircuito:
    caida_v: Decimal                 # |U_origen| − |U en la última carga| (de línea)
    caida_pct: Decimal
    tensiones_v: dict                # distancia → |U| de línea en esa carga
    circuito: object


def caida_circuito(sistema, tension_v, cargas, seccion_mm2, gamma, x_ohm_km=0,
                   frecuencia: str = "50 Hz") -> CaidaCircuito:
    """La línea como red en escalera resuelta con `solve_fasorial` (ver el módulo)."""
    from academic_core.domain.circuits.circuit import Circuit, Component
    from academic_core.domain.circuits.circuits.fasores import solve_fasorial
    from academic_core.domain.circuits.math.trig import decimal_pi, make_context
    from academic_core.domain.circuits.units import Quantity, parse_quantity, parse_unit
    sistema = _sistema(sistema)
    u, s, g, x = (_f(tension_v, "U"), _f(seccion_mm2, "S"), _f(gamma, "γ"),
                  _f(x_ohm_km, "x", cero=True))
    cs = sorted((c if isinstance(c, Carga) else Carga.de(*c) for c in cargas),
                key=lambda c: c.distancia_m)
    if not cs:
        raise EntradaInvalida("sin cargas no hay caída")
    f_hz = parse_quantity(frecuencia).to_base()
    with con_precision():
        w = 2 * decimal_pi(make_context()) * f_hz
        ud = Decimal(u.numerator) / Decimal(u.denominator)
        # por fase (trifásica equilibrada: estrella equivalente, U/√3 y P/3)
        uf = ud if sistema == "monofasica" else ud / Decimal(3).sqrt()
    vueltas = 2 if sistema == "monofasica" else 1     # ida y vuelta en la monofásica
    c = Circuit("linea")
    ohm, henry, volt = parse_unit("ohm"), parse_unit("H"), parse_unit("V")
    c.add(Component("V1", "V", Quantity(+uf, volt), {"+": "n0", "-": "0"}))
    previo, d_prev, k = "n0", Fraction(0), 0
    for i, carga in enumerate(cs, 1):
        tramo = carga.distancia_m - d_prev
        nodo = f"n{i}"
        if tramo > 0:
            k += 1
            r = vueltas * tramo / (g * s)
            mid = f"m{i}"
            with con_precision():
                lval = (vueltas * x * tramo / 1000) / 1
                l_h = Decimal(lval.numerator) / Decimal(lval.denominator) / w
            c.add(Component(f"R{k}", "R", Quantity(Decimal(r.numerator) / Decimal(r.denominator), ohm),
                            {"1": previo, "2": mid if x else nodo}))
            if x:
                c.add(Component(f"L{k}", "L", Quantity(+l_h, henry), {"1": mid, "2": nodo}))
        else:
            nodo = previo
        # la carga como impedancia: P y Q a la tensión nominal (por fase)
        with con_precision():
            p = Decimal(carga.potencia_w.numerator) / Decimal(carga.potencia_w.denominator)
            pf = p if sistema == "monofasica" else p / 3
            if pf > 0:
                cd = Decimal(carga.cos_phi.numerator) / Decimal(carga.cos_phi.denominator)
                sa = pf / cd
                z = uf * uf / sa
                rz, xz = z * cd, z * (1 - cd * cd).sqrt() * (1 if carga.inductiva else -1)
        if pf > 0:
            m2 = f"z{i}"
            c.add(Component(f"R{100 + i}", "R", Quantity(+rz, ohm), {"1": nodo, "2": m2 if xz else "0"}))
            if xz > 0:
                c.add(Component(f"L{100 + i}", "L", Quantity(+(xz / w), henry), {"1": m2, "2": "0"}))
            elif xz < 0:
                with con_precision():
                    cap = 1 / (w * -xz)
                c.add(Component(f"C{100 + i}", "C", Quantity(+cap, parse_unit("F")), {"1": m2, "2": "0"}))
        previo, d_prev = nodo, carga.distancia_m
    inf = solve_fasorial(c, frecuencia)
    escala = Decimal(1) if sistema == "monofasica" else Decimal(3).sqrt()
    tens = {}
    for i, carga in enumerate(cs, 1):
        nodo = f"n{i}" if f"n{i}" in inf.tensiones else None
        if nodo is None:      # carga en el mismo punto que la anterior
            continue
        with con_precision():
            tens[carga.distancia_m] = +(Decimal(inf.tensiones[nodo][0]) * escala)
    ultima = tens[max(tens)]
    with con_precision():
        dv = ud - ultima
        pct = 100 * dv / ud
    return CaidaCircuito(+dv, +pct, tens, c)


__all__ = ["SECCIONES_IEC", "Carga", "Caida", "Seccion", "CaidaCircuito", "resistencia",
           "caida_momentos", "seccion_por_caida", "caida_circuito"]
