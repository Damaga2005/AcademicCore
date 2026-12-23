"""Symbolic discrete-time sequences: convolution, z-transform, rectangular pulses.

Sequences are finite sums of

* causal terms ``f(n) u[n - a]`` (``f`` a SymPy expression in ``n``), and
* impulses ``c delta[n - d]``,

with ``a``, ``d`` integers (possibly symbolic) and coefficients that may hold
the statement's parameters.  Convolution is exact:

* ``f(n)u[n-a] * g(n)u[n-b] = u[n-a-b] sum_{k=a}^{n-b} f(k) g(n-k)`` (SymPy
  ``summation``; an unevaluated sum fails closed),
* ``c delta[n-d] * g(n)u[n-b] = c g(n-d) u[n-b-d]``.

The z-transform handles causal expressions (including ``floor(n/M)`` exponents
by the polyphase split ``n = M m + r``) and sums of shifted impulses
``sum_k c(k) delta[n - d(k)]``.  The region of convergence is returned as the
condition SymPy attaches to the geometric series; ``roc_radius`` reads ``R``
from conditions of the form ``|c z^{-M}| < 1``.

Exam cases: UPC Primer Parcial 28-10-2022 Ej1 (ES-87), MIT 6.003 F11 Q1
(ES-115), MIT 6.003 S10 Q1 (ES-119), UPC Control 22-12-2020 Q1-Q5 (ES-67).
"""

from __future__ import annotations

from dataclasses import dataclass
from functools import reduce
from math import lcm
from typing import Tuple

from academic_core.domain.signals.errors import SignalsError, SignalsStatus
from academic_core.domain.signals.symbolic_core import equivalent, sympy_module
from .errors import engine_entry


@dataclass(frozen=True)
class CausalTerm:
    expr: object  # f(n)
    start: object  # a in u[n - a]


@dataclass(frozen=True)
class Impulse:
    coef: object
    at: object


def _closed_sum(body, k, lo, hi):
    """SymPy summation; if it stays unevaluated, retry with every exp(a k + c)
    written as e^c q^k (q a fresh symbol replaced by e^a afterwards), which
    turns exponential-polynomial sums into the geometric forms SymPy closes."""
    sp = sympy_module()
    s = sp.summation(body, (k, lo, hi))
    if not s.has(sp.Sum):
        return s
    subs = {}

    def split(e):
        arg = sp.expand(e.args[0])
        a = arg.coeff(k)
        if a == 0 or a.has(k):
            return e
        q = subs.setdefault(a, sp.Dummy("q", nonzero=True))
        return sp.exp(sp.simplify(arg - a * k)) * q ** k

    b2 = sp.expand(body).replace(lambda e: isinstance(e, sp.exp) and e.has(k), split)
    s2 = sp.summation(b2, (k, lo, hi))
    if s2.has(sp.Sum):
        return s2
    return sp.simplify(s2.subs({q: sp.exp(a) for a, q in subs.items()}))


