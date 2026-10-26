# SPDX-License-Identifier: MIT
"""F8-H: el punto de trabajo DC ya no se certifica con 0 iteraciones.

Defecto: si el residuo inicial pasaba la prueba de bloques (KCL en
amperios contra ``ATOL + RTOL·max(1, max|x|)``, escala en voltios), el
solver devolvía CONVERGED sin dar ni un paso de Newton. En un nodo de alta
impedancia la cota en amperios equivale a voltios de error: con un
arranque en caliente 1 V desviado en un nodo de 1 GΩ salía 3,5 V en vez de
2,5 V, y un barrido con ``warm_start`` repetía el punto anterior. Ahora
siempre hay al menos un paso y el certificado residuo + paso se aplica.

Oráculos: divisor resistivo y ley de Ohm (V = I·R), escritos a mano.
Alcance: circuitos lineales con nodos de 1 GΩ; arranque frío, caliente y
barrido. No cubre dispositivos no lineales en esta regresión (el cambio
solo quita la salida temprana; sus pruebas propias siguen en F8-H/I/K).
"""

from __future__ import annotations

from decimal import Decimal as D

import pytest

from academic_core.domain.engineering.circuit import Circuit, Component
from academic_core.domain.engineering.mna.analysis import (
    GridSpec, ObservableSpec, ParamAddress, SweepConfig, SweepStatus,
    solve_dc_sweep,
)
from academic_core.domain.engineering.mna.nonlinear import (
    NonlinearStatus, solve_nonlinear_dc, solve_nonlinear_dc_state,
)
from academic_core.domain.engineering.units import parse_quantity as q


def _divisor_gohm() -> Circuit:
    c = Circuit("hz")
    c.add(Component("V1", "V", q("5 V"), {"+": "in", "-": "0"}))
    c.add(Component("R1", "R", q("1 Gohm"), {"1": "in", "2": "a"}))
    c.add(Component("R2", "R", q("1 Gohm"), {"1": "a", "2": "0"}))
    return c


def _v(res, net: str) -> D:
    return next(n.voltage.to_base() for n in res.node_voltages if n.node == net)


@pytest.mark.parametrize("desvio", ["0.001", "1", "-2"])
def test_arranque_en_caliente_desviado_converge_a_la_solucion(desvio):
    c = _divisor_gohm()
    frio, estado = solve_nonlinear_dc_state(c)
    assert frio.status is NonlinearStatus.CONVERGED
    assert abs(_v(frio, "a") - D("2.5")) < D("1e-30")
    x = list(estado.x)
    x[estado.problem.node_index["a"]] += D(desvio)
    caliente = solve_nonlinear_dc(c, x_init=tuple(x))
    assert caliente.status is NonlinearStatus.CONVERGED
    assert abs(_v(caliente, "a") - D("2.5")) < D("1e-30"), _v(caliente, "a")
    assert caliente.system_summary["iterations"] >= 1


def test_arranque_en_la_solucion_no_se_mueve():
    c = _divisor_gohm()
    _, estado = solve_nonlinear_dc_state(c)
    r = solve_nonlinear_dc(c, x_init=tuple(estado.x))
    assert r.status is NonlinearStatus.CONVERGED
    assert r.system_summary["iterations"] <= 1
    assert abs(_v(r, "a") - _v(solve_nonlinear_dc(c), "a")) < D("1e-40")


def test_solo_un_residuo_exactamente_cero_se_acepta_sin_paso():
    # circuito sin excitación: x = 0 resuelve F(x) = 0 exactamente
    c = Circuit("cero")
    c.add(Component("V1", "V", q("0 V"), {"+": "in", "-": "0"}))
    c.add(Component("R1", "R", q("1 kohm"), {"1": "in", "2": "a"}))
    c.add(Component("R2", "R", q("1 kohm"), {"1": "a", "2": "0"}))
    r = solve_nonlinear_dc(c)
    assert r.status is NonlinearStatus.CONVERGED
    assert r.system_summary["iterations"] == 0 and _v(r, "a") == 0
    assert any("exactly zero and Jacobian nonsingular" in d for d in r.diagnostics)
    # residuo pequeño pero no nulo (1 mV en el nodo de 1 GΩ ⇒ 2 pA): da paso
    d = _divisor_gohm()
    _, estado = solve_nonlinear_dc_state(d)
    x = list(estado.x)
    x[estado.problem.node_index["a"]] += D("0.001")
    w = solve_nonlinear_dc(d, x_init=tuple(x))
    assert w.system_summary["iterations"] >= 1
    assert not any("exactly zero" in s for s in w.diagnostics)


