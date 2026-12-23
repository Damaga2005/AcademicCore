"""Filter template specification and tolerance conversions (SS-16, Topic 10 & 11).

Implements exact conversions between:
- Attenuation specifications in dB (alpha_p, alpha_a)
- Linear ripple tolerances (delta_p, delta_a)
- Normalized frequencies F_p, F_a and transition bandwidth Delta_F
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from enum import Enum
from typing import Optional

from academic_core.domain.signals.errors import SignalsError, SignalsStatus
from academic_core.domain.signals.errors import require_finite
from academic_core.domain.signals.errors import require_member


class FilterType(str, Enum):
    """Filter response type."""

    LOWPASS = "LOWPASS"
    HIGHPASS = "HIGHPASS"
    BANDPASS = "BANDPASS"
    BANDSTOP = "BANDSTOP"


@dataclass(frozen=True)
class FilterTemplate:
    """Exact specification of a digital filter template."""

    filter_type: FilterType
    Fp: float
    Fa: float
    alpha_p_db: float
    alpha_a_db: float
    delta_p: float
    delta_a: float
    href: float
    fm_hz: Optional[float] = None

    @property
    def transition_band_F(self) -> float:
        return abs(self.Fa - self.Fp)

    @classmethod
    def from_hz(
        cls,
        filter_type: FilterType,
        fp_hz: float,
        fa_hz: float,
        fm_hz: float,
        alpha_p_db: float,
        alpha_a_db: float,
    ) -> FilterTemplate:
        """Template from edges in Hz and the sampling frequency: Fp=fp/fm, Fa=fa/fm."""
        require_finite("from_hz", locals())
        require_member(filter_type, FilterType, "filter_type")
        vals = [float(v) for v in (fp_hz, fa_hz, fm_hz)]
        if not all(math.isfinite(v) for v in vals) or vals[2] <= 0.0:
            raise SignalsError(SignalsStatus.INVALID, "fp, fa, fm must be finite and fm > 0")
        return cls.from_db(filter_type=filter_type, Fp=vals[0] / vals[2], Fa=vals[1] / vals[2],
                           alpha_p_db=alpha_p_db, alpha_a_db=alpha_a_db, fm_hz=vals[2])

    @classmethod
    def from_db(
        cls,
        filter_type: FilterType,
        Fp: float,
        Fa: float,
        alpha_p_db: float,
        alpha_a_db: float,
        fm_hz: Optional[float] = None,
    ) -> FilterTemplate:
        """Create FilterTemplate from dB specifications (alpha_p, alpha_a)."""
        require_finite("from_db", locals())
        require_member(filter_type, FilterType, "filter_type")
        if alpha_p_db <= 0 or alpha_a_db <= 0:
            raise SignalsError(SignalsStatus.INVALID, "alpha_p and alpha_a in dB must be > 0")
        if not (0.0 <= Fp <= 0.5 and 0.0 <= Fa <= 0.5):
            raise SignalsError(SignalsStatus.INVALID, "Normalized frequencies Fp, Fa must lie in [0, 0.5]")

        # Exact formulas from course slide 3 (Topic 10):
        # delta_p = (1 - 10^(-alpha_p / 20)) / (1 + 10^(-alpha_p / 20))
        # delta_a = (1 + delta_p) * 10^(-alpha_a / 20)
        ten_p = 10.0 ** (-alpha_p_db / 20.0)
        dp = (1.0 - ten_p) / (1.0 + ten_p)

        ten_a = 10.0 ** (-alpha_a_db / 20.0)
        da = (1.0 + dp) * ten_a

        href = 1.0 + dp

        return cls(
            filter_type=filter_type,
            Fp=float(Fp),
            Fa=float(Fa),
            alpha_p_db=float(alpha_p_db),
            alpha_a_db=float(alpha_a_db),
            delta_p=float(dp),
            delta_a=float(da),
            href=float(href),
            fm_hz=fm_hz,
        )

    @classmethod
    def from_tolerances(
        cls,
        filter_type: FilterType,
        Fp: float,
        Fa: float,
        delta_p: float,
        delta_a: float,
        fm_hz: Optional[float] = None,
    ) -> FilterTemplate:
        """Create FilterTemplate from linear tolerances (delta_p, delta_a)."""
        require_finite("from_tolerances", locals())
        require_member(filter_type, FilterType, "filter_type")
        if delta_p <= 0 or delta_a <= 0 or delta_p >= 1.0:
            raise SignalsError(SignalsStatus.INVALID, "delta_p in (0, 1) and delta_a > 0 required")

        href = 1.0 + delta_p
        # alpha_p = -20 * log10((1 - delta_p) / (1 + delta_p))
        alpha_p = -20.0 * math.log10((1.0 - delta_p) / href)
        # alpha_a = -20 * log10(delta_a / href)
        alpha_a = -20.0 * math.log10(delta_a / href)

        return cls(
            filter_type=filter_type,
            Fp=float(Fp),
            Fa=float(Fa),
            alpha_p_db=float(alpha_p),
            alpha_a_db=float(alpha_a),
            delta_p=float(delta_p),
            delta_a=float(delta_a),
            href=float(href),
            fm_hz=fm_hz,
        )


def require_single_band(template: FilterTemplate) -> None:
    """Fail closed for band types: a template has one (Fp, Fa) pair, and the designers built on it would
    silently treat BANDPASS / BANDSTOP as low-pass (they did until 2026-12-22)."""
    if template.filter_type in (FilterType.BANDPASS, FilterType.BANDSTOP):
        raise SignalsError(SignalsStatus.INVALID,
                           "A two-edge FilterTemplate does not express a band-pass or band-stop filter")
