# SPDX-License-Identifier: MIT
"""Prototipos IIR analogicos y diseno digital completo (Butterworth, Chebyshev I/II, eliptico).

Tema: catalogo de prototipos analogicos normalizados, transformaciones
paso-bajo -> paso-alto / paso-banda / banda-eliminada y transformacion
bilineal con prewarping a secciones SOS digitiales estables.

Entrada publica principal: ``design_iir`` (desde una plantilla LP/HP) y
``design_iir_digital`` (bordes explicitos, incluye BP/BS), mas el
prototipo ``analog_iir_prototype``. Las funciones elipticas de Jacobi
necesarias para el prototipo eliptico se calculan aqui (sin depender de
SciPy, que solo se usa como oraculo en los tests si esta disponible).
"""

from __future__ import annotations

import cmath
import math
from dataclasses import dataclass
from typing import List, Sequence, Tuple

from academic_core.domain.signals.errors import SignalsError, SignalsStatus
from academic_core.domain.signals.iir_design import (
    IIRDesignResult,
    IIRFamily,
    SOSSection,
    _poly_mul,
    estimate_butterworth_order,
    estimate_cauer_order,
    estimate_chebyshev1_order,
)
from academic_core.domain.signals.template import FilterTemplate, FilterType
from academic_core.domain.signals.errors import require_finite
from .errors import engine_entry, fail_closed


@dataclass(frozen=True)
class AnalogPrototypeResult:
    """Prototipo analogico normalizado H(s) = gain * prod(s-z) / prod(s-p)."""

    family: IIRFamily
    order: int
    poles: List[complex]
    zeros: List[complex]
    gain: float
    ripple_pass_db: float
    attenuation_stop_db: float

    def magnitude_at(self, omega: float) -> float:
        """|H(j*omega)| del prototipo normalizado."""
        require_finite("magnitude_at", locals())
        s = complex(0.0, omega)
        num = complex(self.gain, 0.0)
        for z in self.zeros:
            num *= (s - z)
        den = 1.0 + 0.0j
        for p in self.poles:
            den *= (s - p)
        return abs(num / den) if abs(den) > 0 else float("inf")


# ---------------------------------------------------------------------------
# Funciones elipticas propias (Jacobi sn/cn/dn y K), parametro m = k^2
# ---------------------------------------------------------------------------

def elliptic_k_complete(m: float) -> float:
    """K(m) completo por media aritmetico-geometrica: pi / (2 AGM(1, sqrt(1-m)))."""
    if not (0.0 <= m < 1.0):
        raise SignalsError(SignalsStatus.INVALID, "m debe cumplir 0 <= m < 1")
    a, b = 1.0, math.sqrt(1.0 - m)
    for _ in range(100):
        a_next = 0.5 * (a + b)
        b_next = math.sqrt(a * b)
        a, b = a_next, b_next
        if abs(a - b) < 1e-16 * a:
            break
    return math.pi / (2.0 * a)


def _simpson_integrate(func, a: float, b: float, tol: float = 1e-12, max_depth: int = 24) -> float:
    """Integral adaptativa (Simpson) de func en [a, b]."""
    if a == b:
        return 0.0
    fa, fb = func(a), func(b)
    m = 0.5 * (a + b)
    fm = func(m)
    whole = (b - a) * (fa + 4.0 * fm + fb) / 6.0

    def recurse(aa, bb, faa, fmm, fbb, whole_est, eps, depth):
        mm = 0.5 * (aa + bb)
        lm = 0.5 * (aa + mm)
        rm = 0.5 * (mm + bb)
        flm, frm = func(lm), func(rm)
        left = (mm - aa) * (faa + 4.0 * flm + fmm) / 6.0
        right = (bb - mm) * (fmm + 4.0 * frm + fbb) / 6.0
        delta = left + right - whole_est
        if depth <= 0 or abs(delta) <= 15.0 * eps:
            return left + right + delta / 15.0
        return (recurse(aa, mm, faa, flm, fmm, left, eps / 2.0, depth - 1)
                + recurse(mm, bb, fmm, frm, fbb, right, eps / 2.0, depth - 1))

    return recurse(a, b, fa, fm, fb, whole, tol, max_depth)


