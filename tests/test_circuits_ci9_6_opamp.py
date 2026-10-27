# SPDX-License-Identifier: MIT
"""CI-9.6 (ola 34): op-amp ideal y real (§10.4, §10.5).

Oráculos:

- **sympy**: las ecuaciones nodales de cada montaje escritas aquí con el
  op-amp de ganancia finita `A` simbólica. Su límite `A → ∞` tiene que ser la
  fórmula ideal del dominio y su valor en `A = A0` la salida que el dominio
  obtiene del MNA de producción (exacta, racional). No comparte netlist ni
  solucionador con el dominio.
- **los ejemplos del spec** (CI-AN-16, 18, 21 y 22).
- **ngspice** (`test_circuits_ci9_6_ngspice.py`, ``external``) para el
  op-amp real: el corte de −3 dB, la impedancia de salida y el error de
  continua con `Vos`, `IB+` e `IB−` como fuentes.
"""

from __future__ import annotations

from decimal import Decimal
from fractions import Fraction

import pytest

from academic_core.domain.engineering.circuit import Circuit, Component
from academic_core.domain.engineering.circuits.contrato import EntradaInvalida
from academic_core.domain.engineering.circuits.opamp_lab import (
    MONTAJES,
    OPAMPS,
    analiza_opamp_real,
    realimentacion_estable,
    resuelve_opamp,
)
from academic_core.domain.engineering.units import Quantity, parse_unit

sympy = pytest.importorskip("sympy")
A = sympy.Symbol("A", positive=True)


def _r(x) -> sympy.Rational:
    return sympy.Rational(str(Fraction(x)))


# Ecuaciones nodales a mano, op-amp de ganancia A: Vo = A·(V+ − V−).
def _simbolico(montaje, r, e):
    R = {k: _r(v) for k, v in r.items()}
    E = {k: _r(v) for k, v in e.items()}
    if montaje == "inversor":
        vn, vo = sympy.symbols("vn vo")
        sol = sympy.solve([(E["Vin"] - vn) / R["R1"] + (vo - vn) / R["Rf"], vo + A * vn],
                          [vn, vo], dict=True)[0]
        return sol[vo]
    if montaje == "no_inversor":
        vn, vo = sympy.symbols("vn vo")
        sol = sympy.solve([-vn / R["R1"] + (vo - vn) / R["Rf"], vo - A * (E["Vin"] - vn)],
                          [vn, vo], dict=True)[0]
        return sol[vo]
    if montaje == "seguidor":
        vo = sympy.Symbol("vo")
        return sympy.solve(vo - A * (E["Vin"] - vo), vo)[0]
    if montaje == "sumador":
        vn, vo = sympy.symbols("vn vo")
        kcl = (vo - vn) / R["Rf"] + sum((E[f"V{k}"] - vn) / R[f"R{k}"]
                                         for k in range(1, 10) if f"V{k}" in E)
        sol = sympy.solve([kcl, vo + A * vn], [vn, vo], dict=True)[0]
        return sol[vo]
    if montaje == "diferencial":
        vn, vo = sympy.symbols("vn vo")
        vp = E["V2"] * R["R4"] / (R["R3"] + R["R4"])
        sol = sympy.solve([(E["V1"] - vn) / R["R1"] + (vo - vn) / R["R2"],
                           vo - A * (vp - vn)], [vn, vo], dict=True)[0]
        return sol[vo]
    if montaje == "instrumentacion":
        na, nb, oa, ob, n, p, vo = sympy.symbols("na nb oa ob n p vo")
        eqs = [
            oa - A * (E["V1"] - na), ob - A * (E["V2"] - nb),
            (oa - na) / R["R"] + (nb - na) / R["Rg"],
            (ob - nb) / R["R"] + (na - nb) / R["Rg"],
            (oa - n) / R["R3"] + (vo - n) / R["R4"],
            (ob - p) / R["R3"] - p / R["R4"],
            vo - A * (p - n),
        ]
        return sympy.solve(eqs, [na, nb, oa, ob, n, p, vo], dict=True)[0][vo]
    if montaje == "conversor_iv":
        vn, vo = sympy.symbols("vn vo")
        sol = sympy.solve([E["Iin"] + (vo - vn) / R["R"], vo + A * vn], [vn, vo], dict=True)[0]
        return sol[vo]
    if montaje == "howland":
        vn, vp, vo = sympy.symbols("vn vp vo")
        eqs = [-vn / R["R1"] + (vo - vn) / R["R2"],
               (E["Vin"] - vp) / R["R3"] + (vo - vp) / R["R4"] - vp / R["RL"],
               vo - A * (vp - vn)]
        sol = sympy.solve(eqs, [vn, vp, vo], dict=True)[0]
        return sol[vp] / R["RL"]
    if montaje == "amplificador_corriente":
        vn, vx, vo = sympy.symbols("vn vx vo")
        eqs = [E["Iin"] + (vx - vn) / R["R2"],
               (vn - vx) / R["R2"] - vx / R["R1"] + (vo - vx) / R["RL"],
               vo + A * vn]
        sol = sympy.solve(eqs, [vn, vx, vo], dict=True)[0]
        return (sol[vo] - sol[vx]) / R["RL"]
    raise AssertionError(montaje)


