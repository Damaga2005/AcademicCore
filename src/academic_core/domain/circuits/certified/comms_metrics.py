"""Correctly rounded binary64 values of the comms formulas (Q, RC/RRC pulses, BER, Shannon).

Added 2026-12-21 (SignalsLab SIG-GAP-07, third round of residual limits).  Inputs are
binary64 numbers read as the exact rationals they are; a dB input enters through the
exact definition x = 10^(dB/10) (not through a rounded float x), so the dB → linear
step is inside the guarantee.  Each value is the double nearest to the exact value of
the formula (ties to even), certified per call by ``correct_rounding.certify`` (Ziv's
strategy: a rigorous enclosure whose two ends round to the same double), or the call
fails closed with ``CertificationError``.

The formulas are those of the canonical Decimal engine ``comms.pulse`` and
``comms.metrics`` (and the exact square-QAM composition of the Signals adapter):

* Q(x) = P(N(0, 1) > x);
* RC: h = sinc(u)·cos(π a u)/(1 − (2 a u)²), u = t/T, with h(0) = 1 and the limit
  (π/4)·sinc(1/(2a)) at |2 a u| = 1; a = 0 gives sinc(u);
* RRC: h = [sin(π u (1 − a)) + 4 a u cos(π u (1 + a))]/[π u (1 − (4 a u)²)], with
  h(0) = 1 + a(4/π − 1) and the L'Hôpital limit N'(u0)/D'(u0) at |4 a u| = 1;
* BER: BPSK/QPSK Q(√(2x)), BFSK Q(√x), 8-PSK min(½, (2/3)·Q(√(6x)·sin(π/8))),
  square M-QAM p = 2(1 − 1/√M)·Q(√(3 k x/(M − 1))), BER = min(½, (2p − p²)/k);
* Shannon: the positive root of η = log2(1 + η x) when x > ln 2, else 0.

Structural zeros are decided exactly up front (sinc at a nonzero integer, cos(π a u) at
a half-odd multiple, both RRC terms at once).  That only saves time: any exact zero is
also certified once its enclosure lies inside (−2^−1075, 2^−1075), where every value
rounds to ±0 (the sign of a zero is not certified).  An exact rounding midpoint of a
transcendental expression makes the call fail closed.
"""
from __future__ import annotations

import math
import struct
from fractions import Fraction
from functools import lru_cache

from academic_core.domain.circuits.certified.correct_rounding import (
    CertificationError,
    PRECISIONS,
    certify,
)
from academic_core.domain.circuits.certified.rigorous_interval import (
    IntervalError,
    Iv,
    exp10_iv,
    gauss_tail_iv,
    ln_iv,
    log10_iv,
    pi_iv,
    pi_times,
    bits_for,
    sin_cos_iv,
    sinc_series_iv,
    sqrt_iv,
)

__all__ = [
    "ber", "ber_square_qam", "db_plus_log10", "gray_pam_weights", "q", "raised_cosine", "root_raised_cosine", "shannon_efficiency",
]


def _q(x) -> Fraction:
    return Fraction(float(x))


def _is_int(q: Fraction) -> bool:
    return q.denominator == 1


# ----------------------------------------------------------------- Q

@lru_cache(maxsize=8192)
def q(x) -> float:
    """Q(x) = P(N(0, 1) > x), correctly rounded, any finite x."""
    xv = _q(x)
    if xv == 0:
        return 0.5
    return certify(lambda p: gauss_tail_iv(Iv(xv), p))


# ----------------------------------------------------------------- pulses

def _sinc_iv(u: Fraction, p: int) -> Iv:
    """sin(πu)/(πu) for an exact u (u = 0 → 1; u a nonzero integer → the exact 0)."""
    if u == 0:
        return Iv(1)
    if _is_int(u):
        return Iv(0)
    w = pi_times(u, p)
    if abs(u) <= Fraction(1, 2):
        return sinc_series_iv(w, p)
    s, _ = sin_cos_iv(w, p)
    return s / w


def raised_cosine(t, t_sym, alpha) -> float:
    """RC pulse at t (symbol period T > 0, roll-off 0 <= a <= 1), correctly rounded."""
    u = _q(t) / _q(t_sym)
    a = _q(alpha)
    if a == 0:
        return certify(lambda p: _sinc_iv(u, p))
    if u == 0:
        return 1.0
    s = 2 * a * abs(u)
    if s == 1:
        half = 1 / (2 * a)
        return certify(lambda p: pi_iv(bits_for(p) + 8) / 4 * _sinc_iv(half, p))
    if _is_int(u):
        return 0.0  # sinc(u) = 0
    if _is_int(a * u - Fraction(1, 2)):
        return 0.0  # cos(π a u) = 0 and 1 − s² ≠ 0

    def enclose(p):
        _, c = sin_cos_iv(pi_times(a * u, p), p)
        return _sinc_iv(u, p) * c / (1 - s * s)

    return certify(enclose)