def elliptic_f_incomplete(phi: float, m: float) -> float:
    """F(phi | m) = integral_0^phi dtheta / sqrt(1 - m sin^2 theta)."""
    require_finite("elliptic_f_incomplete", locals())
    if not (0.0 <= m < 1.0):
        raise SignalsError(SignalsStatus.INVALID, "m debe cumplir 0 <= m < 1")
    if phi < 0:
        return -elliptic_f_incomplete(-phi, m)
    if phi >= math.pi / 2.0:
        return elliptic_k_complete(m)

    def integrand(theta: float) -> float:
        return 1.0 / math.sqrt(max(1e-300, 1.0 - m * math.sin(theta) ** 2))

    return _simpson_integrate(integrand, 0.0, phi)


def jacobi_sncndn(u: float, m: float) -> Tuple[float, float, float]:
    """(sn(u|m), cn(u|m), dn(u|m)) para u real, por inversion de F con Newton."""
    require_finite("jacobi_sncndn", locals())
    if not (0.0 <= m < 1.0):
        raise SignalsError(SignalsStatus.INVALID, "m debe cumplir 0 <= m < 1")
    K = elliptic_k_complete(m)
    # Reduccion a [0, K] con las identidades de periodo 4K y simetria.
    sign_u = 1.0
    if u < 0:
        sign_u = -1.0
        u = -u
    u = math.fmod(u, 4.0 * K)
    if u > 2.0 * K:
        u = 4.0 * K - u
        sign_u = -sign_u if u > K else sign_u
    # sn(2K - u) = sn(u); trabajamos en [0, K] y luego aplicamos el signo.
    reflected = False
    if u > K:
        u = 2.0 * K - u
        reflected = True
    if u == 0.0:
        return (0.0, 1.0, 1.0)
    # Resolver F(phi | m) = u en [0, pi/2] (Newton con salvaguarda de intervalo).
    lo, hi = 0.0, math.pi / 2.0
    phi = min(hi - 1e-12, max(lo + 1e-12, (math.pi / 2.0) * (u / K)))
    for _ in range(60):
        F = elliptic_f_incomplete(phi, m)
        err = F - u
        if abs(err) < 1e-12:
            break
        if err > 0:
            hi = phi
        else:
            lo = phi
        deriv = 1.0 / math.sqrt(max(1e-300, 1.0 - m * math.sin(phi) ** 2))
        cand = phi - err / deriv
        if not (lo < cand < hi):
            cand = 0.5 * (lo + hi)
        phi = cand
    sn = math.sin(phi)
    cn = math.cos(phi)
    dn = math.sqrt(max(0.0, 1.0 - m * sn * sn))
    if reflected:
        # cn(2K-u) = -cn(u), dn(2K-u) = dn(u)
        cn = -cn
    return (sign_u * sn, cn, dn)


def _ellipdeg(n: int, m1: float) -> float:
    """Grado eliptico: resuelve n K(m)/K'(m) = K(m1)/K'(m1) via omenes (theta)."""
    K1 = elliptic_k_complete(m1)
    K1p = elliptic_k_complete(1.0 - m1)
    q1 = math.exp(-math.pi * K1p / K1)
    q = q1 ** (1.0 / n)
    mmax = 7
    num = sum(q ** (j * (j + 1)) for j in range(mmax + 1))
    den = 1.0 + 2.0 * sum(q ** (j * j) for j in range(1, mmax + 1))
    return 16.0 * q * (num / den) ** 4


def _arc_jac_sc1(w: float, m: float) -> float:
    """z tal que sc(z | 1-m) = w (w real >= 0): z = F(atan(w) | 1-m)."""
    return elliptic_f_incomplete(math.atan(w), 1.0 - m)


# ---------------------------------------------------------------------------
# Prototipos analogicos normalizados (corte en 1 rad/s)
# ---------------------------------------------------------------------------

