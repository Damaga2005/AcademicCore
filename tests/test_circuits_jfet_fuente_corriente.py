# SPDX-License-Identifier: MIT
"""`calc_jfet_fuente_corriente` (2026-12-10): fuente de corriente con JFET, rango de U_E.

Oráculos independientes de la fórmula de la calculadora:
- el OP no lineal del laboratorio (`solve_nonlinear_dc`, JFET cuadrático) sobre la red sin diodo:
  en U_E dentro del rango da la corriente de la calculadora, y justo por debajo de U_E,min da menos;
- la ecuación de autopolarización por sustitución;
- casos de límite (V_DS,max frente a potencia) y rechazos.
"""

from __future__ import annotations

from decimal import Decimal

import pytest

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits.calc_dispositivos_fisica import calc_jfet_fuente_corriente as F
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida
from academic_core.domain.circuits.mna.analysis import LAMBDA_DIM, _unit1
from academic_core.domain.circuits.mna.nonlinear import solve_nonlinear_dc
from academic_core.domain.circuits.units import Quantity, parse_unit

D = Decimal


def _op(ue, r, rs, idss, vp):
    """Red V–R–JFET(n)–RS con la puerta a masa (extremo de RS): corriente de drenador del motor."""
    q = lambda v, u: Quantity(D(v), parse_unit(u))  # noqa: E731
    c = Circuit("fuente")
    c.add(Component("V1", "V", q(ue, "V"), {"+": "in", "-": "0"}))
    c.add(Component("R1", "R", q(r, "ohm"), {"1": "in", "2": "d"}))
    c.add(Component("J1", "J", None, {"D": "d", "G": "0", "S": "s"},
                    {"polarity": "NCHAN", "Idss": q(idss, "A"), "Vp": q(vp, "V"),
                     "Lambda": Quantity(D(0), _unit1(LAMBDA_DIM))}))
    c.add(Component("R2", "R", q(rs, "ohm"), {"1": "s", "2": "0"}))
    sol = solve_nonlinear_dc(c)
    assert sol.status.name == "CONVERGED"
    return next(b.current.to_base() for b in sol.branch_currents if b.ref == "J1:D")


@pytest.mark.parametrize("idss, vp, r, rs", [("0.010", "4", "1000", "200"), ("0.003", "2.4", "4700", "470"),
                                              ("0.016", "3.7", "1200", "1e-9")])
def test_corriente_y_umin_contra_el_op_no_lineal(idss, vp, r, rs):
    res = F(f"{idss} A", f"{vp} V", f"{r} ohm", rs=f"{rs} ohm")
    assert res.sello.veredicto == "verificado"
    i, umin = res.valor["I"], res.valor["UE_min"]
    # dentro del rango (U_E,min + 5 V) el motor da la misma corriente
    assert abs(_op(umin + 5, r, rs, idss, vp) / i - 1) < D("1e-8")
    # por debajo de U_E,min (óhmica) la corriente es menor
    assert _op(umin - D("0.5"), r, rs, idss, vp) < i * (1 - D("1e-4"))
    # autopolarización por sustitución
    assert abs(D(idss) * (1 - i * D(rs) / D(vp)) ** 2 / i - 1) < D("1e-25")  # Decimal del test: 28 cifras


def test_sin_limites_no_hay_umax_y_vdsmax_limita():
    r = F("16 mA", "3.7 V", "1.2 kohm")
    assert r.valor["UE_max"] is None and r.valor["limita"] is None
    r = F("16 mA", "3.7 V", "1.2 kohm", vds_max="23 V", p_max="1 W")   # 1 W/16 mA = 62,5 V > 23
    assert r.valor["limita"] == "V_DS,max"
    assert r.valor["UE_max"] == D("0.016") * 1200 + 23


def test_rechazos():
    with pytest.raises(EntradaInvalida):           # R disipa 0,3072 W > 0,25 W
        F("16 mA", "3.7 V", "1.2 kohm", p_r_max="250 mW")
    with pytest.raises(EntradaInvalida):           # diodo: 0,7·16 mA = 11,2 mW > 10 mW
        F("16 mA", "3.7 V", "1.2 kohm", vgamma="0.7 V", p_d_max="10 mW")
    with pytest.raises(EntradaInvalida):           # V_DS,lim = 2 V < V_DS,sat = 3,7 V
        F("16 mA", "3.7 V", "1.2 kohm", vds_max="2 V")
    with pytest.raises(EntradaInvalida):
        F("16 mA", "3.7 V", rf="1 ohm")            # R_f sin V_γ
    with pytest.raises(EntradaInvalida):
        F("0 A", "3.7 V")
    with pytest.raises(EntradaInvalida):
        F("16 mA", "3.7 V", p_max="-1 W")


def test_vp_con_signo_se_toma_en_magnitud():
    a, b = F("16 mA", "3.7 V", "1 kohm", rs="100 ohm"), F("16 mA", "-3.7 V", "1 kohm", rs="100 ohm")
    assert a.valor["UE_min"] == b.valor["UE_min"]
