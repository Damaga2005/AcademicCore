# SPDX-License-Identifier: MIT
"""``AnalogFilterPrototype`` y ``AnalogFilterRealization`` (SIGNALS_LAB.md §12.11, §23.4, D8).

El orden mínimo, los polos/ceros normalizados y la realización activa (Sallen-Key,
MFB, Tow-Thomas, KHN, etc.) provienen del motor canónico de CircuitsLab
(``circuits/filtros_aprox.py`` y ``circuits/filtros.py``); aquí se llevan a la
plantilla en Hz (paso bajo, paso alto, paso banda, rechazo de banda, más Bessel
con orden explícito) y se puentea la realización sin duplicar ningún solver.
"""

from __future__ import annotations

import cmath
import math
from dataclasses import dataclass
from decimal import Decimal
from typing import Dict, Optional, Tuple

from academic_core.domain.circuits.circuits import filtros as circuitos_filtros
from academic_core.domain.circuits.circuits import filtros_aprox
from academic_core.domain.circuits.circuits.contrato import EntradaInvalida, con_precision

from .errors import SignalsError, SignalsStatus, engine_entry, require_finite

FAMILIES = ("butterworth", "chebyshev1", "chebyshev2", "eliptico")
ALL_FAMILIES = (*FAMILIES, "bessel")
RESPONSES = ("lowpass", "highpass", "bandpass", "bandstop")
_MAX_ORDER = 30
_RESPONSE_TO_CIRCUITS = {
    "lowpass": "paso_bajo",
    "highpass": "paso_alto",
    "bandpass": "paso_banda",
    "bandstop": "rechazo_banda",
}


@dataclass(frozen=True)
class AnalogSection:
    w0_rad_s: float
    q: Optional[float]  # None: first-order section
    zero_w_rad_s: Optional[float]  # finite zero pair on the jw axis
    kind: str  # "lowpass" | "highpass" | "bandpass" | "bandstop" | "*-notch"


@dataclass(frozen=True)
class AnalogFilterPrototype:
    family: str
    response: str  # "lowpass" | "highpass" | "bandpass" | "bandstop"
    order: int
    fp_hz: float
    fa_hz: float
    alpha_p_db: float
    alpha_a_db: float
    zeros: Tuple[complex, ...]  # rad/s
    poles: Tuple[complex, ...]  # rad/s
    gain: float  # H(s) = gain * prod(s - z) / prod(s - p)
    h_ref: float  # |H| at DC (LP/BS), infinity (HP), or w0 (BP)
    sections: Tuple[AnalogSection, ...]
    fp2_hz: Optional[float] = None
    fa2_hz: Optional[float] = None
    prototype_order: Optional[int] = None

    def prototype_magnitude_at_hz(self, f_hz: float) -> float:
        require_finite("prototype_magnitude_at_hz", locals())
        s = complex(0.0, 2.0 * math.pi * f_hz)
        h = complex(self.gain)
        for i, p in enumerate(self.poles):
            h *= ((s - self.zeros[i]) if i < len(self.zeros) else 1.0) / (s - p)
        return abs(h)

    def attenuation_db_at_hz(self, f_hz: float) -> float:
        m = self.prototype_magnitude_at_hz(f_hz)
        return math.inf if m == 0.0 else -20.0 * math.log10(m)


@dataclass(frozen=True)
class AnalogStageRealization:
    """Resumen de una etapa activa realizada por CircuitsLab."""

    index: int
    topology: str
    kind: str
    f0_hz: float
    q: Optional[float]
    gain: float
    components: Tuple[Tuple[str, float, str], ...]


@dataclass(frozen=True)
class AnalogFilterRealization:
    """Realización de circuito activo delegada en ``circuits/filtros.py`` (D8)."""

    prototype: AnalogFilterPrototype
    tecnologia: str
    stages: Tuple[AnalogStageRealization, ...]
    ap_real_db: float
    as_real_db: float
    mna_verified: bool
    verification_notes: Tuple[str, ...]
    convention: str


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


def _quadratic_roots(a: complex, b: complex, c: complex) -> Tuple[complex, complex]:
    disc = cmath.sqrt(b * b - 4.0 * a * c)
    return ((-b + disc) / (2.0 * a), (-b - disc) / (2.0 * a))


def _normalize_gain_at(poles, zeros, s_ref: complex, target_mag: float) -> float:
    h = complex(1.0)
    for i, p in enumerate(poles):
        h *= ((s_ref - zeros[i]) if i < len(zeros) else 1.0) / (s_ref - p)
    mag = abs(h)
    if mag == 0.0 or not math.isfinite(mag):
        raise SignalsError(SignalsStatus.NUMERICAL_ERROR, "cannot normalize filter gain at reference frequency")
    return float(target_mag / mag)