@fail_closed
def analog_iir_prototype(
    family: IIRFamily,
    order: int,
    ripple_pass_db: float = 1.0,
    attenuation_stop_db: float = 40.0,
) -> AnalogPrototypeResult:
    """Prototipo analogico normalizado de la familia indicada.

    Butterworth: |p| = 1, sin ceros finitos, ganancia DC 1.
    Chebyshev I: rizado rp en paso, corte = primer punto a -rp dB.
    Chebyshev II: atenuacion rs en parada, corte = primer punto a -rs dB.
    Eliptico: rizados rp/rs (requiere las funciones elipticas propias).
    """
    require_finite("analog_iir_prototype", locals())
    if order < 1:
        raise SignalsError(SignalsStatus.INVALID, "El orden debe ser >= 1")
    N = order
    if family == IIRFamily.BUTTERWORTH:
        poles = []
        for k in range(1, N + 1):
            angle = math.pi * (2 * k + N - 1) / (2.0 * N)
            poles.append(cmath.rect(1.0, angle))
        gain = 1.0
        for p in poles:
            gain *= abs(p)
        gain = 1.0
        return AnalogPrototypeResult(family, N, poles, [], gain, ripple_pass_db, attenuation_stop_db)

    if ripple_pass_db <= 0 or attenuation_stop_db <= ripple_pass_db:
        raise SignalsError(SignalsStatus.INVALID, "Se requiere 0 < rp < rs en dB")

    if family == IIRFamily.CHEBYSHEV_I:
        eps_sq = 10.0 ** (0.1 * ripple_pass_db) - 1.0
        eps = math.sqrt(eps_sq)
        mu = math.asinh(1.0 / eps) / N
        poles = []
        for idx in range(-N + 1, N, 2):
            theta = math.pi * idx / (2.0 * N)
            poles.append(-cmath.sinh(complex(mu, theta)))
        prod = 1.0 + 0.0j
        for p in poles:
            prod *= -p
        gain = prod.real
        if N % 2 == 0:
            gain /= math.sqrt(1.0 + eps_sq)
        return AnalogPrototypeResult(family, N, poles, [], float(gain), ripple_pass_db, attenuation_stop_db)

    if family == IIRFamily.CHEBYSHEV_II:
        de = 1.0 / math.sqrt(10.0 ** (0.1 * attenuation_stop_db) - 1.0)
        mu = math.asinh(1.0 / de) / N
        if N % 2:
            ms = list(range(-N + 1, 0, 2)) + list(range(2, N, 2))
        else:
            ms = list(range(-N + 1, N, 2))
        zeros = [1j / math.sin(mm * math.pi / (2.0 * N)) for mm in ms]
        poles = []
        for idx in range(-N + 1, N, 2):
            theta = math.pi * idx / (2.0 * N)
            poles.append(-1.0 / cmath.sinh(complex(mu, theta)))
        num = 1.0 + 0.0j
        for p in poles:
            num *= -p
        den = 1.0 + 0.0j
        for z in zeros:
            den *= -z
        gain = float((num / den).real) if zeros else float(num.real)
        if not zeros:
            gain = float(num.real)
        return AnalogPrototypeResult(family, N, poles, zeros, gain, ripple_pass_db, attenuation_stop_db)

    if family == IIRFamily.CAUER_ELLIPTIC:
        if N == 1:
            p = -math.sqrt(1.0 / (10.0 ** (0.1 * ripple_pass_db) - 1.0))
            return AnalogPrototypeResult(family, N, [complex(p, 0.0)], [], float(-p), ripple_pass_db, attenuation_stop_db)
        eps_sq = 10.0 ** (0.1 * ripple_pass_db) - 1.0
        eps = math.sqrt(eps_sq)
        ck1_sq = eps_sq / (10.0 ** (0.1 * attenuation_stop_db) - 1.0)
        if ck1_sq <= 0.0:
            raise SignalsError(SignalsStatus.INVALID, "Parametros elipticos invalidos (ck1_sq <= 0)")
        K1 = elliptic_k_complete(ck1_sq)
        m_deg = _ellipdeg(N, ck1_sq)
        if not (0.0 < m_deg < 1.0):
            raise SignalsError(SignalsStatus.NUMERICAL_ERROR, f"Parametro eliptico fuera de rango: m={m_deg}")
        capk = elliptic_k_complete(m_deg)
        js = list(range(1 - (N % 2), N, 2))
        zeros_mag: List[float] = []
        poles_c: List[complex] = []
        r = _arc_jac_sc1(1.0 / eps, ck1_sq)
        v0 = capk * r / (N * K1)
        sv, cv, dv = jacobi_sncndn(v0, 1.0 - m_deg)
        for j in js:
            sn_j, cn_j, dn_j = jacobi_sncndn(j * capk / N, m_deg)
            if abs(sn_j) > 1e-15:
                zeros_mag.append(1.0 / (math.sqrt(m_deg) * sn_j))
            denom_p = 1.0 - (dn_j * sv) ** 2
            pj = -(cn_j * dn_j * sv * cv + 1j * sn_j * dv) / denom_p
            poles_c.append(pj)
        zeros: List[complex] = []
        for zm in zeros_mag:
            zeros.append(complex(0.0, zm))
            zeros.append(complex(0.0, -zm))
        poles: List[complex] = []
        for pj in poles_c:
            poles.append(pj)
            if abs(pj.imag) > 1e-12:
                poles.append(pj.conjugate())
        num = 1.0 + 0.0j
        for p in poles:
            num *= -p
        den = 1.0 + 0.0j
        for z in zeros:
            den *= -z
        gain = float((num / den).real) if zeros else float(num.real)
        if N % 2 == 0:
            gain /= math.sqrt(1.0 + eps_sq)
        return AnalogPrototypeResult(family, N, poles, zeros, gain, ripple_pass_db, attenuation_stop_db)

    raise SignalsError(SignalsStatus.INVALID, f"Familia desconocida: {family}")


