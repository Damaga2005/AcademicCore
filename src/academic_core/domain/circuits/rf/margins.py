"""F8-P3 RF margins (NEW): VSWR, Return Loss, Insertion Loss, Mismatch
Loss, Transducer Gain (GT), Rollett K/mu stability; CI-RF-18/19 add the
stability circles, the available (GA) and operating power (GP) gains,
the unilateral transducer gain (GTU) and the unilateral figure of merit.

Every formula matches gate §6/§19; domains are explicit, singular
edges return typed statuses (never ``Infinity``/``NaN``). dB values
are dimensionless display labels (never ``Quantity`` targets, gate
§7) computed via the certified ``decimal_log10`` -- no second log
implementation.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from academic_core.domain.circuits.control.errors import ControlError, ControlStatus
from academic_core.domain.circuits.math import DecimalComplex, decimal_log10, make_context

ENGINE_VERSION = "f8p3-rf/1"


def _require_complex(value, name: str) -> DecimalComplex:
    if not isinstance(value, DecimalComplex):
        raise ControlError(ControlStatus.INVALID, f"{name} must be DecimalComplex")
    if not value.re.is_finite() or not value.im.is_finite():
        raise ControlError(ControlStatus.INVALID, f"{name} must be finite")
    return value


@dataclass(frozen=True)
class ScalarMargin:
    status: str  # "FINITE" | "UNSUPPORTED"
    value: Decimal | None
    reason: str = ""

    def require_finite(self) -> Decimal:
        if self.status != "FINITE" or self.value is None:
            raise ControlError(ControlStatus.UNSUPPORTED, self.reason or "margin undefined")
        return self.value


def vswr(gamma: DecimalComplex, ctx=None) -> ScalarMargin:
    """VSWR = (1+|Gamma|)/(1-|Gamma|) for |Gamma| < 1.
    |Gamma| = 1 -> UNSUPPORTED (infinite VSWR, never Infinity stored).
    |Gamma| > 1 -> UNSUPPORTED (active load, VSWR undefined)."""
    c = ctx or make_context()
    _require_complex(gamma, "Gamma")
    mag = gamma.modulus()
    if mag == 1:
        return ScalarMargin("UNSUPPORTED", None, "infinite VSWR at |Gamma| = 1")
    if mag > 1:
        return ScalarMargin("UNSUPPORTED", None, "VSWR undefined for active load (|Gamma| > 1)")
    return ScalarMargin("FINITE", c.divide(c.add(Decimal(1), mag), c.subtract(Decimal(1), mag)))


def vswr_from_load(z_norm: DecimalComplex, ctx=None) -> ScalarMargin:
    """VSWR of a normalized load z = x + jy without forming 1 − |Gamma| (no cancellation).

    1 − |Gamma|^2 = 4x/|z + 1|^2, so VSWR = (1 + |Gamma|)^2/(1 − |Gamma|^2)
    = (|z + 1| + |z − 1|)^2 / (4x).  The classification is exact from the
    sign of x: x > 0 -> FINITE; x = 0 -> UNSUPPORTED (|Gamma| = 1 exactly,
    infinite VSWR); x < 0 -> UNSUPPORTED (active load); z = −1 -> UNSUPPORTED
    (Gamma undefined).  ``vswr(gamma)`` forms 1 − |Gamma| and loses all digits
    once 1 − |Gamma| < 10^−50; this form keeps the working relative precision
    for every x > 0 (SIGNALS_FLOAT_DECIMAL_BOUND.md).  Added 2026-12-20."""
    c = ctx or make_context()
    _require_complex(z_norm, "z")
    x = z_norm.re
    if x == -1 and z_norm.im == 0:
        return ScalarMargin("UNSUPPORTED", None, "Gamma undefined at z = -1")
    if x == 0:
        return ScalarMargin("UNSUPPORTED", None, "infinite VSWR at |Gamma| = 1 (Re z = 0)")
    if x < 0:
        return ScalarMargin("UNSUPPORTED", None, "VSWR undefined for active load (Re z < 0)")
    one = DecimalComplex(Decimal(1), Decimal(0))
    s = c.add((z_norm + one).modulus(), (z_norm - one).modulus())
    return ScalarMargin("FINITE", c.divide(c.multiply(s, s), c.multiply(Decimal(4), x)))


def return_loss_db(gamma: DecimalComplex, ctx=None) -> ScalarMargin:
    """RL = -20*log10(|Gamma|), |Gamma| > 0 finite (sign preserved:
    negative RL = return gain, documented). |Gamma| = 0 -> UNSUPPORTED
    (infinite RL, never Infinity stored)."""
    c = ctx or make_context()
    _require_complex(gamma, "Gamma")
    mag = gamma.modulus()
    if mag == 0:
        return ScalarMargin("UNSUPPORTED", None, "infinite return loss at Gamma = 0")
    log_mag = decimal_log10(mag, c)
    return ScalarMargin("FINITE", c.minus(c.multiply(Decimal(20), log_mag)))


def insertion_loss_db(s21: DecimalComplex, ctx=None) -> ScalarMargin:
    """IL = -20*log10(|S21|), same domain rule as RL."""
    c = ctx or make_context()
    _require_complex(s21, "S21")
    mag = s21.modulus()
    if mag == 0:
        return ScalarMargin("UNSUPPORTED", None, "infinite insertion loss at S21 = 0")
    log_mag = decimal_log10(mag, c)
    return ScalarMargin("FINITE", c.minus(c.multiply(Decimal(20), log_mag)))


def mismatch_loss_db(gamma: DecimalComplex, ctx=None) -> ScalarMargin:
    """ML = -10*log10(1 - |Gamma|^2), |Gamma| < 1 (mismatch loss >= 0).
    |Gamma| >= 1 -> UNSUPPORTED."""
    c = ctx or make_context()
    _require_complex(gamma, "Gamma")
    mag = gamma.modulus()
    if mag >= 1:
        return ScalarMargin("UNSUPPORTED", None, "mismatch loss undefined for |Gamma| >= 1")
    one_minus = c.subtract(Decimal(1), c.multiply(mag, mag))
    log_val = decimal_log10(one_minus, c)
    return ScalarMargin("FINITE", c.minus(c.multiply(Decimal(10), log_val)))


@dataclass(frozen=True)
class SParametersLike:
    """Minimal 2x2 S-parameter view consumed by margins (avoids an
    import cycle with ``rf.sparams``; both operate on the same plain
    DecimalComplex fields)."""

    s11: DecimalComplex
    s12: DecimalComplex
    s21: DecimalComplex
    s22: DecimalComplex


def input_reflection_loaded(s: SParametersLike, gamma_load: DecimalComplex, ctx=None) -> DecimalComplex:
    """Gamma_in = S11 + S12*S21*Gamma_L / (1 - S22*Gamma_L)."""
    denom = DecimalComplex.one() - s.s22 * gamma_load
    if denom.is_zero_exact():
        raise ControlError(ControlStatus.SINGULAR, "Gamma_in singular (1 - S22*GammaL == 0)")
    return s.s11 + (s.s12 * s.s21 * gamma_load) / denom


def transducer_gain(
    s: SParametersLike, gamma_source: DecimalComplex, gamma_load: DecimalComplex, ctx=None
) -> ScalarMargin:
    """GT = |S21|^2*(1-|Gs|^2)*(1-|GL|^2) / (|1-Gs*Gin|^2*|1-S22*GL|^2),
    Gin the loaded input reflection (gate §6). GA, GP and GTU live in
    ``available_gain``/``power_gain``/``unilateral_gain`` (CI-RF-19)."""
    c = ctx or make_context()
    denom22 = DecimalComplex.one() - s.s22 * gamma_load
    if denom22.is_zero_exact():
        return ScalarMargin("UNSUPPORTED", None, "GT singular (1 - S22*GammaL == 0)")
    gamma_in = input_reflection_loaded(s, gamma_load, c)
    denom_gs = DecimalComplex.one() - gamma_source * gamma_in
    if denom_gs.is_zero_exact():
        return ScalarMargin("UNSUPPORTED", None, "GT singular (1 - Gs*Gin == 0)")
    num = c.multiply(
        c.multiply(s.s21.squared_modulus(), c.subtract(Decimal(1), gamma_source.squared_modulus())),
        c.subtract(Decimal(1), gamma_load.squared_modulus()),
    )
    den = c.multiply(denom_gs.squared_modulus(), denom22.squared_modulus())
    if den == 0:
        return ScalarMargin("UNSUPPORTED", None, "GT singular (zero denominator)")
    return ScalarMargin("FINITE", c.divide(num, den))


@dataclass(frozen=True)
class StabilityFactors:
    delta: DecimalComplex
    k: Decimal
    mu: Decimal


def rollett_stability(s: SParametersLike, ctx=None) -> StabilityFactors:
    """Rollett K and mu stability factors (standard closed forms):

        Delta = S11*S22 - S12*S21
        K = (1 - |S11|^2 - |S22|^2 + |Delta|^2) / (2*|S12*S21|)
        mu = (1 - |S11|^2) / (|S22 - Delta*conj(S11)| + |S12*S21|)

    K > 1 and mu > 1 both indicate unconditional stability (mu is the
    single-parameter test, gate §19 P3-I020 bounds only GT for passive
    networks; K/mu are additional diagnostics)."""
    c = ctx or make_context()
    delta = s.s11 * s.s22 - s.s12 * s.s21
    s12s21_mag = (s.s12 * s.s21).modulus()
    if s12s21_mag == 0:
        raise ControlError(ControlStatus.SINGULAR, "K singular: S12*S21 == 0")
    numerator = c.add(
        c.subtract(
            c.subtract(Decimal(1), s.s11.squared_modulus()),
            s.s22.squared_modulus(),
        ),
        delta.squared_modulus(),
    )
    k = c.divide(numerator, c.multiply(Decimal(2), s12s21_mag))
    mu_denom = c.add((s.s22 - delta * s.s11.conjugate()).modulus(), s12s21_mag)
    if mu_denom == 0:
        raise ControlError(ControlStatus.SINGULAR, "mu singular: zero denominator")
    mu = c.divide(c.subtract(Decimal(1), s.s11.squared_modulus()), mu_denom)
    return StabilityFactors(delta=delta, k=k, mu=mu)


def output_reflection_loaded(s: SParametersLike, gamma_source: DecimalComplex, ctx=None) -> DecimalComplex:
    """Gamma_out = S22 + S12*S21*Gamma_s / (1 - S11*Gamma_s)."""
    _require_complex(gamma_source, "Gamma_s")
    denom = DecimalComplex.one() - s.s11 * gamma_source
    if denom.is_zero_exact():
        raise ControlError(ControlStatus.SINGULAR, "Gamma_out singular (1 - S11*GammaS == 0)")
    return s.s22 + (s.s12 * s.s21 * gamma_source) / denom


def available_gain(s: SParametersLike, gamma_source: DecimalComplex, ctx=None) -> ScalarMargin:
    """GA = |S21|^2*(1-|Gs|^2) / (|1-S11*Gs|^2*(1-|Gout|^2)) (CI-RF-19).

    The available output power only exists while the output port is
    passive (|Gout| < 1); otherwise UNSUPPORTED. GA = GT at GL = Gout*."""
    c = ctx or make_context()
    _require_complex(gamma_source, "Gamma_s")
    denom11 = DecimalComplex.one() - s.s11 * gamma_source
    if denom11.is_zero_exact():
        return ScalarMargin("UNSUPPORTED", None, "GA singular (1 - S11*GammaS == 0)")
    gamma_out = output_reflection_loaded(s, gamma_source, c)
    one_minus_out = c.subtract(Decimal(1), gamma_out.squared_modulus())
    if one_minus_out <= 0:
        return ScalarMargin("UNSUPPORTED", None, "GA undefined: |Gamma_out| >= 1 (active output port)")
    num = c.multiply(s.s21.squared_modulus(), c.subtract(Decimal(1), gamma_source.squared_modulus()))
    return ScalarMargin("FINITE", c.divide(num, c.multiply(denom11.squared_modulus(), one_minus_out)))


def power_gain(s: SParametersLike, gamma_load: DecimalComplex, ctx=None) -> ScalarMargin:
    """GP = |S21|^2*(1-|GL|^2) / (|1-S22*GL|^2*(1-|Gin|^2)) (CI-RF-19).

    Needs a passive input port (|Gin| < 1); otherwise UNSUPPORTED.
    GP = GT at Gs = Gin*."""
    c = ctx or make_context()
    _require_complex(gamma_load, "Gamma_L")
    denom22 = DecimalComplex.one() - s.s22 * gamma_load
    if denom22.is_zero_exact():
        return ScalarMargin("UNSUPPORTED", None, "GP singular (1 - S22*GammaL == 0)")
    gamma_in = input_reflection_loaded(s, gamma_load, c)
    one_minus_in = c.subtract(Decimal(1), gamma_in.squared_modulus())
    if one_minus_in <= 0:
        return ScalarMargin("UNSUPPORTED", None, "GP undefined: |Gamma_in| >= 1 (active input port)")
    num = c.multiply(s.s21.squared_modulus(), c.subtract(Decimal(1), gamma_load.squared_modulus()))
    return ScalarMargin("FINITE", c.divide(num, c.multiply(denom22.squared_modulus(), one_minus_in)))


@dataclass(frozen=True)
class UnilateralGain:
    """GTU = Gs*G0*GL (S12 assumed 0), each factor kept apart."""

    g_source: Decimal
    g_device: Decimal
    g_load: Decimal
    gtu: Decimal


def unilateral_gain(
    s: SParametersLike, gamma_source: DecimalComplex, gamma_load: DecimalComplex, ctx=None
) -> UnilateralGain:
    """Gs = (1-|Gs|^2)/|1-S11*Gs|^2, G0 = |S21|^2,
    GL = (1-|GL|^2)/|1-S22*GL|^2 and GTU = Gs*G0*GL (CI-RF-19).

    S12 is ignored by definition; ``unilateral_figure_of_merit`` bounds
    the error that makes against GT."""
    c = ctx or make_context()
    _require_complex(gamma_source, "Gamma_s")
    _require_complex(gamma_load, "Gamma_L")
    d_s = DecimalComplex.one() - s.s11 * gamma_source
    d_l = DecimalComplex.one() - s.s22 * gamma_load
    if d_s.is_zero_exact() or d_l.is_zero_exact():
        raise ControlError(ControlStatus.SINGULAR, "GTU singular (1 - S11*Gs or 1 - S22*GL == 0)")
    g_s = c.divide(c.subtract(Decimal(1), gamma_source.squared_modulus()), d_s.squared_modulus())
    g_0 = s.s21.squared_modulus()
    g_l = c.divide(c.subtract(Decimal(1), gamma_load.squared_modulus()), d_l.squared_modulus())
    return UnilateralGain(g_s, g_0, g_l, c.multiply(c.multiply(g_s, g_0), g_l))


@dataclass(frozen=True)
class UnilateralFigure:
    """U and the bounds 1/(1+U)^2 < GT/GTU < 1/(1-U)^2 (upper only if U < 1)."""

    u: Decimal
    lower: Decimal
    upper: Decimal | None
    reason: str = ""


def unilateral_figure_of_merit(s: SParametersLike, ctx=None) -> UnilateralFigure:
    """U = |S12*S21*S11*S22| / ((1-|S11|^2)*(1-|S22|^2)), valid for
    |S11| < 1 and |S22| < 1 (the bound is stated for the conjugately
    matched unilateral design; outside that domain INVALID)."""
    c = ctx or make_context()
    a = c.subtract(Decimal(1), s.s11.squared_modulus())
    b = c.subtract(Decimal(1), s.s22.squared_modulus())
    if a <= 0 or b <= 0:
        raise ControlError(ControlStatus.INVALID, "U needs |S11| < 1 and |S22| < 1")
    u = c.divide((s.s12 * s.s21 * s.s11 * s.s22).modulus(), c.multiply(a, b))
    one_plus = c.add(Decimal(1), u)
    lower = c.divide(Decimal(1), c.multiply(one_plus, one_plus))
    if u >= 1:
        return UnilateralFigure(u, lower, None, "U >= 1: no upper bound")
    one_minus = c.subtract(Decimal(1), u)
    return UnilateralFigure(u, lower, c.divide(Decimal(1), c.multiply(one_minus, one_minus)))


@dataclass(frozen=True)
class StabilityCircle:
    """|Gamma_in| = 1 (plane "load") or |Gamma_out| = 1 (plane "source").

    ``stable_inside`` is True when the stable region is the disc,
    False when it is the outside, None when undecidable (the reference
    reflection |S11| or |S22| is exactly 1). status "LINE" marks the
    degenerate |S_kk|^2 == |Delta|^2 case (the circle becomes a line;
    centre and radius are None)."""

    plane: str
    status: str  # "CIRCLE" | "LINE"
    center: DecimalComplex | None
    radius: Decimal | None
    stable_inside: bool | None
    reason: str = ""


def _circle(plane: str, s_kk: DecimalComplex, s_other: DecimalComplex, delta: DecimalComplex,
            s12s21_mag: Decimal, c) -> StabilityCircle:
    den = c.subtract(s_kk.squared_modulus(), delta.squared_modulus())
    if den == 0:
        return StabilityCircle(plane, "LINE", None, None, None,
                               "|S_kk|^2 == |Delta|^2: the stability boundary is a straight line")
    center = (s_kk - delta * s_other.conjugate()).conjugate() / DecimalComplex(den, Decimal(0))
    radius = c.divide(s12s21_mag, den.copy_abs())  # copy_abs: no 28-digit rounding
    # The origin of this plane maps to |Gamma| = |S_other|: stable iff < 1.
    ref = s_other.modulus()
    if ref == 1:
        return StabilityCircle(plane, "CIRCLE", center, radius, None,
                               "|S_other| == 1: the origin lies on the boundary, side undecided")
    origin_inside = center.modulus() < radius
    return StabilityCircle(plane, "CIRCLE", center, radius, origin_inside == (ref < 1))


def stability_circles(s: SParametersLike, ctx=None) -> tuple[StabilityCircle, StabilityCircle]:
    """Load and source stability circles (CI-RF-18, spec §11.9):

        C_L = (S22 - Delta*conj(S11))* / (|S22|^2 - |Delta|^2),
        r_L = |S12*S21| / ||S22|^2 - |Delta|^2|,
        C_s = (S11 - Delta*conj(S22))* / (|S11|^2 - |Delta|^2),
        r_s = |S12*S21| / ||S11|^2 - |Delta|^2|.

    The stable side follows from the origin: Gamma_L = 0 gives
    Gamma_in = S11, so the origin of the load plane is stable iff
    |S11| < 1 (symmetrically |S22| for the source plane)."""
    c = ctx or make_context()
    delta = s.s11 * s.s22 - s.s12 * s.s21
    s12s21_mag = (s.s12 * s.s21).modulus()
    if s12s21_mag == 0:
        raise ControlError(ControlStatus.SINGULAR, "stability circles need S12*S21 != 0 (unilateral device)")
    load = _circle("load", s.s22, s.s11, delta, s12s21_mag, c)
    source = _circle("source", s.s11, s.s22, delta, s12s21_mag, c)
    return load, source