@engine_entry
def analog_filter_prototype(
    family: str,
    fp_hz: float,
    fa_hz: float,
    alpha_p_db: float,
    alpha_a_db: float,
    order: Optional[int] = None,
    *,
    fp2_hz: Optional[float] = None,
    fa2_hz: Optional[float] = None,
) -> AnalogFilterPrototype:
    """Prototipo analógico LP, HP, BP o BS en Hz (Butterworth, Chebyshev I/II, Elíptico y Bessel).

    - Paso bajo: ``fp < fa`` (sin ``fp2_hz``/``fa2_hz``).
    - Paso alto: ``fp > fa`` (sin ``fp2_hz``/``fa2_hz``).
    - Paso banda: ``fa < fp < fp2 < fa2``.
    - Rechazo de banda: ``fp < fa < fa2 < fp2``.
    - Bessel requiere ``order`` explícito (misma regla que ``circuits/filtros.py``).
    """
    require_finite("analog_filter_prototype", locals())
    if family not in ALL_FAMILIES:
        raise SignalsError(SignalsStatus.INVALID, f"family must be one of {ALL_FAMILIES}, got {family!r}")
    if family == "bessel" and order is None:
        raise SignalsError(SignalsStatus.INVALID, "bessel prototype requires an explicit integer order")
    if (fp2_hz is None) != (fa2_hz is None):
        raise SignalsError(SignalsStatus.INVALID, "fp2_hz and fa2_hz must both be provided or both omitted")
    if fp_hz <= 0 or fa_hz <= 0 or fp_hz == fa_hz:
        raise SignalsError(SignalsStatus.INVALID, "fp and fa must be positive and different")
    if not 0 < alpha_p_db < alpha_a_db:
        raise SignalsError(SignalsStatus.INVALID, "need 0 < alpha_p < alpha_a (dB)")

    if fp2_hz is None:
        response = "lowpass" if fp_hz < fa_hz else "highpass"
    else:
        if fp2_hz <= 0 or fa2_hz <= 0:
            raise SignalsError(SignalsStatus.INVALID, "fp2 and fa2 must be positive")
        if fa_hz < fp_hz < fp2_hz < fa2_hz:
            response = "bandpass"
        elif fp_hz < fa_hz < fa2_hz < fp2_hz:
            response = "bandstop"
        else:
            raise SignalsError(
                SignalsStatus.INVALID,
                "for bandpass need fa < fp < fp2 < fa2; for bandstop need fp < fa < fa2 < fp2",
            )

    ap, aa = Decimal(repr(float(alpha_p_db))), Decimal(repr(float(alpha_a_db)))
    try:
        with con_precision():
            fp, fa = Decimal(repr(float(fp_hz))), Decimal(repr(float(fa_hz)))
            if response == "lowpass":
                omega_s = fa / fp
            elif response == "highpass":
                omega_s = fp / fa
            elif response == "bandpass":
                fp2, fa2 = Decimal(repr(float(fp2_hz))), Decimal(repr(float(fa2_hz)))
                w0_sq = fp * fp2
                bw = fp2 - fp
                o1 = abs(fa * fa - w0_sq) / (bw * fa)
                o2 = abs(fa2 * fa2 - w0_sq) / (bw * fa2)
                omega_s = min(o1, o2)
            else:  # bandstop
                fp2, fa2 = Decimal(repr(float(fp2_hz))), Decimal(repr(float(fa2_hz)))
                w0_sq = fp * fp2
                bw = fp2 - fp
                o1 = (bw * fa) / abs(fa * fa - w0_sq)
                o2 = (bw * fa2) / abs(fa2 * fa2 - w0_sq)
                omega_s = min(o1, o2)

            if order is not None:
                n = order
            else:
                n = filtros_aprox.orden_minimo(family, ap, aa, omega_s)[0]
            max_proto = _MAX_ORDER // 2 if response in ("bandpass", "bandstop") else _MAX_ORDER
            if isinstance(n, bool) or not isinstance(n, int) or not 1 <= n <= max_proto:
                raise SignalsError(SignalsStatus.INVALID, f"order {n} outside 1..{max_proto}")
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
    elif response == "highpass":
        poles = [wp / p for p in p0]
        zeros = [wp / z for z in z0] + [0j] * (len(p0) - len(z0))
        gain = h_ref
    elif response == "bandpass":
        wp2 = 2.0 * math.pi * float(fp2_hz)
        w0 = math.sqrt(wp * wp2)
        bw = wp2 - wp
        poles = []
        for p in p0:
            poles.extend(_quadratic_roots(1.0, -bw * p, w0 * w0))
        zeros = []
        for z in z0:
            zeros.extend(_quadratic_roots(1.0, -bw * z, w0 * w0))
        zeros.extend([0j] * (len(p0) - len(z0)))
        gain = _normalize_gain_at(poles, zeros, complex(0.0, w0), h_ref)
    else:  # bandstop
        wp2 = 2.0 * math.pi * float(fp2_hz)
        w0 = math.sqrt(wp * wp2)
        bw = wp2 - wp
        poles = []
        for p in p0:
            poles.extend(_quadratic_roots(p, -bw, p * w0 * w0))
        zeros = []
        for z in z0:
            zeros.extend(_quadratic_roots(z, -bw, z * w0 * w0))
        for _ in range(len(p0) - len(z0)):
            zeros.extend([complex(0.0, w0), complex(0.0, -w0)])
        gain = _normalize_gain_at(poles, zeros, 0j, h_ref)

    if not math.isfinite(gain):
        raise SignalsError(SignalsStatus.NUMERICAL_ERROR, "gain overflows a double")
    total_order = len(poles)
    return AnalogFilterPrototype(
        family=family,
        response=response,
        order=total_order,
        fp_hz=float(fp_hz),
        fa_hz=float(fa_hz),
        alpha_p_db=float(alpha_p_db),
        alpha_a_db=float(alpha_a_db),
        zeros=tuple(zeros),
        poles=tuple(poles),
        gain=float(gain),
        h_ref=h_ref,
        sections=_sections(poles, zeros, response),
        fp2_hz=float(fp2_hz) if fp2_hz is not None else None,
        fa2_hz=float(fa2_hz) if fa2_hz is not None else None,
        prototype_order=n,
    )


