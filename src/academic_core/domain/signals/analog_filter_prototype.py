# SPDX-License-Identifier: MIT
"""``AnalogFilterPrototype`` (SIGNALS_LAB.md §23.4, D8).

The minimum order and the normalized poles and zeros come from the circuits lab, which was
built first (``circuits/filtros_aprox.py``); here they are only taken to the template in Hz:
``s -> s / wp`` (low-pass) or ``s -> wp / s`` (high-pass), plus the split into sections.
Band-pass, band-stop and Bessel are not covered.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from decimal import Decimal
from typing import Optional, Tuple

from academic_core.domain.circuits.circuits import filtros_aprox
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida, con_precision

from .errors import SignalsError, SignalsStatus, engine_entry, require_finite

FAMILIES = ("butterworth", "chebyshev1", "chebyshev2", "eliptico")
_MAX_ORDER = 30


@dataclass(frozen=True)
class AnalogSection:
    w0_rad_s: float
    q: Optional[float]  # None: first-order section
    zero_w_rad_s: Optional[float]  # finite zero pair on the jw axis
    kind: str  # "lowpass" | "highpass" | "lowpass-notch" | "highpass-notch"


@dataclass(frozen=True)
class AnalogFilterPrototype:
    family: str
    response: str  # "lowpass" | "highpass"
    order: int
    fp_hz: float
    fa_hz: float
    alpha_p_db: float
    alpha_a_db: float
    zeros: Tuple[complex, ...]  # rad/s
    poles: Tuple[complex, ...]  # rad/s
    gain: float  # H(s) = gain * prod(s - z) / prod(s - p)
    h_ref: float  # |H| at DC (low-pass) or at infinity (high-pass)
    sections: Tuple[AnalogSection, ...]

    def prototype_magnitude_at_hz(self, f_hz: float) -> float:
        require_finite("prototype_magnitude_at_hz", locals())
        s = complex(0.0, 2.0 * math.pi * f_hz)
        h = complex(self.gain)
        # one zero per pole where there is one, so the products do not overflow
        for i, p in enumerate(self.poles):
            h *= ((s - self.zeros[i]) if i < len(self.zeros) else 1.0) / (s - p)
        return abs(h)

    def attenuation_db_at_hz(self, f_hz: float) -> float:
        m = self.prototype_magnitude_at_hz(f_hz)
        return math.inf if m == 0.0 else -20.0 * math.log10(m)


def _sections(poles, zeros, response: str) -> Tuple[AnalogSection, ...]:
    tol = 1e-9 * max(abs(p) for p in poles)
    upper = [p for p in poles if p.imag > tol]
    real = [p for p in poles if abs(p.imag) <= tol]
    notches = sorted(abs(z.imag) for z in zeros if z.imag > tol)
    out = [AnalogSection(abs(p), None, None, response) for p in real]
    # Highest Q takes the closest remaining zero (same rule as circuits §10.11).
    pairs = sorted(upper, key=lambda p: abs(p) / (-2.0 * p.real), reverse=True)
    for p in pairs:
        zw = None
        if notches:
            zw = min(notches, key=lambda w: abs(w - abs(p)))
            notches.remove(zw)
        out.append(AnalogSection(abs(p), abs(p) / (-2.0 * p.real), zw, response + ("-notch" if zw else "")))
    return tuple(sorted(out, key=lambda s: s.q or 0.0))


@engine_entry
def analog_filter_prototype(
    family: str,
    fp_hz: float,
    fa_hz: float,
    alpha_p_db: float,
    alpha_a_db: float,
    order: Optional[int] = None,
) -> AnalogFilterPrototype:
    """Analog low-pass (``fp < fa``) or high-pass (``fp > fa``) prototype for a template in Hz."""
    require_finite("analog_filter_prototype", locals())
    if family not in FAMILIES:
        raise SignalsError(SignalsStatus.INVALID, f"family must be one of {FAMILIES}, got {family!r}")
    if fp_hz <= 0 or fa_hz <= 0 or fp_hz == fa_hz:
        raise SignalsError(SignalsStatus.INVALID, "fp and fa must be positive and different")
    if not 0 < alpha_p_db < alpha_a_db:
        raise SignalsError(SignalsStatus.INVALID, "need 0 < alpha_p < alpha_a (dB)")
    response = "lowpass" if fp_hz < fa_hz else "highpass"
    ap, aa = Decimal(repr(float(alpha_p_db))), Decimal(repr(float(alpha_a_db)))
    try:
        with con_precision():
            fp, fa = Decimal(repr(float(fp_hz))), Decimal(repr(float(fa_hz)))
            omega_s = fa / fp if response == "lowpass" else fp / fa
            n = order if order is not None else filtros_aprox.orden_minimo(family, ap, aa, omega_s)[0]
            if isinstance(n, bool) or not isinstance(n, int) or not 1 <= n <= _MAX_ORDER:
                raise SignalsError(SignalsStatus.INVALID, f"order {n} outside 1..{_MAX_ORDER}")
            proto = filtros_aprox.prototipo(family, n, ap, aa, omega_s)
    except EntradaInvalida as exc:
        raise SignalsError(SignalsStatus.INVALID, str(exc)) from exc

    wp = 2.0 * math.pi * fp_hz
    p0 = [complex(float(p.re), float(p.im)) for p in proto.polos]
    z0 = [complex(float(z.re), float(z.im)) for z in proto.ceros]
    h_ref = float(proto.ganancia)
    if response == "lowpass":
        poles = [p * wp for p in p0]
        zeros = [z * wp for z in z0]
        gain = h_ref
        for i, p in enumerate(poles):
            gain *= (-p) / (-zeros[i]) if i < len(zeros) else -p
        gain = gain.real
    else:
        poles = [wp / p for p in p0]
        zeros = [wp / z for z in z0] + [0j] * (len(p0) - len(z0))
        gain = h_ref
    if not math.isfinite(gain):
        raise SignalsError(SignalsStatus.NUMERICAL_ERROR, "gain overflows a double")
    return AnalogFilterPrototype(
        family=family, response=response, order=n, fp_hz=float(fp_hz), fa_hz=float(fa_hz),
        alpha_p_db=float(alpha_p_db), alpha_a_db=float(alpha_a_db), zeros=tuple(zeros),
        poles=tuple(poles), gain=float(gain), h_ref=h_ref, sections=_sections(poles, zeros, response),
    )