def test_barrido_en_caliente_de_una_corriente_en_un_nodo_de_1_gohm():
    # 0,1…0,5 nA sobre 1 GΩ: el salto de residuo KCL entre puntos (0,1 nA)
    # quedaba bajo la cota (~1 nA) y el barrido repetía el punto anterior
    c = Circuit("i-hz")
    c.add(Component("I1", "I", q("0.1 nA"), {"+": "a", "-": "0"}))
    c.add(Component("R1", "R", q("1 Gohm"), {"1": "a", "2": "0"}))
    r = solve_dc_sweep(c, SweepConfig(
        ParamAddress("I1", "value"),
        GridSpec.linear(D("1e-10"), D("5e-10"), D("1e-10")),
        (ObservableSpec("node_voltage", "a"),)))
    assert r.status is SweepStatus.COMPLETED
    assert [p.init_mode for p in r.points] == ["cold"] + ["warm"] * 4
    for p, esperado in zip(r.points, ("0.1", "0.2", "0.3", "0.4", "0.5")):
        assert abs(p.observables["node_voltage:a"] - D(esperado)) < D("1e-30"), (
            p.index, p.observables["node_voltage:a"])


def _lazo_de_fuentes_con_masa_virtual() -> Circuit:
    # V1 y V2 (0 V) en lazo con la masa virtual del op-amp: V(out) libre
    c = Circuit("singular")
    c.add(Component("V1", "V", q("0 V"), {"+": "in", "-": "0"}))
    c.add(Component("V2", "V", q("0 V"), {"+": "in", "-": "n"}))
    c.add(Component("R1", "R", q("10 kohm"), {"1": "n", "2": "out"}))
    c.add(Component("O1", "O", None, {"+": "0", "-": "n", "o": "out"}))
    return c


def test_residuo_cero_con_jacobiano_singular_no_es_solucion_unica():
    r = solve_nonlinear_dc(_lazo_de_fuentes_con_masa_virtual())
    assert r.status is NonlinearStatus.SINGULAR_JACOBIAN
    assert any("not unique" in d for d in r.diagnostics)


def test_con_allow_nonunique_se_acepta_y_queda_marcado():
    from academic_core.domain.engineering.mna.nonlinear import NON_UNIQUE_TAG
    r = solve_nonlinear_dc(_lazo_de_fuentes_con_masa_virtual(), allow_nonunique=True)
    assert r.status is NonlinearStatus.CONVERGED
    assert any(NON_UNIQUE_TAG in d for d in r.diagnostics)
    # sin la marca no: el divisor de 1 GΩ tiene solución única
    assert not any(NON_UNIQUE_TAG in d for d in solve_nonlinear_dc(
        _divisor_gohm(), allow_nonunique=True).diagnostics)


# -- suelo de redondeo ---------------------------------------------------------
# Defecto previo (ya en f80fa4b, antes de estos cambios): en un circuito
# lineal la 1.ª iteración da la solución exacta y deja el residuo en ~1e−49;
# la 2.ª no puede bajarlo estrictamente y la búsqueda lineal se agotaba
# («backtracking exhausted» ⇒ DIVERGED) sobre una solución. Los dos circuitos
# salieron de una búsqueda aleatoria (20 de 6000 fallaban). Oráculo: la
# solución exacta con Fraction, calculada a mano.

def _c691():
    from fractions import Fraction as F
    c = Circuit("c691")
    c.add(Component("V1", "V", q("3.3 V"), {"+": "a", "-": "0"}))
    c.add(Component("R1", "R", q("1 Mohm"), {"1": "b", "2": "a"}))
    c.add(Component("R2", "R", q("10 Mohm"), {"1": "0", "2": "b"}))
    c.add(Component("R3", "R", q("1 ohm"), {"1": "b", "2": "c"}))
    c.add(Component("R4", "R", q("10 Mohm"), {"1": "c", "2": "d"}))      # d sin corriente
    return c, {"a": F(33, 10), "b": F(3), "c": F(3), "d": F(3)}


def _c4():
    from fractions import Fraction as F
    c = Circuit("c4")
    c.add(Component("V1", "V", q("1 V"), {"+": "a", "-": "0"}))
    c.add(Component("R1", "R", q("1 Gohm"), {"1": "d", "2": "a"}))
    c.add(Component("R2", "R", q("1 Mohm"), {"1": "d", "2": "a"}))
    c.add(Component("R3", "R", q("100 kohm"), {"1": "0", "2": "c"}))
    c.add(Component("R4", "R", q("1 Gohm"), {"1": "d", "2": "a"}))
    c.add(Component("R5", "R", q("100 kohm"), {"1": "c", "2": "d"}))
    c.add(Component("R6", "R", q("1 ohm"), {"1": "c", "2": "b"}))
    g_ad = F(1, 10**9) + F(1, 10**6) + F(1, 10**9)
    d = F(200000) / (F(200000) + 1 / g_ad)
    return c, {"a": F(1), "d": d, "c": d / 2, "b": d / 2}


@pytest.mark.parametrize("fabrica", [_c691, _c4])
def test_divisor_lineal_que_se_atascaba_en_el_suelo_de_redondeo(fabrica):
    from fractions import Fraction as F
    c, exacto = fabrica()
    r = solve_nonlinear_dc(c)
    assert r.status is NonlinearStatus.CONVERGED, r.diagnostics[-2:]
    for nv in r.node_voltages:
        if nv.node in exacto:
            assert abs(F(str(nv.voltage.to_base())) - exacto[nv.node]) < F(1, 10**40), nv.node