def estimate_chebyshev2_order(template: FilterTemplate) -> int:
    """Orden minimo Chebyshev II por busqueda sobre el prototipo.

    Menor N tal que, escalado con el borde de parada en Fa, el rizado en
    paso en Fp cumple alpha_p. (La formula cerrada tipo Chebyshev I no
    reproduce el orden de Chebyshev II porque el borde normalizado es el
    de parada.)
    """
    if template.filter_type != FilterType.LOWPASS:
        # Para paso alto se intercambian los papeles de Fp/Fa (ver design_iir).
        swapped = FilterTemplate.from_db(FilterType.LOWPASS, template.Fa, template.Fp, template.alpha_p_db, template.alpha_a_db, template.fm_hz)
        template = swapped
    omega_p = math.tan(math.pi * template.Fp)
    omega_a = math.tan(math.pi * template.Fa)
    if omega_p <= 0 or omega_a <= omega_p:
        raise SignalsError(SignalsStatus.INVALID, "Se requiere Fp < Fa para Chebyshev II")
    target_pass = 10.0 ** (-template.alpha_p_db / 20.0)
    target_stop = 10.0 ** (-template.alpha_a_db / 20.0)
    for N in range(1, 512):
        proto = analog_iir_prototype(IIRFamily.CHEBYSHEV_II, N, template.alpha_p_db, template.alpha_a_db)
        # Normalizar: borde de parada (proto en 1) -> omega_a.
        mag_pass = proto.magnitude_at(omega_p / omega_a)
        mag_stop = proto.magnitude_at(1.0)
        if mag_pass >= target_pass and mag_stop <= target_stop * (1.0 + 1e-9):
            return N
    raise SignalsError(SignalsStatus.NUMERICAL_ERROR, "Orden Chebyshev II no alcanzado")