CASOS = [
    ("inversor", {"R1": "10k", "Rf": "100k"}, {"Vin": "0.5 V"}),          # CI-AN-16: −10
    ("no_inversor", {"R1": "1k", "Rf": "9k"}, {"Vin": "0.3 V"}),
    ("seguidor", {}, {"Vin": "1.7 V"}),
    ("sumador", {"Rf": "10k", "R1": "10k", "R2": "5k", "R3": "20k"},
     {"V1": "1 V", "V2": "0.5 V", "V3": "-2 V"}),
    ("diferencial", {"R1": "10k", "R2": "20k", "R3": "10k", "R4": "20k"},
     {"V1": "1 V", "V2": "1.5 V"}),
    ("diferencial", {"R1": "10k", "R2": "22k", "R3": "10k", "R4": "20k"},
     {"V1": "1 V", "V2": "1 V"}),                                       # desapareado: Vc no se anula
    ("instrumentacion", {"R": "25k", "Rg": "1k", "R3": "10k", "R4": "10k"},
     {"V1": "1 V", "V2": "1.01 V"}),                                    # CI-AN-18: G = 51
    ("conversor_iv", {"R": "1M"}, {"Iin": "1 uA"}),
    ("howland", {"R1": "10k", "R2": "10k", "R3": "10k", "R4": "10k", "RL": "1k"},
     {"Vin": "1 V"}),
    ("howland", {"R1": "10k", "R2": "12k", "R3": "10k", "R4": "10k", "RL": "1k"},
     {"Vin": "1 V"}),                                                   # no equilibrada
    ("amplificador_corriente", {"R1": "1k", "R2": "9k", "RL": "100"}, {"Iin": "1 mA"}),
]


@pytest.mark.parametrize("montaje,r,e", CASOS)
def test_montaje_contra_sympy(montaje, r, e):
    s = resuelve_opamp(montaje, r, e, a0="1e5")
    fallos = [(t, d) for t, ok, d in s.verificacion if not ok]
    assert not fallos, fallos
    from academic_core.domain.engineering.circuits.calculadoras import _base, _mag
    rr = {k: Fraction(_base(_mag(v, "ohm", k))) for k, v in r.items()}
    ee = {k: Fraction(_base(_mag(v, "A" if k.startswith("I") else "V", k))) for k, v in e.items()}
    h = _simbolico(montaje, rr, ee)
    ideal = sympy.limit(h, A, sympy.oo)
    assert sympy.Rational(s.vo.numerator, s.vo.denominator) == ideal
    # El MNA de producción resuelve en racionales y entrega Decimal (28 cifras).
    for obtenido, a in ((s.vo_a0, 100000), (s.vo_mna, 10 ** 6)):
        esperado = h.subs(A, a)
        got = sympy.Rational(obtenido.numerator, obtenido.denominator)
        assert abs(got - esperado) <= abs(esperado) * sympy.Rational(1, 10 ** 25) + sympy.Rational(1, 10 ** 40)


def test_ejemplos_del_spec():
    assert resuelve_opamp("inversor", {"R1": "10k", "Rf": "100k"}, {"Vin": "1 V"}).ganancia == -10
    assert resuelve_opamp("instrumentacion", {"R": "25k", "Rg": "1k", "R3": "10k", "R4": "10k"},
                          {"V1": "0 V", "V2": "0.01 V"}).ganancia == 51
    real = analiza_opamp_real("no_inversor", "1k", "99k",
                              opamp={**OPAMPS["741"], "gbw": "1e6", "sr": "0.5e6"},
                              vp="10 V")
    assert real.fh == Decimal("1e4")                                        # CI-AN-21
    assert round(real.f_plena_potencia) == 7958                             # CI-AN-22: 7,96 kHz


def test_saturacion_y_la_hipotesis_de_zona_lineal():
    s = resuelve_opamp("inversor", {"R1": "10k", "Rf": "100k"}, {"Vin": "2 V"}, vsat="13 V")
    assert s.saturado and s.vo == -20 and s.vo_final == -13
    assert any(not ok and "zona lineal" in t for t, ok, _d in s.verificacion)
    dentro = resuelve_opamp("inversor", {"R1": "10k", "Rf": "100k"}, {"Vin": "1 V"}, vsat="13 V")
    assert not dentro.saturado and dentro.vo_final == -10


def _q(v, u):
    return Quantity(Decimal(v), parse_unit(u))