@engine_entry
def realize_analog_filter(
    prototype: AnalogFilterPrototype,
    *,
    tecnologia: str = "rc",
    c_ref_f: Optional[float] = None,
) -> AnalogFilterRealization:
    """Realiza un ``AnalogFilterPrototype`` delegando en ``circuits/filtros.py`` (D8).

    Devuelve etapas (topología, componentes, ``f0``, ``Q``) y estado de verificación MNA
    calculados por el motor canónico de CircuitsLab.
    """
    if not isinstance(prototype, AnalogFilterPrototype):
        raise SignalsError(SignalsStatus.INVALID, "prototype must be an AnalogFilterPrototype")
    if tecnologia not in ("rc", "ota", "gic"):
        raise SignalsError(SignalsStatus.INVALID, f"tecnologia must be 'rc', 'ota' or 'gic', got {tecnologia!r}")
    if c_ref_f is not None:
        require_finite("realize_analog_filter", {"c_ref_f": c_ref_f})
        if c_ref_f <= 0:
            raise SignalsError(SignalsStatus.INVALID, "c_ref_f must be positive")

    opciones: Dict[str, object] = {
        "respuesta": _RESPONSE_TO_CIRCUITS[prototype.response],
        "tecnologia": tecnologia,
    }
    if prototype.fp2_hz is not None and prototype.fa2_hz is not None:
        opciones["fp2"] = Decimal(repr(prototype.fp2_hz))
        opciones["fs2"] = Decimal(repr(prototype.fa2_hz))
    if c_ref_f is not None:
        opciones["c"] = Decimal(repr(float(c_ref_f)))

    proto_order = prototype.prototype_order or (
        prototype.order // 2 if prototype.response in ("bandpass", "bandstop") else prototype.order
    )
    try:
        filtro = circuitos_filtros.disena_filtro(
            prototype.family,
            Decimal(repr(prototype.fp_hz)),
            Decimal(repr(prototype.alpha_p_db)),
            Decimal(repr(prototype.fa_hz)),
            Decimal(repr(prototype.alpha_a_db)),
            n=proto_order,
            **opciones,
        )
    except EntradaInvalida as exc:
        raise SignalsError(SignalsStatus.INVALID, str(exc)) from exc

    stages = []
    for idx, etapa in enumerate(filtro.etapas, start=1):
        raw_comps = getattr(etapa, "componentes", ())
        comps = []
        if isinstance(raw_comps, dict):
            for nombre, val in raw_comps.items():
                unidad = "F" if nombre.upper().startswith("C") else ("Ω" if nombre.upper().startswith("R") else "")
                comps.append((str(nombre), float(val), unidad))
        else:
            for item in raw_comps:
                if len(item) >= 3:
                    comps.append((str(item[0]), float(item[1]), str(item[2])))
                elif len(item) == 2:
                    comps.append((str(item[0]), float(item[1]), ""))
        f0_val = getattr(etapa, "f0", None)
        q_val = getattr(etapa, "q", None)
        stages.append(
            AnalogStageRealization(
                index=idx,
                topology=str(getattr(etapa, "topologia", "etapa")),
                kind=str(getattr(etapa, "forma", prototype.response)),
                f0_hz=float(f0_val) if f0_val is not None else 0.0,
                q=float(q_val) if q_val is not None else None,
                gain=float(getattr(etapa, "ganancia", 1.0)),
                components=tuple(comps),
            )
        )

    mna_ok = bool(filtro.mna_cascada) and all(bool(getattr(p, "ok", True)) for p in filtro.mna_cascada)
    notes = tuple(f"{v[0]}: {v[1]}" if isinstance(v, tuple) and len(v) >= 2 else str(v) for v in filtro.verificacion)
    return AnalogFilterRealization(
        prototype=prototype,
        tecnologia=tecnologia,
        stages=tuple(stages),
        ap_real_db=float(filtro.ap_real),
        as_real_db=float(filtro.as_real),
        mna_verified=mna_ok,
        verification_notes=notes,
        convention=str(filtro.convencion),
    )