def root_raised_cosine(t, t_sym, alpha) -> float:
    """RRC pulse at t, correctly rounded (same domain as ``raised_cosine``)."""
    x = _q(t) / _q(t_sym)
    a = _q(alpha)
    if a == 0:
        return certify(lambda p: _sinc_iv(x, p))
    if x == 0:
        return certify(lambda p: 1 + a * (4 / pi_iv(bits_for(p) + 8) - 1))
    if 4 * a * abs(x) == 1:
        def limit(p):
            _, c1 = sin_cos_iv(pi_times(x * (1 - a), p), p)
            s2, c2 = sin_cos_iv(pi_times(x * (1 + a), p), p)
            dn = pi_times(1 - a, p) * c1 + 4 * a * c2 - pi_times(4 * a * x * (1 + a), p) * s2
            dd = pi_times(1 - 48 * a * a * x * x, p)
            return dn / dd
        return certify(limit)
    if _is_int(x * (1 - a)) and _is_int(x * (1 + a) - Fraction(1, 2)):
        return 0.0  # sin(π x (1 − a)) = 0 and cos(π x (1 + a)) = 0

    def enclose(p):
        s1, _ = sin_cos_iv(pi_times(x * (1 - a), p), p)
        _, c2 = sin_cos_iv(pi_times(x * (1 + a), p), p)
        num = s1 + 4 * a * x * c2
        den = pi_times(x, p) * (1 - 16 * a * a * x * x)
        return num / den

    return certify(enclose)


# ----------------------------------------------------------------- BER

def _lin(db: Fraction, p: int) -> Iv:
    """x = 10^(dB/10) (exact for a dB that is a multiple of 10)."""
    return exp10_iv(Iv(db / 10), p)


def _qsqrt(arg: Iv, p: int) -> Iv:
    return gauss_tail_iv(sqrt_iv(arg, p), p + 4)


def _min_half(v: Iv) -> Iv:
    """min(½, v) as an enclosure; exact ½ when v certainly exceeds it."""
    half = Fraction(1, 2)
    if v.lo >= half:
        return Iv(half)
    return Iv(v.lo, min(v.hi, half))


@lru_cache(maxsize=8192)
@lru_cache(maxsize=16)
def gray_pam_weights(levels: int) -> tuple[Fraction, ...]:
    """w_n such that the bit error rate of a Gray PAM is Σ w_n·Q((2n + 1)·d), d = half the level spacing in σ.

    The received value falls in region j ≠ i with a probability that is a difference of two Q, and it costs
    as many bits as the two Gray labels differ in. The constants of Q(−x) = 1 − Q(x) cancel out by construction:
    they are kept out by measuring every threshold from the side of the sent level."""
    w = [Fraction(0)] * (levels - 1)
    labels = [i ^ (i >> 1) for i in range(levels)]
    for i in range(levels):
        for side in (range(i + 1, levels), range(i - 1, -1, -1)):
            before = 0
            for n, j in enumerate(side):                    # P(beyond the n-th threshold) = Q((2n + 1)d)
                bits = (labels[i] ^ labels[j]).bit_count()
                w[n] += bits - before
                before = bits
    k = levels.bit_length() - 1
    return tuple(x / (levels * k) for x in w)


def ber_square_qam(m: int, eb_n0_db) -> float:
    """Exact bit error rate of Gray square M-QAM: every bit that changes in every region is counted.

    Until 2026-12-24 this was SER/k, (2p − p²)/k, which assumes one wrong bit per wrong symbol and
    falls short with little signal (36 % in 64-QAM at 0 dB)."""
    root = int(round(m ** 0.5))
    k = m.bit_length() - 1
    db = _q(eb_n0_db)
    r = Fraction(3 * k, m - 1)
    weights = gray_pam_weights(root)

    def enclose(p):
        x = r * _lin(db, p)
        total = Iv(Fraction(0))
        for n, w in enumerate(weights):
            if w:
                total = total + w * _qsqrt((2 * n + 1) ** 2 * x, p)
        return total

    return certify(enclose)


