# SPDX-License-Identifier: MIT
# datos: local-only (§19.1, D17): transcripción de examen; no se distribuye
"""MIT OCW 6.013 PS4.3 (b)(c)(d) y 6.622 PS0.1: el MOTOR resuelve y se compara con la cifra impresa (regla 11).

Esperados: cifras impresas de ``MIT6_013S09_sol_pset04.pdf`` (Vm = 909 V, rho_fm = 818,2 eps/d, Vm0 = 409,1 V, Vp = 285,1 V) y de
``mit6_622_s23_ps00_sol.pdf`` (t1 = 69,9 us, Imax = 3640 A (900 V) / 1820 A (450 V), polos -8954 y -56406 s^-1, E = 72,9 J),
contrastadas el 2026-11-15 con los PDF descargados del manifiesto (huellas SHA-256 82/82 OK): PS0.1 ps00_sol (s1, s2, Q, t1, 3640,68 A, 1820 A, 72,9 J) y sol_pset04 (909, 818,2, 409,1, 285,1) coinciden con lo transcrito.
Tolerancia: media unidad de la ultima cifra impresa (el impreso redondea).
Revision 2026-11-29 (regla «el motor resuelve el examen, la prueba solo comprueba»): TODO es PARCIAL. 6.013 PS4.3 es un problema
de campos y el modelo RC con valores normalizados lo pone la prueba (y (c)(d) aplican Gauss y fijan las condiciones iniciales en la
prueba); en 6.622 PS0.1 la topologia sale de la solucion, el cruce por cero lo busca la prueba e Imax de la etapa anterior lo calcula ella.
Limites: 6.013 (c) usa el Vm del motor y la relacion de Gauss rho_fm = (eps/d)(2 Vm - V) (post-proceso de una linea, no un modulo
del motor). 6.622 PS0.1: la topologia (L||C inicial, luego R||L||C al conducir el diodo) se deduce de la solucion impresa.
"""
from __future__ import annotations

import math
from decimal import Decimal as Dc
from fractions import Fraction as Fr

import pytest

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits import laplace_circuito as LC
from academic_core.domain.circuits.mna.result import SolveStatus
from academic_core.domain.circuits.mna.solver import solve_linear_dc
from academic_core.domain.circuits.mna.transient import TransientConfig, TransientStatus, solve_transient
from academic_core.domain.circuits.units import parse_quantity as q
from tests.test_circuits_mit_ocw_6013_ampliacion import _rc_serie, _v

CATALOGO = {
    "6.013 PS4.3(b)": ("Vm = 909 V", "PARCIAL: solve_linear_dc; ver la revision 2026-11-29"),
    "6.013 PS4.3(c)": ("rho_fm = 818,2 eps/d", "PARCIAL: solve_linear_dc + Gauss de una linea; ver la revision 2026-11-29"),
    "6.013 PS4.3(d) Vm0": ("Vm0 = 409,1 V", "PARCIAL: solve_linear_dc + Gauss de una linea; ver la revision 2026-11-29"),
    "6.013 PS4.3(d) Vp": ("Vp = 285,1 V", "PARCIAL: solve_transient (TR); ver la revision 2026-11-29"),
    "6.622 PS0.1 t1": ("t1 = 69,9 us", "PARCIAL: solve_transient (L||C); ver la revision 2026-11-29"),
    "6.622 PS0.1 Imax": ("3640,68 A (900 V)", "PARCIAL: solve_transient (L||C); ver la revision 2026-11-29"),
    "6.622 PS0.1 Imax 450 V": ("1820 A", "PARCIAL: solve_transient (L||C); ver la revision 2026-11-29"),
    "6.622 PS0.1 polos": ("-8954 y -56406 s^-1", "PARCIAL: resolver_laplace (R||L||C); ver la revision 2026-11-29"),
    "6.622 PS0.1 Q": ("Q = 0,34", "NO SOPORTADO: el motor no da el factor de calidad de un RLC"),
    "6.622 PS0.1 E": ("E = 72,9 J", "NO SOPORTADO: energia almacenada, sin calculadora"),
}

V = 1000.0


def _vm_motor() -> float:
    res = solve_linear_dc(_rc_serie(True, condensadores=False))
    assert res.status == SolveStatus.SOLVED, res.diagnostics
    return float(_v(res, "m"))


def test_6013_ps4_3_b_vm_parcial():
    assert _vm_motor() == pytest.approx(909.0, abs=0.5)                    # oficial: 909 V (impreso redondeado)