class SymbolicSequence:
    """Sum of causal terms and impulses in the integer variable ``n``."""

    def __init__(self, n, terms=(), impulses=()):
        self.n = n
        self.terms: Tuple[CausalTerm, ...] = tuple(terms)
        self.impulses: Tuple[Impulse, ...] = tuple(impulses)

    # ------------------------------------------------------------ constructors
    @classmethod
    def causal(cls, expr, n, start=0) -> "SymbolicSequence":
        """``expr(n) u[n - start]``, as the statement writes it."""
        sp = sympy_module()
        return cls(n, terms=[CausalTerm(sp.sympify(expr), sp.sympify(start))])

    @classmethod
    def impulse(cls, n, coef=1, at=0) -> "SymbolicSequence":
        """``coef * delta[n - at]``."""
        sp = sympy_module()
        return cls(n, impulses=[Impulse(sp.sympify(coef), sp.sympify(at))])

    def __add__(self, other: "SymbolicSequence") -> "SymbolicSequence":
        return SymbolicSequence(self.n, self.terms + other.terms, self.impulses + other.impulses)

    # ------------------------------------------------------------ evaluation
    def value_at(self, k):
        """x[k] for an integer ``k`` (the shifts must be comparable with it)."""
        sp = sympy_module()
        total = sp.Integer(0)
        for t in self.terms:
            d = sp.simplify(k - t.start)
            if d.is_number is not True:
                raise SignalsError(SignalsStatus.INVALID, "cannot decide u[k - a] for symbolic k - a")
            if d >= 0:
                total += t.expr.subs(self.n, k)
        for i in self.impulses:
            d = sp.simplify(k - i.at)
            if d.is_number is not True:
                raise SignalsError(SignalsStatus.INVALID, "cannot decide delta[k - d] for symbolic k - d")
            if d == 0:
                total += i.coef
        return sp.simplify(total)

    # ------------------------------------------------------------ convolution
    def convolve(self, other: "SymbolicSequence") -> "SymbolicSequence":
        sp = sympy_module()
        n = self.n
        if other.n != n:
            other = SymbolicSequence(n, [CausalTerm(t.expr.subs(other.n, n), t.start) for t in other.terms],
                                     other.impulses)
        k = sp.Dummy("k", integer=True)
        terms, imps = [], []
        for a in self.terms:
            for b in other.terms:
                body = a.expr.subs(n, k) * b.expr.subs(n, n - k)
                s = _closed_sum(body, k, a.start, n - b.start)
                if s.has(sp.Sum):
                    raise SignalsError(SignalsStatus.NOT_FOUND, "convolution sum has no closed form in SymPy")
                terms.append(CausalTerm(sp.simplify(s), sp.simplify(a.start + b.start)))
        for i in self.impulses:
            for b in other.terms:
                terms.append(CausalTerm(sp.simplify(i.coef * b.expr.subs(n, n - i.at)), sp.simplify(b.start + i.at)))
        for i in other.impulses:
            for a in self.terms:
                terms.append(CausalTerm(sp.simplify(i.coef * a.expr.subs(n, n - i.at)), sp.simplify(a.start + i.at)))
        for i in self.impulses:
            for j in other.impulses:
                imps.append(Impulse(sp.simplify(i.coef * j.coef), sp.simplify(i.at + j.at)))
        return SymbolicSequence(n, terms, imps).merged()

    def merged(self) -> "SymbolicSequence":
        """Join causal terms with the same start and impulses at the same place."""
        sp = sympy_module()
        terms, imps = [], []
        for t in self.terms:
            for idx, u in enumerate(terms):
                if sp.simplify(u.start - t.start) == 0:
                    terms[idx] = CausalTerm(sp.simplify(u.expr + t.expr), u.start)
                    break
            else:
                terms.append(t)
        for i in self.impulses:
            for idx, j in enumerate(imps):
                if sp.simplify(j.at - i.at) == 0:
                    imps[idx] = Impulse(sp.simplify(j.coef + i.coef), j.at)
                    break
            else:
                imps.append(i)
        terms = [t for t in terms if sp.simplify(t.expr) != 0]
        imps = [i for i in imps if sp.simplify(i.coef) != 0]
        return SymbolicSequence(self.n, terms, imps)

    def equals(self, other: "SymbolicSequence") -> bool:
        """Exact equality as sequences (proved; undecidable -> False).

        Needs numeric integer starts/impulse positions (otherwise False).
        """
        sp = sympy_module()
        a, b = self.merged(), other.merged()
        if b.n != a.n:
            b = SymbolicSequence(a.n, [CausalTerm(t.expr.subs(b.n, a.n), t.start) for t in b.terms], b.impulses)
        starts = [t.start for t in a.terms + b.terms] + [i.at for i in a.impulses + b.impulses]
        if any(not sp.sympify(s).is_integer or not sp.sympify(s).is_number for s in starts):
            return False
        knots = sorted({int(s) for s in starts})
        if not knots:
            return True
        # Before the first knot both are 0.  Between consecutive knots the
        # finitely many integers are compared one by one (exact); after the last
        # knot the active expressions must be identical (sufficient; an
        # undecided identity fails closed).
        for i, lo in enumerate(knots):
            hi = knots[i + 1] if i + 1 < len(knots) else None
            for kk in range(lo, hi if hi is not None else lo + 1):
                if not equivalent(a.value_at(kk), b.value_at(kk)):
                    return False
        ea = sum((t.expr for t in a.terms), sp.Integer(0))
        eb = sum((t.expr for t in b.terms), sp.Integer(0))
        return equivalent(ea, eb)

    def first_nonzero_index(self, search: int = 200):
        """First index with x[n] != 0 (integer starts only; proved non-zero)."""
        sp = sympy_module()
        m = self.merged()
        starts = sorted({int(t.start) for t in m.terms} | {int(i.at) for i in m.impulses})
        for s in starts:
            for kk in range(s, s + search):
                v = m.value_at(kk)
                if v != 0 and sp.simplify(v) != 0:
                    return kk
        raise SignalsError(SignalsStatus.NOT_FOUND, "no non-zero sample found")