def _order_for_family(family: IIRFamily, template: FilterTemplate) -> int:
    if family == IIRFamily.CHEBYSHEV_II:
        return estimate_chebyshev2_order(template)
    # Para paso alto, la estimacion paso-bajo se aplica intercambiando bordes.
    if template.filter_type == FilterType.HIGHPASS:
        template = FilterTemplate.from_db(FilterType.LOWPASS, template.Fa, template.Fp, template.alpha_p_db, template.alpha_a_db, template.fm_hz)
    if family == IIRFamily.BUTTERWORTH:
        return estimate_butterworth_order(template)
    if family == IIRFamily.CHEBYSHEV_I:
        return estimate_chebyshev1_order(template)
    if family == IIRFamily.CAUER_ELLIPTIC:
        return estimate_cauer_order(template)
    raise SignalsError(SignalsStatus.INVALID, f"Familia desconocida: {family}")


# ---------------------------------------------------------------------------
# Transformaciones analogicas y bilineal -> SOS
# ---------------------------------------------------------------------------

def _transform_prototype(proto: AnalogPrototypeResult, kind: str, edges_norm: Tuple[float, ...]) -> Tuple[List[complex], List[complex]]:
    """Devuelve (polos, ceros) analogicos ya transformados (sin ganancia)."""
    if kind == "lowpass":
        scale = edges_norm[0]
        return [p * scale for p in proto.poles], [z * scale for z in proto.zeros]
    if kind == "highpass":
        scale = edges_norm[0]
        poles = [scale / p for p in proto.poles]
        zeros = [scale / z for z in proto.zeros if abs(z) > 1e-300]
        # Los ceros en el infinito del prototipo LP pasan a ceros en s=0.
        n_at_inf = len(proto.poles) - len(proto.zeros)
        zeros += [0.0j] * n_at_inf
        return poles, zeros
    if kind in ("bandpass", "bandstop"):
        lo, hi = edges_norm
        B = hi - lo
        w0 = math.sqrt(lo * hi)
        if B <= 0 or w0 <= 0:
            raise SignalsError(SignalsStatus.INVALID, "Bordes de banda invalidos")
        # Transformacion raiz a raiz (conserva multiplicidades):
        # BP: (s^2+w0^2)/(B s) = r  ->  s^2 - B r s + w0^2 = 0
        # BS: (B s)/(s^2+w0^2) = r  ->  r s^2 - B s + r w0^2 = 0
        def map_root(r: complex) -> List[complex]:
            if kind == "bandpass":
                disc = cmath.sqrt((B * r) ** 2 - 4.0 * w0 * w0)
                return [(B * r + disc) / 2.0, (B * r - disc) / 2.0]
            if abs(r) < 1e-300:
                return [0.0j]
            disc = cmath.sqrt(complex(B * B, 0.0) - 4.0 * r * r * w0 * w0)
            return [(B + disc) / (2.0 * r), (B - disc) / (2.0 * r)]

        poles = []
        for p in proto.poles:
            poles.extend(map_root(p))
        zeros = []
        for z in proto.zeros:
            zeros.extend(map_root(z))
        # Ceros en el infinito del prototipo: en BP aportan un cero en s=0;
        # en BS aportan el par +-j*w0.
        n_at_inf = len(proto.poles) - len(proto.zeros)
        if kind == "bandpass":
            zeros += [0.0j] * n_at_inf
        else:
            for _ in range(n_at_inf):
                zeros.append(complex(0.0, w0))
                zeros.append(complex(0.0, -w0))
        return poles, zeros
    raise SignalsError(SignalsStatus.INVALID, f"Transformacion desconocida: {kind}")


def _pair_zeros(zeros: List[complex]) -> Tuple[List[Tuple[complex, complex]], List[complex]]:
    pairs: List[Tuple[complex, complex]] = []
    reals: List[complex] = []
    pool = list(zeros)
    for z in list(pool):
        if abs(z.imag) <= 1e-9 * max(1.0, abs(z)):
            reals.append(complex(z.real, 0.0))
            pool.remove(z)
    for z in list(pool):
        if z.imag > 0 and any(abs(w - z.conjugate()) < 1e-6 * max(1.0, abs(z)) for w in pool):
            match = min((w for w in pool if w != z), key=lambda w: abs(w - z.conjugate()))
            pairs.append((z, match))
            pool.remove(z)
            pool.remove(match)
    # Restos (deberia estar vacio con coeficientes reales): como reales.
    for z in pool:
        reals.append(z)
    return pairs, reals