@lru_cache(maxsize=8192)
def ber(kind: str, eb_n0_db) -> float:
    """Analytic AWGN BER by modulation name ('BPSK', 'QPSK', 'BFSK', '8-PSK', '16-QAM', '64-QAM').

    8-PSK is still SER/3, an approximation; the exact value is ``signals.gray_ber.psk_ber``."""
    db = _q(eb_n0_db)
    if kind in ("BPSK", "QPSK"):
        return certify(lambda p: _qsqrt(2 * _lin(db, p), p))
    if kind == "BFSK":
        return certify(lambda p: _qsqrt(_lin(db, p), p))
    if kind == "8-PSK":
        def psk8(p):
            s, _ = sin_cos_iv(pi_iv(bits_for(p) + 8) / 8, p)
            return _min_half(Fraction(2, 3) * gauss_tail_iv(sqrt_iv(6 * _lin(db, p), p) * s, p + 4))
        return certify(psk8)
    if kind == "16-QAM":
        return ber_square_qam(16, eb_n0_db)
    if kind == "64-QAM":
        return ber_square_qam(64, eb_n0_db)
    raise ValueError(f"unsupported modulation {kind!r}")


def db_plus_log10(db, k) -> float:
    """dB + 10·log10(k) (e.g. Es/N0 from Eb/N0 with k bits per symbol), correctly rounded."""
    d, kk = _q(db), Fraction(k)
    return certify(lambda p: d + 10 * log10_iv(Iv(kk), p))


# ----------------------------------------------------------------- Shannon

def _g_sign(m: Fraction, db: Fraction):
    """Sign of g(m) = m − ln(1 + m x)/ln 2, x = 10^(dB/10), by enclosures of rising precision."""
    for p in PRECISIONS:
        try:
            x = _lin(db, p)
            v = m - ln_iv(1 + m * x, p) / ln_iv(Iv(2), p)
        except IntervalError:
            continue
        sg = v.sign()
        if sg is not None and sg != 0:
            return sg
    raise CertificationError("Shannon: sign of g not certified")


def _x_above_ln2(db: Fraction) -> bool:
    for p in PRECISIONS:
        try:
            d = _lin(db, p) - ln_iv(Iv(2), p)
        except IntervalError:
            continue
        if d.lo > 0:
            return True
        if d.hi < 0:
            return False
    raise CertificationError("Shannon: Eb/N0 vs ln 2 not decided")


def _mid(a: float, b: float) -> Fraction:
    return (Fraction(a) + Fraction(b)) / 2


def _dbl(i: int) -> float:
    """The positive double whose IEEE bit pattern is the integer i (monotone in i)."""
    return struct.unpack("<d", struct.pack("<q", i))[0]


def _bits(x: float) -> int:
    return struct.unpack("<q", struct.pack("<d", x))[0]


def shannon_efficiency(eb_n0_db, candidate: float = 1.0) -> float:
    """Correctly rounded positive root η* of η = log2(1 + η x) (x = 10^(dB/10) > ln 2), else 0.

    g(η) = η − log2(1 + η x) is convex with g(0) = 0 and g'(0) < 0 when x > ln 2, so g < 0 on
    (0, η*) and g > 0 beyond.  Write M(i) for the midpoint between the positive doubles with bit
    patterns i and i + 1.  The double c = double(i) is RN(η*) exactly when g(M(i − 1)) < 0 < g(M(i)),
    and each sign is certified by an enclosure.  ``candidate`` (e.g. a Newton result) only sets the
    start of a short walk; if the walk does not settle, a bisection over i finds the index.  The
    certificate is the two signs, never the candidate."""
    db = _q(eb_n0_db)
    if not _x_above_ln2(db):
        return 0.0

    def pos(i: int) -> bool:  # g(M(i)) > 0 ?
        return _g_sign(_mid(_dbl(i), _dbl(i + 1)), db) > 0

    def low_ok(i: int) -> bool:  # g(M(i − 1)) < 0 (M(−1) is half the smallest subnormal)
        m = _mid(_dbl(i - 1), _dbl(i)) if i > 0 else Fraction(_dbl(1)) / 4
        return _g_sign(m, db) < 0

    c = float(candidate)
    if math.isfinite(c) and c > 0:
        i = _bits(c)
        for _ in range(8):
            up, down = pos(i), None
            if up:
                down = low_ok(i)
                if down:
                    return _dbl(i)
                i -= 1
            else:
                i += 1
    lo, hi = 0, _bits(1.0)
    while not pos(hi):
        hi = min(hi * 2, _bits(math.inf) - 1)
    while lo < hi:  # smallest i with g(M(i)) > 0
        mid = (lo + hi) // 2
        if pos(mid):
            hi = mid
        else:
            lo = mid + 1
    if not low_ok(lo):  # pragma: no cover - contradicts the convexity argument
        raise CertificationError("Shannon: bracketing failed")
    return _dbl(lo)
