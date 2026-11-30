# SPDX-License-Identifier: MIT
# datos: local-only (§19.1, D17): transcripción de examen; no se distribuye
"""MIT OCW 6.013 PS4.3 (b)(c)(d) y 6.622 PS0.1: el MOTOR resuelve y se compara con la cifra impresa (regla 11).

Esperados: cifras impresas de ``MIT6_013S09_sol_pset04.pdf`` (Vm = 909 V, rho_fm = 818,2 eps/d, Vm0 = 409,1 V, Vp = 285,1 V) y de
``mit6_622_s23_ps00_sol.pdf`` (t1 = 69,9 us, Imax = 3640 A (900 V) / 1820 A (450 V), polos -8954 y -56406 s^-1, E = 72,9 J),
contrastadas el 2026-11-15 con los PDF descargados del manifiesto (huellas SHA-256 82/82 OK): PS0.1 ps00_sol (s1, s2, Q, t1, 3640,68 A, 1820 A, 72,9 J) y sol_pset04 (909, 818,2, 409,1, 285,1) coinciden con lo transcrito.
Tolerancia: media unidad de la ultima cifra impresa (el impreso redondea).
Revision 2026-11-30: 6.622 PS0.1 entero lo resuelve el MOTOR sobre el circuito de la figura (solve_con_diodos con el diodo
ideal, transitorio_metricas.extremo y balance_energia, calc_rlc); la prueba solo transcribe la figura y los datos.
Revision 2026-11-29 (regla «el motor resuelve el examen, la prueba solo comprueba»): TODO era PARCIAL. 6.013 PS4.3 es un problema
de campos y el modelo RC con valores normalizados lo pone la prueba (y (c)(d) aplican Gauss y fijan las condiciones iniciales en la
prueba); en 6.622 PS0.1 (hasta el 2026-11-30) la topologia salia de la solucion y el cruce por cero lo buscaba la prueba.
Limites: 6.013 (c) usa el Vm del motor y la relacion de Gauss rho_fm = (eps/d)(2 Vm - V) (post-proceso de una linea, no un modulo
del motor).
"""
from __future__ import annotations

import functools
import math
from decimal import Decimal as Dc
from fractions import Fraction as Fr

import pytest

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits import calc_potencia_conmutada as PC
from academic_core.domain.circuits.circuits import transitorio_metricas as TM
from academic_core.domain.circuits.circuits.tramos import ModeloDiodo
from academic_core.domain.circuits.circuits.transitorio import EstadoInicial, Tramo, solve_con_diodos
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
    "6.622 PS0.1 t1": ("t1 = 69,9 us", "motor: solve_con_diodos sobre la figura (instante en que D pasa a ON)"),
    "6.622 PS0.1 Imax": ("3640,68 A (900 V)", "motor: solve_con_diodos + transitorio_metricas.extremo"),
    "6.622 PS0.1 Imax 450 V": ("1820 A", "motor: solve_con_diodos + transitorio_metricas.extremo"),
    "6.622 PS0.1 polos": ("-8954 y -56406 s^-1", "motor: calc_rlc (paralelo)"),
    "6.622 PS0.1 Q": ("Q = 0,34", "motor: calc_rlc (paralelo)"),
    "6.622 PS0.1 E": ("E = 72,9 J", "motor: solve_con_diodos + transitorio_metricas.balance_energia"),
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


# ---- 6.622 PS0.1: el circuito de la figura 0.1 tal como esta dibujado (C, L y la rama D + R entre los mismos dos
# nudos; S cerrado desde t = 0; diodo ideal, enunciado (a)). El MOTOR simula las dos etapas (diodo OFF y ON), halla el
# instante de conmutacion, el pico de i_coil y el balance de energia; Q y los polos de la etapa con el diodo
# conduciendo salen de calc_rlc con R, L y C en paralelo (la conexion de la figura cuando D conduce).
_L, _C, _R = "11 uH", "180 uF", "85 mohm"
_DIODO = {"D1": ModeloDiodo("D1", "IDEAL", Fr(0), Fr(0))}


def _estimulador() -> Circuit:
    c = Circuit("ps0_1")
    c.add(Component("C1", "C", q(_C), {"1": "n", "2": "0"}))
    c.add(Component("L1", "L", q(_L), {"1": "n", "2": "0"}))
    c.add(Component("D1", "D", None, {"A": "0", "K": "m"}))
    c.add(Component("R1", "R", q(_R), {"1": "m", "2": "n"}))
    return c


@functools.lru_cache(maxsize=None)
def _ps0_1(vx: int):
    c = _estimulador()
    sol = solve_con_diodos([Tramo(c, Fr(0), None)], "L1", _DIODO,
                           EstadoInicial("valores", valores={"C1": Fr(vx), "L1": Fr(0)}))
    return c, sol


def test_6622_ps0_1_t1_motor():
    _, sol = _ps0_1(900)
    assert sol.tramos[1].estados == {"D1": "ON"}
    assert float(sol.tramos[1].t_ini) * 1e6 == pytest.approx(69.9, abs=0.05)          # oficial: t1 = 69,9 us


@pytest.mark.parametrize(("vx", "oficial", "tol"), [(900, 3640.68, 0.005), (450, 1820.0, 0.5)])
def test_6622_ps0_1_imax_motor(vx, oficial, tol):
    _, sol = _ps0_1(vx)
    pico = TM.extremo(sol, "abs")
    assert float(pico.valor) == pytest.approx(oficial, abs=tol)                        # oficial: 3640,68 A / 1820 A


def test_6622_ps0_1_energia_disipada_motor():
    c, sol = _ps0_1(900)
    bal = TM.balance_energia(c, sol, _DIODO)
    assert bal.solo_resistencias
    assert float(bal.disipada) == pytest.approx(72.9, abs=0.05)                        # oficial: E = 72,9 J


def test_6622_ps0_1_q_y_polos_motor():
    r = PC.calc_rlc(_R, _L, _C, "paralelo")
    assert r.sello.veredicto == "verificado"
    assert float(r.valor["Q"]) == pytest.approx(0.34, abs=0.005)                       # oficial: Q = 0,34
    assert r.valor["regimen"] == "sobreamortiguado"
    assert float(r.valor["s1"]) == pytest.approx(-8954, abs=0.5)                       # oficial: s1 = -8954
    assert float(r.valor["s2"]) == pytest.approx(-56406, abs=0.5)                      # oficial: s2 = -56406


def test_catalogo_cuenta_honestamente():
    par = [k for k, v in CATALOGO.items() if v[1].startswith("PARCIAL")]
    ns = [k for k, v in CATALOGO.items() if v[1].startswith("NO SOPORTADO")]
    motor = [k for k, v in CATALOGO.items() if v[1].startswith("motor")]
    assert (len(motor), len(par), len(ns)) == (6, 4, 0) and len(CATALOGO) == 10