def _sos_from_z_poles_zeros(z_poles: List[complex], finite_zeros: List[complex], degree: int) -> List[SOSSection]:
    n_inf_zeros = degree - len(finite_zeros)
    if n_inf_zeros < 0:
        raise SignalsError(SignalsStatus.NUMERICAL_ERROR, "Demasiados ceros finitos para el grado")
    zeros = list(finite_zeros) + [complex(-1.0, 0.0)] * n_inf_zeros
    zero_pairs, real_zeros = _pair_zeros(zeros)
    # Polos: pares conjugados y reales.
    pole_pairs: List[Tuple[complex, complex]] = []
    real_poles: List[complex] = []
    pool_p = list(z_poles)
    for p in list(pool_p):
        if abs(p.imag) <= 1e-9 * max(1.0, abs(p)):
            real_poles.append(complex(p.real, 0.0))
            pool_p.remove(p)
    for p in list(pool_p):
        if p.imag > 0:
            match = min((w for w in pool_p if w != p), key=lambda w: abs(w - p.conjugate()))
            pole_pairs.append((p, match))
            pool_p.remove(p)
            pool_p.remove(match)
    for p in pool_p:
        real_poles.append(p)

    sections: List[SOSSection] = []
    # 1) Secciones complejas con pares de ceros conjugados.
    for (p, pc) in pole_pairs:
        a1 = -2.0 * p.real
        a2 = abs(p) ** 2
        if zero_pairs:
            z1, z2 = zero_pairs.pop(0)
            b1 = -(z1 + z2).real
            b2 = (z1 * z2).real
        else:
            z1 = real_zeros.pop(0)
            z2 = real_zeros.pop(0)
            b1 = -(z1.real + z2.real)
            b2 = z1.real * z2.real
        sections.append(SOSSection(b=(1.0, float(b1), float(b2)), a=(1.0, float(a1), float(a2))))
    # 2) Dos polos reales con un par de ceros complejos: banda eliminada ancha de
    # orden impar, donde el polo real del prototipo da dos polos reales.
    while zero_pairs and len(real_poles) >= 2:
        p1, p2 = real_poles.pop(0), real_poles.pop(0)
        z1, z2 = zero_pairs.pop(0)
        sections.append(SOSSection(b=(1.0, float(-(z1 + z2).real), float((z1 * z2).real)), a=(1.0, float(-(p1.real + p2.real)), float(p1.real * p2.real))))
    # 3) Secciones reales (primer orden rellenadas a segundo orden con b2=a2=0).
    for p in real_poles:
        z1 = real_zeros.pop(0)
        sections.append(SOSSection(b=(1.0, float(-z1.real), 0.0), a=(1.0, float(-p.real), 0.0)))
    if real_zeros or zero_pairs:
        raise SignalsError(SignalsStatus.NUMERICAL_ERROR, "Pares polo-cero desbalanceados en SOS")
    return sections


def _eval_sos(sos_sections: Sequence[SOSSection], z: complex) -> complex:
    zin = 1.0 / z
    val = 1.0 + 0.0j
    for sec in sos_sections:
        b0, b1, b2 = sec.b
        a0, a1, a2 = sec.a
        val *= (b0 + b1 * zin + b2 * zin * zin) / (a0 + a1 * zin + a2 * zin * zin)
    return val


def iir_magnitude_response(result: IIRDesignResult, freqs_norm: Sequence[float]) -> List[float]:
    """|H(F)| evaluada desde las secciones SOS, F en [0, 0.5]."""
    out: List[float] = []
    for F in freqs_norm:
        if not (0.0 <= F <= 0.5):
            raise SignalsError(SignalsStatus.INVALID, f"F={F} fuera de [0, 0.5]")
        z = cmath.exp(complex(0.0, 2.0 * math.pi * F))
        out.append(abs(_eval_sos(result.sos, z)))
    return out