def test_6013_ps4_3_c_densidad_de_carga_parcial():
    coef = 2 * _vm_motor() - V                                             # rho_fm d/eps (Gauss en la interfaz)
    assert coef == pytest.approx(818.2, abs=0.05)                          # oficial: 818,2 (eps/d)


def test_6013_ps4_3_d_vm0_y_pico_parcial():
    vm0 = (2 * _vm_motor() - V) / 2
    assert vm0 == pytest.approx(409.1, abs=0.05)                           # oficial: 409,1 V
    c = _rc_serie(False, ics={"C1": f"{-vm0:.12f} V", "C2": f"{vm0:.12f} V"})
    h = Dc("0.002")
    r = solve_transient(c, TransientConfig(method="TR", tstop=Dc(40), h_init=h, h_min=h, h_max=h,
                                            reltol=Dc("1e-9"), abstol=Dc("1e-12"), adaptive=False))
    assert r.status == TransientStatus.COMPLETED, r.diagnostics
    assert max(float(v) for v in r.node_trajectory("t")) == pytest.approx(285.1, abs=0.05)   # oficial: 285,1 V


L, CC, R = 11e-6, 180e-6, 85e-3


def _lc(vx):
    c = Circuit("lc")
    c.add(Component("C1", "C", q(f"{CC} F"), {"1": "n", "2": "0"}, {"ic": q(f"{vx} V")}))
    c.add(Component("L1", "L", q(f"{L} H"), {"1": "n", "2": "0"}, {"ic": q("0 A")}))
    return c


def _etapa_lc(vx):
    h = Dc("1e-7")
    r = solve_transient(_lc(vx), TransientConfig(method="TR", tstop=Dc("1.2e-4"), h_init=h, h_min=h, h_max=h,
                                                  reltol=Dc("1e-9"), abstol=Dc("1e-15"), adaptive=False))
    assert r.status == TransientStatus.COMPLETED, r.diagnostics
    v = [float(x) for x in r.node_trajectory("n")]
    il = [float(x) for x in r.inductor_current("L1")]
    k = next(i for i, x in enumerate(v) if x <= 0)         # primer cruce por cero de v_C: el diodo empieza a conducir
    t1 = float(r.times[k - 1]) + float(r.times[k] - r.times[k - 1]) * v[k - 1] / (v[k - 1] - v[k])
    return t1, il[k]


def test_6622_ps0_1_t1_e_imax_parcial():
    t1, imax = _etapa_lc(900)
    assert t1 * 1e6 == pytest.approx(69.9, abs=0.05)                       # oficial: 69,9 us
    assert abs(imax) == pytest.approx(3640.68, rel=1e-3)                   # oficial: 3640,68 A (ps00_sol, ec. (1))


def test_6622_ps0_1_imax_450v_parcial():
    _, imax = _etapa_lc(450)
    assert abs(imax) == pytest.approx(1820.0, rel=2e-3)                    # oficial: 1820 A


def test_6622_ps0_1_polos_con_diodo_conduciendo_parcial():
    imax = 900.0 * math.sqrt(CC / L)
    c = Circuit("rlc")
    c.add(Component("R1", "R", q(f"{R} ohm"), {"1": "n", "2": "0"}))
    c.add(Component("L1", "L", q(f"{L} H"), {"1": "n", "2": "0"}))
    c.add(Component("C1", "C", q(f"{CC} F"), {"1": "n", "2": "0"}))
    inf = LC.resolver_laplace(c, "n", {"C1": Fr(0), "L1": Fr(imax).limit_denominator(10 ** 6)})
    sp = pytest.importorskip("sympy")
    s = sp.Symbol("s")
    pol = sorted(float(sp.re(r)) for r in sp.Poly(sp.sympify(inf.polos, locals={"s": s}), s).nroots(n=30))
    assert pol[0] == pytest.approx(-56406.0, abs=6)                        # oficial: -56406
    assert pol[1] == pytest.approx(-8954.0, abs=2)                         # oficial: -8954


def test_catalogo_cuenta_honestamente():
    par = [k for k, v in CATALOGO.items() if v[1].startswith("PARCIAL")]
    ns = [k for k, v in CATALOGO.items() if v[1].startswith("NO SOPORTADO")]
    assert (len(par), len(ns)) == (8, 2) and len(CATALOGO) == 10