def test_la_realimentacion_positiva_se_detecta():
    """Las entradas cambiadas (Schmitt sin histéresis útil) dan un polo a la derecha."""
    negativa = Circuit("neg")
    negativa.add(Component("V1", "V", _q("1", "V"), {"+": "i", "-": "0"}))
    negativa.add(Component("R1", "R", _q("10000", "ohm"), {"1": "i", "2": "n"}))
    negativa.add(Component("R2", "R", _q("100000", "ohm"), {"1": "n", "2": "o"}))
    negativa.add(Component("O1", "O", None, {"+": "0", "-": "n", "o": "o"}))
    positiva = Circuit("pos")
    positiva.add(Component("V1", "V", _q("1", "V"), {"+": "i", "-": "0"}))
    positiva.add(Component("R1", "R", _q("10000", "ohm"), {"1": "i", "2": "n"}))
    positiva.add(Component("R2", "R", _q("100000", "ohm"), {"1": "n", "2": "o"}))
    positiva.add(Component("O1", "O", None, {"+": "n", "-": "0", "o": "o"}))
    ok_n, re_n = realimentacion_estable(negativa)
    ok_p, re_p = realimentacion_estable(positiva)
    assert ok_n and re_n < 0
    assert not ok_p and re_p > 0


def test_error_de_ganancia_con_a0_contra_la_formula():
    for montaje, r in (("inversor", {"R1": "1k", "Rf": "99k"}),
                       ("no_inversor", {"R1": "1k", "Rf": "99k"})):
        s = resuelve_opamp(montaje, r, {"Vin": "1 mV"}, a0="2e5")
        assert s.error_predicho == Fraction(-100, 200100)
        assert abs(s.error_a0 - s.error_predicho) <= abs(s.error_predicho) * Fraction(1, 10 ** 20)


def test_entradas_invalidas():
    with pytest.raises(EntradaInvalida):
        resuelve_opamp("comparador", {}, {})
    with pytest.raises(EntradaInvalida):
        resuelve_opamp("inversor", {"R1": "10k"}, {"Vin": "1"})
    with pytest.raises(EntradaInvalida):
        resuelve_opamp("inversor", {"R1": "-10k", "Rf": "1k"}, {"Vin": "1"})
    with pytest.raises(EntradaInvalida):
        resuelve_opamp("sumador", {"Rf": "1k", "R1": "1k"}, {"V1": "1", "V2": "1"})
    with pytest.raises(EntradaInvalida):
        resuelve_opamp("inversor", {"R1": "1k", "Rf": "1k"}, {"Vin": "1"}, a0="1")
    with pytest.raises(EntradaInvalida):
        analiza_opamp_real("diferencial")
    with pytest.raises(EntradaInvalida):
        analiza_opamp_real(opamp="NE5532")
    with pytest.raises(EntradaInvalida):
        analiza_opamp_real(opamp={"a0": "1e5"})


def test_todos_los_montajes_del_spec_tienen_caso():
    assert {m for m, _r, _e in CASOS} == set(MONTAJES)


# ---------------------------------------------------------------------------
# Op-amp real: balance de errores contra un cálculo escrito aquí
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("nombre", sorted(OPAMPS))
@pytest.mark.parametrize("montaje", ["inversor", "no_inversor"])
def test_balance_de_errores_contra_superposicion(nombre, montaje):
    """Superposición con sympy: cada fuente de error sola en el circuito."""
    d = OPAMPS[nombre]
    r1, rf, rm = 1000, 99000, Fraction(1000 * 99000, 100000)
    a = analiza_opamp_real(montaje, "1k", "99k", opamp=nombre, r_mas="comp",
                           vc="1 V", dvs="0.5 V")
    assert all(ok for _t, ok, _d in a.verificacion), a.verificacion
    vos, ib, ios = (sympy.Rational(d[k]) for k in ("vos", "ib", "ios"))
    ibm, ibmenos = ib + ios / 2, ib - ios / 2
    vn, vo = sympy.symbols("vn vo")

    def salida(v_offset, i_mas, i_menos):
        # Op-amp ideal con Vos en serie con V+ y las corrientes de entrada como
        # fuentes que salen de cada nudo; V+ = −i_mas·R+ + Vos.
        vp = -i_mas * rm + v_offset
        sol = sympy.solve([-(vn) / r1 + (vo - vn) / rf - i_menos, vn - vp], [vn, vo], dict=True)[0]
        return sol[vo]
    gr = 1 + sympy.Rational(rf, r1)
    cmrr = 10 ** (sympy.Rational(d["cmrr_db"]) / 20)
    psrr = 10 ** (sympy.Rational(d["psrr_db"]) / 20)
    esperadas = [salida(vos, 0, 0), salida(0, 0, ibmenos), salida(0, ibm, 0),
                 gr / cmrr, gr * sympy.Rational(1, 2) / psrr]
    for (_nombre, valor), esperado in zip(a.contribuciones, esperadas):
        assert abs(Decimal(str(sympy.N(esperado, 40))) - valor) <= Decimal("1e-30") + abs(valor) * Decimal("1e-25")
    peor = sum(abs(sympy.N(x, 40)) for x in esperadas)
    assert abs(Decimal(str(peor)) - a.error_peor) <= abs(a.error_peor) * Decimal("1e-25")
    # Con R+ = R1∥Rf el término de IB se reduce a Ios·Rf.
    assert abs(salida(0, ibm, ibmenos) - (-ios * rf)) < sympy.Rational(1, 10 ** 30)
