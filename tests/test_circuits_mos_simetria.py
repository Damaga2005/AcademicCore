# SPDX-License-Identifier: MIT
"""Regresión: simetría drenador-fuente del MOSFET de nivel 1 (``mna.mosfet``), hallada el 2026-11-29.

Con VDS < 0 el modelo usaba la rama de tríodo tal cual: con λ > 0 la corriente se anulaba en VDS = -1/λ (raíz espuria: un
inversor CMOS con λ = 0,1 daba la salida a 15 V con VDD = 5 V) y con VGD > Vth > VGS el transistor salía en corte aunque el
canal conduce desde el drenador. Ahora se evalúa intercambiado, como SPICE: ID(VGS, VDS, VSB) = -ID(VGD, -VDS, VDB).
Oráculo: la propia definición de simetría (independiente de la implementación de cada rama) y la derivada numérica del Jacobiano.
"""
from __future__ import annotations

from decimal import Decimal as D, localcontext

import pytest

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits.mos_componente import componente_mos
from academic_core.domain.circuits.mna import mosfet as M
from academic_core.domain.circuits.mna.nonlinear import solve_nonlinear_dc
from academic_core.domain.circuits.units import parse_quantity as q


def _p(pol="NMOS", lam="0.1", gamma="0"):
    return M.extract_mosfet_params(componente_mos("M1", "d", "g", "s", "b", polaridad=pol, vt="1 V", kp="1 mA/V2",
                                                  lam=lam, gamma=gamma))


@pytest.mark.parametrize("pol", ["NMOS", "PMOS"])
@pytest.mark.parametrize("vd,vg,vs,vb", [(0, 3, 1, 0), (-2, 1, 0, -3), (0.2, 2, 1, 0), (0, 4, 5, 0)])
def test_corriente_antisimetrica_al_intercambiar_drenador_y_fuente(pol, vd, vg, vs, vb):
    s = 1 if pol == "NMOS" else -1
    p = _p(pol, gamma="0.4")
    with localcontext() as ctx:
        ctx.prec = 40
        a = M.mos_terminal_currents(*(D(s * x) for x in (vd, vg, vs, vb)), p, ctx)[0]
        b = M.mos_terminal_currents(*(D(s * x) for x in (vs, vg, vd, vb)), p, ctx)[0]
        assert a != 0 and abs(ctx.add(a, b)) <= D("1e-35")


def test_no_hay_raiz_espuria_en_vds_menos_uno_entre_lambda():
    p = _p()
    with localcontext() as ctx:
        ctx.prec = 40
        i = M.mos_terminal_currents(D(-10), D(5), D(0), D(0), p, ctx)[0]   # VDS = -1/λ
    assert i < 0                                                            # antes: 0


def test_conduce_al_reves_con_la_puerta_por_encima_del_drenador():
    p = _p(lam="0")
    with localcontext() as ctx:
        ctx.prec = 40
        i = M.mos_terminal_currents(D(-2), D(0.5), D(0), D(-3), p, ctx)[0]  # VGS = 0,5 < Vth, VGD = 2,5 > Vth
    assert i < 0                                                            # antes: corte (0)


def test_jacobiano_coincide_con_la_derivada_numerica_en_inversa():
    p = _p(gamma="0.4")
    with localcontext() as ctx:
        ctx.prec = 50
        x = [D("-1.3"), D("2.1"), D("0.4"), D("-1")]
        j = M.mos_jacobian(*x, p, ctx)[0]
        h = D("1e-20")
        for k in range(4):
            xp, xm = list(x), list(x)
            xp[k] += h
            xm[k] -= h
            num = (M.mos_terminal_currents(*xp, p, ctx)[0] - M.mos_terminal_currents(*xm, p, ctx)[0]) / (2 * h)
            assert abs(num - j[k]) < D("1e-15"), (k, num, j[k])


def test_inversor_cmos_con_lambda_no_sube_por_encima_de_vdd():
    c = Circuit("inv")
    c.add(Component("V1", "V", q("5 V"), {"+": "vdd", "-": "0"}))
    c.add(Component("V2", "V", q("0 V"), {"+": "i", "-": "0"}))
    c.add(componente_mos("M1", "o", "i", "0", vt="0.5 V", kp="200 uA/V2", lam="0.1"))
    c.add(componente_mos("M2", "o", "i", "vdd", polaridad="PMOS", vt="-1 V", kp="370 uA/V2", lam="0.1"))
    c.add(Component("R9", "R", q("1 Gohm"), {"1": "o", "2": "0"}))
    r = solve_nonlinear_dc(c)
    assert r.status.name == "CONVERGED"
    vo = float(next(nv.voltage.value for nv in r.node_voltages if nv.node == "o"))
    assert 4.99 < vo <= 5.0                                                 # antes: 15 V
