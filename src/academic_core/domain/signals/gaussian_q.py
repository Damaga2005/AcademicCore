# SPDX-License-Identifier: MIT
"""Gaussian Q function: float adapter over the canonical comms engine.

Q(x) = 0.5·erfc(x/√2) comes from ``circuits.comms.metrics.q_function``
(Decimal), the single engine for Q, pulses and BER (SIGNALS_LAB §38).  It lives in
its own topic module, not in the communications block (``trs_digital``), so
the TRS 230918 modules (detection, estimation) use it without depending on
the communications modules (SIG-GAP-07, 2026-12-20). ``trs_digital.q_func``
re-exports it.
"""

from __future__ import annotations

from decimal import Decimal
from functools import lru_cache

from academic_core.domain.circuits.comms.metrics import q_function as _comms_q_function


@lru_cache(maxsize=8192)
def _q_func_cached(x: float) -> float:
    # exact binary value of x: Q has condition number ~x², so Decimal(str(x))
    # (up to 0.5 ulp away) cost hundreds of ulp near x = 30
    return float(_comms_q_function(Decimal(x)))


def q_func(x: float) -> float:
    """Gaussian Q function delegated to the canonical comms engine (Decimal).

    Same definition, Q(x) = 0.5·erfc(x/√2), as Circuits' Decimal engine
    (`comms.metrics.q_function`). This float adapter keeps the symmetry
    Q(−x) = 1 − Q(x) for x < 0.
    """
    if x < 0:
        return 1.0 - q_func(-x)
    return _q_func_cached(float(x))
