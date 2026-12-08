# SPDX-License-Identifier: MIT
"""AE perturbaciones: aceleraciones de J2 (norte-sur), J2,2 (este-oeste) y tercer cuerpo (NUEVO).

Convención del potencial (la del curso AE2104 de TU Delft y de muchos textos):

    U = −μ/r · [1 − Σ Jn (R/r)^n Pn(sin δ) + Σ Jn,m (R/r)^n Pn,m(sin δ) cos(m(λ − λn,m))]

con a_NS = −(1/r)·∂U/∂δ y a_EW = −1/(r cos δ)·∂U/∂λ. Con P2(x) = (3x² − 1)/2 y
P2,2(x) = (1 − x²)·P2''(x) = 3(1 − x²):

* ``j2_north_south``: a_NS = −3·μ·J2·R²/r⁴ · sin δ cos δ; se devuelve el
  coeficiente −3μJ2R²/r⁴ (la aceleración para cualquier δ es coeficiente·sin δ cos δ).
* ``j22_east_west``: a_EW = −6·μ·J2,2·R²·cos δ/r⁴ · sin(2(λ − λ2,2)); coeficiente
  −6μJ2,2R²cos δ/r⁴ y longitudes de equilibrio (a_EW = 0): λ2,2 + k·90°.
* ``third_body_max_perturbation``: tercer cuerpo en órbita circular coplanaria con la
  Tierra; aceleración perturbadora = directa − la que sufre la Tierra. La máxima es con
  el cuerpo en la distancia mínima |r_cuerpo − r_Tierra| y el satélite en la recta, del
  lado del cuerpo: μ[1/(d − r)² − 1/d²].

Segundos caminos (otro código, no la fórmula cerrada):

* J2 y J2,2: derivada numérica centrada del potencial, con P2 por la recurrencia de
  Bonnet (P0 = 1, P1 = x, 2·P2 = 3x·P1 − P0) y P2,2 = (1 − x²)·P2'' con P2'' por
  diferencias finitas; se compara el cociente con el coeficiente cerrado.
* Equilibrios: la aceleración evaluada con la fórmula completa vale 0 en cada uno.
* Tercer cuerpo: aceleración vectorial |μ(ρ/|ρ|³ − d/|d|³)| en una malla de
  configuraciones (fase del cuerpo × posición del satélite, cada 10°): ninguna supera
  la máxima cerrada y la configuración alineada la reproduce.

Hipótesis: solo el término pedido del potencial; tercer cuerpo y Tierra en órbitas
circulares coplanarias; satélite en órbita circular en ese mismo plano.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from academic_core.domain.circuits.control.errors import ControlError, ControlStatus
from academic_core.domain.circuits.math import (
    decimal_cos,
    decimal_pi,
    decimal_sin,
    decimal_sqrt,
    make_context,
)
from academic_core.domain.circuits.orbital.transfers import compare, compare_abs

PERTURBATIONS_VERSION = "ae-perturbations/2"

_STEP = Decimal("1E-12")       # paso de la derivada numérica (rad)
_STEP_2 = Decimal("1E-10")     # paso de la segunda derivada de P2
_DERIV_TOL = Decimal("1E-18")  # tolerancia relativa del segundo camino numérico


def _dec(value: object, label: str) -> Decimal:
    if isinstance(value, bool) or not isinstance(value, Decimal) or not value.is_finite():
        raise ControlError(ControlStatus.INVALID, f"{label} debe ser un Decimal finito")
    return value


def _pos(value: object, label: str) -> Decimal:
    v = _dec(value, label)
    if v <= 0:
        raise ControlError(ControlStatus.INVALID, f"{label} debe ser > 0")
    return v


def _verified(checks: tuple) -> bool:
    return bool(checks) and all(c.passed for c in checks)


def _rad(deg: Decimal) -> Decimal:
    ctx = make_context()
    return ctx.divide(ctx.multiply(deg, decimal_pi()), Decimal(180))


def _deg(rad: Decimal) -> Decimal:
    ctx = make_context()
    return ctx.divide(ctx.multiply(rad, Decimal(180)), decimal_pi())


def _p2_bonnet(x: Decimal) -> Decimal:
    """P2 por la recurrencia de Bonnet (n+1)P_{n+1} = (2n+1)x·P_n − n·P_{n−1}."""
    ctx = make_context()
    p0, p1 = Decimal(1), x
    return ctx.divide(ctx.subtract(ctx.multiply(ctx.multiply(Decimal(3), x), p1), p0), Decimal(2))


def _check_radius(r: Decimal, body_radius: Decimal) -> None:
    if r <= body_radius:
        raise ControlError(ControlStatus.INVALID, "el radio de la órbita queda dentro del cuerpo")


# -- J2: aceleración norte-sur ---------------------------------------------------------------

@dataclass(frozen=True)
class J2NorthSouth:
    mu_m3_s2: Decimal
    body_radius_m: Decimal
    j2: Decimal
    r_m: Decimal
    coefficient_m_s2: Decimal   # a_NS = coeficiente · sin δ · cos δ
    checks: tuple
    hypotheses: tuple = ("solo el término J2 del potencial", "a_NS = −(1/r)·∂U/∂δ")

    @property
    def verified(self) -> bool:
        return _verified(self.checks)

    @property
    def coefficient_km_s2(self) -> Decimal:
        return make_context().divide(self.coefficient_m_s2, Decimal(1000))

    def acceleration_m_s2(self, latitude_rad: Decimal) -> Decimal:
        d = _dec(latitude_rad, "δ")
        ctx = make_context()
        return ctx.multiply(self.coefficient_m_s2, ctx.multiply(decimal_sin(d), decimal_cos(d)))


def _u_j2(mu: Decimal, rb: Decimal, j2: Decimal, r: Decimal, lat: Decimal) -> Decimal:
    """Término J2 del potencial: U2 = +μ/r·J2·(R/r)²·P2(sin δ)."""
    ctx = make_context()
    return ctx.multiply(ctx.multiply(ctx.divide(mu, r), j2),
                        ctx.multiply(ctx.power(ctx.divide(rb, r), 2), _p2_bonnet(decimal_sin(lat))))


def j2_north_south(mu_m3_s2: Decimal, body_radius_m: Decimal, j2: Decimal,
                   r_m: Decimal) -> J2NorthSouth:
    """Coeficiente de la aceleración norte-sur de J2 a radio r: −3μJ2R²/r⁴."""
    mu, rb, jj, r = (_pos(mu_m3_s2, "mu"), _pos(body_radius_m, "radio del cuerpo"),
                     _pos(j2, "J2"), _pos(r_m, "r"))
    _check_radius(r, rb)
    ctx = make_context()
    coef = ctx.minus(ctx.divide(ctx.multiply(ctx.multiply(Decimal(3), ctx.multiply(mu, jj)),
                                             ctx.multiply(rb, rb)), ctx.power(r, 4)))
    checks = []
    for lat_deg in (Decimal(30), Decimal(-55)):
        lat = _rad(lat_deg)
        du = ctx.subtract(_u_j2(mu, rb, jj, r, ctx.add(lat, _STEP)),
                          _u_j2(mu, rb, jj, r, ctx.subtract(lat, _STEP)))
        a_ns = ctx.minus(ctx.divide(ctx.divide(du, ctx.multiply(Decimal(2), _STEP)), r))
        checks.append(compare(f"−(1/r)∂U/∂δ numérico / (sin δ cos δ) en δ = {lat_deg}°",
                              ctx.divide(a_ns, ctx.multiply(decimal_sin(lat), decimal_cos(lat))),
                              coef, _DERIV_TOL))
    return J2NorthSouth(mu, rb, jj, r, coef, tuple(checks))


# -- J2,2: aceleración este-oeste ------------------------------------------------------------

@dataclass(frozen=True)
class J22EastWest:
    mu_m3_s2: Decimal
    body_radius_m: Decimal
    j22: Decimal
    lambda22_rad: Decimal
    r_m: Decimal
    latitude_rad: Decimal
    coefficient_m_s2: Decimal   # a_EW = coeficiente · sin(2(λ − λ2,2))
    equilibrium_longitudes_rad: tuple
    checks: tuple
    hypotheses: tuple = ("solo el término (2,2) del potencial", "a_EW = −1/(r cos δ)·∂U/∂λ")

    @property
    def verified(self) -> bool:
        return _verified(self.checks)

    @property
    def coefficient_km_s2(self) -> Decimal:
        return make_context().divide(self.coefficient_m_s2, Decimal(1000))

    @property
    def equilibrium_longitudes_deg(self) -> tuple:
        """Longitudes de equilibrio en [0°, 360°), de menor a mayor."""
        return tuple(_deg(x) for x in self.equilibrium_longitudes_rad)

    @property
    def equilibrium_longitude_mod90_deg(self) -> Decimal:
        """Representante de λ2,2 + k·90° en [−45°, 45°): «λ2,2 módulo 90°»."""
        ctx = make_context()
        x = ctx.remainder(_deg(self.lambda22_rad), Decimal(90))
        if x >= 45:
            x = ctx.subtract(x, Decimal(90))
        elif x < -45:
            x = ctx.add(x, Decimal(90))
        return x

    @property
    def equilibrium_spacing_deg(self) -> Decimal:
        return Decimal(90)

    def acceleration_m_s2(self, longitude_rad: Decimal) -> Decimal:
        lon = _dec(longitude_rad, "λ")
        ctx = make_context()
        return ctx.multiply(self.coefficient_m_s2,
                            decimal_sin(ctx.multiply(Decimal(2), ctx.subtract(lon, self.lambda22_rad))))


def _u_j22(mu, rb, j22, lam22, r, lat, lon) -> Decimal:
    """Término (2,2): U22 = −μ/r·J2,2·(R/r)²·P2,2(sin δ)·cos(2(λ − λ2,2)),
    con P2,2 = (1 − x²)·P2'' y P2'' por diferencias finitas de la recurrencia."""
    ctx = make_context()
    x = decimal_sin(lat)
    h = _STEP_2
    p2pp = ctx.divide(ctx.add(ctx.subtract(_p2_bonnet(ctx.add(x, h)),
                                           ctx.multiply(Decimal(2), _p2_bonnet(x))),
                              _p2_bonnet(ctx.subtract(x, h))), ctx.multiply(h, h))
    p22 = ctx.multiply(ctx.subtract(Decimal(1), ctx.multiply(x, x)), p2pp)
    return ctx.minus(ctx.multiply(ctx.multiply(ctx.divide(mu, r), j22),
                                  ctx.multiply(ctx.multiply(ctx.power(ctx.divide(rb, r), 2), p22),
                                               decimal_cos(ctx.multiply(Decimal(2),
                                                                        ctx.subtract(lon, lam22))))))


def j22_east_west(mu_m3_s2: Decimal, body_radius_m: Decimal, j22: Decimal, lambda22_rad: Decimal,
                  r_m: Decimal, latitude_rad: Decimal = Decimal(0)) -> J22EastWest:
    """Coeficiente de la aceleración este-oeste de J2,2 y longitudes de equilibrio."""
    mu, rb, jj, r = (_pos(mu_m3_s2, "mu"), _pos(body_radius_m, "radio del cuerpo"),
                     _pos(j22, "J2,2"), _pos(r_m, "r"))
    lam22, lat = _dec(lambda22_rad, "λ2,2"), _dec(latitude_rad, "δ")
    _check_radius(r, rb)
    ctx = make_context()
    half_pi = ctx.divide(decimal_pi(), Decimal(2))
    if ctx.abs(lat) >= half_pi:
        raise ControlError(ControlStatus.INVALID, "|δ| < 90° (en el polo a_EW no está definida)")
    coef = ctx.minus(ctx.divide(ctx.multiply(ctx.multiply(ctx.multiply(Decimal(6), ctx.multiply(mu, jj)),
                                                          ctx.multiply(rb, rb)), decimal_cos(lat)),
                                ctx.power(r, 4)))
    two_pi = ctx.multiply(Decimal(2), decimal_pi())
    base = ctx.remainder(lam22, half_pi)
    if base < 0:
        base = ctx.add(base, half_pi)
    eq = tuple(ctx.add(base, ctx.multiply(Decimal(k), half_pi)) for k in range(4))
    if any(x < 0 or x >= two_pi for x in eq):  # pragma: no cover - defensa
        raise ControlError(ControlStatus.INCONSISTENT, "equilibrios fuera de [0, 2π)")
    checks = []
    for lon_deg in (Decimal(10), Decimal(-100)):
        lon = _rad(lon_deg)
        du = ctx.subtract(_u_j22(mu, rb, jj, lam22, r, lat, ctx.add(lon, _STEP)),
                          _u_j22(mu, rb, jj, lam22, r, lat, ctx.subtract(lon, _STEP)))
        a_ew = ctx.minus(ctx.divide(ctx.divide(du, ctx.multiply(Decimal(2), _STEP)),
                                    ctx.multiply(r, decimal_cos(lat))))
        s = decimal_sin(ctx.multiply(Decimal(2), ctx.subtract(lon, lam22)))
        checks.append(compare(f"−1/(r cos δ)∂U/∂λ numérico / sin 2(λ−λ22) en λ = {lon_deg}°",
                              ctx.divide(a_ew, s), coef, _DERIV_TOL))
    result = J22EastWest(mu, rb, jj, lam22, r, lat, coef, eq, ())
    scale = ctx.multiply(ctx.abs(coef), Decimal("1E-40"))
    for x in eq:
        checks.append(compare_abs(f"a_EW = 0 en λ = {_deg(x)}°", result.acceleration_m_s2(x),
                                  Decimal(0), scale))
    return J22EastWest(mu, rb, jj, lam22, r, lat, coef, eq, tuple(checks))


# -- tercer cuerpo: aceleración perturbadora máxima ------------------------------------------

@dataclass(frozen=True)
class ThirdBodyPerturbation:
    mu_body_m3_s2: Decimal
    body_orbit_radius_m: Decimal
    earth_orbit_radius_m: Decimal
    satellite_radius_m: Decimal
    min_distance_m: Decimal
    max_acceleration_m_s2: Decimal     # satélite entre la Tierra y el cuerpo
    far_side_acceleration_m_s2: Decimal  # satélite al otro lado de la Tierra
    grid_max_acceleration_m_s2: Decimal  # máximo vectorial en la malla de 10° (segundo camino)
    checks: tuple
    hypotheses: tuple = ("Tierra y cuerpo en órbitas circulares coplanarias",
                         "satélite en órbita circular en ese plano",
                         "aceleración perturbadora = directa − la de la Tierra")

    @property
    def verified(self) -> bool:
        return _verified(self.checks)


def _vector_perturbation(mu, rb, re, rs, phi, psi) -> Decimal:
    """|μ(ρ/|ρ|³ − d/|d|³)| con la Tierra en (re, 0), el cuerpo a fase φ y el satélite a ψ."""
    ctx = make_context()
    bx, by = ctx.multiply(rb, decimal_cos(phi)), ctx.multiply(rb, decimal_sin(phi))
    dx, dy = ctx.subtract(bx, re), by
    sx, sy = ctx.multiply(rs, decimal_cos(psi)), ctx.multiply(rs, decimal_sin(psi))
    px, py = ctx.subtract(dx, sx), ctx.subtract(dy, sy)
    dn = decimal_sqrt(ctx.add(ctx.multiply(dx, dx), ctx.multiply(dy, dy)))
    pn = decimal_sqrt(ctx.add(ctx.multiply(px, px), ctx.multiply(py, py)))
    d3, p3 = ctx.power(dn, 3), ctx.power(pn, 3)
    ax = ctx.multiply(mu, ctx.subtract(ctx.divide(px, p3), ctx.divide(dx, d3)))
    ay = ctx.multiply(mu, ctx.subtract(ctx.divide(py, p3), ctx.divide(dy, d3)))
    return decimal_sqrt(ctx.add(ctx.multiply(ax, ax), ctx.multiply(ay, ay)))


def third_body_max_perturbation(mu_body_m3_s2: Decimal, body_orbit_radius_m: Decimal,
                                earth_orbit_radius_m: Decimal,
                                satellite_radius_m: Decimal) -> ThirdBodyPerturbation:
    """Aceleración perturbadora máxima de un tercer cuerpo sobre un satélite terrestre."""
    mu = _pos(mu_body_m3_s2, "mu del cuerpo")
    rb, re = _pos(body_orbit_radius_m, "radio orbital del cuerpo"), _pos(earth_orbit_radius_m,
                                                                          "radio orbital de la Tierra")
    rs = _pos(satellite_radius_m, "radio del satélite")
    ctx = make_context()
    d = ctx.abs(ctx.subtract(rb, re))
    if rs >= d:
        raise ControlError(ControlStatus.INVALID,
                           "el satélite no puede estar más lejos de la Tierra que el cuerpo perturbador")
    inv2 = ctx.divide(Decimal(1), ctx.multiply(d, d))
    near_d, far_d = ctx.subtract(d, rs), ctx.add(d, rs)
    near = ctx.multiply(mu, ctx.subtract(ctx.divide(Decimal(1), ctx.multiply(near_d, near_d)), inv2))
    far = ctx.multiply(mu, ctx.subtract(inv2, ctx.divide(Decimal(1), ctx.multiply(far_d, far_d))))
    # Segundo camino: vector completo en una malla de configuraciones.
    pi = decimal_pi()
    # Distancia mínima: cuerpo y Tierra en la misma fase (φ = 0); el satélite, del lado
    # del cuerpo (ψ = 0 si el cuerpo es exterior, ψ = π si es interior).
    aligned = _vector_perturbation(mu, rb, re, rs, Decimal(0), Decimal(0) if rb > re else pi)
    grid_max = Decimal(0)
    for i in range(36):
        phi = _rad(Decimal(10 * i))
        for j in range(36):
            grid_max = max(grid_max, _vector_perturbation(mu, rb, re, rs, phi, _rad(Decimal(10 * j))))
    checks = (
        compare("configuración alineada (vector) = μ[1/(d−r)² − 1/d²]", aligned, near),
        compare_abs("ninguna configuración de la malla supera la máxima",
                    max(Decimal(0), ctx.subtract(grid_max, near)), Decimal(0),
                    ctx.multiply(near, Decimal("1E-30"))),
        compare_abs("el lado lejano es menor que el cercano", max(Decimal(0), ctx.subtract(far, near)),
                    Decimal(0), Decimal(0)),
    )
    return ThirdBodyPerturbation(mu, rb, re, rs, d, near, far, grid_max, checks)


# -- Jn,m (y Jn): aceleración radial ---------------------------------------------------------

_RADIAL_STEP = Decimal("1E-12")  # paso relativo de la derivada numérica en r
_ROOT_TOL = Decimal("1E-40")     # tolerancia de la bisección de los ceros en x = sin δ
_ROOT_GRID = 4000                # celdas para aislar los ceros de d^m Pn / dx^m


def _legendre_derivative_poly(n: int, m: int) -> tuple:
    """Coeficientes exactos (Fraction, de grado 0 a n − m) de dᵐPn/dxᵐ por Rodrigues:
    Pn = 1/(2ⁿ n!) · dⁿ/dxⁿ (x² − 1)ⁿ (equivale a la forma del enunciado con (−2)ⁿ y (1 − x²)ⁿ)."""
    from fractions import Fraction
    from math import comb, factorial

    coeffs = [Fraction(0)] * (n - m + 1)
    order = n + m
    for k in range(n + 1):
        power = 2 * k
        if power < order:
            continue
        c = Fraction(comb(n, k) * (-1) ** (n - k) * factorial(power), factorial(power - order))
        coeffs[power - order] += c
    scale = Fraction(1, 2 ** n * factorial(n))
    return tuple(c * scale for c in coeffs)


def _poly_value(coeffs: tuple, x: Decimal) -> Decimal:
    ctx = make_context()
    acc = Decimal(0)
    for c in reversed(coeffs):
        acc = ctx.add(ctx.multiply(acc, x), ctx.divide(Decimal(c.numerator), Decimal(c.denominator)))
    return acc


def _pnm_rodrigues(n: int, m: int, x: Decimal) -> Decimal:
    """Pn,m(x) = (1 − x²)^{m/2} · dᵐPn/dxᵐ (sin la fase de Condon-Shortley, como el enunciado)."""
    ctx = make_context()
    w = ctx.subtract(Decimal(1), ctx.multiply(x, x))
    factor = Decimal(1) if m == 0 else ctx.power(decimal_sqrt(w), m)
    return ctx.multiply(factor, _poly_value(_legendre_derivative_poly(n, m), x))


def _pnm_recurrence(n: int, m: int, x: Decimal) -> Decimal:
    """Segundo camino: recurrencia estándar en el grado (sin fase de Condon-Shortley).
    P_mm = (2m − 1)!!·(1 − x²)^{m/2}; P_{m+1,m} = (2m + 1)·x·P_mm;
    (l − m)·P_lm = (2l − 1)·x·P_{l−1,m} − (l + m − 1)·P_{l−2,m}."""
    ctx = make_context()
    w = decimal_sqrt(ctx.subtract(Decimal(1), ctx.multiply(x, x)))
    pmm = Decimal(1)
    for k in range(1, m + 1):
        pmm = ctx.multiply(pmm, ctx.multiply(Decimal(2 * k - 1), w))
    if n == m:
        return pmm
    prev, cur = pmm, ctx.multiply(ctx.multiply(Decimal(2 * m + 1), x), pmm)
    for ell in range(m + 2, n + 1):
        nxt = ctx.divide(ctx.subtract(ctx.multiply(ctx.multiply(Decimal(2 * ell - 1), x), cur),
                                      ctx.multiply(Decimal(ell + m - 1), prev)), Decimal(ell - m))
        prev, cur = cur, nxt
    return cur


def _poly_roots_in_open_interval(coeffs: tuple) -> tuple:
    """Ceros reales de un polinomio en (−1, 1): aislamiento por cambio de signo en una
    malla y bisección. Para dᵐPn/dxᵐ son n − m ceros simples (se comprueba fuera)."""
    ctx = make_context()
    xs = [ctx.add(Decimal(-1), ctx.divide(Decimal(2 * i), Decimal(_ROOT_GRID))) for i in range(_ROOT_GRID + 1)]
    vals = [_poly_value(coeffs, x) for x in xs]
    roots = []
    for i in range(_ROOT_GRID):
        a, b, fa, fb = xs[i], xs[i + 1], vals[i], vals[i + 1]
        if i > 0 and fa == 0:
            roots.append(a)
            continue
        if fa == 0 or fb == 0 or (fa > 0) == (fb > 0):
            continue
        while ctx.subtract(b, a) > _ROOT_TOL:
            mid = ctx.divide(ctx.add(a, b), Decimal(2))
            fm = _poly_value(coeffs, mid)
            if fm == 0:
                a = b = mid
                break
            if (fm > 0) == (fa > 0):
                a, fa = mid, fm
            else:
                b = mid
        roots.append(ctx.divide(ctx.add(a, b), Decimal(2)))
    return tuple(roots)


@dataclass(frozen=True)
class RadialHarmonic:
    mu_m3_s2: Decimal
    body_radius_m: Decimal
    degree: int
    order: int
    coefficient_jnm: Decimal
    lambda_nm_rad: Decimal
    r_m: Decimal
    coefficient_m_s2: Decimal          # a_r = coeficiente · Pn,m(sin δ) · cos(m(λ − λn,m))
    zero_latitudes_rad: tuple          # ceros de Pn,m(sin δ) en (−90°, 90°): cambios de signo
    zero_at_poles: bool                # Pn,m = 0 en δ = ±90° (m ≥ 1): no son cambios de signo
    checks: tuple
    hypotheses: tuple = ("solo el término pedido del potencial",
                         "U = −μ/r·[1 − Σ Jn(R/r)ⁿPn + Σ Jn,m(R/r)ⁿPn,m cos(m(λ − λn,m))]",
                         "a_r = −∂U/∂r; Pn,m sin fase de Condon-Shortley")

    @property
    def verified(self) -> bool:
        return _verified(self.checks)

    @property
    def coefficient_km_s2(self) -> Decimal:
        return make_context().divide(self.coefficient_m_s2, Decimal(1000))

    @property
    def zero_latitudes_deg(self) -> tuple:
        return tuple(_deg(z) for z in self.zero_latitudes_rad)

    def acceleration_m_s2(self, latitude_rad: Decimal, longitude_rad: Decimal = Decimal(0)) -> Decimal:
        lat, lon = _dec(latitude_rad, "δ"), _dec(longitude_rad, "λ")
        ctx = make_context()
        if ctx.abs(lat) > ctx.divide(decimal_pi(), Decimal(2)):
            raise ControlError(ControlStatus.INVALID, "|δ| debe ser <= 90°")
        lon_factor = decimal_cos(ctx.multiply(Decimal(self.order),
                                              ctx.subtract(lon, self.lambda_nm_rad)))
        return ctx.multiply(self.coefficient_m_s2,
                            ctx.multiply(_pnm_rodrigues(self.degree, self.order, decimal_sin(lat)), lon_factor))


def _u_nm(mu, rb, n, m, jnm, lam, r, lat, lon) -> Decimal:
    """Término (n, m) del potencial con el signo del enunciado (zonal +, teseral −)."""
    ctx = make_context()
    base = ctx.multiply(ctx.multiply(ctx.divide(mu, r), jnm),
                        ctx.multiply(ctx.power(ctx.divide(rb, r), n), _pnm_recurrence(n, m, decimal_sin(lat))))
    if m == 0:
        return base
    return ctx.minus(ctx.multiply(base, decimal_cos(ctx.multiply(Decimal(m), ctx.subtract(lon, lam)))))


def radial_harmonic(mu_m3_s2: Decimal, body_radius_m: Decimal, degree: int, order: int,
                    coefficient: Decimal, r_m: Decimal, lambda_nm_rad: Decimal = Decimal(0)) -> RadialHarmonic:
    """Aceleración radial del término Jn (``order`` = 0) o Jn,m del potencial a radio r.

    Coeficiente: −(n + 1)·μ·Jn,m·Rⁿ/r^{n+2} (teseral) o +(n + 1)·μ·Jn·Rⁿ/r^{n+2} (zonal),
    de modo que a_r = coeficiente · Pn,m(sin δ) · cos(m(λ − λn,m)). Los ceros en latitud son
    los de dᵐPn/dxᵐ (n − m ceros simples en (−1, 1)); con m ≥ 1 también se anula en los polos.
    """
    for v, label in ((degree, "grado n"), (order, "orden m")):
        if isinstance(v, bool) or not isinstance(v, int):
            raise ControlError(ControlStatus.INVALID, f"{label} debe ser entero")
    if degree < 2 or not 0 <= order <= degree:
        raise ControlError(ControlStatus.INVALID, "se exige n >= 2 y 0 <= m <= n")
    if degree > 60:
        raise ControlError(ControlStatus.UNSUPPORTED, "grado n > 60 no soportado")
    mu, rb, r = _pos(mu_m3_s2, "mu"), _pos(body_radius_m, "radio del cuerpo"), _pos(r_m, "r")
    jnm = _dec(coefficient, "Jn,m")
    if jnm == 0:
        raise ControlError(ControlStatus.INVALID, "Jn,m no puede ser 0")
    lam = _dec(lambda_nm_rad, "λn,m")
    _check_radius(r, rb)
    n, m = degree, order
    ctx = make_context()
    mag = ctx.divide(ctx.multiply(ctx.multiply(Decimal(n + 1), ctx.multiply(mu, jnm)), ctx.power(rb, n)),
                     ctx.power(r, n + 2))
    coef = mag if m == 0 else ctx.minus(mag)

    poly = _legendre_derivative_poly(n, m)
    xs = _poly_roots_in_open_interval(poly)
    zeros = tuple(decimal_asin_safe(x) for x in xs)

    checks = [compare_abs("nº de ceros de dᵐPn/dxᵐ en (−1, 1) = n − m", Decimal(len(xs)), Decimal(n - m), Decimal(0))]
    for k in range(len(xs) // 2):  # paridad: ceros simétricos respecto de x = 0
        checks.append(compare_abs(f"simetría de los ceros ({k})", ctx.add(xs[k], xs[-1 - k]), Decimal(0),
                                  Decimal("1E-35")))
    for x in xs:
        checks.append(compare_abs("Pn,m (recurrencia) = 0 en el cero", _pnm_recurrence(n, m, x), Decimal(0),
                                  Decimal("1E-30")))
    h = ctx.multiply(r, _RADIAL_STEP)
    for lat_deg, lon_deg in ((Decimal(30), Decimal(20)), (Decimal(-55), Decimal(-110))):
        lat, lon = _rad(lat_deg), _rad(lon_deg)
        x = decimal_sin(lat)
        checks.append(compare("Pn,m: Rodrigues ≡ recurrencia", _pnm_rodrigues(n, m, x), _pnm_recurrence(n, m, x)))
        du = ctx.subtract(_u_nm(mu, rb, n, m, jnm, lam, ctx.add(r, h), lat, lon),
                          _u_nm(mu, rb, n, m, jnm, lam, ctx.subtract(r, h), lat, lon))
        numeric = ctx.minus(ctx.divide(du, ctx.multiply(Decimal(2), h)))
        lon_factor = Decimal(1) if m == 0 else decimal_cos(ctx.multiply(Decimal(m), ctx.subtract(lon, lam)))
        closed = ctx.multiply(coef, ctx.multiply(_pnm_rodrigues(n, m, x), lon_factor))
        checks.append(compare("−∂U/∂r numérica ≡ cerrada", numeric, closed, _DERIV_TOL))
    return RadialHarmonic(mu, rb, n, m, jnm, lam, r, coef, zeros, m >= 1, tuple(checks))


def decimal_asin_safe(x: Decimal) -> Decimal:
    """asin en [−π/2, π/2] por atan2 (estable cerca de ±1)."""
    from academic_core.domain.circuits.math import decimal_atan2

    ctx = make_context()
    return decimal_atan2(x, decimal_sqrt(ctx.subtract(Decimal(1), ctx.multiply(x, x))))


# -- perturbación del tercer cuerpo en el borde de la esfera de influencia -------------------

@dataclass(frozen=True)
class SoiPerturbation:
    distance_m: Decimal                 # cuerpo principal – tercer cuerpo
    soi_radius_m: Decimal               # r_SoI = d·(M_principal/M_tercero)^0,4
    main_acceleration_m_s2: Decimal     # μ_principal/r_SoI²
    direct_acceleration_m_s2: Decimal   # μ_3/(d − r_SoI)²
    main_body_acceleration_m_s2: Decimal  # μ_3/d² (la que sufre el cuerpo principal)
    effective_acceleration_m_s2: Decimal  # directa − la del cuerpo principal
    checks: tuple
    hypotheses: tuple = ("punto de la esfera de influencia en la recta cuerpo principal – tercer cuerpo, "
                         "del lado del tercero",
                         "r_SoI de Laplace con exponente 0,4",
                         "aceleración perturbadora = directa − la del cuerpo principal")

    @property
    def verified(self) -> bool:
        return _verified(self.checks)

    @property
    def soi_radius_km(self) -> Decimal:
        return make_context().divide(self.soi_radius_m, Decimal(1000))

    def _km(self, v: Decimal) -> Decimal:
        return make_context().divide(v, Decimal(1000))

    @property
    def main_acceleration_km_s2(self) -> Decimal:
        return self._km(self.main_acceleration_m_s2)

    @property
    def direct_acceleration_km_s2(self) -> Decimal:
        return self._km(self.direct_acceleration_m_s2)

    @property
    def main_body_acceleration_km_s2(self) -> Decimal:
        return self._km(self.main_body_acceleration_m_s2)

    @property
    def effective_acceleration_km_s2(self) -> Decimal:
        return self._km(self.effective_acceleration_m_s2)

    @property
    def relative_perturbation_percent(self) -> Decimal:
        ctx = make_context()
        return ctx.multiply(ctx.divide(self.effective_acceleration_m_s2, self.main_acceleration_m_s2),
                            Decimal(100))


def soi_perturbation(mu_main_m3_s2: Decimal, mu_third_m3_s2: Decimal, mass_main_kg: Decimal,
                     mass_third_kg: Decimal, distance_m: Decimal) -> SoiPerturbation:
    """Atracción del cuerpo principal y perturbación del tercero en el borde de la SoI."""
    from academic_core.domain.circuits.orbital.maneuvers import sphere_of_influence

    mu_m, mu_3 = _pos(mu_main_m3_s2, "mu del cuerpo principal"), _pos(mu_third_m3_s2, "mu del tercer cuerpo")
    soi = sphere_of_influence(_pos(distance_m, "distancia"), _pos(mass_main_kg, "masa del cuerpo principal"),
                              _pos(mass_third_kg, "masa del tercer cuerpo"))
    d, r = soi.distance_m, soi.radius_m
    ctx = make_context()
    main = ctx.divide(mu_m, ctx.multiply(r, r))
    near = ctx.subtract(d, r)
    direct = ctx.divide(mu_3, ctx.multiply(near, near))
    on_main = ctx.divide(mu_3, ctx.multiply(d, d))
    effective = ctx.subtract(direct, on_main)
    # Segundo camino: vector completo, con el tercer cuerpo en el origen, el principal en
    # (d, 0) y el punto de la SoI hacia el origen (ψ = π).
    vector = _vector_perturbation(mu_3, Decimal(0), d, r, Decimal(0), decimal_pi())
    checks = tuple(soi.checks) + (
        compare("perturbación vectorial ≡ directa − principal", vector, effective),
    )
    return SoiPerturbation(d, r, main, direct, on_main, effective, checks)