# ---------------------------------------------------------------- z-transform
@dataclass(frozen=True)
class ZTransform:
    expr: object
    roc: object  # SymPy condition (True if unconditional)


def _first_piece(res):
    sp = sympy_module()
    res = sp.piecewise_fold(res)
    if isinstance(res, sp.Piecewise):
        expr, cond = res.args[0]
        if expr.has(sp.Sum):
            raise SignalsError(SignalsStatus.NOT_FOUND, "z-transform series has no closed form")
        return expr, cond
    if res.has(sp.Sum):
        raise SignalsError(SignalsStatus.NOT_FOUND, "z-transform series has no closed form")
    return res, sp.true


def z_transform(expr, n, z) -> ZTransform:
    """Unilateral z-transform of ``expr`` (causal: n >= 0) or of a sum of
    shifted impulses ``Sum(c(k) * KroneckerDelta(n, d(k)), (k, lo, hi))``."""
    sp = sympy_module()
    expr = sp.sympify(expr)
    if isinstance(expr, sp.Sum):
        body, (k, lo, hi) = expr.function, expr.limits[0]
        deltas = [d for d in body.atoms(sp.KroneckerDelta) if d.has(n)]
        if len(deltas) != 1:
            raise SignalsError(SignalsStatus.INVALID, "expected one KroneckerDelta(n, d(k)) in the summand")
        d = deltas[0]
        pos = d.args[1] if d.args[0] == n else d.args[0]
        coef = sp.simplify(body / d)
        if coef.has(n):
            raise SignalsError(SignalsStatus.INVALID, "the impulse weights must not depend on n")
        res = sp.summation(coef * z ** (-pos), (k, lo, hi))
        e, c = _first_piece(res)
        return ZTransform(sp.simplify(e), c)
    floors = [f for f in expr.atoms(sp.floor) if f.has(n)]
    if floors:
        Ms = []
        for f in floors:
            q = sp.simplify(f.args[0] / n)
            if q.has(n) or not q.is_rational:
                raise SignalsError(SignalsStatus.INVALID, "only floor(n/M) with rational 1/M is supported")
            Ms.append(int(sp.Rational(q).q))
        M = reduce(lcm, Ms)
        m = sp.Dummy("m", integer=True, nonnegative=True)
        total, conds = sp.Integer(0), []
        for r in range(M):
            br = sp.simplify(expr.subs(n, M * m + r))
            if br.has(sp.floor):
                raise SignalsError(SignalsStatus.NOT_FOUND, "polyphase split did not remove floor()")
            e, c = _first_piece(sp.summation(br * z ** (-(M * m + r)), (m, 0, sp.oo)))
            total += e
            conds.append(c)
        return ZTransform(sp.simplify(total), sp.And(*conds))
    e, c = _first_piece(sp.summation(expr * z ** (-n), (n, 0, sp.oo)))
    return ZTransform(sp.simplify(e), c)