@fail_closed
def design_iir_digital(
    family: IIRFamily,
    order: int,
    kind: str,
    pass_edge_norm: float | Tuple[float, float],
    ripple_pass_db: float = 1.0,
    attenuation_stop_db: float = 40.0,
) -> IIRDesignResult:
    """Diseno digital SOS completo desde bordes explicitos.

    ``kind``: lowpass (borde de paso), highpass (borde de paso),
    bandpass (par de bordes de paso), bandstop (par de bordes de parada),
    en F normalizada [0, 0.5]. Prewarping bilineal: Omega = tan(pi F).
    La ganancia se normaliza en el punto de referencia de la prototipo
    (DC para LP/BS, Nyquist para HP, centro geometrico para BP).
    """
    require_finite("design_iir_digital", locals())
    kind = kind.lower().strip()
    if kind not in ("lowpass", "highpass", "bandpass", "bandstop"):
        raise SignalsError(SignalsStatus.INVALID, f"kind desconocido: {kind!r}")
    proto = analog_iir_prototype(family, order, ripple_pass_db, attenuation_stop_db)
    # Referencia normativa: Cheby-I y eliptico de orden par caen en DC.
    eps_sq = 10.0 ** (0.1 * ripple_pass_db) - 1.0
    ref_gain = 1.0 / math.sqrt(1.0 + eps_sq) if (family in (IIRFamily.CHEBYSHEV_I, IIRFamily.CAUER_ELLIPTIC) and order % 2 == 0) else 1.0

    if kind == "lowpass":
        Fp = float(pass_edge_norm)  # type: ignore[arg-type]
        if not (0.0 < Fp < 0.5):
            raise SignalsError(SignalsStatus.INVALID, "Fp debe estar en (0, 0.5)")
        # Cheby-II normaliza el borde de parada: sin Fa explicito se escala
        # con Fp como borde de referencia de parada solo si el llamante usa
        # design_iir (que pasa Fa). Aqui, para Cheby-II, pass_edge_norm se
        # interpreta como borde de parada cuando se llama con kind lowpass
        # desde design_iir; documentado en design_iir.
        scale = math.tan(math.pi * Fp)
        if family == IIRFamily.BUTTERWORTH:
            # El prototipo corta a -3 dB; para cumplir rp en Fp la
            # frecuencia de corte analogica es Omega_p * eps_p^(-1/2N).
            eps_p = 10.0 ** (0.1 * ripple_pass_db) - 1.0
            scale *= eps_p ** (-1.0 / (2.0 * order))
        edges = (scale,)
        z_ref = complex(1.0, 0.0)
    elif kind == "highpass":
        Fp = float(pass_edge_norm)  # type: ignore[arg-type]
        if not (0.0 < Fp < 0.5):
            raise SignalsError(SignalsStatus.INVALID, "Fp debe estar en (0, 0.5)")
        scale = math.tan(math.pi * Fp)
        if family == IIRFamily.BUTTERWORTH:
            # Paso alto: Omega_c = Omega_p * eps_p^(1/2N) para cumplir rp en Fp.
            eps_p = 10.0 ** (0.1 * ripple_pass_db) - 1.0
            scale *= eps_p ** (1.0 / (2.0 * order))
        edges = (scale,)
        z_ref = complex(-1.0, 0.0)
    elif kind in ("bandpass", "bandstop"):
        lo_f, hi_f = pass_edge_norm  # type: ignore[misc]
        if not (0.0 < lo_f < hi_f < 0.5):
            raise SignalsError(SignalsStatus.INVALID, "Bordes de banda: se requiere 0 < Flo < Fhi < 0.5")
        edges = (math.tan(math.pi * lo_f), math.tan(math.pi * hi_f))
        if kind == "bandpass":
            w0 = math.sqrt(edges[0] * edges[1])
            F0 = math.atan(w0) / math.pi
            z_ref = cmath.exp(complex(0.0, 2.0 * math.pi * F0))
        else:
            z_ref = complex(1.0, 0.0)
    else:
        raise SignalsError(SignalsStatus.INVALID, f"kind desconocido: {kind!r}")

    # Cheby-II: el prototipo normaliza el borde de parada (=1). En LP eso
    # significa escalar con Omega_a; eso lo decide design_iir pasando el
    # borde correcto como referencia. En BP/BS los bordes ya son los de
    # parada/paso segun el kind y el escalado de banda usa ambos.
    a_poles, a_zeros = _transform_prototype(proto, kind, edges)
    degree = len(a_poles)
    z_poles = [(1.0 + s) / (1.0 - s) for s in a_poles]
    z_zeros_finite = [(1.0 + s) / (1.0 - s) for s in a_zeros]
    sos = _sos_from_z_poles_zeros(z_poles, z_zeros_finite, degree)

    gain_here = abs(_eval_sos(sos, z_ref))
    if gain_here <= 0 or not math.isfinite(gain_here):
        raise SignalsError(SignalsStatus.NUMERICAL_ERROR, "Ganancia de referencia nula o no finita en SOS")
    k_scale = ref_gain / gain_here
    if sos:
        s0 = sos[0]
        sos[0] = SOSSection(b=(s0.b[0] * k_scale, s0.b[1] * k_scale, s0.b[2] * k_scale), a=s0.a)

    # Polinomios directos desde SOS (convolucion), b escalado en la 1a seccion.
    b_poly: List[float] = [1.0]
    a_poly: List[float] = [1.0]
    for sec in sos:
        b_sec = [sec.b[0], sec.b[1], sec.b[2]] if sec.b[2] != 0.0 else [sec.b[0], sec.b[1]]
        a_sec = [sec.a[0], sec.a[1], sec.a[2]] if sec.a[2] != 0.0 else [sec.a[0], sec.a[1]]
        b_poly = _poly_mul(b_poly, b_sec)
        a_poly = _poly_mul(a_poly, a_sec)

    return IIRDesignResult(
        family=family,
        order_M=order,
        b_poly=[float(x) for x in b_poly],
        a_poly=[float(x) for x in a_poly],
        sos=sos,
        poles=z_poles,
        zeros=z_zeros_finite + [complex(-1.0, 0.0)] * (degree - len(z_zeros_finite)),
        is_stable=all(abs(p) < 1.0 - 1e-12 for p in z_poles),
    )


