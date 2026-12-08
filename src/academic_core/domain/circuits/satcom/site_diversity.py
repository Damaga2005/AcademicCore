"""Diversidad de emplazamiento: probabilidad conjunta de corte (``ae-site-diversity/1``).

Rec. ITU-R P.618-14 §2.2.4.1: probabilidad (%) de que la atenuación por lluvia
supere a1 en el emplazamiento 1 **y** a2 en el 2,

    P(A1 ≥ a1, A2 ≥ a2) = 100 · Pr · Pa,

con Pr la probabilidad conjunta de lluvia (umbrales R_k = Q⁻¹(P_k/100),
correlación ρr = 0,7e^(−d/60) + 0,3e^(−(d/700)²)) y Pa la de atenuación
(umbrales (ln a_k − m_lnA,k)/σ_lnA,k, correlación ρa = 0,94e^(−d/30) +
0,06e^(−(d/500)²)), ambas como integral normal bivariante de cola superior.

Ajuste log-normal de cada emplazamiento: mínimos cuadrados de ln Aᵢ frente a
Q⁻¹(Pᵢ/P_k) (``rain_scaling.lognormal_fit``) con los pares de la CDF cuyo Pᵢ
pertenece a {0,01; 0,02; 0,03; 0,05; 0,1; 0,2; 0,3; 0,5; 1; 2; 3; 5; 10} % y
Pᵢ < P_k. Ese conjunto se confirmó contra la hoja «SD-JP» de la UIT y la
biblioteca ``itur`` (leída, no ejecutada); el texto de la Recomendación no se ha
contrastado aquí. Pares fuera del conjunto se ignoran (supuesto declarado).

Entradas como en un enunciado: P_k (P.837), la CDF de atenuación de cada
emplazamiento (P.618 §2.2.1.1) y la separación d. El motor no lee mapas.

Integral bivariante (Plackett): P(X > h, Y > k; ρ) = Q(h)Q(k) +
(1/2π)∫₀^ρ exp(−(h² − 2rhk + k²)/(2(1 − r²)))/√(1 − r²) dr, por cuadratura de
Gauss–Legendre adaptativa a 50 cifras; falla cerrado si no converge.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from academic_core.domain.circuits.comms.metrics import q_function
from academic_core.domain.circuits.control.errors import ControlError, ControlStatus
from academic_core.domain.circuits.math import decimal_cos, decimal_pi, make_context
from academic_core.domain.circuits.satcom.propagation import inverse_q
from academic_core.domain.circuits.satcom.rain_scaling import lognormal_fit

ENGINE_VERSION = "ae-site-diversity/1"

_D = Decimal
_P618_FIT_SET = tuple(_D(x) for x in ("0.01", "0.02", "0.03", "0.05", "0.1", "0.2", "0.3", "0.5", "1", "2", "3",
                                       "5", "10"))
_GL_N = 20
_GL_CACHE: dict = {}


def _fail(status: ControlStatus, message: str) -> ControlError:
    return ControlError(status, message)


def _dec(value: object, label: str) -> Decimal:
    if isinstance(value, bool) or not isinstance(value, (Decimal, int)):
        raise _fail(ControlStatus.INVALID, f"{label}: se espera Decimal o int")
    v = _D(value)
    if not v.is_finite():
        raise _fail(ControlStatus.INVALID, f"{label}: debe ser finito")
    return v


def _gauss_legendre(n: int) -> tuple:
    """Nodos y pesos de Gauss–Legendre en [−1, 1] (Newton sobre P_n, 50 cifras)."""
    if n in _GL_CACHE:
        return _GL_CACHE[n]
    ctx = make_context()
    pi = decimal_pi()
    nodes, weights = [], []
    for i in range(1, n + 1):
        x = decimal_cos(ctx.divide(ctx.multiply(pi, ctx.subtract(i, _D("0.25"))), ctx.add(n, _D("0.5"))))
        for _ in range(100):
            p0, p1 = _D(1), x
            for k in range(2, n + 1):
                p0, p1 = p1, ctx.divide(ctx.subtract(ctx.multiply(ctx.multiply(2 * k - 1, x), p1),
                                                     ctx.multiply(k - 1, p0)), k)
            dp = ctx.divide(ctx.multiply(n, ctx.subtract(ctx.multiply(x, p1), p0)), ctx.subtract(ctx.multiply(x, x), 1))
            dx = ctx.divide(p1, dp)
            x = ctx.subtract(x, dx)
            if dx.copy_abs() < _D("1E-48"):
                break
        else:
            raise _fail(ControlStatus.MAX_ITERATIONS, "nodos de Gauss–Legendre sin converger")
        nodes.append(x)
        weights.append(ctx.divide(2, ctx.multiply(ctx.subtract(1, ctx.multiply(x, x)), ctx.multiply(dp, dp))))
    _GL_CACHE[n] = (tuple(nodes), tuple(weights))
    return _GL_CACHE[n]


def bivariate_normal_upper(h: object, k: object, rho: object) -> Decimal:
    """P(X > h, Y > k) para (X, Y) normal estándar bivariante de correlación ρ, |ρ| < 1."""
    hh = _dec(h, "h")
    kk = _dec(k, "k")
    r = _dec(rho, "ρ")
    if not (-1 < r < 1):
        raise _fail(ControlStatus.UNSUPPORTED, "|ρ| < 1 (ρ = ±1 es degenerado)")
    ctx = make_context()
    base = ctx.multiply(q_function(hh), q_function(kk))
    if r == 0:
        return base
    h2k2 = ctx.add(ctx.multiply(hh, hh), ctx.multiply(kk, kk))
    hk2 = ctx.multiply(2, ctx.multiply(hh, kk))

    def f(t: Decimal) -> Decimal:
        one_m = ctx.subtract(1, ctx.multiply(t, t))
        return ctx.divide(ctx.exp(ctx.minus(ctx.divide(ctx.subtract(h2k2, ctx.multiply(hk2, t)), ctx.multiply(2, one_m)))),
                          ctx.sqrt(one_m))

    nodes, weights = _gauss_legendre(_GL_N)

    def gl(a: Decimal, b: Decimal) -> Decimal:
        half = ctx.divide(ctx.subtract(b, a), 2)
        mid = ctx.divide(ctx.add(a, b), 2)
        s = _D(0)
        for x, w in zip(nodes, weights):
            s = ctx.add(s, ctx.multiply(w, f(ctx.add(mid, ctx.multiply(half, x)))))
        return ctx.multiply(half, s)

    budget = [0]

    def adapt(a: Decimal, b: Decimal, whole: Decimal, depth: int) -> Decimal:
        budget[0] += 1
        if budget[0] > 4000 or depth > 40:
            raise _fail(ControlStatus.MAX_ITERATIONS, "integral bivariante sin converger")
        m = ctx.divide(ctx.add(a, b), 2)
        left, right = gl(a, m), gl(m, b)
        both = ctx.add(left, right)
        if ctx.subtract(both, whole).copy_abs() <= ctx.multiply(_D("1E-40"), ctx.add(both.copy_abs(), _D("1E-60"))):
            return both
        return ctx.add(adapt(a, m, left, depth + 1), adapt(m, b, right, depth + 1))

    integral = adapt(_D(0), r, gl(_D(0), r), 0)
    return ctx.add(base, ctx.divide(integral, ctx.multiply(2, decimal_pi())))


@dataclass(frozen=True)
class SiteDiversityOutage:
    rho_a: Decimal
    rho_r: Decimal
    r1: Decimal
    r2: Decimal
    sigma_ln_a1: Decimal
    sigma_ln_a2: Decimal
    m_ln_a1: Decimal
    m_ln_a2: Decimal
    pr: Decimal
    pa: Decimal
    probability_percent: Decimal


def _fit(cdf: tuple, pk: Decimal, label: str):
    try:
        pairs = [(_dec(p, f"{label} Pᵢ"), _dec(a, f"{label} Aᵢ")) for p, a in cdf]
    except (TypeError, ValueError):
        raise _fail(ControlStatus.INVALID, f"{label}: CDF como pares (P %, A dB)")
    used = [(p, a) for p, a in pairs if p in _P618_FIT_SET and p < pk]
    if len(used) < 2:
        raise _fail(ControlStatus.INVALID, f"{label}: hacen falta ≥ 2 pares con Pᵢ del conjunto de P.618 y Pᵢ < P_k")
    return lognormal_fit(percentages=tuple(p for p, _ in used), attenuations_db=tuple(a for _, a in used),
                         rain_probability=pk)


def site_diversity_rain_outage(*, separation_km: object, rain_probability_1_percent: object,
                               rain_probability_2_percent: object, cdf_1: tuple, cdf_2: tuple,
                               a1_db: object, a2_db: object) -> SiteDiversityOutage:
    """P.618-14 §2.2.4.1: P(A1 ≥ a1, A2 ≥ a2) en %, con sus términos intermedios."""
    d = _dec(separation_km, "d")
    p1 = _dec(rain_probability_1_percent, "P1")
    p2 = _dec(rain_probability_2_percent, "P2")
    a1 = _dec(a1_db, "a1")
    a2 = _dec(a2_db, "a2")
    if d < 0:
        raise _fail(ControlStatus.INVALID, "d ≥ 0")
    for p in (p1, p2):
        if not (0 < p < 100):
            raise _fail(ControlStatus.INVALID, "0 < P_k < 100 %")
    if a1 <= 0 or a2 <= 0:
        raise _fail(ControlStatus.INVALID, "a1, a2 > 0 dB (se toma ln a)")
    ctx = make_context()
    rho_r = ctx.add(ctx.multiply(_D("0.7"), ctx.exp(ctx.minus(ctx.divide(d, 60)))),
                    ctx.multiply(_D("0.3"), ctx.exp(ctx.minus(ctx.power(ctx.divide(d, 700), 2)))))
    rho_a = ctx.add(ctx.multiply(_D("0.94"), ctx.exp(ctx.minus(ctx.divide(d, 30)))),
                    ctx.multiply(_D("0.06"), ctx.exp(ctx.minus(ctx.power(ctx.divide(d, 500), 2)))))
    r1 = inverse_q(ctx.divide(p1, 100))
    r2 = inverse_q(ctx.divide(p2, 100))
    pr = bivariate_normal_upper(r1, r2, rho_r)
    f1 = _fit(cdf_1, p1, "emplazamiento 1")
    f2 = _fit(cdf_2, p2, "emplazamiento 2")
    lim1 = ctx.divide(ctx.subtract(ctx.ln(a1), f1.mu), f1.sigma)
    lim2 = ctx.divide(ctx.subtract(ctx.ln(a2), f2.mu), f2.sigma)
    pa = bivariate_normal_upper(lim1, lim2, rho_a)
    return SiteDiversityOutage(rho_a, rho_r, r1, r2, f1.sigma, f2.sigma, f1.mu, f2.mu, pr, pa,
                               ctx.multiply(100, ctx.multiply(pr, pa)))
