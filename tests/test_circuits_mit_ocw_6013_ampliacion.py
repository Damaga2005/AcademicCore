# SPDX-License-Identifier: MIT
# datos: local-only (§19.1, D17): transcripción de examen; no se distribuye
"""MIT OCW 6.013 (primavera 2009): ampliacion con PS3, PS4-P3 y Quiz 1/2 (soluciones impresas).

Fuente: https://ocw.mit.edu/courses/6-013-electromagnetics-and-applications-spring-2009/ (CC BY-NC-SA 4.0).
PDF no versionados: ver docs/labs/CIRCUITS_OCW_FUENTES_MANIFIESTO.md (huellas SHA-256 y como bajarlos).

Revision uno a uno de los PDF «sin usar» de 6.013 (AGENTS.md: inventario antes de afirmar cobertura):
- sol_pset02: fasores y ondas planas, sin circuitos -> NO sirve (fuera del motor).
- sol_pset03: P3.1 (fuerza en condensador), P3.2 (Io: tension y fuerza), P3.4 (inductor con entrehierro) -> probados
  contra derivadas simbolicas (sympy) y aritmetica; P3.3 (radio ciclotron) -> aritmetica; electromecanica, no motor MNA.
- sol_pset04: P3 (condensador con perdidas = dos pares RC en serie) -> probado con el MOTOR MNA (DC y transitorio).
  P1/P2/P4/P5/P6 (iman, reluctancia, transistor, presion de radiacion, Laplace): no probados (campos o figuras).
- sol_pset05 (polarizacion/Brewster), sol_pset09 (reflexion/refraccion de ondas), sol_pset11 (antenas), sol_pset12 (laser/
  acustica): ondas y optica, sin circuito -> NO sirven; solo se comprobo con grep que no hay circuitos.
- sol_quiz01: P4 (inductor toroidal con nucleo parcial) probado; P1-P3 son ondas/fuerzas: no probados.
- sol_quiz02: P2 (linea con perdidas/ganancia) y P3 (ondas TM) probados con aritmetica; P1 (respuesta al escalon, lee la
  figura del enunciado) no probado; P4 ya estaba en test_circuits_mit_ocw_6013.py.
Limites: los datos salen del enunciado y de la solucion impresa; estos tests prueban que los numeros impresos son coherentes
con oraculos independientes, no que el motor cubra electromecanica ni optica.
"""

from __future__ import annotations

import cmath
import math
from decimal import Decimal as D

import mpmath as mp
import pytest
import sympy as sp

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.control.errors import ControlError
from academic_core.domain.circuits.mna.result import SolveStatus
from academic_core.domain.circuits.mna.solver import solve_linear_dc
from academic_core.domain.circuits.mna.transient import (
    TransientConfig, TransientStatus, solve_transient,
)
from academic_core.domain.circuits.rf import lines as L
from academic_core.domain.circuits.units import parse_quantity as q

INVENTARIO = {
    "PS2": "no sirve: fasores/ondas planas", "PS3.1(a)(b)": "probado (sympy)", "PS3.1(c)": "probado (aritmetica impresa)",
    "PS3.2": "probado (aritmetica)", "PS3.3": "probado (no relativista y relativista)", "PS3.4(a)-(c),(e)": "probado (sympy)",
    "PS4.3(a)(b)": "probado con el motor MNA", "PS4.3(c)": "probado (aritmetica)", "PS4.3(d)": "probado con transitorio MNA",
    "PS4 resto": "no probado", "PS5/PS9/PS11/PS12": "no sirven: ondas/optica/antenas/laser",
    "Quiz1 P4": "probado", "Quiz1 P1-P3": "no probado", "Quiz2 P2,P3": "probado", "Quiz2 P1": "no probado: figura",
}

MU0 = 4e-7 * math.pi
EPS0 = 8.854187817e-12


# --------------------------------------------------------------------------- #
# PS4 P3: condensador con perdidas = dos pares RC en serie, sigma_a = 10 sigma_b (Ra = 1, Rb = 10, Ca = Cb = 1)
# --------------------------------------------------------------------------- #

def _rc_serie(con_fuente: bool, ra="1 ohm", rb="10 ohm", ics=None, condensadores=True):
    c = Circuit("ps4p3")
    ics = ics or {}

    def add(ref, tipo, valor, pines):
        p = {"ic": q(ics[ref])} if ref in ics else {}
        c.add(Component(ref, tipo, q(valor), pines, p))
    if con_fuente:
        add("V1", "V", "1000 V", {"+": "t", "-": "0"})
    add("R1", "R", ra, {"1": "t", "2": "m"})
    add("R2", "R", rb, {"1": "m", "2": "0"})
    if condensadores:
        add("C1", "C", "1 F", {"1": "t", "2": "m"})
        add("C2", "C", "1 F", {"1": "m", "2": "0"})
    return c


def _v(res, nodo):
    return next(n.voltage for n in res.node_voltages if n.node == nodo).to_base()


def test_ps4_3_b_tension_en_el_punto_medio_en_continua():
    """Impreso: Vm = V Rb/(Ra+Rb) = 1000/1,1 = 909 V (en continua los condensadores son circuito abierto).
    El solver DC del motor NO admite C (falla cerrado: UNSUPPORTED); se resuelve el circuito equivalente sin C."""
    res = solve_linear_dc(_rc_serie(True, condensadores=False))
    assert res.status == SolveStatus.SOLVED, res.diagnostics
    assert abs(_v(res, "m") - D(10000) / D(11)) < D("1e-9")
    assert abs(float(_v(res, "m")) - 909.09) < 0.01          # impreso: ≈ 909 V


def test_ps4_3_b_el_solver_dc_rechaza_condensadores_fail_closed():
    res = solve_linear_dc(_rc_serie(True))
    assert res.status == SolveStatus.UNSUPPORTED