@engine_entry
def design_iir(family: IIRFamily, template: FilterTemplate, order: int | None = None) -> IIRDesignResult:
    """Diseno IIR completo desde una plantilla paso bajo / paso alto.

    Orden minimo automatico por familia si ``order`` es None. En paso
    bajo, Chebyshev II escala el prototipo con el borde de parada Fa
    (su normalizacion); el resto con el borde de paso Fp. En paso alto
    se aplica la transformacion reciproca con el borde de paso Fp.
    """
    if order is None:
        order = _order_for_family(family, template)
    rp = template.alpha_p_db
    rs = template.alpha_a_db
    if template.filter_type == FilterType.LOWPASS:
        if family == IIRFamily.CHEBYSHEV_II:
            # pass_edge_norm actua como referencia de parada para Cheby-II:
            # se disena como LP escalado a Fa y luego se verifica en tests
            # que el borde de paso cumple alpha_p por la busqueda de orden.
            return design_iir_digital(family, order, "lowpass", template.Fa, rp, rs)
        return design_iir_digital(family, order, "lowpass", template.Fp, rp, rs)
    if template.filter_type == FilterType.HIGHPASS:
        return design_iir_digital(family, order, "highpass", template.Fp, rp, rs)
    raise SignalsError(
        SignalsStatus.INVALID,
        "FilterTemplate de dos bordes no expresa BP/BS: usa design_iir_digital con bordes explicitos",
    )