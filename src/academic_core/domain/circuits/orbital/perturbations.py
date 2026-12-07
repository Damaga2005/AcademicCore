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

PERTURBATIONS_VERSION = "ae-perturbations/1"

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