def roc_radius(roc, z):
    """R of ``|z| > R`` from conditions ``g(|z|) < h`` with ``g = c |z|^{-M}``
    (M > 0, c > 0 free of z), or an And of them (the largest R).

    Every occurrence of ``z`` must be inside ``Abs`` (the condition depends only
    on |z|); any other shape fails closed.
    """
    sp = sympy_module()
    r = sp.Dummy("r", positive=True)
    conds = list(roc.args) if isinstance(roc, sp.And) else [roc]
    radii = []
    for c in conds:
        if not isinstance(c, sp.StrictLessThan) or c.rhs.has(z):
            raise SignalsError(SignalsStatus.NOT_FOUND, f"unrecognized ROC condition: {c}")
        lhs = c.lhs
        abs_z = [A for A in lhs.atoms(sp.Abs) if A.has(z)]
        probe = lhs.subs({A: sp.Dummy() for A in abs_z})
        if probe.has(z):
            raise SignalsError(SignalsStatus.NOT_FOUND, f"ROC condition is not a function of |z|: {c}")
        g = sp.simplify(lhs.subs({A: A.subs(z, r) for A in abs_z}) / c.rhs)
        coef, expo = g.as_coeff_exponent(r)
        if coef.has(r) or expo.is_negative is not True or coef.is_positive is not True:
            raise SignalsError(SignalsStatus.NOT_FOUND, f"unrecognized ROC condition: {c}")
        radii.append(sp.simplify(coef ** (1 / (-expo))))
    return radii[0] if len(radii) == 1 else sp.Max(*radii)


# ----------------------------------------------------- rectangular pulses
def pulse_energy(amplitude, length):
    """Energy of ``A p_L[n]`` (L samples): sum_{n=0}^{L-1} A^2."""
    sp = sympy_module()
    k = sp.Dummy("k", integer=True)
    return sp.simplify(sp.summation(sp.sympify(amplitude) ** 2, (k, 0, sp.sympify(length) - 1)))


def pulse_length_for_energy(amplitude, energy, length_symbol):
    """L such that the energy of ``A p_L[n]`` equals ``energy`` (unique, else fail)."""
    sp = sympy_module()
    sols = sp.solve(sp.Eq(pulse_energy(amplitude, length_symbol), energy), length_symbol)
    if len(sols) != 1:
        raise SignalsError(SignalsStatus.NOT_FOUND, f"pulse length not unique: {sols}")
    return sp.simplify(sols[0])


@dataclass(frozen=True)
class RectChannelEstimate:
    delay_samples: object
    attenuation: object
    delay_seconds: object
    rx_peak: object
    ryx_peak: object


@engine_entry
def estimate_rect_channel(x_amp, x_start, y_amp, y_start, length, fm) -> RectChannelEstimate:
    """Channel ``y = b x[n - n0]`` from a transmitted pulse ``x_amp p_L[n - x_start]``
    and the received ``y_amp p_L[n - y_start]`` (same length L).

    r_x[m] = sum x[n] x[n-m] peaks at m = 0 (value x_amp^2 L); r_yx[m] =
    sum y[n] x[n-m] peaks where the supports coincide, m = y_start - x_start,
    with value x_amp y_amp L (both sums computed by SymPy over the overlap).
    Then n0 is that lag and b = r_yx_peak / r_x_peak.
    """
    sp = sympy_module()
    k = sp.Dummy("k", integer=True)
    L = sp.sympify(length)
    xa, ya = sp.sympify(x_amp), sp.sympify(y_amp)
    rx = sp.simplify(sp.summation(xa * xa, (k, 0, L - 1)))
    n0 = sp.simplify(sp.sympify(y_start) - sp.sympify(x_start))
    ryx = sp.simplify(sp.summation(ya * xa, (k, 0, L - 1)))
    return RectChannelEstimate(n0, sp.simplify(ryx / rx), sp.simplify(n0 / sp.sympify(fm)), rx, ryx)
