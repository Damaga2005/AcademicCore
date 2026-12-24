# SPDX-License-Identifier: MIT
"""DG-1: la explicación de una transición es la de esa, y no la de otra posterior de la misma cadena.

Se mira contra el circuito (quién mueve esa red) y contra el instante de la transición, no contra la propia traza."""

from __future__ import annotations

from decimal import Decimal

import pytest

from academic_core.application.digital_service import AnalyzerRequest, DigitalAnalysisService
from academic_core.application.explain_service import ExplainService, transition_explanation
from academic_core.application.logic_drawing import from_text
from academic_core.domain.execution import EventKind

DIGITAL = DigitalAnalysisService()
FULL = DIGITAL.register_design(from_text("S = A⊕B⊕Cin\nCout = A·B + Cin·(A⊕B)"))


@pytest.mark.parametrize("demo", [d.key for d in DIGITAL.demos()])
def test_each_transition_is_explained_by_its_own_cause(demo):
    circuit = DIGITAL.new_circuit(demo)
    nets = {c.channel_id: c.net_id for c in DIGITAL.channels(demo)}
    ex = ExplainService(None, DIGITAL)
    trace = ex.capture_trace(AnalyzerRequest(demo, tuple(nets), "0", "5"), delta=True)
    seen = 0
    for channel, net in nets.items():
        steps = [e for e in trace.events if e.kind is EventKind.STEP and e.title.startswith(f"{channel}: ") and {"time", "previous", "new"} <= {n for n, _v in e.values}]
        for i, step in enumerate(steps):
            got = transition_explanation(trace, channel, i)
            if not got.event_ids[1:]:
                continue                                    # sin causa: ya lo dice la propia explicación
            seen += 1
            cause = trace.event(got.event_ids[1])
            assert got.event_ids[0] == step.event_id and f" {channel} → {got.new} " in cause.title, (channel, i, cause.title)
            assert got.driver == circuit.driver(net)
            when = dict(cause.values).get("time")
            assert when is None or when.number == Decimal(got.time)
    assert seen
