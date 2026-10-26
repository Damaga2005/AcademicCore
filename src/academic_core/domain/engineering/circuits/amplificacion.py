# SPDX-License-Identifier: MIT
"""CI-9.11 (ola 36): amplificación con carga y cascada de etapas (§10.1).

* ``efecto_carga`` — CI-AN-01: `Avs = Av0·Ri/(Ri+Rs)·RL/(RL+Ro)`, `Ai`,
  `Ap` y sus dB, con el balance de potencias.
* ``cascada`` — CI-AN-02: la ganancia total con la carga de cada etapa sobre
  la anterior frente a la **trampa** del producto de ganancias en vacío, y
  `Ri`, `Ro` de la cascada.

Modelo de cada etapa: Thévenin de tensión (`Av0` en vacío, `Ri`, `Ro`),
unilateral. El segundo camino es el MNA de producción (`mna.solver`) del
circuito con una `E` por etapa: no usa las fórmulas de los divisores.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from fractions import Fraction

from academic_core.domain.engineering.circuit import Circuit, Component
from academic_core.domain.engineering.circuits.calculadoras import _base, _mag
from academic_core.domain.engineering.circuits.contrato import EntradaInvalida, con_precision
from academic_core.domain.engineering.units import Quantity, parse_unit

__all__ = ["Etapa", "efecto_carga", "cascada"]


@dataclass(frozen=True)
class Etapa:
    av0: Fraction
    ri: Fraction
    ro: Fraction


def _f(texto, unidad, que) -> Fraction:
    return Fraction(_base(_mag(texto, unidad, que)))


def _d(f: Fraction) -> Decimal:
    return Decimal(f.numerator) / Decimal(f.denominator)


def _mna(etapas: tuple, rs: Fraction, rl: Fraction) -> dict:
    """Vs = 1 V: tensiones de entrada de cada etapa y de la carga por MNA."""
    from academic_core.domain.engineering.mna.solver import solve_linear_dc
    c = Circuit("cascada")
    q = lambda v, u: Quantity(_d(v), parse_unit(u))
    c.add(Component("V1", "V", q(Fraction(1), "V"), {"+": "s", "-": "0"}))
    c.add(Component("R1", "R", q(rs, "ohm"), {"1": "s", "2": "i1"}) if rs > 0 else
          Component("V2", "V", q(Fraction(0), "V"), {"+": "s", "-": "i1"}))
    k_r = 2
    for k, e in enumerate(etapas, start=1):
        entrada, salida = f"i{k}", f"i{k + 1}"
        c.add(Component(f"R{k_r}", "R", q(e.ri, "ohm"), {"1": entrada, "2": "0"}))
        c.add(Component(f"E{k}", "E", q(e.av0, "1"), {"+": f"x{k}", "-": "0"},
                        {"cp": entrada, "cn": "0"}))
        c.add(Component(f"R{k_r + 1}", "R", q(e.ro, "ohm"), {"1": f"x{k}", "2": salida}))
        k_r += 2
    c.add(Component(f"R{k_r}", "R", q(rl, "ohm"), {"1": f"i{len(etapas) + 1}", "2": "0"}))
    r = solve_linear_dc(c)
    if r.status.name != "SOLVED":
        raise EntradaInvalida(f"el MNA no resolvió la cascada: {r.status.name}")
    return {n.node: Fraction(n.voltage.value) for n in r.node_voltages}


def efecto_carga(av0, ri, ro, rs, rl) -> dict:
    """CI-AN-01 con su balance de potencias."""
    e = Etapa(_f(av0, "1", "Av0"), _f(ri, "ohm", "Ri"), _f(ro, "ohm", "Ro"))
    Rs, RL = _f(rs, "ohm", "Rs"), _f(rl, "ohm", "RL")
    if e.ri <= 0 or e.ro < 0 or Rs < 0 or RL <= 0:
        raise EntradaInvalida("Ri > 0, Ro ≥ 0, Rs ≥ 0 y RL > 0")
    return _resultado((e,), Rs, RL)


def cascada(etapas, rs, rl) -> dict:
    """CI-AN-02: `etapas = [(Av0, Ri, Ro), …]` como textos con unidad."""
    if not etapas:
        raise EntradaInvalida("hace falta al menos una etapa")
    lista = tuple(Etapa(_f(a, "1", "Av0"), _f(i, "ohm", "Ri"), _f(o, "ohm", "Ro"))
                  for a, i, o in etapas)
    if any(e.ri <= 0 or e.ro < 0 for e in lista):
        raise EntradaInvalida("cada etapa con Ri > 0 y Ro ≥ 0")
    Rs, RL = _f(rs, "ohm", "Rs"), _f(rl, "ohm", "RL")
    if Rs < 0 or RL <= 0:
        raise EntradaInvalida("Rs ≥ 0 y RL > 0")
    return _resultado(lista, Rs, RL)


def _resultado(etapas: tuple, rs: Fraction, rl: Fraction) -> dict:
    # Divisores: entrada de la etapa k cargada por la Ri de la siguiente.
    avs = etapas[0].ri / (etapas[0].ri + rs)
    pasos = [("entrada", f"Ri1/(Ri1 + Rs) = {_d(avs)}")]
    for k, e in enumerate(etapas):
        carga = etapas[k + 1].ri if k + 1 < len(etapas) else rl
        factor = e.av0 * carga / (carga + e.ro)
        pasos.append((f"etapa {k + 1}", f"Av0·Rcarga/(Rcarga + Ro) = {_d(factor)}"))
        avs *= factor
    vacio = Fraction(1)
    for e in etapas:
        vacio *= e.av0
    ri_tot = etapas[0].ri
    ro_tot = etapas[-1].ro
    ai = avs * (rs + ri_tot) / rl                    # i_L/i_s con i_s = Vs/(Rs + Ri)
    p_in = (Fraction(1) / (rs + ri_tot)) ** 2 * ri_tot
    p_out = avs * avs / rl
    ap = p_out / p_in
    with con_precision():
        def db(x, k):
            return k * (_d(abs(x))).log10()
        avs_db, ap_db = db(avs, 20), db(ap, 10)
        ai_db = db(ai, 20)
    v = _mna(etapas, rs, rl)
    avs_mna = v[f"i{len(etapas) + 1}"]
    verif = [
        ("el MNA de producción da la misma Avs",
         abs(avs_mna - avs) <= abs(avs) * Fraction(1, 10 ** 24),
         f"MNA {_d(avs_mna)}, divisores {_d(avs)}"),
        ("el balance de potencias del MNA (V_L²/RL frente a V_i²/Ri) da la misma Ap",
         abs((avs_mna ** 2 / rl) / (v["i1"] ** 2 / ri_tot) - ap) <= ap * Fraction(1, 10 ** 20),
         f"Ap = {_d(ap)}"),
    ]
    return {
        "Avs": avs, "Avs_dB": avs_db, "Ai": ai, "Ai_dB": ai_db, "Ap": ap, "Ap_dB": ap_db,
        "Av_vacio": vacio, "error_trampa": (vacio - avs) / avs if avs != 0 else None,
        "Ri": ri_tot, "Ro": ro_tot, "pasos": tuple(pasos), "Avs_MNA": avs_mna,
        "verificacion": tuple(verif),
        "convencion": ("etapas unilaterales de tensión (Av0 en vacío, Ri, Ro); Ai = iL/is "
                       "con is la corriente que entra en la etapa 1; Ap = PL/Pin"),
    }
