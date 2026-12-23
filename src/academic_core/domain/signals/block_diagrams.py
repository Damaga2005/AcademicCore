"""Block-diagram algebra for SignalsLab: DT delay/gain/sum loops and CT Black inversion.

A statement's block diagram is transcribed as a composition of these operators
(delay, gain, cascade, parallel, feedback loop); the engine then reduces it to a
transfer function and, for a free forward gain K, finds the K ranges that keep the
closed loop stable.

Conventions
-----------
* DT systems are :class:`TransferFunctionZ` (coefficients in powers of z^-1).
* ``feedback_loop(forward, feedback, positive)`` is the loop w = x -/+ feedback(w-out):
  H = F / (1 + F B) for negative feedback, F / (1 - F B) for positive feedback.
* ``z_stable_gain_intervals(L)``: K ranges for which K L / (1 + K L) is BIBO
  stable and causal (a0 + K b0 != 0).  Stability can only change where a closed-loop
  pole crosses |z| = 1 or escapes to infinity (a0 + K b0 = 0); the engine finds all
  those K exactly (roots of a polynomial) and classifies each sub-interval at an
  interior point, so the answer is exact up to root-finding tolerance and holds for
  unbounded intervals too.  Fails closed when the candidate polynomial vanishes.

(SignalsLab, cierre regla 11, 2026-12-19: MIT 6.003 F11 Q2 / S10 Q4.)
"""

from __future__ import annotations

import math
from typing import List, Sequence, Tuple

from academic_core.domain.signals.errors import SignalsError, SignalsStatus
from academic_core.domain.signals.transfer_function import (
    TransferFunctionS,
    TransferFunctionZ,
    find_polynomial_roots,
)
from academic_core.domain.signals.errors import require_finite
from .errors import engine_entry


def _mul(p: Sequence[complex], q: Sequence[complex]) -> List[complex]:
    out = [0j] * (len(p) + len(q) - 1)
    for i, x in enumerate(p):
        for j, y in enumerate(q):
            out[i + j] += x * y
    return out


def _add(p: Sequence[complex], q: Sequence[complex]) -> List[complex]:
    n = max(len(p), len(q))
    return [(p[i] if i < len(p) else 0j) + (q[i] if i < len(q) else 0j) for i in range(n)]


def _real(c: Sequence[complex], what: str) -> List[float]:
    out = []
    for x in c:
        x = complex(x)
        if abs(x.imag) > 1e-12 * max(1.0, abs(x)):
            raise SignalsError(SignalsStatus.INVALID, f"{what} must have real coefficients")
        out.append(x.real)
    return out


# --------------------------------------------------------------------- DT blocks
@engine_entry
def z_delay(n: int = 1) -> TransferFunctionZ:
    """n-sample delay R^n = z^-n."""
    if int(n) != n or n < 0:
        raise SignalsError(SignalsStatus.INVALID, "delay must be an integer >= 0")
    return TransferFunctionZ(b=[0.0] * int(n) + [1.0])


def z_gain(k: float) -> TransferFunctionZ:
    k = float(k)
    if not math.isfinite(k):
        raise SignalsError(SignalsStatus.INVALID, "gain must be finite")
    return TransferFunctionZ(b=[k])


def z_series(*blocks: TransferFunctionZ) -> TransferFunctionZ:
    """Cascade H1 H2 ... (order irrelevant for LTI blocks)."""
    if not blocks:
        raise SignalsError(SignalsStatus.INVALID, "series needs at least one block")
    b, a = [1 + 0j], [1 + 0j]
    for h in blocks:
        if not isinstance(h, TransferFunctionZ):
            raise SignalsError(SignalsStatus.INVALID, "series needs TransferFunctionZ blocks")
        b, a = _mul(b, h.b), _mul(a, h.a)
    return TransferFunctionZ(b=b, a=a)


def z_parallel(*blocks: TransferFunctionZ) -> TransferFunctionZ:
    """Sum node fed by blocks in parallel: H1 + H2 + ..."""
    if not blocks:
        raise SignalsError(SignalsStatus.INVALID, "parallel needs at least one block")
    out = blocks[0]
    for h in blocks[1:]:
        out = out.parallel(h)
    return out


def z_feedback_loop(forward: TransferFunctionZ, feedback: TransferFunctionZ = None,
                    positive: bool = False) -> TransferFunctionZ:
    """Loop around a sum node: F / (1 + F B) (negative) or F / (1 - F B) (positive).

    ``feedback=None`` is a unity feedback path.  Raises when the loop is not causal
    (the z^0 coefficient of the denominator vanishes: a delay-free algebraic loop
    with loop gain exactly 1).
    """
    fb = feedback if feedback is not None else z_gain(1.0)
    sign = -1.0 if positive else 1.0
    num = _mul(forward.b, fb.a)
    den = _add(_mul(forward.a, fb.a), [sign * c for c in _mul(forward.b, fb.b)])
    if abs(den[0]) < 1e-15:
        raise SignalsError(SignalsStatus.DIVERGENT, "algebraic loop with unit loop gain: not causal")
    return TransferFunctionZ(b=num, a=den)


