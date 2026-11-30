# SPDX-License-Identifier: MIT
"""Medidas de respuesta en frecuencia sobre el circuito completo (2026-11-29).

Lo que piden los exámenes de amplificadores una vez montado el circuito: la frecuencia de −3 dB
respecto de la banda media y la impedancia de entrada vista desde la fuente. Con transistores o
diodos el circuito se resuelve en pequeña señal alrededor de su punto de trabajo
(``solve_small_signal_ac``); si es lineal, con ``solve_ac``. La excitación es la de las fuentes
del circuito (``ac_mag`` en la fuente de señal).

Segundo camino de cada medida: ``frecuencia_corte`` comprueba que la ganancia en el corte hallado
es la de referencia entre √2 (a 1e-6) y que el intervalo dado encierra un único cruce (muestreo
logarítmico de 40 puntos, sin otro cambio de lado). ``impedancia_entrada`` no tiene segundo camino
propio: es el cociente de dos salidas del análisis AC (que ya comprueba KCL/KVL).
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from academic_core.domain.circuits.circuit import Circuit
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida

_NO_LINEALES = {"M", "Q", "D", "J"}


def _f(f) -> Decimal:
    """Frecuencia en Hz: número o texto con unidad («1 MHz»)."""
    if isinstance(f, str) and any(ch.isalpha() for ch in f.replace("e", "").replace("E", "")):
        from academic_core.domain.circuits.units import parse_quantity
        return Decimal(parse_quantity(f).to_base())
    return Decimal(str(f))


def _hz(f) -> str:
    return f"{_f(f):.12E} Hz"


def _resuelve(c: Circuit, f, dc):
    if any(x.type.upper() in _NO_LINEALES for x in c.components):
        from academic_core.domain.circuits.ac import solve_small_signal_ac
        r = solve_small_signal_ac(c, _hz(f), dc_result=dc)
    else:
        from academic_core.domain.circuits.ac import solve_ac
        r = solve_ac(c, _hz(f))
    if r.status.name != "SOLVED":
        raise EntradaInvalida(f"el análisis AC no se resolvió a {f} Hz: {r.status.name}")
    return r


def _modulo(r, nodo: str) -> Decimal:
    v = r.voltage_of(nodo)
    if v is None:
        raise EntradaInvalida(f"no hay nodo {nodo}")
    return (Decimal(str(v.re)) ** 2 + Decimal(str(v.im)) ** 2).sqrt()


def _punto_de_trabajo(c: Circuit):
    if not any(x.type.upper() in _NO_LINEALES for x in c.components):
        return None
    from academic_core.domain.circuits.circuit import Circuit as C
    from academic_core.domain.circuits.mna.nonlinear import solve_nonlinear_dc
    sin_c = C(f"{c.name}·dc")
    for x in c.components:
        if x.type.upper() != "C":            # en continua los condensadores son circuitos abiertos
            sin_c.add(x)
    dc = solve_nonlinear_dc(sin_c, limit_junctions=True)
    if dc.status.name != "CONVERGED":
        raise EntradaInvalida(f"el punto de trabajo no converge: {dc.status.name}")
    return dc


@dataclass(frozen=True)
class Corte:
    f: Decimal                  # Hz
    ganancia_ref: Decimal       # |V(nodo)| en f_ref
    comprobacion: str


def frecuencia_corte(circuito: Circuit, nodo: str, *, f_ref, f_lo, f_hi, superior: bool = True,
                     iteraciones: int = 80) -> Corte:
    """Frecuencia donde ``|V(nodo)|`` cae a ``|V(nodo, f_ref)|/√2`` dentro de ``[f_lo, f_hi]``.

    ``superior``: corte de alta (el módulo decrece con f en el intervalo); si no, de baja.
    """
    lo, hi = _f(f_lo), _f(f_hi)
    if not 0 < lo < hi:
        raise EntradaInvalida("0 < f_lo < f_hi")
    dc = _punto_de_trabajo(circuito)
    ref = _modulo(_resuelve(circuito, f_ref, dc), nodo)
    objetivo = ref / Decimal(2).sqrt()
    def lado(f):
        return _modulo(_resuelve(circuito, f, dc), nodo) > objetivo
    # un único cruce en el intervalo (muestreo logarítmico)
    muestras = [lo * (hi / lo) ** (Decimal(k) / 40) for k in range(41)]
    lados = [lado(f) for f in muestras]
    cambios = sum(1 for a, b in zip(lados, lados[1:]) if a != b)
    if cambios != 1 or lados[0] != superior:
        raise EntradaInvalida(f"el intervalo [{lo}, {hi}] Hz no encierra un único corte de "
                              f"{'alta' if superior else 'baja'} ({cambios} cruces)")
    for _ in range(iteraciones):
        m = (lo * hi).sqrt()
        if lado(m) == superior:
            lo = m
        else:
            hi = m
    fc = (lo * hi).sqrt()
    g = _modulo(_resuelve(circuito, fc, dc), nodo)
    if abs(g - objetivo) > objetivo * Decimal("1e-6"):
        raise EntradaInvalida("la bisección no alcanzó la ganancia de −3 dB")
    return Corte(fc, ref, f"|V| en el corte = |V(f_ref)|/√2 (a 1e-6); un único cruce en 40 muestras")


def impedancia_entrada(circuito: Circuit, nodo: str, elemento: str, f) -> complex:
    """``Z = V(nodo)/I(elemento)``: la impedancia que ve la fuente en ``nodo`` cuando le llega la
    corriente por el elemento en serie ``elemento`` (sentido pin 1 → pin 2, hacia ``nodo``)."""
    dc = _punto_de_trabajo(circuito)
    r = _resuelve(circuito, f, dc)
    comp = next((x for x in circuito.components if x.ref == elemento), None)
    if comp is None or nodo not in comp.pins.values():
        raise EntradaInvalida(f"{elemento} no llega al nodo {nodo}")
    i = next((b.current for b in r.branch_currents if b.ref == elemento), None)
    if i is None:
        raise EntradaInvalida(f"el análisis no da la corriente de {elemento}")
    signo = 1 if list(comp.pins.values())[-1] == nodo else -1
    v = r.voltage_of(nodo)
    vz = complex(float(v.re), float(v.im))
    iz = signo * complex(float(i.re), float(i.im))
    if iz == 0:
        raise EntradaInvalida("no circula corriente por el elemento de entrada")
    return vz / iz


@dataclass(frozen=True)
class ConstantesCA:
    """Constantes de tiempo en circuito abierto (2026-11-30)."""

    resistencias: dict      # ref del C → R que ve con los demás C abiertos (Ω, Decimal)
    tau: dict               # ref del C → R·C (s)
    suma: Decimal           # Σ τ
    w_h: Decimal            # 1/Σ τ (rad/s): estimación de la frecuencia de corte superior
    f_h: Decimal            # w_h/2π (Hz)
    sello: str


def _sin_condensadores(circuito: Circuit) -> Circuit:
    """El circuito con los C abiertos, las fuentes V a 0 V y las fuentes I quitadas (abiertas)."""
    from academic_core.domain.circuits.circuit import Component
    from academic_core.domain.circuits.units import Quantity, parse_unit
    c2 = Circuit(f"{circuito.name}·tca")
    for x in circuito.components:
        t = x.type.upper()
        if t == "C" or t == "I":
            continue
        if t in _NO_LINEALES:
            raise EntradaInvalida(f"{x.ref}: el método se aplica al circuito lineal de pequeña señal; "
                                  f"sustituye los dispositivos por su modelo (g_m, r_o, …)")
        if t == "L":
            raise EntradaInvalida(f"{x.ref}: con bobinas el método de constantes en circuito abierto no aplica")
        if t == "V":
            c2.add(Component(x.ref, "V", Quantity(Decimal(0), parse_unit("V")), dict(x.pins)))
            continue
        c2.add(x)
    c2.nets.update(circuito.nets)
    return c2


def _r_vista(base: Circuit, a: str, b: str, ref: str, con_tension: bool) -> Decimal:
    """R entre ``a`` y ``b`` en ``base``: inyectando 1 A (o aplicando 1 V y leyendo la corriente)."""
    from fractions import Fraction

    from academic_core.domain.circuits.circuit import Component
    from academic_core.domain.circuits.circuits.solver import resolver_dc
    from academic_core.domain.circuits.units import Quantity, parse_unit
    c = Circuit(base.name)
    for x in base.components:
        c.add(x)
    c.nets.update(base.nets)
    letra, k = ("V" if con_tension else "I"), 9300
    usados = {x.ref.upper() for x in base.components}
    while f"{letra}{k}" in usados:
        k += 1
    prueba = f"{letra}{k}"
    if con_tension:
        c.add(Component(prueba, "V", Quantity(Decimal(1), parse_unit("V")), {"+": a, "-": b}))
    else:
        c.add(Component(prueba, "I", Quantity(Decimal(1), parse_unit("A")), {"+": a, "-": b}))
    try:
        sol = resolver_dc(c).solucion
    except Exception as exc:
        raise EntradaInvalida(f"{ref}: con los demás condensadores abiertos el circuito no tiene solución "
                              f"({exc}); algún nodo solo se une al resto por condensadores") from exc
    if con_tension:
        i = Fraction(sol.corrientes[prueba])
        if i == 0:
            raise EntradaInvalida(f"{ref}: no circula corriente con 1 V: resistencia infinita")
        r = -1 / i                       # la corriente +→− por la fuente sale del circuito por a
        return Decimal(r.numerator) / Decimal(r.denominator)
    v = sol.tensiones
    r = Fraction(v.get(a, 0)) - Fraction(v.get(b, 0))
    return Decimal(r.numerator) / Decimal(r.denominator)


def constantes_tiempo_circuito_abierto(circuito: Circuit) -> ConstantesCA:
    """Método de las constantes de tiempo en circuito abierto sobre un circuito lineal de pequeña señal.

    Para cada condensador C_k: R_k es la resistencia entre sus bornes con los demás condensadores
    abiertos, las fuentes independientes anuladas (V en corto, I abiertas) y las dependientes activas;
    τ_k = R_k·C_k y ω_H ≈ 1/Σ τ_k. Es una **estimación** de la frecuencia de corte superior, no el −3 dB
    exacto; `frecuencia_corte` da el exacto.

    Segundo camino: cada R_k se calcula también aplicando 1 V y leyendo la corriente (V/I), y debe
    coincidir con la de inyectar 1 A (exactas, en fracciones). Rehúsa dispositivos no lineales (pasa su
    modelo de pequeña señal), bobinas y nodos unidos al resto solo por condensadores."""
    from fractions import Fraction

    from academic_core.domain.circuits.circuits.contrato import con_precision
    from academic_core.domain.circuits.circuits.transitorio_orden_n import almacenadores
    from academic_core.domain.circuits.math.trig import decimal_pi
    caps = {r: v for r, v in almacenadores(circuito).items() if v[0] == "C"}
    if not caps:
        raise EntradaInvalida("el circuito no tiene condensadores")
    base = _sin_condensadores(circuito)
    rs, taus, ok = {}, {}, True
    with con_precision():
        for ref, (_t, valor, (a, b)) in sorted(caps.items()):
            r = _r_vista(base, a, b, ref, con_tension=False)
            r2 = _r_vista(base, a, b, ref, con_tension=True)
            ok = ok and abs(r - r2) <= abs(r) * Decimal("1e-40")
            if r <= 0:
                raise EntradaInvalida(f"{ref}: resistencia vista {r} Ω ≤ 0 (realimentación positiva): el método no aplica")
            rs[ref] = r
            taus[ref] = r * Decimal(valor.numerator) / Decimal(valor.denominator)
        suma = sum(taus.values(), Decimal(0))
        w = 1 / suma
        f = w / (2 * decimal_pi())
    sello = ("R por 1 A inyectado y por 1 V aplicado coinciden" if ok
             else "DIFIERE: las R por 1 A y por 1 V no coinciden")
    return ConstantesCA(rs, taus, suma, w, f, sello)


__all__ = ["Corte", "ConstantesCA", "frecuencia_corte", "impedancia_entrada", "constantes_tiempo_circuito_abierto"]
