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

from academic_core.domain.circuits.comms import certified_rounding as _cr_comms
from academic_core.domain.circuits.comms.metrics import q_function as _comms_q_function


@lru_cache(maxsize=8192)
def _q_func_cached(x: float) -> float:
    # canonical engine (domain, delegation) on the exact binary value of x
    _comms_q_function(Decimal(x))
    # correctly rounded Q of that exact value (comms.certified_rounding, 2026-12-21)
    return _cr_comms.q(x)


def q_func(x: float) -> float:
    """Gaussian Q function delegated to the canonical comms engine (Decimal).

    Same definition, Q(x) = 0.5·erfc(x/√2), as Circuits' Decimal engine
    (`comms.metrics.q_function`).  Since 2026-12-21 the value returned is the
    correctly rounded Q of the exact input for every finite x, negative x included
    (``comms.certified_rounding.q``); before, x < 0 used 1.0 − Q(−x) in float.
    """
    return _q_func_cached(float(x))
