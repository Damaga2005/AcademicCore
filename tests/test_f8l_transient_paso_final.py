"""F8-L: the rounding sliver before ``tstop`` (regression).

With ``tstop = N*h`` and a step that does not terminate in decimal, the
running sum of the times falls short of ``tstop`` by a rounding residue
(~1e-50 s at 50 digits). Before the fix the engine took that residue as its
own step, Newton failed on it and the whole run came back DIVERGED with no
data (seen in the Hartley oscillator of CI-9 ola 32). The residue is now
absorbed into the step before it when it is at most ``1e-12*h``.

Oracle: the closed form of each fixed-step recurrence on an RC discharge
(BE: ``v0/(1+h/tau)^n``; TR: ``v0*((1-h/2tau)/(1+h/2tau))^n``), independent
of the engine's companion models and Newton loop (TR with the engine's
documented BE-probe start).
"""
from __future__ import annotations

from decimal import Decimal, localcontext

import pytest

from academic_core.domain.engineering.circuit import Circuit, Component
from academic_core.domain.engineering.mna import (
    TransientConfig,
    TransientStatus,
    solve_transient,
)
from academic_core.domain.engineering.mna.transient import _SLIVER
from academic_core.domain.engineering.units import parse_quantity

R = Decimal(1000)
C = Decimal("1e-6")
TAU = R * C
V0 = Decimal(5)


def _rc() -> Circuit:
    c = Circuit("rc_sliver")
    c.add(Component("V1", "V", parse_quantity("0 V"), {"+": "n1", "-": "0"}))
    c.add(Component("R1", "R", parse_quantity("1 kohm"), {"1": "n1", "2": "out"}))
    c.add(Component("C1", "C", parse_quantity("1 uF"), {"1": "out", "2": "0"},
                    parameters={"ic": parse_quantity("5 V")}))
    return c


def _fixed(method: str, h: Decimal, tstop: Decimal) -> TransientConfig:
    return TransientConfig(method, tstop, h, h, h, Decimal("1e-6"),
                           Decimal("1e-12"), False)


def _recurrence(method: str, h: Decimal, n: int) -> Decimal:
    if method == "BE":
        return V0 / (1 + h / TAU) ** n
    # TR starts from dv/dt(0) estimated by a BE probe of h*1e-6 (engine
    # diagnostic "TR start: i_C/v_L at t=0 from a BE probe"); after the first
    # step the TR derivative is exactly -v/tau.
    hp = h * Decimal("1e-6")
    d0 = (V0 / (1 + hp / TAU) - V0) / hp
    v = (V0 / h + d0 / 2) / (1 / h + 1 / (2 * TAU))
    a = h / (2 * TAU)
    return v * ((1 - a) / (1 + a)) ** (n - 1)


@pytest.mark.parametrize("method", ["BE", "TR"])
@pytest.mark.parametrize("n", [3, 300, 1000])
def test_tstop_multiple_of_a_non_terminating_step_completes(method, n):
    with localcontext() as ctx:
        ctx.prec = 50
        h = TAU / Decimal(7)
        tstop = h * n
        sol = solve_transient(_rc(), _fixed(method, h, tstop))
        assert sol.status == TransientStatus.COMPLETED, sol.diagnostics[-3:]
        assert len(sol.times) == n + 1
        assert sol.times[-1] == tstop
        steps = [b - a for a, b in zip(sol.times, sol.times[1:])]
        assert max(steps) <= h * (1 + _SLIVER)
        assert min(steps) >= h * (1 - _SLIVER)
        v = sol.node_trajectory("out")
        # The last step is h plus at most a 1e-12 relative residue: the
        # recurrence error it introduces is far below this bound.
        assert abs(v[-1] / _recurrence(method, h, n) - 1) < Decimal("1e-20")


def test_a_genuine_partial_final_step_is_still_taken():
    with localcontext() as ctx:
        ctx.prec = 50
        h = TAU / Decimal(7)
        tstop = h * Decimal("10.5")
        sol = solve_transient(_rc(), _fixed("BE", h, tstop))
        assert sol.status == TransientStatus.COMPLETED
        assert len(sol.times) == 12
        assert sol.times[-1] == tstop
        last = sol.times[-1] - sol.times[-2]
        assert abs(last / (h / 2) - 1) < Decimal("1e-40")
        v = sol.node_trajectory("out")
        expect = _recurrence("BE", h, 10) / (1 + (h / 2) / TAU)
        assert abs(v[-1] / expect - 1) < Decimal("1e-40")


def test_residue_above_the_sliver_is_not_absorbed():
    # tstop = (N + 1e-9)*h: the residue is 1e-9*h > 1e-12*h, so it is a real
    # (tiny) final step, not merged; the engine must not silently stretch h.
    with localcontext() as ctx:
        ctx.prec = 50
        h = TAU / Decimal(8)
        tstop = h * (Decimal(5) + Decimal("1e-9"))
        sol = solve_transient(_rc(), _fixed("BE", h, tstop))
        assert sol.times[-1] == tstop or sol.status != TransientStatus.COMPLETED
        if sol.status == TransientStatus.COMPLETED:
            assert len(sol.times) == 7


def test_mutation_without_absorption_the_run_is_lost(monkeypatch):
    # Falsifiability: with the absorption disabled the defect reappears on
    # these inputs, so the tests above do exercise it.
    import academic_core.domain.engineering.mna.transient as tr
    monkeypatch.setattr(tr, "_SLIVER", Decimal(0))
    lost = 0
    with localcontext() as ctx:
        ctx.prec = 50
        h = TAU / Decimal(7)
        for n in (3, 300, 1000):
            sol = solve_transient(_rc(), _fixed("BE", h, h * n))
            lost += sol.status != TransientStatus.COMPLETED or \
                len(sol.times) != n + 1
    assert lost >= 1
