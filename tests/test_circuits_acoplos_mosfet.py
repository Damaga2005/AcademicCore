# SPDX-License-Identifier: MIT
"""L4 (2026-11-09): un MOSFET con bobinas acopladas en DC y en alterna (pequeña señal).

Hasta ahora solo el BJT con acoplos tenía prueba; el MOSFET va por el mismo camino
(equivalente por modos + Newton de CI-9 + pequeña señal) y no se había probado.

Red: V1 = 12 V (vdd), L1 = 1 mH de vdd a d, NMOS (Kp = 2 mA/V², Vto = 1 V, λ = 0,
γ = 0) con la puerta a V2 = 3 V (+ 1 mV de alterna) y fuente y sustrato a masa;
secundario L2 = 10 mH de o a masa con R2 = 1 kΩ; M = 2 mH.

Oráculo **a mano** (no usa el motor):

* DC: L1 es un corto, v_d = 12 V ≥ V_ov = 2 V (saturación) e I_D = Kp/2·V_ov² = 4 mA;
* AC: g_m = Kp·V_ov = 4 mS e i_d = g_m·v_g entra por el drenador, así que
  i1 = g_m·v_g; el secundario: −R·i2 = jωL2·i2 + jωM·i1 → i2 = −jωM·i1/(R + jωL2),
  v_o = −R·i2 y v_d = −(jωL1·i1 + jωM·i2) (vdd es masa en alterna).

No cubre: JFET con acoplos (mismo camino, sin probar); el transitorio del MOSFET
con acoplos (el del BJT sí está, en `test_circuits_acoplos_transistores.py`).
"""

from __future__ import annotations

from decimal import Decimal as D
from fractions import Fraction as F

import pytest

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits import acoplos as A
from academic_core.domain.circuits.units import Quantity, Unit, parse_quantity as q

mp = pytest.importorskip("mpmath")

KP_DIM, LAM_DIM, DIMLESS = (-2, -4, 6, 3, 0, 0, 0), (-1, -2, 3, 1, 0, 0, 0), (0,) * 7
MUT = [("L1", "L2", F(2, 1000))]


def red(ac=None):
    c = Circuit("mk")
    c.add(Component("V1", "V", q("12 V"), {"+": "vdd", "-": "0"}))
    c.add(Component("V2", "V", q("3 V"), {"+": "g", "-": "0"}, ac or {}))
    c.add(Component("M1", "M", None, {"D": "d", "G": "g", "S": "0", "B": "0"}, {
        "polarity": "NMOS", "Kp": Quantity(D("0.002"), Unit("A/V2", "A", "", KP_DIM, D(1))),
        "Vto": q("1 V"), "Lambda": Quantity(D(0), Unit("1/V", "V", "", LAM_DIM, D(1))),
        "Phi": q("0.6 V"), "Gamma": Quantity(D(0), Unit("1", "1", "", DIMLESS, D(1)))}))
    c.add(Component("L1", "L", q("1 mH"), {"1": "vdd", "2": "d"}))
    c.add(Component("L2", "L", q("10 mH"), {"1": "o", "2": "0"}))
    c.add(Component("R2", "R", q("1 kohm"), {"1": "o", "2": "0"}))
    return c


def test_mosfet_con_acoplo_en_dc_a_mano():
    dc = A.solve_dc_acoplada(red(), MUT)
    assert dc.tension("d") == 12 and dc.tension("o") == 0
    i1 = dc.corriente("L1")
    assert abs(D(str(i1)) - D("0.004")) < D("1e-14"), i1      # Newton de CI-9: ~10⁻¹⁶ relativo


@pytest.mark.parametrize("w", [F(1000), F(100000), F(3, 7)])
def test_mosfet_con_acoplo_en_alterna_a_mano(w):
    with mp.workdps(40):
        om, j = mp.mpf(w.numerator) / w.denominator, mp.mpc(0, 1)
        l1, l2, m, r = mp.mpf("1e-3"), mp.mpf("1e-2"), mp.mpf("2e-3"), mp.mpf(1000)
        vg = mp.mpf("0.001")
        i1 = mp.mpf("0.004") * vg
        i2 = -j * om * m * i1 / (r + j * om * l2)
        esperado = {"o": -r * i2, "d": -(j * om * l1 * i1 + j * om * m * i2), "g": vg}
        o = A.solve_rps_acoplada(red({"ac_mag": q("1 mV")}), w, MUT)
        for nudo, ref in esperado.items():
            z = o.tensiones[nudo]
            got = mp.mpc(str(z.re), str(z.im))
            assert abs(got - ref) < mp.mpf("1e-14") * max(abs(ref), mp.mpf("1e-30")), (nudo, got, ref)
        z = o.corrientes["L2"]
        assert abs(mp.mpc(str(z.re), str(z.im)) - i2) < mp.mpf("1e-14") * abs(i2)
        assert not o.exacto
