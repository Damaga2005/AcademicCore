# SPDX-License-Identifier: MIT
"""Arranque de la trapezoidal (F8-L) coherente con KCL/KVL en t = 0+ (D12 bis).

Defecto encontrado (2026-11-22) al investigar los dos fallos del Pierce de
`test_circuits_ci9_ola37_osciladores_reales.py`: con D12 las corrientes de los C
CON condición inicial se tomaban «exactas» de la resolución en t = 0, donde un C
SIN condición inicial es un abierto; si ese C cierra un lazo con ellos, su
corriente real en t = 0+ no es cero y la sonda BE la daba, así que las corrientes
de arranque no cumplían KCL. La trapezoidal arrastra ese error: en el Pierce la
isla a–x–y (unida al resto solo por condensadores) quedaba con una carga ∝ h, una
continua en v(a) que sesgaba la tasa medida un 0,7 % con 100 pasos por ciclo.

Oráculos independientes del motor (identidades físicas, no su propio resultado):

* **carga de una isla capacitiva**: la suma de las cargas de los C que la unen al
  resto es 0 en t = 0 y la conserva cualquier integrador que cumpla KCL;
* **reparto de tensión entre dos bobinas en serie** (el dual: L sin condición
  inicial en un corte con una L que sí la tiene): con i_L1 = i_L2,
  v(m) = v(a)·L2/(L1 + L2) en todo instante.

Antes del arreglo el primer test daba una carga de 2,1·10⁻¹⁶ C relativa ~10⁻⁴ y el
segundo un reparto de v(m) equivocado en 0,56 V (comprobado revirtiendo el arreglo).
No cubre: la muestra de t = 0 de las tensiones de nudo, que es la del circuito
sustituto y no la de 0+ (no se arrastra); transformadores ideales ni líneas de transmisión en el lazo o el corte.
"""

from __future__ import annotations

from decimal import Decimal

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.mna.transient import (
    TransientConfig, TransientStatus, solve_transient,
)
from academic_core.domain.circuits.units import Quantity, parse_unit


def _c(circ, ref, tipo, valor, unidad, pins, ic=None):
    params = {} if ic is None else {"ic": Quantity(Decimal(ic), parse_unit("A" if tipo == "L" else "V"))}
    circ.add(Component(ref, tipo, Quantity(Decimal(valor), parse_unit(unidad)), pins, params))


def _tr(circ, h, pasos):
    h = Decimal(h)
    res = solve_transient(circ, TransientConfig("TR", h * pasos, h, h, h,
                                                Decimal("1e-6"), Decimal("1e-12"), False))
    assert res.status == TransientStatus.COMPLETED, res.diagnostics
    return res


def test_isla_capacitiva_conserva_su_carga():
    # Isla {a, x}: C1 a masa, C0 (C3) a b, Cs (C4) de x a b; la bobina queda dentro.
    circ = Circuit("isla")
    _c(circ, "C1", "C", "33e-12", "F", {"1": "a", "2": "0"}, ic="0")
    _c(circ, "C2", "C", "33e-12", "F", {"1": "b", "2": "0"}, ic="0")
    _c(circ, "R1", "R", "2000", "Ω", {"1": "b", "2": "0"})
    _c(circ, "C3", "C", "6e-12", "F", {"1": "a", "2": "b"})          # C0, sin IC: en lazo C1–C0–C2
    _c(circ, "L1", "L", "1e-3", "H", {"1": "a", "2": "x"}, ic="1e-6")
    _c(circ, "C4", "C", "1e-12", "F", {"1": "x", "2": "b"}, ic="0")
    res = _tr(circ, "1e-10", 400)
    va, vb, vx = (res.node_trajectory(n) for n in ("a", "b", "x"))
    c1, c0, cs = Decimal("33e-12"), Decimal("6e-12"), Decimal("1e-12")
    escala = max(abs(v) for v in va) * c1
    assert escala > 0
    for k in range(len(va)):
        q = c1 * va[k] + c0 * (va[k] - vb[k]) + cs * (vx[k] - vb[k])
        assert abs(q) <= escala * Decimal("1e-24"), (k, q, escala)


def test_bobinas_en_serie_reparten_la_tension_por_su_inductancia():
    # Nudo m solo con L1 (IC) y L2 (sin IC): corte {L1, L2}, i_L1 = i_L2 siempre (el
    # MNA ya lo impone), así que v_L1/L1 = v_L2/L2 = di/dt y v(m) = v(a)·L2/(L1 + L2).
    # R da −1 V en t = 0, que se reparte 1:3.
    circ = Circuit("serie")
    _c(circ, "R1", "R", "1000", "Ω", {"1": "a", "2": "0"})
    _c(circ, "L1", "L", "1e-3", "H", {"1": "a", "2": "m"}, ic="1e-3")
    _c(circ, "L2", "L", "3e-3", "H", {"1": "m", "2": "0"})
    res = _tr(circ, "1e-8", 400)
    va, vm = res.node_trajectory("a"), res.node_trajectory("m")
    i1, i2 = res.inductor_currents["L1"], res.inductor_currents["L2"]
    # La muestra k = 0 es la del circuito sustituto de t = 0 (L2 como corto: v(m) = 0),
    # no la de 0+; no se arrastra. Se comprueba desde el primer paso.
    for k in range(1, len(va)):
        assert i1[k] == i2[k], k
        assert abs(vm[k] - va[k] * Decimal(3) / Decimal(4)) <= Decimal("1e-24"), (k, vm[k], va[k])