def z_stable_gain_intervals(open_loop: TransferFunctionZ, k_min: float = -math.inf,
                            k_max: float = math.inf) -> List[Tuple[float, float]]:
    """Open K intervals in (k_min, k_max) where K L / (1 + K L) is stable and causal.

    L = B/A in powers of z^-1 (real coefficients).  Closed-loop characteristic
    polynomial in z: P_K(z) = A(z) + K B(z) (both padded to degree n, read as
    descending powers of z).  Candidates:
      * a0 + K b0 = 0 (a pole escapes to infinity: non-causal loop);
      * K real with P_K(e^{jt}) = 0: Im[A(z) conj B(z)] = 0 on |z| = 1, i.e. the
        unit-circle roots of Q(z) - Q(1/z), Q(z) = A(z) B(1/z), then K = -A/B.
    Each open sub-interval is classified at an interior point (finite midpoint, or
    a point beyond the last candidate for an unbounded end).
    """
    require_finite("z_stable_gain_intervals", locals())
    lo, hi = float(k_min), float(k_max)
    if math.isnan(lo) or math.isnan(hi) or not lo < hi:
        raise SignalsError(SignalsStatus.INVALID, "need k_min < k_max")
    A = _real(open_loop.a, "denominator")
    B = _real(open_loop.b, "numerator")
    n = max(len(A), len(B))
    A = A + [0.0] * (n - len(A))
    B = B + [0.0] * (n - len(B))
    if all(abs(x) < 1e-15 for x in B):
        raise SignalsError(SignalsStatus.INVALID, "open loop is identically zero")
    cands = set()
    if abs(B[0]) > 1e-15:
        cands.add(-A[0] / B[0])
    # Q(z) = A(z) B(1/z) as Laurent series in z^-1: A(z)=sum A_i z^-i, B(1/z)=sum B_j z^j
    # coefficient of z^m (m = j - i) -> c[m + (n-1)]
    c = [0.0] * (2 * n - 1)
    for i, ai in enumerate(A):
        for j, bj in enumerate(B):
            c[(j - i) + (n - 1)] += ai * bj
    # Q(z) - Q(1/z): coefficient of z^m is c_m - c_{-m}; times z^{n-1} -> poly degree 2n-2
    d = [c[m + (n - 1)] - c[-m + (n - 1)] for m in range(-(n - 1), n)]  # ascending z^m, m=-(n-1)..n-1
    desc = list(reversed(d))
    while desc and abs(desc[0]) < 1e-14:
        desc.pop(0)
    if not desc:
        raise SignalsError(SignalsStatus.DIVERGENT, "A and B proportional on |z| = 1")
    roots = find_polynomial_roots(desc) if len(desc) > 1 else []
    for z in roots:
        if abs(abs(z) - 1.0) > 1e-6:
            continue
        z = z / abs(z)
        bv = sum(bk * z ** (-k) for k, bk in enumerate(B))
        if abs(bv) < 1e-12:
            continue
        av = sum(ak * z ** (-k) for k, ak in enumerate(A))
        kc = -av / bv
        if abs(kc.imag) <= 1e-7 * max(1.0, abs(kc)):
            cands.add(kc.real)
    inner = sorted(x for x in cands if lo < x < hi)
    pts = [lo] + inner + [hi]

    def stable(k: float) -> bool:
        ch = [a + k * b for a, b in zip(A, B)]
        if abs(ch[0]) < 1e-12:
            return False
        while len(ch) > 1 and abs(ch[-1]) < 1e-15:
            ch.pop()  # trailing zeros: poles at z = 0
        if len(ch) == 1:
            return True
        return all(abs(r) < 1.0 - 1e-9 for r in find_polynomial_roots(ch))

    def probe(a_: float, b_: float) -> float:
        if math.isinf(a_) and math.isinf(b_):
            return 0.0
        if math.isinf(a_):
            return b_ - 1.0 - abs(b_)
        if math.isinf(b_):
            return a_ + 1.0 + abs(a_)
        return 0.5 * (a_ + b_)

    out: List[Tuple[float, float]] = []
    for a_, b_ in zip(pts[:-1], pts[1:]):
        if stable(probe(a_, b_)):
            if out and out[-1][1] == a_:
                out[-1] = (out[-1][0], b_)
            else:
                out.append((a_, b_))
    return out


# --------------------------------------------------------------------- CT Black
def open_loop_from_closed_loop(closed: TransferFunctionS) -> TransferFunctionS:
    """Invert Black's formula for unity negative feedback: H = G/(1+G) -> G = H/(1-H).

    With H = N/D: G = N / (D - N).  Raises when D - N vanishes (H = 1)."""
    N = list(closed.num)
    D = list(closed.den)
    n = max(len(N), len(D))
    N = [0.0] * (n - len(N)) + N
    D = [0.0] * (n - len(D)) + D
    den = [d - m for d, m in zip(D, N)]
    while den and abs(den[0]) < 1e-15:
        den.pop(0)
    if not den:
        raise SignalsError(SignalsStatus.DIVERGENT, "H = 1: no finite open loop")
    num = list(closed.num)
    while len(num) > 1 and abs(num[0]) < 1e-15:
        num.pop(0)
    return TransferFunctionS(num=num, den=den)
