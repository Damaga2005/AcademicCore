# SPDX-License-Identifier: MIT
"""Pruebas de mejoras de Circuitos:
1. Dibujo final en fasores y Laplace en TransformBridge (qml_transform.py).
2. Optimización de transitorios rígidos no lineales con PLU Decimal real (mna/transient.py + nonlinear.py).
3. Ampliación de semiconductores en el motor exacto (ModeloMOSFETTramos y ModeloOpAmpSaturacion en tramos_bjt.py).
"""

from __future__ import annotations

import time
from decimal import Decimal
from fractions import Fraction

import pytest

from academic_core.domain.circuits.circuit import Circuit, Component
from academic_core.domain.circuits.circuits.tramos_bjt import (
    ModeloMOSFETTramos,
    ModeloOpAmpSaturacion,
    solve_piecewise_bjt,
)
from academic_core.domain.circuits.mna.transient import (
    TransientConfig,
    TransientStatus,
    solve_transient,
)
from academic_core.domain.circuits.units import Quantity, parse_unit


def _q(val, unit: str) -> Quantity:
    return Quantity(Decimal(str(val)), parse_unit(unit))


def test_exact_piecewise_mosfet_switch_cutoff_and_conduction():
    """MOSFET interruptor exacto (Fraction): CORTE (Vgs < Vth) y CONDUCCION (Rds_on)."""
    # V1 = 10 V, R1 = 100 ohm, M1 (Vth = 2 V, Rds_on = 25 ohm) -> divisor exacto 10 * 25 / 125 = 2 V
    for vg, expected_state, expected_vd in ((1, "CORTE", Fraction(10)), (5, "CONDUCCION", Fraction(2))):
        c = Circuit(f"mos_sw_{vg}")
        c.add(Component("V1", "V", _q(10, "V"), {"+": "vdd", "-": "0"}))
        c.add(Component("V2", "V", _q(vg, "V"), {"+": "g", "-": "0"}))
        c.add(Component("R1", "R", _q(100, "ohm"), {"1": "vdd", "2": "d"}))
        c.add(Component("M1", "M", None, {"D": "d", "G": "g", "S": "0", "B": "0"}))
        sol = solve_piecewise_bjt(c, {"M1": ModeloMOSFETTramos("M1", Fraction(2), Fraction(25), "NMOS")})
        assert sol.estados["M1"] == expected_state
        assert sol.v("d") == expected_vd
        assert sol.no_lineal is False


def test_exact_piecewise_saturating_opamp_linear_and_saturated():
    """Op-amp con saturación exacta (Fraction): amplificador no inversor de ganancia 3 con ±12 V."""
    # Ganancia = 1 + 20k/10k = 3. Con Vin = 2 V -> Vout = 6 V (LINEAL); con Vin = 5 V -> Vout = 12 V (SAT_POS);
    # con Vin = -5 V -> Vout = -12 V (SAT_NEG).
    for vin, expected_state, expected_vo in ((2, "LINEAL", Fraction(6)), (5, "SAT_POS", Fraction(12)), (-5, "SAT_NEG", Fraction(-12))):
        c = Circuit(f"opamp_sat_{vin}")
        c.add(Component("V1", "V", _q(vin, "V"), {"+": "vp", "-": "0"}))
        c.add(Component("R1", "R", _q(10000, "ohm"), {"1": "vn", "2": "0"}))
        c.add(Component("R2", "R", _q(20000, "ohm"), {"1": "vo", "2": "vn"}))
        c.add(Component("O1", "O", None, {"+": "vp", "-": "vn", "o": "vo"}))
        sol = solve_piecewise_bjt(c, {"O1": ModeloOpAmpSaturacion("O1", Fraction(12), Fraction(-12))})
        assert sol.estados["O1"] == expected_state
        assert sol.v("vo") == expected_vo
        assert sol.no_lineal is False


def test_stiff_nonlinear_diode_rc_transient_fast_and_accurate():
    """Transitorio rígido no lineal (diodo + RC rápido/lento) converge exacto en Decimal y con buen tiempo."""
    c = Circuit("stiff_diode_rc")
    c.add(Component("V1", "V", _q(5, "V"), {"+": "in", "-": "0"}))
    c.add(Component("R1", "R", _q(100, "ohm"), {"1": "in", "2": "a"}))
    c.add(Component("D1", "D", None, {"A": "a", "K": "out"},
                    parameters={"Is": _q("1e-14", "A"), "Vt": _q("0.02585", "V"), "n": _q("1", "1")}))
    c.add(Component("C1", "C", _q(1e-6, "F"), {"1": "out", "2": "0"}, parameters={"ic": _q(0, "V")}))
    c.add(Component("R2", "R", _q(10000, "ohm"), {"1": "out", "2": "0"}))
    cfg = TransientConfig(
        method="BDF2",
        tstop=Decimal("5e-4"),
        h_init=Decimal("1e-6"),
        h_min=Decimal("1e-12"),
        h_max=Decimal("5e-5"),
        reltol=Decimal("1e-3"),
        abstol=Decimal("1e-6"),
    )
    t0 = time.perf_counter()
    res = solve_transient(c, cfg)
    elapsed = time.perf_counter() - t0
    assert res.status == TransientStatus.COMPLETED
    v_end = res.node_trajectories["out"][-1]
    # A 5*tau (tau ≈ 100 us), V(out) ≈ 5 V - Vd (~0.68 V) ≈ 4.3 V
    assert Decimal("4.1") < v_end < Decimal("4.5")
    assert elapsed < 3.0, f"transitorio rígido demasiado lento: {elapsed:.2f}s"


def test_transform_bridge_final_drawing_in_phasors_and_laplace(qapp):
    """En fasores y Laplace, al llegar al último paso `turn.after` devuelve el esquema transformado."""
    pytest.importorskip("PySide6")
    from PySide6.QtCore import QThreadPool
    from PySide6.QtTest import QTest
    from academic_core.ui import qml_nav
    from academic_core.ui.qml_bench import BenchBridge
    from academic_core.ui.qml_transform import TransformBridge

    nav = qml_nav.Nav(core=None)
    bench = BenchBridge(nav)
    bench.example("rc")
    turn = TransformBridge(nav, bench)
    turn.start()
    for _ in range(3):
        QThreadPool.globalInstance().waitForDone(10000)
        QTest.qWait(30)

    for mode in ("fasores", "laplace_simbolico"):
        turn.setMode(mode)
        for _ in range(3):
            QThreadPool.globalInstance().waitForDone(10000)
            QTest.qWait(30)
        turn.jump(0)
        assert turn.after is None
        turn.jump(99)
        assert turn.after is not None and turn.after["drawn"] is True
        assert turn.view["canOpen"] is False