def test_ps4_3_b_regimen_permanente_del_transitorio_con_condensadores():
    """Misma Vm pero con los condensadores en el circuito: transitorio con fuente de 1000 V, tras 20 tau2 = 200 s (condiciones iniciales coherentes con la fuente: vC1 = 1000, vC2 = 0; solo se da el de C1: dar los dos formaria un lazo redundante de fuentes ideales y el motor falla cerrado)."""
    h = D("0.05")
    cfg = TransientConfig(method="TR", tstop=D(200), h_init=h, h_min=h, h_max=h,
                          reltol=D("1e-9"), abstol=D("1e-12"), adaptive=False)
    r = solve_transient(_rc_serie(True, ics={"C1": "1000 V"}), cfg)
    assert r.status == TransientStatus.COMPLETED, r.diagnostics
    assert abs(float(r.final_state()["m"]) - 10000 / 11) < 1e-3


def test_ps4_3_b_mutacion_invertir_las_conductividades_cambia_la_respuesta():
    """Contraejemplo: con Ra = 10 Rb (sigma_a y sigma_b intercambiadas) Vm = 1000/11 ≈ 90,9 V, no 909 V."""
    res = solve_linear_dc(_rc_serie(True, ra="10 ohm", rb="1 ohm", condensadores=False))
    assert abs(_v(res, "m") - D(1000) / D(11)) < D("1e-9")


def test_ps4_3_a_capacitancia_total_en_alta_frecuencia():
    """Impreso: Ctotal = Ca Cb/(Ca+Cb) = Ca/2 y a muy alta frecuencia el reparto de tension es 1/2. El motor (``solve_ac``) resuelve el divisor RC a 1e9 rad/s."""
    from academic_core.domain.circuits.ac.solver import solve_ac
    c = _rc_serie(False)
    c.add(Component("V1", "V", q("1 V"), {"+": "t", "-": "0"}))
    sol = solve_ac(c, f"{1e9 / (2 * math.pi):.12g} Hz")
    assert sol.status.name == "SOLVED", sol.diagnostics
    vm, vt = sol.voltage_of("m"), sol.voltage_of("t")
    assert abs(complex(float(vm.re), float(vm.im)) / complex(float(vt.re), float(vt.im)) - 0.5) < 1e-6   # Ca = Cb: 1/2


def test_ps4_3_c_densidades_superficiales_de_carga():
    """Impreso: rho_fm = (eps/d)(2 Vm - V) = 9000/11 (eps/d) ≈ 818,2 (eps/d) con Vm del divisor en continua (que resuelve el motor)."""
    vm = float(_v(solve_linear_dc(_rc_serie(True, condensadores=False)), "m"))
    coef = 2 * vm - 1000.0
    assert abs(coef - 9000 / 11) < 1e-9 and abs(coef - 818.2) < 0.05


def test_ps4_3_d_tension_inicial_y_pico_tras_cortocircuito_momentaneo():
    """Impreso: Vm0 = 409,1 V (= (2 Vm - V)/2, con Vm del motor) y pico 285,1 V (lo comprueba el motor en el transitorio de abajo)."""
    vm = float(_v(solve_linear_dc(_rc_serie(True, condensadores=False)), "m"))
    assert abs((2 * vm - 1000.0) / 2 - 409.1) < 0.05


@pytest.mark.parametrize("metodo", ["TR", "BDF2"])
def test_ps4_3_d_transitorio_con_el_motor_coincide_con_la_forma_cerrada(metodo):
    """El motor (MNA transitorio, sin fuente, condensadores con condicion inicial tras el cortocircuito) debe dar
    V1(t) = Vm0 (e^{-t/tau2} - e^{-t/tau1}) con tau1 = 1, tau2 = 10 y pico 0,6968 Vm0 en t* = tau1 ln(10) 10/9."""
    vm0 = D(9000) / D(22)
    c = _rc_serie(False, ics={"C1": f"{-vm0:.12f} V", "C2": f"{vm0:.12f} V"})
    h = D("0.002")
    cfg = TransientConfig(method=metodo, tstop=D(40), h_init=h, h_min=h, h_max=h,
                          reltol=D("1e-9"), abstol=D("1e-12"), adaptive=False)
    r = solve_transient(c, cfg)
    assert r.status == TransientStatus.COMPLETED, r.diagnostics
    tr = r.node_trajectory("t")
    cota = 5e-4 if metodo == "TR" else 5e-3          # BDF2 es menos preciso con paso fijo y h = 0,002
    for i in range(0, len(r.times), 997):
        t = float(r.times[i])
        ref = float(vm0) * (math.exp(-t / 10) - math.exp(-t))
        assert abs(float(tr[i]) - ref) < cota * float(vm0), (t, float(tr[i]), ref)
    pico = max(float(v) for v in tr)
    assert abs(pico - 285.1) < 0.1                                  # impreso: ≈ 285,1 V
    t_pico = float(r.times[[float(v) for v in tr].index(pico)])
    assert abs(t_pico - math.log(10) * 10 / 9) < 0.02              # t* = ln(10) tau1 tau2/(tau2 - tau1)


# --------------------------------------------------------------------------- #
# PS3: electromecanica con condensador e inductor
# --------------------------------------------------------------------------- #

# --------------------------------------------------------------------------- #
# Quiz 1 P4 y Quiz 2 P2, P3
# --------------------------------------------------------------------------- #

def test_quiz2_p2_el_motor_rechaza_alpha_negativo_falla_cerrado():
    """Limite documentado: `PropagationConstant` exige alpha >= 0 (solo lineas pasivas); una linea con ganancia no se modela."""
    with pytest.raises(ControlError):
        L.PropagationConstant(D("-0.314"), D("62.8"))

