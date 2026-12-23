# SPDX-License-Identifier: MIT
"""AE maniobras: órbita circular, cambio de plano, maniobra combinada,
transferencia de un impulso tangente, bielíptica, escape y esfera de
influencia (NUEVO).

Modelo común (hipótesis declaradas, parte de cada resultado):

- dos cuerpos, sin perturbaciones;
- maniobras **impulsivas** (Δv instantáneo, sin pérdidas de gravedad);
- órbitas inicial y final circulares salvo donde se diga.

Fórmulas (una vez cada una):

- circular: ``v = sqrt(mu/r)``, ``T = 2π sqrt(r^3/mu)``,
  ``v_esc = sqrt(2 mu/r)``;
- cambio de plano simple a módulo constante: ``Δv = 2 v sin(Δi/2)``;
- maniobra combinada (ley de cosenos):
  ``Δv = sqrt(v1^2 + v2^2 - 2 v1 v2 cos θ)``;
- ángulo entre dos planos orbitales a partir de (i, Ω): ángulo entre sus
  vectores normales unitarios;
- un impulso tangente desde el pericentro: ``e = 1 - rA/a``,
  ``cos ν = (a(1-e^2)/rB - 1)/e``, ``tan φ = e sin ν/(1 + e cos ν)``,
  ``Δv_B`` por ley de cosenos con el ángulo de trayectoria φ y tiempo de
  vuelo por la ecuación de Kepler;
- bielíptica: dos elipses tangentes con apoapsis común ``rb``;
- exceso hiperbólico: ``V∞^2 = v^2 - v_esc^2``;
- esfera de influencia (Laplace): ``R = D (m_p/m_s)^(2/5)``.

Cada resultado lleva comprobaciones por segundo camino (``checks``) y
``verified``; las entradas de enunciado de :mod:`.problems` rechazan el
resultado si alguna no cuadra.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from decimal import Decimal

from academic_core.domain.circuits.control.errors import ControlError, ControlStatus
from academic_core.domain.circuits.math import (
    decimal_atan2,
    decimal_cos,
    decimal_pi,
    decimal_sin,
    decimal_sqrt,
    make_context,
)
from academic_core.domain.circuits.orbital.kepler import (
    eccentric_from_true_rad,
    mean_from_eccentric_rad,
    true_from_eccentric_rad,
)
from academic_core.domain.circuits.orbital.orbits import (
    circular_period_s,
    circular_velocity_m_s,
    radius_from_period_m,
    vis_viva_velocity_m_s,
)
from academic_core.domain.circuits.orbital.transfers import (
    Check,
    HohmannTransfer,
    acos,
    compare,
    compare_abs,
    hohmann_transfer,
)

def _fail(status: ControlStatus, message: str) -> ControlError:
    return ControlError(status, message)

MANEUVERS_VERSION = "ae-maneuvers/2"

IMPULSIVE_HYPOTHESES = (
    "dos cuerpos (sin perturbaciones)",
    "maniobras impulsivas",
)

# Tolerancia absoluta para ángulos y cantidades que pueden valer 0.
_ABS_TOL = Decimal("1E-30")


def _dec(value: object, label: str) -> Decimal:
    if isinstance(value, bool) or not isinstance(value, Decimal):
        raise ControlError(ControlStatus.INVALID, f"{label} debe ser Decimal")
    if not value.is_finite():
        raise ControlError(ControlStatus.INVALID, f"{label} debe ser finito")
    return value


def _pos(value: object, label: str) -> Decimal:
    v = _dec(value, label)
    if v <= 0:
        raise ControlError(ControlStatus.INVALID, f"{label} debe ser > 0")
    return v


def _nonneg(value: object, label: str) -> Decimal:
    v = _dec(value, label)
    if v < 0:
        raise ControlError(ControlStatus.INVALID, f"{label} debe ser >= 0")
    return v


def _verified(checks: tuple) -> bool:
    return bool(checks) and all(c.passed for c in checks)


def _law_of_cosines(v1: Decimal, v2: Decimal, angle: Decimal) -> Decimal:
    ctx = make_context()
    sq = ctx.subtract(ctx.add(ctx.multiply(v1, v1), ctx.multiply(v2, v2)),
                      ctx.multiply(ctx.multiply(Decimal(2), ctx.multiply(v1, v2)),
                                   decimal_cos(angle)))
    # El radicando es >= 0 en exacto; un residuo negativo de redondeo es 0.
    return decimal_sqrt(sq) if sq > 0 else Decimal(0)


def _vector_difference(v1: Decimal, v2: Decimal, angle: Decimal) -> Decimal:
    """|v2 - v1| construyendo los dos vectores en el plano (segundo camino)."""
    ctx = make_context()
    dx = ctx.subtract(ctx.multiply(v2, decimal_cos(angle)), v1)
    dy = ctx.multiply(v2, decimal_sin(angle))
    return decimal_sqrt(ctx.add(ctx.multiply(dx, dx), ctx.multiply(dy, dy)))


# -- órbita circular ------------------------------------------------------------

@dataclass(frozen=True)
class CircularOrbit:
    mu_m3_s2: Decimal
    r_m: Decimal
    v_m_s: Decimal
    period_s: Decimal
    v_escape_m_s: Decimal
    checks: tuple
    hypotheses: tuple = ("dos cuerpos", "órbita circular")
    body_radius_m: Decimal | None = None  # radio del cuerpo, si se dio, para la altitud

    @property
    def verified(self) -> bool:
        return _verified(self.checks)

    @property
    def r_km(self) -> Decimal:
        return make_context().divide(self.r_m, Decimal(1000))

    @property
    def altitude_km(self) -> Decimal | None:
        """Altitud r − R en km; None si no se dio el radio del cuerpo."""
        if self.body_radius_m is None:
            return None
        ctx = make_context()
        return ctx.divide(ctx.subtract(self.r_m, self.body_radius_m), Decimal(1000))

    @property
    def v_km_s(self) -> Decimal:
        return make_context().divide(self.v_m_s, Decimal(1000))

    @property
    def energy_km2_s2(self) -> Decimal:
        """Energía específica −μ/(2r) en km²/s²."""
        ctx = make_context()
        return ctx.minus(ctx.divide(self.mu_m3_s2, ctx.multiply(Decimal(2), ctx.multiply(self.r_m, Decimal(10) ** 6))))

    @property
    def period_min(self) -> Decimal:
        return make_context().divide(self.period_s, Decimal(60))

    @property
    def gravity_acceleration_m_s2(self) -> Decimal:
        """Aceleración radial del término central: μ/r² (= v²/r en la circular)."""
        ctx = make_context()
        return ctx.divide(self.mu_m3_s2, ctx.multiply(self.r_m, self.r_m))

    @property
    def v_escape_km_s(self) -> Decimal:
        return make_context().divide(self.v_escape_m_s, Decimal(1000))

    @property
    def dv_to_escape_km_s(self) -> Decimal:
        """Δv tangencial de la circular a la parábola de escape en el mismo punto: v_esc − v."""
        ctx = make_context()
        return ctx.divide(ctx.subtract(self.v_escape_m_s, self.v_m_s), Decimal(1000))


def circular_orbit(r_m: Decimal, mu_m3_s2: Decimal) -> CircularOrbit:
    """Velocidad, periodo y velocidad de escape de una órbita circular de radio r."""
    r = _pos(r_m, "r")
    mu = _pos(mu_m3_s2, "mu")
    ctx = make_context()
    v = circular_velocity_m_s(r, mu)
    t = circular_period_s(r, mu)
    v_esc = decimal_sqrt(ctx.divide(ctx.multiply(Decimal(2), mu), r))
    two_pi_r = ctx.multiply(ctx.multiply(Decimal(2), decimal_pi()), r)
    checks = (
        compare("v·T = 2πr", ctx.multiply(v, t), two_pi_r),
        compare("energía v²/2 - mu/r = -mu/(2r)",
                ctx.subtract(ctx.divide(ctx.multiply(v, v), Decimal(2)), ctx.divide(mu, r)),
                ctx.divide(ctx.minus(mu), ctx.multiply(Decimal(2), r))),
        compare("energía de escape v_esc²/2 - mu/r = 0 (escala mu/r)",
                ctx.divide(ctx.multiply(v_esc, v_esc), Decimal(2)), ctx.divide(mu, r)),
    )
    return CircularOrbit(mu, r, v, t, v_esc, checks)


def circular_orbit_from_period(period_s: Decimal, mu_m3_s2: Decimal) -> CircularOrbit:
    """Órbita circular de periodo dado (p. ej. geosíncrona con el día sidéreo)."""
    t = _pos(period_s, "periodo")
    mu = _pos(mu_m3_s2, "mu")
    r = radius_from_period_m(t, mu)
    orbit = circular_orbit(r, mu)
    back = compare("periodo recalculado desde r", orbit.period_s, t)
    return CircularOrbit(orbit.mu_m3_s2, orbit.r_m, orbit.v_m_s, orbit.period_s,
                         orbit.v_escape_m_s, orbit.checks + (back,))


# -- cambio de plano y maniobra combinada --------------------------------------

@dataclass(frozen=True)
class PlaneChange:
    v_m_s: Decimal
    delta_i_rad: Decimal
    dv_m_s: Decimal
    checks: tuple
    hypotheses: tuple = IMPULSIVE_HYPOTHESES + ("módulo de la velocidad constante",)
    units: str = "SI"      # "canonical": v_m_s y dv_m_s están en DU/TU

    @property
    def verified(self) -> bool:
        return _verified(self.checks)

    @property
    def dv_km_s(self) -> Decimal:
        self._si("dv_km_s")
        return make_context().divide(self.dv_m_s, Decimal(1000))

    def _si(self, what: str) -> None:
        if self.units != "SI":
            raise ControlError(ControlStatus.INVALID, f"{what}: resultado en unidades canónicas (use v/dv)")

    @property
    def v(self) -> Decimal:
        """Velocidad en las unidades de entrada (m/s o DU/TU)."""
        return self.v_m_s

    @property
    def dv(self) -> Decimal:
        return self.dv_m_s

    @property
    def delta_i_deg(self) -> Decimal:
        ctx = make_context()
        return ctx.divide(ctx.multiply(self.delta_i_rad, Decimal(180)), decimal_pi())   # ya es |Δi|

    @property
    def v_km_s(self) -> Decimal:
        self._si("v_km_s")
        return make_context().divide(self.v_m_s, Decimal(1000))


def plane_change(v_m_s: Decimal, delta_i_rad: Decimal) -> PlaneChange:
    """Cambio de plano simple sin cambiar el módulo de la velocidad."""
    v = _pos(v_m_s, "v")
    ctx = make_context()
    d = ctx.abs(_dec(delta_i_rad, "Δi"))
    if d > decimal_pi():
        raise ControlError(ControlStatus.INVALID, "|Δi| debe ser <= 180°")
    dv = ctx.multiply(ctx.multiply(Decimal(2), v), decimal_sin(ctx.divide(d, Decimal(2))))
    checks = (compare_abs("Δv por construcción vectorial", dv, _vector_difference(v, v, d),
                          ctx.multiply(v, _ABS_TOL)),)
    return PlaneChange(v, d, dv, checks)


@dataclass(frozen=True)
class CombinedBurn:
    v1_m_s: Decimal
    v2_m_s: Decimal
    angle_rad: Decimal
    dv_m_s: Decimal
    checks: tuple
    hypotheses: tuple = IMPULSIVE_HYPOTHESES

    @property
    def verified(self) -> bool:
        return _verified(self.checks)

    @property
    def dv_km_s(self) -> Decimal:
        return make_context().divide(self.dv_m_s, Decimal(1000))


def combined_burn(v1_m_s: Decimal, v2_m_s: Decimal, angle_rad: Decimal) -> CombinedBurn:
    """Δv entre dos velocidades que forman un ángulo θ (ley de cosenos)."""
    v1 = _nonneg(v1_m_s, "v1")
    v2 = _nonneg(v2_m_s, "v2")
    ctx = make_context()
    th = ctx.abs(_dec(angle_rad, "ángulo"))
    if th > decimal_pi():
        raise ControlError(ControlStatus.INVALID, "el ángulo entre velocidades debe ser <= 180°")
    dv = _law_of_cosines(v1, v2, th)
    scale = max(v1, v2)
    checks = (compare_abs("Δv por construcción vectorial", dv, _vector_difference(v1, v2, th),
                          ctx.multiply(scale, Decimal("1E-24"))),)
    return CombinedBurn(v1, v2, th, dv, checks)


@dataclass(frozen=True)
class PlaneAngle:
    i1_rad: Decimal
    raan1_rad: Decimal
    i2_rad: Decimal
    raan2_rad: Decimal
    angle_rad: Decimal
    checks: tuple
    hypotheses: tuple = ("planos orbitales definidos por inclinación y longitud del nodo ascendente",)

    @property
    def verified(self) -> bool:
        return _verified(self.checks)

    @property
    def angle_deg(self) -> Decimal:
        ctx = make_context()
        return ctx.divide(ctx.multiply(self.angle_rad, Decimal(180)), decimal_pi())

    @property
    def cos_angle(self) -> Decimal:
        return decimal_cos(self.angle_rad)


def _normal(i: Decimal, raan: Decimal) -> tuple:
    ctx = make_context()
    si = decimal_sin(i)
    return (ctx.multiply(si, decimal_sin(raan)),
            ctx.minus(ctx.multiply(si, decimal_cos(raan))),
            decimal_cos(i))


def plane_change_angle(i1_rad: Decimal, raan1_rad: Decimal,
                       i2_rad: Decimal, raan2_rad: Decimal) -> PlaneAngle:
    """Ángulo entre dos planos orbitales (inclinación y nodo ascendente)."""
    ctx = make_context()
    pi = decimal_pi()
    vals = []
    for label, v in (("i1", i1_rad), ("i2", i2_rad)):
        v = _dec(v, label)
        if v < 0 or v > pi:
            raise ControlError(ControlStatus.INVALID, f"{label} debe estar en [0°, 180°]")
        vals.append(v)
    i1, i2 = vals
    o1 = _dec(raan1_rad, "Ω1")
    o2 = _dec(raan2_rad, "Ω2")
    a = _normal(i1, o1)
    b = _normal(i2, o2)
    dot = ctx.add(ctx.add(ctx.multiply(a[0], b[0]), ctx.multiply(a[1], b[1])),
                  ctx.multiply(a[2], b[2]))
    dot = min(Decimal(1), max(Decimal(-1), dot))
    angle = acos(dot)
    cx = ctx.subtract(ctx.multiply(a[1], b[2]), ctx.multiply(a[2], b[1]))
    cy = ctx.subtract(ctx.multiply(a[2], b[0]), ctx.multiply(a[0], b[2]))
    cz = ctx.subtract(ctx.multiply(a[0], b[1]), ctx.multiply(a[1], b[0]))
    cross = decimal_sqrt(ctx.add(ctx.add(ctx.multiply(cx, cx), ctx.multiply(cy, cy)),
                                 ctx.multiply(cz, cz)))
    # Trigonometría esférica (otra fórmula, sin vectores):
    # cos θ = cos i1 cos i2 + sin i1 sin i2 cos(ΔΩ).
    spher = ctx.add(ctx.multiply(decimal_cos(i1), decimal_cos(i2)),
                    ctx.multiply(ctx.multiply(decimal_sin(i1), decimal_sin(i2)),
                                 decimal_cos(ctx.subtract(o2, o1))))
    checks = (
        compare_abs("ángulo por atan2(|a×b|, a·b)", angle, decimal_atan2(cross, dot),
                    Decimal("1E-24")),
        compare_abs("cos θ por trigonometría esférica", dot, spher, Decimal("1E-30")),
    )
    return PlaneAngle(i1, o1, i2, o2, angle, checks)


# -- Hohmann con cambio de plano en la segunda maniobra ------------------------

@dataclass(frozen=True)
class HohmannPlaneChange:
    hohmann: HohmannTransfer
    delta_i_rad: Decimal
    dv1_m_s: Decimal
    dv2_m_s: Decimal
    dv_total_m_s: Decimal
    checks: tuple
    hypotheses: tuple = IMPULSIVE_HYPOTHESES + (
        "Hohmann coplanaria en la primera maniobra",
        "todo el cambio de plano en la segunda maniobra (en r2), combinado con la circularización",
    )

    @property
    def verified(self) -> bool:
        return self.hohmann.verified and _verified(self.checks)

    @property
    def dv1_km_s(self) -> Decimal:
        return make_context().divide(self.dv1_m_s, Decimal(1000))

    @property
    def dv2_km_s(self) -> Decimal:
        return make_context().divide(self.dv2_m_s, Decimal(1000))

    @property
    def dv_total_km_s(self) -> Decimal:
        return make_context().divide(self.dv_total_m_s, Decimal(1000))


def hohmann_with_plane_change(r1_m: Decimal, r2_m: Decimal, mu_m3_s2: Decimal,
                              delta_i_rad: Decimal) -> HohmannPlaneChange:
    """Hohmann con el cambio de plano combinado en la llegada a r2."""
    h = hohmann_transfer(r1_m, r2_m, mu_m3_s2)
    ctx = make_context()
    d = ctx.abs(_dec(delta_i_rad, "Δi"))
    if d > decimal_pi():
        raise ControlError(ControlStatus.INVALID, "|Δi| debe ser <= 180°")
    burn = combined_burn(h.v_transfer_2_m_s, h.v_circ_2_m_s, d)
    return HohmannPlaneChange(h, d, h.dv1_m_s, burn.dv_m_s,
                              ctx.add(h.dv1_m_s, burn.dv_m_s), burn.checks)


# -- un impulso tangente --------------------------------------------------------

@dataclass(frozen=True)
class OneTangentBurn:
    mu_m3_s2: Decimal
    r_a_m: Decimal
    r_b_m: Decimal
    a_m: Decimal
    e: Decimal
    true_anomaly_rad: Decimal
    flight_path_angle_rad: Decimal
    v_initial_m_s: Decimal
    v_final_m_s: Decimal
    v_transfer_a_m_s: Decimal
    v_transfer_b_m_s: Decimal
    dv_a_m_s: Decimal
    dv_b_m_s: Decimal
    dv_total_m_s: Decimal
    eccentric_anomaly_rad: Decimal
    time_of_flight_s: Decimal
    checks: tuple
    hypotheses: tuple = IMPULSIVE_HYPOTHESES + (
        "órbitas inicial y final circulares y coplanarias",
        "salida tangente en el pericentro de la elipse de transferencia (rA < rB)",
        "llegada a rB antes del apocentro; Δv_B combina el cambio de módulo y el ángulo φ",
    )
    departure_true_anomaly_rad: Decimal = Decimal(0)
    au_m: Decimal | None = None

    @property
    def verified(self) -> bool:
        return _verified(self.checks)

    @property
    def delta_true_anomaly_rad(self) -> Decimal:
        return make_context().subtract(self.true_anomaly_rad, self.departure_true_anomaly_rad)

    @property
    def delta_true_anomaly_deg(self) -> Decimal:
        ctx = make_context()
        return ctx.divide(ctx.multiply(self.delta_true_anomaly_rad, Decimal(180)), decimal_pi())

    @property
    def true_anomaly_deg(self) -> Decimal:
        ctx = make_context()
        return ctx.divide(ctx.multiply(self.true_anomaly_rad, Decimal(180)), decimal_pi())

    @property
    def flight_path_angle_deg(self) -> Decimal:
        ctx = make_context()
        return ctx.divide(ctx.multiply(self.flight_path_angle_rad, Decimal(180)), decimal_pi())

    @property
    def time_of_flight_h(self) -> Decimal:
        return make_context().divide(self.time_of_flight_s, Decimal(3600))

    @property
    def time_of_flight_days(self) -> Decimal:
        return make_context().divide(self.time_of_flight_s, Decimal(86400))

    @property
    def time_of_flight_years(self) -> Decimal:
        """Años julianos (365.25 días)."""
        return make_context().divide(self.time_of_flight_s, Decimal("31557600"))

    @property
    def a_km(self) -> Decimal:
        return make_context().divide(self.a_m, Decimal(1000))

    @property
    def a_au(self) -> Decimal:
        if self.au_m is None:
            raise ControlError(ControlStatus.INVALID, "a en AU: el enunciado no fijó la AU")
        return make_context().divide(self.a_m, self.au_m)

    @property
    def v_initial_km_s(self) -> Decimal:
        return make_context().divide(self.v_initial_m_s, Decimal(1000))

    @property
    def v_transfer_a_km_s(self) -> Decimal:
        return make_context().divide(self.v_transfer_a_m_s, Decimal(1000))

    def departure_phase_angle_rad(self, target_angular_velocity_rad_s: Decimal) -> Decimal:
        """Ángulo de fase en la salida: γ = Δν - ω_destino·TOF (destino en órbita circular)."""
        w = _pos(target_angular_velocity_rad_s, "velocidad angular del destino")
        ctx = make_context()
        return ctx.subtract(self.delta_true_anomaly_rad, ctx.multiply(w, self.time_of_flight_s))

    def departure_phase_angle_deg(self, target_angular_velocity_rad_s: Decimal) -> Decimal:
        ctx = make_context()
        return ctx.divide(ctx.multiply(self.departure_phase_angle_rad(target_angular_velocity_rad_s),
                                       Decimal(180)), decimal_pi())


def _unwrap(angle: Decimal, near: Decimal) -> Decimal:
    """``angle`` + 2πk más cercano a ``near`` (para comparar ángulos módulo 2π)."""
    ctx = make_context()
    two_pi = ctx.multiply(Decimal(2), decimal_pi())
    k = ctx.divide(ctx.subtract(near, angle), two_pi).to_integral_value()
    return ctx.add(angle, ctx.multiply(k, two_pi))


_INWARD_HYPOTHESES = IMPULSIVE_HYPOTHESES + (
    "órbitas inicial y final circulares y coplanarias",
    "salida tangente en el apocentro de la elipse de transferencia (rA > rB)",
    "llegada a rB antes del pericentro; Δv_B combina el cambio de módulo y el ángulo φ",
)


def one_tangent_burn(r_a_m: Decimal, r_b_m: Decimal, a_transfer_m: Decimal,
                     mu_m3_s2: Decimal) -> OneTangentBurn:
    """Transferencia de un impulso tangente de rA a rB.

    Hacia fuera (rA < rB) la salida es el pericentro de la elipse (ν = 0);
    hacia dentro (rA > rB), el apocentro (ν = π). ``true_anomaly_rad`` es
    la anomalía verdadera de llegada medida desde el pericentro y
    ``delta_true_anomaly_rad`` el ángulo barrido. Los Δv son módulos.
    """
    ra = _pos(r_a_m, "rA")
    rb = _pos(r_b_m, "rB")
    a = _pos(a_transfer_m, "a de transferencia")
    mu = _pos(mu_m3_s2, "mu")
    if rb == ra:
        raise ControlError(ControlStatus.INVALID, "rA y rB son iguales: no hay transferencia")
    ctx = make_context()
    pi = decimal_pi()
    inward = rb < ra
    if not inward:
        if a <= ra:
            raise ControlError(ControlStatus.INVALID,
                               "a de transferencia debe ser > rA para salir en el pericentro")
        if ctx.subtract(ctx.multiply(Decimal(2), a), ra) < rb:
            raise ControlError(ControlStatus.INVALID,
                               "la elipse de transferencia no llega a rB (apocentro < rB)")
        e = ctx.subtract(Decimal(1), ctx.divide(ra, a))
    else:
        if a >= ra:
            raise ControlError(ControlStatus.INVALID,
                               "a de transferencia debe ser < rA para salir en el apocentro")
        if ctx.subtract(ctx.multiply(Decimal(2), a), ra) > rb:
            raise ControlError(ControlStatus.INVALID,
                               "la elipse de transferencia no baja hasta rB (pericentro > rB)")
        e = ctx.subtract(ctx.divide(ra, a), Decimal(1))
        if e >= 1:
            raise ControlError(ControlStatus.INVALID,
                               "a de transferencia debe ser > rA/2 (elipse con apocentro rA)")
    p = ctx.multiply(a, ctx.subtract(Decimal(1), ctx.multiply(e, e)))
    cos_nu = ctx.divide(ctx.subtract(ctx.divide(p, rb), Decimal(1)), e)
    cos_nu = min(Decimal(1), max(Decimal(-1), cos_nu))
    nu = acos(cos_nu)
    if inward:  # rama descendente: ν en (π, 2π)
        nu = ctx.subtract(ctx.multiply(Decimal(2), pi), nu)
    nu_dep = pi if inward else Decimal(0)
    sin_nu = decimal_sin(nu)
    one_e_cos = ctx.add(Decimal(1), ctx.multiply(e, cos_nu))
    phi = decimal_atan2(ctx.multiply(e, sin_nu), one_e_cos)

    vi = circular_velocity_m_s(ra, mu)
    vf = circular_velocity_m_s(rb, mu)
    vta = vis_viva_velocity_m_s(ra, a, mu)
    vtb = vis_viva_velocity_m_s(rb, a, mu)
    dva = ctx.abs(ctx.subtract(vta, vi))
    dvb = _law_of_cosines(vtb, vf, ctx.abs(phi))

    two_pi = ctx.multiply(Decimal(2), pi)
    big_e = eccentric_from_true_rad(nu, e)
    if inward and big_e < pi:  # llegada justo al pericentro: E = 2π, no 0
        big_e = ctx.add(big_e, two_pi)
    mean = mean_from_eccentric_rad(big_e, e)
    mean_dep = pi if inward else Decimal(0)
    tof = ctx.multiply(ctx.subtract(mean, mean_dep),
                       decimal_sqrt(ctx.divide(ctx.power(a, 3), mu)))

    # Segundos caminos.
    r_at_nu = ctx.divide(p, one_e_cos)
    e_alt = acos(min(Decimal(1), max(Decimal(-1), ctx.divide(ctx.add(e, cos_nu), one_e_cos))))
    if inward:
        e_alt = ctx.subtract(ctx.multiply(Decimal(2), pi), e_alt)
    checks = (
        compare("r(ν) por la ecuación de la órbita = rB", r_at_nu, rb),
        compare("momento angular rA·vA = rB·vB·cos φ",
                ctx.multiply(ra, vta), ctx.multiply(ctx.multiply(rb, vtb), decimal_cos(phi))),
        compare_abs("E por acos((e + cos ν)/(1 + e cos ν))", big_e, e_alt, Decimal("1E-24")),
        compare_abs("ν recuperada desde E", _unwrap(true_from_eccentric_rad(big_e, e), nu), nu,
                    Decimal("1E-24")),
        compare_abs("Δv_B por construcción vectorial", dvb,
                    _vector_difference(vtb, vf, ctx.abs(phi)),
                    ctx.multiply(vf, Decimal("1E-24"))),
    )
    return OneTangentBurn(mu, ra, rb, a, e, nu, phi, vi, vf, vta, vtb, dva, dvb,
                          ctx.add(dva, dvb), big_e, tof, checks,
                          hypotheses=_INWARD_HYPOTHESES if inward else OneTangentBurn.hypotheses,
                          departure_true_anomaly_rad=nu_dep)


# -- maniobra en un ápside común (coplanaria o con cambio de inclinación) --------

@dataclass(frozen=True)
class ApsisManeuver:
    mu_m3_s2: Decimal
    rp1_m: Decimal
    ra1_m: Decimal
    rp2_m: Decimal
    ra2_m: Decimal
    r_burn_m: Decimal
    apsis_1: str            # «circular», «pericentro» o «apocentro» de la órbita 1
    apsis_2: str
    v1_m_s: Decimal
    v2_m_s: Decimal
    delta_i_rad: Decimal
    dv_m_s: Decimal
    checks: tuple
    hypotheses: tuple = IMPULSIVE_HYPOTHESES + (
        "las dos órbitas comparten un ápside (velocidades horizontales en el punto de la maniobra)",
        "el giro del plano es el cambio de inclinación, en la línea de nodos que pasa por ese ápside",
    )

    @property
    def verified(self) -> bool:
        return _verified(self.checks)

    @property
    def v1_km_s(self) -> Decimal:
        return make_context().divide(self.v1_m_s, Decimal(1000))

    @property
    def v2_km_s(self) -> Decimal:
        return make_context().divide(self.v2_m_s, Decimal(1000))

    @property
    def dv_km_s(self) -> Decimal:
        return make_context().divide(self.dv_m_s, Decimal(1000))

    @property
    def speed_change_km_s(self) -> Decimal:
        """Cambio de módulo de la velocidad v2 − v1 (con signo: negativo si frena)."""
        ctx = make_context()
        return ctx.divide(ctx.subtract(self.v2_m_s, self.v1_m_s), Decimal(1000))


def apsis_maneuver(rp1_m: Decimal, ra1_m: Decimal, rp2_m: Decimal, ra2_m: Decimal, mu_m3_s2: Decimal,
                   delta_i_rad: Decimal) -> ApsisManeuver:
    """Δv de una maniobra impulsiva en el ápside común de dos órbitas (ley de cosenos con Δi)."""
    rp1, ra1, rp2, ra2 = (_pos(x, n) for x, n in ((rp1_m, "rp1"), (ra1_m, "ra1"), (rp2_m, "rp2"), (ra2_m, "ra2")))
    mu = _pos(mu_m3_s2, "mu")
    di = _dec(delta_i_rad, "Δi")
    if rp1 > ra1 or rp2 > ra2:
        raise ControlError(ControlStatus.INVALID, "el pericentro no puede superar al apocentro")
    if (rp1, ra1) == (rp2, ra2) and di == 0:
        raise ControlError(ControlStatus.INVALID, "las dos órbitas son la misma: no hay maniobra")
    common = sorted({rp1, ra1} & {rp2, ra2})
    if not common:
        raise ControlError(ControlStatus.UNSUPPORTED,
                           "las órbitas no comparten ningún ápside: la maniobra no es tangente en un punto común")
    if len(common) > 1:
        raise ControlError(ControlStatus.UNSUPPORTED,
                           "las órbitas comparten los dos ápsides: el punto de la maniobra es ambiguo")
    r = common[0]
    ctx = make_context()

    def where(rp: Decimal, ra: Decimal) -> str:
        return "circular" if rp == ra else ("pericentro" if r == rp else "apocentro")

    def speed(rp: Decimal, ra: Decimal) -> Decimal:
        return vis_viva_velocity_m_s(r, ctx.divide(ctx.add(rp, ra), Decimal(2)), mu)

    def h(rp: Decimal, ra: Decimal) -> Decimal:
        return decimal_sqrt(ctx.divide(ctx.multiply(ctx.multiply(Decimal(2), mu), ctx.multiply(rp, ra)),
                                       ctx.add(rp, ra)))

    v1, v2 = speed(rp1, ra1), speed(rp2, ra2)
    burn = combined_burn(v1, v2, di)
    checks = (
        compare("órbita 1: v = h/r en el ápside", v1, ctx.divide(h(rp1, ra1), r)),
        compare("órbita 2: v = h/r en el ápside", v2, ctx.divide(h(rp2, ra2), r)),
    ) + tuple(burn.checks)
    return ApsisManeuver(mu, rp1, ra1, rp2, ra2, r, where(rp1, ra1), where(rp2, ra2), v1, v2, burn.angle_rad,
                         burn.dv_m_s, checks)


@dataclass(frozen=True)
class ManeuverPropellant:
    """Una maniobra (cualquier resultado con Δv) y el encendido que la paga."""
    maneuver: object
    burn: object

    @property
    def verified(self) -> bool:
        return bool(self.maneuver.verified and self.burn.verified)

    @property
    def dv_m_s(self) -> Decimal:
        return self.burn.delta_v_m_s

    @property
    def propellant_kg(self) -> Decimal:
        return self.burn.propellant_mass_kg


# -- bielíptica -----------------------------------------------------------------

@dataclass(frozen=True)
class BiellipticTransfer:
    mu_m3_s2: Decimal
    r1_m: Decimal
    r2_m: Decimal
    rb_m: Decimal
    a1_m: Decimal
    a2_m: Decimal
    dv1_m_s: Decimal
    dv2_m_s: Decimal
    dv3_m_s: Decimal
    dv_total_m_s: Decimal
    transfer_time_s: Decimal
    checks: tuple
    v_circ_1: Decimal | None = None   # órbita inicial
    v_circ_2: Decimal | None = None   # órbita final
    v1_r1: Decimal | None = None      # elipse 1 en r1
    v1_rb: Decimal | None = None      # elipse 1 en rb
    v2_rb: Decimal | None = None      # elipse 2 en rb
    v2_r2: Decimal | None = None      # elipse 2 en r2
    units: str = "SI"                 # «canonical»: longitudes en DU, velocidades en DU/TU, tiempo en TU
    du_m: Decimal | None = None
    tu_s: Decimal | None = None
    hypotheses: tuple = IMPULSIVE_HYPOTHESES + (
        "órbitas inicial y final circulares y coplanarias",
        "dos semielipses tangentes con apocentro común rb >= max(r1, r2)",
    )

    @property
    def verified(self) -> bool:
        return _verified(self.checks)

    @property
    def dv3_signed(self) -> Decimal:
        """v_circ(r2) − v_elipse2(r2): negativo si la última maniobra frena (r2 < rb)."""
        return make_context().subtract(self.v_circ_2, self.v2_r2)

    def _speed_unit_km_s(self) -> Decimal:
        if self.tu_s is None:  # en SI no hay TU (solo la fija el modo canónico)
            raise ControlError(ControlStatus.INVALID,
                               "velocidad canónica en km/s: solo en modo canónico con la TU del enunciado")
        ctx = make_context()
        return ctx.divide(ctx.divide(self.du_m, self.tu_s), Decimal(1000))

    @property
    def dv_total_canonical_km_s(self) -> Decimal:
        """Δv total (DU/TU) pasado a km/s con la DU y la TU del enunciado."""
        return make_context().multiply(self.dv_total_m_s, self._speed_unit_km_s())

    def _time_s(self) -> Decimal:
        if self.units == "canonical":
            if self.tu_s is None:
                raise ControlError(ControlStatus.INVALID, "tiempo en horas: el enunciado no fijó la TU")
            return make_context().multiply(self.transfer_time_s, self.tu_s)
        return self.transfer_time_s

    @property
    def transfer_time_h(self) -> Decimal:
        return make_context().divide(self._time_s(), Decimal(3600))

    @property
    def transfer_time_days(self) -> Decimal:
        return make_context().divide(self._time_s(), Decimal(86400))


def bielliptic_transfer(r1_m: Decimal, r2_m: Decimal, rb_m: Decimal,
                        mu_m3_s2: Decimal) -> BiellipticTransfer:
    """Bielíptica de r1 a r2 pasando por el apocentro intermedio rb."""
    r1 = _pos(r1_m, "r1")
    r2 = _pos(r2_m, "r2")
    rb = _pos(rb_m, "rb")
    mu = _pos(mu_m3_s2, "mu")
    if r1 == r2:
        raise ControlError(ControlStatus.INVALID, "r1 y r2 son iguales: no hay transferencia")
    if rb < max(r1, r2):
        raise ControlError(ControlStatus.INVALID, "rb debe ser >= max(r1, r2)")
    ctx = make_context()
    a1 = ctx.divide(ctx.add(r1, rb), Decimal(2))
    a2 = ctx.divide(ctx.add(r2, rb), Decimal(2))
    v1 = vis_viva_velocity_m_s(r1, a1, mu)
    v1b = vis_viva_velocity_m_s(rb, a1, mu)
    v2b = vis_viva_velocity_m_s(rb, a2, mu)
    v2 = vis_viva_velocity_m_s(r2, a2, mu)
    vc1 = circular_velocity_m_s(r1, mu)
    vc2 = circular_velocity_m_s(r2, mu)
    dv1 = ctx.abs(ctx.subtract(v1, vc1))
    dv2 = ctx.abs(ctx.subtract(v2b, v1b))
    dv3 = ctx.abs(ctx.subtract(v2, vc2))
    pi = decimal_pi()
    t = ctx.multiply(pi, ctx.add(decimal_sqrt(ctx.divide(ctx.power(a1, 3), mu)),
                                 decimal_sqrt(ctx.divide(ctx.power(a2, 3), mu))))

    def h(r_p: Decimal, r_q: Decimal) -> Decimal:
        # h = sqrt(2 mu rp rq/(rp + rq)) (momento angular por los ápsides).
        return decimal_sqrt(ctx.divide(ctx.multiply(ctx.multiply(Decimal(2), mu),
                                                    ctx.multiply(r_p, r_q)),
                                       ctx.add(r_p, r_q)))

    h1 = h(r1, rb)
    h2 = h(r2, rb)
    checks = (
        compare("elipse 1: v(r1) = h1/r1", v1, ctx.divide(h1, r1)),
        compare("elipse 1: v(rb) = h1/rb", v1b, ctx.divide(h1, rb)),
        compare("elipse 2: v(rb) = h2/rb", v2b, ctx.divide(h2, rb)),
        compare("elipse 2: v(r2) = h2/r2", v2, ctx.divide(h2, r2)),
    )
    return BiellipticTransfer(mu, r1, r2, rb, a1, a2, dv1, dv2, dv3,
                              ctx.add(ctx.add(dv1, dv2), dv3), t, checks,
                              v_circ_1=vc1, v_circ_2=vc2, v1_r1=v1, v1_rb=v1b, v2_rb=v2b, v2_r2=v2)


# -- escape y esfera de influencia ---------------------------------------------

@dataclass(frozen=True)
class HyperbolicExcess:
    mu_m3_s2: Decimal
    r_m: Decimal
    v_burnout_m_s: Decimal
    v_escape_m_s: Decimal
    v_inf_m_s: Decimal
    checks: tuple
    hypotheses: tuple = ("dos cuerpos", "sin pérdidas tras el apagado")

    @property
    def verified(self) -> bool:
        return _verified(self.checks)

    @property
    def energy_km2_s2(self) -> Decimal:
        """En = v²/2 − μ/r en km²/s²."""
        ctx = make_context()
        en = ctx.subtract(ctx.divide(ctx.multiply(self.v_burnout_m_s, self.v_burnout_m_s), Decimal(2)),
                          ctx.divide(self.mu_m3_s2, self.r_m))
        return ctx.divide(en, Decimal(1000000))

    @property
    def v_inf_km_s(self) -> Decimal:
        return make_context().divide(self.v_inf_m_s, Decimal(1000))

    @property
    def v_escape_km_s(self) -> Decimal:
        return make_context().divide(self.v_escape_m_s, Decimal(1000))


def hyperbolic_excess(v_burnout_m_s: Decimal, r_m: Decimal,
                      mu_m3_s2: Decimal) -> HyperbolicExcess:
    """V∞ de una nave con velocidad v a distancia r (exige v > v_esc)."""
    v = _pos(v_burnout_m_s, "v de apagado")
    r = _pos(r_m, "r")
    mu = _pos(mu_m3_s2, "mu")
    ctx = make_context()
    v_esc2 = ctx.divide(ctx.multiply(Decimal(2), mu), r)
    v_esc = decimal_sqrt(v_esc2)
    rad = ctx.subtract(ctx.multiply(v, v), v_esc2)
    if rad <= 0:
        raise ControlError(ControlStatus.INVALID,
                           "v de apagado no supera la velocidad de escape: no hay V∞")
    v_inf = decimal_sqrt(rad)
    energy = ctx.subtract(ctx.divide(ctx.multiply(v, v), Decimal(2)), ctx.divide(mu, r))
    checks = (compare("energía = V∞²/2", energy,
                      ctx.divide(ctx.multiply(v_inf, v_inf), Decimal(2))),)
    return HyperbolicExcess(mu, r, v, v_esc, v_inf, checks)


@dataclass(frozen=True)
class SphereOfInfluence:
    distance_m: Decimal
    mass_planet_kg: Decimal
    mass_sun_kg: Decimal
    radius_m: Decimal
    checks: tuple
    hypotheses: tuple = ("criterio de Laplace R = D·(m_p/m_s)^(2/5)", "m_p << m_s")

    @property
    def verified(self) -> bool:
        return _verified(self.checks)

    @property
    def radius_km(self) -> Decimal:
        return make_context().divide(self.radius_m, Decimal(1000))


def sphere_of_influence(distance_m: Decimal, mass_planet_kg: Decimal,
                        mass_sun_kg: Decimal) -> SphereOfInfluence:
    """Radio de la esfera de influencia de Laplace."""
    d = _pos(distance_m, "distancia")
    mp = _pos(mass_planet_kg, "masa del planeta")
    ms = _pos(mass_sun_kg, "masa del cuerpo principal")
    if mp >= ms:
        raise ControlError(ControlStatus.INVALID,
                           "la masa del planeta debe ser menor que la del cuerpo principal")
    ctx = make_context()
    ratio = ctx.divide(mp, ms)
    two_fifths = Decimal("0.4")
    radius = ctx.multiply(d, ctx.exp(ctx.multiply(two_fifths, ctx.ln(ratio))))
    # Segundo camino: (R/D)^5 = (m_p/m_s)^2, solo potencias enteras.
    q = ctx.divide(radius, d)
    checks = (compare("(R/D)^5 = (m_p/m_s)^2", ctx.power(q, 5), ctx.power(ratio, 2),
                      Decimal("1E-28")),)
    return SphereOfInfluence(d, mp, ms, radius, checks)


# -- Hohmann con el cambio de plano repartido óptimamente ---------------------------

@dataclass(frozen=True)
class OptimalPlaneSplit:
    hohmann: HohmannTransfer
    delta_i_rad: Decimal
    delta_i_1_rad: Decimal
    delta_i_2_rad: Decimal
    dv1_m_s: Decimal
    dv2_m_s: Decimal
    dv_total_m_s: Decimal
    dv_all_at_2_m_s: Decimal
    checks: tuple
    hypotheses: tuple = IMPULSIVE_HYPOTHESES + (
        "Hohmann entre órbitas circulares; el giro total Δi se reparte entre las dos maniobras",
        "cada maniobra combina cambio de módulo y giro (ley de cosenos)",
    )

    @property
    def verified(self) -> bool:
        return self.hohmann.verified and _verified(self.checks)

    @property
    def delta_i_1_deg(self) -> Decimal:
        ctx = make_context()
        return ctx.divide(ctx.multiply(self.delta_i_1_rad, Decimal(180)), decimal_pi())

    @property
    def delta_i_2_deg(self) -> Decimal:
        ctx = make_context()
        return ctx.divide(ctx.multiply(self.delta_i_2_rad, Decimal(180)), decimal_pi())


def _split_cost(h: HohmannTransfer, d: Decimal, s: Decimal) -> tuple:
    ctx = make_context()
    dv1 = _law_of_cosines(h.v_circ_1_m_s, h.v_transfer_1_m_s, s)
    dv2 = _law_of_cosines(h.v_transfer_2_m_s, h.v_circ_2_m_s, ctx.subtract(d, s))
    return dv1, dv2


def _split_slope(h: HohmannTransfer, d: Decimal, s: Decimal) -> Decimal:
    """dΔv/ds analítica: v1·vT1·sin s/Δv1 - vT2·v2·sin(Δi - s)/Δv2."""
    ctx = make_context()
    dv1, dv2 = _split_cost(h, d, s)
    t1 = Decimal(0) if dv1 == 0 else ctx.divide(
        ctx.multiply(ctx.multiply(h.v_circ_1_m_s, h.v_transfer_1_m_s), decimal_sin(s)), dv1)
    t2 = Decimal(0) if dv2 == 0 else ctx.divide(
        ctx.multiply(ctx.multiply(h.v_transfer_2_m_s, h.v_circ_2_m_s),
                     decimal_sin(ctx.subtract(d, s))), dv2)
    return ctx.subtract(t1, t2)


def hohmann_optimal_plane_split(r1_m: Decimal, r2_m: Decimal, mu_m3_s2: Decimal,
                                delta_i_rad: Decimal) -> OptimalPlaneSplit:
    """Reparto del giro Δi entre las dos maniobras de una Hohmann que minimiza el Δv total.

    Barrido de 64 tramos de la derivada analítica para acotar el mínimo y
    bisección hasta 1E-35 rad. Si el mínimo está en un extremo (todo el
    giro en una maniobra) se devuelve ese extremo.
    """
    h = hohmann_transfer(r1_m, r2_m, mu_m3_s2)
    ctx = make_context()
    d = ctx.abs(_dec(delta_i_rad, "Δi"))
    if d > decimal_pi():
        raise ControlError(ControlStatus.INVALID, "|Δi| debe ser <= 180°")
    if d == 0:
        s_opt = Decimal(0)
    else:
        n = 64
        grid = [ctx.divide(ctx.multiply(d, Decimal(k)), Decimal(n)) for k in range(n + 1)]
        costs = [ctx.add(*_split_cost(h, d, s)) for s in grid]
        k_min = min(range(n + 1), key=lambda k: costs[k])
        lo = grid[max(0, k_min - 1)]
        hi = grid[min(n, k_min + 1)]
        if _split_slope(h, d, lo) >= 0:
            s_opt = lo
        elif _split_slope(h, d, hi) <= 0:
            s_opt = hi
        else:
            tol = Decimal("1E-35")
            for _ in range(400):
                mid = ctx.divide(ctx.add(lo, hi), Decimal(2))
                if _split_slope(h, d, mid) > 0:
                    hi = mid
                else:
                    lo = mid
                if ctx.subtract(hi, lo) <= tol:
                    break
            s_opt = ctx.divide(ctx.add(lo, hi), Decimal(2))
    dv1, dv2 = _split_cost(h, d, s_opt)
    total = ctx.add(dv1, dv2)
    all_at_2 = ctx.add(*_split_cost(h, d, Decimal(0)))
    step = ctx.multiply(d, Decimal("1E-6"))
    neighbours = [s for s in (ctx.subtract(s_opt, step), ctx.add(s_opt, step)) if 0 <= s <= d]
    interior = 0 < s_opt < d
    slope = _split_slope(h, d, s_opt) if d > 0 else Decimal(0)
    checks = (
        Check("mínimo frente a los vecinos ±1E-6·Δi",
              all(ctx.add(*_split_cost(h, d, s)) >= total for s in neighbours),
              Decimal(0), Decimal(0)),
        Check("no peor que todo el giro en r2 ni que todo en r1",
              total <= all_at_2 and total <= ctx.add(*_split_cost(h, d, d)),
              Decimal(0), Decimal(0)),
        compare_abs("derivada nula en un mínimo interior", slope if interior else Decimal(0),
                    Decimal(0), Decimal("1E-20")),
    )
    return OptimalPlaneSplit(h, d, s_opt, ctx.subtract(d, s_opt), dv1, dv2, total, all_at_2,
                             checks)


# -- presupuesto de Δv de lanzamiento -------------------------------------------------

@dataclass(frozen=True)
class LaunchBudget:
    orbit_velocity_m_s: Decimal
    site_velocity_m_s: Decimal
    azimuth_rad: Decimal
    latitude_rad: Decimal
    inclination_rad: Decimal
    dv_ideal_m_s: Decimal
    gravity_loss_m_s: Decimal
    drag_loss_m_s: Decimal
    steering_loss_m_s: Decimal
    dv_total_m_s: Decimal
    checks: tuple
    hypotheses: tuple = (
        "inyección horizontal en órbita circular de radio r (sin fase de transferencia)",
        "Tierra esférica que gira con periodo sidéreo dado; lanzamiento a la latitud del sitio",
        "las pérdidas de gravedad, arrastre y guiado son datos (estimaciones), no se calculan",
    )

    @property
    def verified(self) -> bool:
        return _verified(self.checks)

    @property
    def inclination_deg(self) -> Decimal:
        ctx = make_context()
        return ctx.divide(ctx.multiply(self.inclination_rad, Decimal(180)), decimal_pi())


def launch_budget(r_orbit_m: Decimal, mu_m3_s2: Decimal, body_radius_m: Decimal,
                  rotation_period_s: Decimal, latitude_rad: Decimal, azimuth_rad: Decimal,
                  gravity_loss_m_s: Decimal = Decimal(0), drag_loss_m_s: Decimal = Decimal(0),
                  steering_loss_m_s: Decimal = Decimal(0)) -> LaunchBudget:
    """Δv de lanzamiento: velocidad orbital menos la del sitio (vectorial) más pérdidas dadas.

    El acimut se mide desde el norte hacia el este. La inclinación
    resultante sale de ``cos i = cos(latitud)·sin(acimut)``.
    """
    r = _pos(r_orbit_m, "radio de la órbita")
    mu = _pos(mu_m3_s2, "mu")
    rb = _pos(body_radius_m, "radio del cuerpo")
    t = _pos(rotation_period_s, "periodo de rotación")
    lat = _dec(latitude_rad, "latitud")
    az = _dec(azimuth_rad, "acimut")
    losses = [_nonneg(v, n) for v, n in ((gravity_loss_m_s, "pérdida de gravedad"),
                                          (drag_loss_m_s, "pérdida de arrastre"),
                                          (steering_loss_m_s, "pérdida de guiado"))]
    ctx = make_context()
    pi = decimal_pi()
    half_pi = ctx.divide(pi, Decimal(2))
    if lat < ctx.minus(half_pi) or lat > half_pi:
        raise ControlError(ControlStatus.INVALID, "la latitud debe estar en [-90°, 90°]")
    if r < rb:
        raise ControlError(ControlStatus.INVALID, "el radio de la órbita es menor que el del cuerpo")
    v_orb = circular_velocity_m_s(r, mu)
    v_site = ctx.divide(ctx.multiply(ctx.multiply(Decimal(2), pi), ctx.multiply(rb, decimal_cos(lat))),
                        t)
    dv = _law_of_cosines(v_orb, v_site, ctx.subtract(half_pi, az))
    cos_i = ctx.multiply(decimal_cos(lat), decimal_sin(az))
    inc = acos(min(Decimal(1), max(Decimal(-1), cos_i)))
    total = ctx.add(dv, ctx.add(losses[0], ctx.add(losses[1], losses[2])))
    # Segundo camino: componentes norte y este del Δv.
    east = ctx.subtract(ctx.multiply(v_orb, decimal_sin(az)), v_site)
    north = ctx.multiply(v_orb, decimal_cos(az))
    checks = (
        compare_abs("Δv ideal por componentes norte/este", dv,
                    decimal_sqrt(ctx.add(ctx.multiply(east, east), ctx.multiply(north, north))),
                    ctx.multiply(v_orb, Decimal("1E-24"))),
    )
    return LaunchBudget(v_orb, v_site, az, lat, inc, dv, losses[0], losses[1], losses[2], total,
                        checks)

@dataclass(frozen=True)
class BiellipticOptimizationResult:
    rb_optimal_m: Decimal
    dv_total_m_s: Decimal
    dv_hohmann_m_s: Decimal
    saving_fraction: Decimal
    iterations: int
    hypotheses: tuple = ("coplanario, impulsivo, dos cuerpos", "rb ≥ max(r1, r2)",
                         "búsqueda áurea en log₁₀(rb) sobre bielliptic_transfer")


def bielliptic_optimize_apogee(*, r1_m: Decimal, r2_m: Decimal,
                               mu_m3_s2: Decimal) -> BiellipticOptimizationResult:
    """Radio intermedio óptimo de la transferencia bielíptica (Oleada 4):
    minimiza el Δv total del motor `bielliptic_transfer` sobre rb ≥
    max(r1, r2) por búsqueda áurea en log₁₀(rb) (float para el control de
    búsqueda; el resultado se recalcula en Decimal con el motor). Devuelve
    también el Δv de Hohmann y el ahorro fraccionario. Para ratios grandes
    el óptimo tiende a ∞ y el Δv al límite (√2−1)(vc1+vc2) (verificado en
    tests): en ese caso rb_optimal es la cota superior de búsqueda."""
    r1 = _pos(r1_m, "r1")
    r2 = _pos(r2_m, "r2")
    mu = _pos(mu_m3_s2, "mu")
    if r1 == r2:
        return BiellipticOptimizationResult(r1, Decimal(0), Decimal(0),
                                            Decimal(0), 0)
    hohmann = hohmann_transfer(r1, r2, mu)
    lo_rb = float(max(r1, r2))
    hi_rb = lo_rb * 1.0e4

    def total_at(rb_f):
        return float(bielliptic_transfer(r1, r2, Decimal(str(rb_f)), mu).dv_total_m_s)

    gr = (math.sqrt(5.0) - 1.0) / 2.0
    a, b = math.log10(lo_rb), math.log10(hi_rb)
    c = b - gr * (b - a)
    d = a + gr * (b - a)
    fc, fd = total_at(10 ** c), total_at(10 ** d)
    iterations = 0
    for iterations in range(1, 201):
        if b - a < 1e-12:
            break
        if fc < fd:
            b, d, fd = d, c, fc
            c = b - gr * (b - a)
            fc = total_at(10 ** c)
        else:
            a, c, fc = c, d, fd
            d = a + gr * (b - a)
            fd = total_at(10 ** d)
    rb_opt = Decimal(str(10 ** ((a + b) / 2.0)))
    best = bielliptic_transfer(r1, r2, rb_opt, mu)
    saving = (Decimal(0) if hohmann.dv_total_m_s == 0 else
              (hohmann.dv_total_m_s - best.dv_total_m_s) / hohmann.dv_total_m_s)
    return BiellipticOptimizationResult(rb_opt, best.dv_total_m_s,
                                        hohmann.dv_total_m_s, saving, iterations)

@dataclass(frozen=True)
class TrajectoryCandidate:
    name: str
    dv_m_s: Decimal
    propellant_kg: Decimal
    rb_optimal_m: Decimal | None
    tof_s: Decimal | None = None
    gravity_loss_m_s: Decimal | None = None
    corrected_dv_m_s: Decimal | None = None


@dataclass(frozen=True)
class TrajectoryOptimizationResult:
    candidates: tuple
    best_name: str
    best_dv_m_s: Decimal
    best_propellant_kg: Decimal
    delta_inclination_rad: Decimal
    hypotheses: tuple
    max_tof_s: Decimal | None = None
    thrust_n: Decimal | None = None
    best_corrected_dv_m_s: Decimal | None = None


def trajectory_transfer_optimize(*, r1_m: Decimal, r2_m: Decimal,
                                 mu_m3_s2: Decimal,
                                 delta_inclination_rad: Decimal = Decimal(0),
                                 initial_mass_kg: Decimal,
                                 isp_s: Decimal,
                                 max_tof_s: Decimal | None = None,
                                 thrust_n: Decimal | None = None
                                 ) -> TrajectoryOptimizationResult:
    """Optimización de estrategia de transferencia circular→circular
    (AE-PRO-002, capa 77): elige el menor Δv (y propelente a igual Isp,
    m0·(1−exp(−Δv/c))) entre tres candidatos — Hohmann con reparto
    óptimo del cambio de plano (`hohmann_optimal_plane_split`),
    bielíptica con el cambio de plano combinado en el apoapsis común
    (rb optimizado por búsqueda áurea en log₁₀(rb) reutilizando
    `bielliptic_transfer`; con Δi=0 es la bielíptica del motor) y
    Edelbaum de baja aceleración (`edelbaum_delta_v`, Δv equivalente de
    empuje continuo). ToF por candidato (elipses de transferencia;
    Edelbaum solo con thrust_n, aproximación a aceleración constante
    dv/(F/m0) declarada) y selección con cota max_tof_s (UNSUPPORTED si
    ningún candidato la cumple). Pérdidas de quemado finito solo
    informadas con thrust_n: modelo declarado de quemado en dirección
    fija (la dirección útil gira n*tb durante el quemado; factor sinc,
    masa secuencial por cohete; Edelbaum: 0, su Δv ya es continuo
    dirigido). Sin thrust_n: pérdidas None (impulsivo ideal)."""
    r1 = _pos(r1_m, "r1")
    r2 = _pos(r2_m, "r2")
    mu = _pos(mu_m3_s2, "mu")
    mass = _pos(initial_mass_kg, "masa inicial")
    isp = _pos(isp_s, "Isp")
    ctx = make_context()
    di = _dec(delta_inclination_rad, "Δi")
    if di < 0 or di > decimal_pi():
        raise ControlError(ControlStatus.INVALID, "Δi en [0, π]")
    exhaust = ctx.multiply(isp, Decimal("9.80665"))
    if max_tof_s is not None:
        max_tof_s = _pos(max_tof_s, "ToF máximo")
    thrust = None if thrust_n is None else _pos(thrust_n, "empuje")

    def _prop(dv):
        return ctx.multiply(mass, ctx.subtract(
            Decimal(1), ctx.exp(ctx.minus(ctx.divide(dv, exhaust)))))


    def _tof_ellipse(a_sma):
        return ctx.multiply(decimal_pi(),
                            decimal_sqrt(ctx.divide(
                                ctx.multiply(a_sma, ctx.multiply(a_sma, a_sma)), mu)))

    def _burn_loss_and_corrected(burns):
        if thrust is None:
            return None, None
        total_loss = Decimal(0)
        total_corr = Decimal(0)
        m_cur = mass
        for dv_b, r_b in burns:
            if dv_b == 0:
                continue
            corr = dv_b
            sinc = Decimal(1)
            for _ in range(4):
                acc = ctx.divide(thrust, m_cur)
                tb = ctx.divide(corr, acc)
                n_b = decimal_sqrt(ctx.divide(mu, ctx.multiply(r_b, ctx.multiply(r_b, r_b))))
                x = ctx.divide(ctx.multiply(n_b, tb), 2)
                sinc = Decimal(1) if x == 0 else ctx.divide(decimal_sin(x), x)
                if sinc <= 0:
                    raise ControlError(ControlStatus.UNSUPPORTED,
                                       "quemado finito: giro durante el quemado >= media vuelta")
                new_corr = ctx.divide(dv_b, sinc)
                if ctx.abs(ctx.subtract(new_corr, corr)) <= ctx.multiply(dv_b, Decimal("1e-12")):
                    corr = new_corr
                    break
                corr = new_corr
            total_loss = ctx.add(total_loss, ctx.subtract(corr, dv_b))
            total_corr = ctx.add(total_corr, corr)
            m_cur = ctx.multiply(m_cur, ctx.exp(ctx.minus(ctx.divide(corr, exhaust))))
        return total_loss, total_corr
    candidates = []
    if r1 == r2:
        # Degenerado: sin cambio de radio el candidato Hohmann es el
        # cambio de plano puro a velocidad circular (los kernels
        # Hohmann rechazan r1 == r2).
        vc = circular_velocity_m_s(r1, mu)
        dv_h = ctx.multiply(ctx.multiply(2, vc),
                            decimal_sin(ctx.divide(di, 2)))
        _l_deg, _c_deg = _burn_loss_and_corrected([(dv_h, r1)])
        candidates.append(TrajectoryCandidate(
            "hohmann_optimal_split", dv_h, _prop(dv_h), None,
            _tof_ellipse(r1), _l_deg, _c_deg))
    else:
        split = hohmann_optimal_plane_split(r1, r2, mu, di)
        _l_h, _c_h = _burn_loss_and_corrected([(split.dv1_m_s, r1), (split.dv2_m_s, r2)])
        candidates.append(TrajectoryCandidate(
            "hohmann_optimal_split", split.dv_total_m_s,
            _prop(split.dv_total_m_s), None,
            _tof_ellipse(ctx.divide(ctx.add(r1, r2), 2)), _l_h, _c_h))
    if di == 0:
        bo = bielliptic_optimize_apogee(r1_m=r1, r2_m=r2, mu_m3_s2=mu)
        bt0 = bielliptic_transfer(r1, r2, bo.rb_optimal_m, mu)
        _l_b0, _c_b0 = _burn_loss_and_corrected(
            [(bt0.dv1_m_s, r1), (bt0.dv2_m_s, bo.rb_optimal_m), (bt0.dv3_m_s, r2)])
        candidates.append(TrajectoryCandidate(
            "bielliptic_plane_apogee", bo.dv_total_m_s,
            _prop(bo.dv_total_m_s), bo.rb_optimal_m, bt0.transfer_time_s,
            _l_b0, _c_b0))
    else:
        cos_di = decimal_cos(di)

        def _total_at(rb_f):
            if r1 == r2:
                # El kernel bielíptico rechaza r1 == r2: vis-viva directo
                # (subir a rb, plano combinado en apoapsis y bajar).
                mu_f, r_f = float(mu), float(r1)
                a_sma = 0.5 * (r_f + rb_f)
                vc = math.sqrt(mu_f / r_f)
                vp = math.sqrt(mu_f * (2.0 / r_f - 1.0 / a_sma))
                va = math.sqrt(mu_f * (2.0 / rb_f - 1.0 / a_sma))
                dv2p = math.sqrt(max(0.0, vp * vp + va * va
                                     - 2.0 * vp * va * float(cos_di)))
                return math.fabs(vp - vc) + dv2p + math.fabs(vc - va)
            bt = bielliptic_transfer(r1, r2, Decimal(str(rb_f)), mu)
            v1, v2 = float(bt.v1_rb), float(bt.v2_rb)
            dv2p = math.sqrt(max(0.0, v1 * v1 + v2 * v2
                                 - 2.0 * v1 * v2 * float(cos_di)))
            return float(bt.dv1_m_s) + dv2p + float(bt.dv3_m_s)

        lo_rb = float(max(r1, r2))
        hi_rb = lo_rb * 1.0e4
        gr = (math.sqrt(5.0) - 1.0) / 2.0
        a, b = math.log10(lo_rb), math.log10(hi_rb)
        c_pt = b - gr * (b - a)
        d_pt = a + gr * (b - a)
        fc, fd = _total_at(10 ** c_pt), _total_at(10 ** d_pt)
        for _it in range(200):
            if b - a < 1e-12:
                break
            if fc < fd:
                b, d_pt, fd = d_pt, c_pt, fc
                c_pt = b - gr * (b - a)
                fc = _total_at(10 ** c_pt)
            else:
                a, c_pt, fc = c_pt, d_pt, fd
                d_pt = a + gr * (b - a)
                fd = _total_at(10 ** d_pt)
        rb_opt = Decimal(str(10 ** ((a + b) / 2.0)))
        if r1 == r2:
            a_sma = ctx.divide(ctx.add(r1, rb_opt), 2)
            vc = decimal_sqrt(ctx.divide(mu, r1))
            vp = decimal_sqrt(ctx.multiply(mu, ctx.subtract(
                ctx.divide(2, r1), ctx.divide(1, a_sma))))
            va = decimal_sqrt(ctx.multiply(mu, ctx.subtract(
                ctx.divide(2, rb_opt), ctx.divide(1, a_sma))))
            dv2p = decimal_sqrt(ctx.subtract(
                ctx.add(ctx.multiply(vp, vp), ctx.multiply(va, va)),
                ctx.multiply(ctx.multiply(2, ctx.multiply(vp, va)), cos_di)))
            total = ctx.add(ctx.add(ctx.abs(ctx.subtract(vp, vc)), dv2p),
                            ctx.abs(ctx.subtract(vc, va)))
        else:
            bt = bielliptic_transfer(r1, r2, rb_opt, mu)
            dv2p = decimal_sqrt(ctx.subtract(
                ctx.add(ctx.multiply(bt.v1_rb, bt.v1_rb),
                        ctx.multiply(bt.v2_rb, bt.v2_rb)),
                ctx.multiply(ctx.multiply(2, ctx.multiply(bt.v1_rb, bt.v2_rb)),
                             cos_di)))
            total = bt.dv1_m_s + dv2p + bt.dv3_m_s
        if r1 == r2:
            _a_bt = ctx.divide(ctx.add(r1, rb_opt), 2)
            _tof_bt = ctx.multiply(2, _tof_ellipse(_a_bt))
            _burns_bt = [(ctx.abs(ctx.subtract(vp, vc)), r1), (dv2p, rb_opt),
                         (ctx.abs(ctx.subtract(vc, va)), r1)]
        else:
            _tof_bt = bt.transfer_time_s
            _burns_bt = [(bt.dv1_m_s, r1), (dv2p, rb_opt), (bt.dv3_m_s, r2)]
        _l_bp, _c_bp = _burn_loss_and_corrected(_burns_bt)
        candidates.append(TrajectoryCandidate(
            "bielliptic_plane_apogee", total, _prop(total), rb_opt,
            _tof_bt, _l_bp, _c_bp))

    from academic_core.domain.circuits.orbital.advanced_orbit import \
        edelbaum_delta_v
    dv_ed = edelbaum_delta_v(r1_m=r1, r2_m=r2, delta_inclination_rad=di,
                             mu_m3_s2=mu)
    _tof_ed = None if thrust is None else ctx.divide(dv_ed, ctx.divide(thrust, mass))
    _loss_ed = None if thrust is None else Decimal(0)
    _corr_ed = None if thrust is None else dv_ed
    candidates.append(TrajectoryCandidate(
        "edelbaum_low_thrust", dv_ed, _prop(dv_ed), None, _tof_ed, _loss_ed, _corr_ed))
    feasible = candidates
    if max_tof_s is not None:
        feasible = [c for c in candidates
                    if c.tof_s is not None and c.tof_s <= max_tof_s]
        if not feasible:
            raise ControlError(ControlStatus.UNSUPPORTED,
                               "ningún candidato cumple el ToF máximo")
    def _rank_dv(cand):
        return (cand.corrected_dv_m_s
                if cand.corrected_dv_m_s is not None else cand.dv_m_s)

    best = min(feasible, key=_rank_dv)
    best_corr = best.corrected_dv_m_s
    best_prop = _prop(best_corr) if best_corr is not None else best.propellant_kg
    return TrajectoryOptimizationResult(
        tuple(candidates), best.name, best.dv_m_s, best.propellant_kg, di,
        ("circulares inicial/final; impulsivo salvo Edelbaum (empuje continuo, "
         "Δv equivalente); mismo Isp para comparar propelente; ToF por candidato "
         "y selección por max_tof_s; pérdidas de quemado finito (modelo sinc "
         "declarado) solo informadas con thrust_n; con thrust_n la selección es por Δv corregido",),
        max_tof_s, thrust, best_corr)


def _solve3f(matrix, rhs):
    aug = [list(matrix[i]) + [rhs[i]] for i in range(3)]
    for col in range(3):
        piv = max(range(col, 3), key=lambda r: math.fabs(aug[r][col]))
        if math.fabs(aug[piv][col]) < 1e-300:
            return None
        aug[col], aug[piv] = aug[piv], aug[col]
        pv = aug[col][col]
        aug[col] = [v / pv for v in aug[col]]
        for row in range(3):
            if row != col and aug[row][col] != 0.0:
                factor = aug[row][col]
                aug[row] = [aug[row][j] - factor * aug[col][j] for j in range(4)]
    return [aug[i][3] for i in range(3)]


def _lambert_float(r1v, r2v, tof, mu_f):
    """Lambert por tiro directo (float): Newton/LM sobre v1 propagando
    Kepler RK4 de paso fijo. Guess vis-viva con a=(r1+r2)/2 en el marco
    perifocal de r1 (progrado). Devuelve (v1, v2) o None si no converge.
    Verificado contra `lambert_p_iteration` del motor en tests."""
    r1n = math.sqrt(sum(v * v for v in r1v))
    r2n = math.sqrt(sum(v * v for v in r2v))
    if r1n == 0.0 or r2n == 0.0 or tof <= 0:
        return None
    er = [v / r1n for v in r1v]
    cross = (r1v[1] * r2v[2] - r1v[2] * r2v[1],
             r1v[2] * r2v[0] - r1v[0] * r2v[2],
             r1v[0] * r2v[1] - r1v[1] * r2v[0])
    cn = math.sqrt(sum(v * v for v in cross))
    if cn > 1e-12 * r1n * r2n:
        h_dir = [v / cn for v in cross]
    else:
        h_dir = (0.0, 0.0, 1.0)
    et = (h_dir[1] * er[2] - h_dir[2] * er[1],
          h_dir[2] * er[0] - h_dir[0] * er[2],
          h_dir[0] * er[1] - h_dir[1] * er[0])
    a_guess = 0.5 * (r1n + r2n)
    vt0 = math.sqrt(mu_f * max(2.0 / r1n - 1.0 / a_guess, 1e-18))
    v_guess = [vt0 * et[i] for i in range(3)]

    def prop(vv):
        state = list(r1v) + list(vv)
        n_steps = 400
        h = tof / n_steps
        for _ in range(n_steps):
            def deriv(s):
                rn = math.sqrt(s[0] * s[0] + s[1] * s[1] + s[2] * s[2])
                f = -mu_f / (rn ** 3)
                return [s[3], s[4], s[5], f * s[0], f * s[1], f * s[2]]

            k1 = deriv(state)
            s2 = [state[i] + 0.5 * h * k1[i] for i in range(6)]
            k2 = deriv(s2)
            s3 = [state[i] + 0.5 * h * k2[i] for i in range(6)]
            k3 = deriv(s3)
            s4 = [state[i] + h * k3[i] for i in range(6)]
            k4 = deriv(s4)
            state = [state[i] + h * (k1[i] + 2 * k2[i] + 2 * k3[i] + k4[i]) / 6.0
                     for i in range(6)]
        return state

    def resid(vv):
        s = prop(vv)
        return [s[i] - r2v[i] for i in range(3)], s

    tol_pos = max(1.0, 1e-9 * r2n)
    u = list(v_guess)
    r_vec, state_now = resid(u)
    norm = math.sqrt(sum(v * v for v in r_vec))
    lam = 1e-6
    for _iter in range(40):
        if norm < tol_pos:
            return u, state_now[3:]
        jac = [[0.0] * 3 for _ in range(3)]
        for col in range(3):
            pert = list(u)
            pert[col] += 0.01
            rp, _sp = resid(pert)
            for row in range(3):
                jac[row][col] = (rp[row] - r_vec[row]) / 0.01
        accepted = False
        for _try in range(14):
            jtj = [[sum(jac[k][i] * jac[k][j] for k in range(3))
                    for j in range(3)] for i in range(3)]
            for i in range(3):
                jtj[i][i] += lam * (math.fabs(jtj[i][i]) + 1e-300)
            rhs = [-sum(jac[k][i] * r_vec[k] for k in range(3)) for i in range(3)]
            delta = _solve3f(jtj, rhs)
            if delta is None:
                lam *= 10.0
                continue
            cand = [u[i] + delta[i] for i in range(3)]
            rc, state_c = resid(cand)
            nc = math.sqrt(sum(v * v for v in rc))
            if nc < norm:
                u, r_vec, norm, state_now = cand, rc, nc, state_c
                lam = max(lam / 3.0, 1e-12)
                accepted = True
                break
            lam *= 10.0
            if lam > 1e12:
                break
        if not accepted:
            return None
    return (u, state_now[3:]) if norm < 100 * tol_pos else None

@dataclass(frozen=True)
class PorkchopResult:
    departure_time_s: Decimal
    arrival_time_s: Decimal
    tof_s: Decimal
    vinf_departure_m_s: Decimal
    vinf_arrival_m_s: Decimal
    total_dv_m_s: Decimal
    v1_vec_m_s: tuple
    v2_vec_m_s: tuple
    evaluations: int
    hypotheses: tuple = ("planetas circulares coplanares progrados (datos)",
                         "Lambert corto progrado por punto de rejilla",
                         "búsqueda en rejilla + refinado por patrón")


def lambert_porkchop_search(*, mu_m3_s2: Decimal, r1_m: Decimal, r2_m: Decimal,
                            theta1_0_rad: Decimal, theta2_0_rad: Decimal,
                            departure_start_s: Decimal, departure_end_s: Decimal,
                            tof_min_s: Decimal, tof_max_s: Decimal,
                            grid_step_s: Decimal) -> PorkchopResult:
    """Porkchop lambertiano: minimiza |v∞ salida| + |v∞ llegada| sobre
    (época de salida, TOF) con planetas circulares coplanares progrados
    cuyos radios/fases iniciales son datos. Lambert flotante propio
    (tiro directo RK4) validado contra `lambert_p_iteration` del
    motor; refinado local por patrón tras la rejilla."""
    mu = _pos(mu_m3_s2, "mu")
    r1d = _pos(r1_m, "r1")
    r2d = _pos(r2_m, "r2")
    th1 = _dec(theta1_0_rad, "fase inicial planeta 1")
    th2 = _dec(theta2_0_rad, "fase inicial planeta 2")
    t0d = _dec(departure_start_s, "inicio ventana salida")
    t1d = _dec(departure_end_s, "fin ventana salida")
    tof_min = _pos(tof_min_s, "TOF mínimo")
    tof_max = _pos(tof_max_s, "TOF máximo")
    step_d = _pos(grid_step_s, "paso de rejilla")
    if t1d < t0d or tof_max < tof_min:
        raise ControlError(ControlStatus.INVALID, "ventanas de búsqueda vacías")
    mu_f = float(mu)
    r1f, r2f = float(r1d), float(r2d)
    n1 = math.sqrt(mu_f / r1f ** 3)
    n2 = math.sqrt(mu_f / r2f ** 3)
    evaluations = 0

    def evaluate(t_dep, tof):
        nonlocal evaluations
        evaluations += 1
        a1 = float(th1) + n1 * t_dep
        a2 = float(th2) + n2 * (t_dep + tof)
        p1 = (r1f * math.cos(a1), r1f * math.sin(a1), 0.0)
        p2 = (r2f * math.cos(a2), r2f * math.sin(a2), 0.0)
        vp1 = (-n1 * p1[1], n1 * p1[0], 0.0)
        vp2 = (-n2 * p2[1], n2 * p2[0], 0.0)
        sol = _lambert_float(p1, p2, tof, mu_f)
        if sol is None:
            return None
        v1v, v2v = sol
        vi1 = math.sqrt(sum((v1v[i] - vp1[i]) ** 2 for i in range(3)))
        vi2 = math.sqrt(sum((vp2[i] - v2v[i]) ** 2 for i in range(3)))
        return (vi1 + vi2, vi1, vi2, v1v, v2v)

    best = None
    t_dep = float(t0d)
    while t_dep <= float(t1d) + 1e-9:
        tof = float(tof_min)
        while tof <= float(tof_max) + 1e-9:
            res = evaluate(t_dep, tof)
            if res is not None and (best is None or res[0] < best[0][0]):
                best = (res, t_dep, tof)
            tof += float(step_d)
        t_dep += float(step_d)
    if best is None:
        raise _fail(ControlStatus.UNSUPPORTED,
                    "sin transferencia lambertiana en la rejilla dada")
    (_tot, _vi1, _vi2, _v1, _v2), b_dep, b_tof = best[0], best[1], best[2]
    step_h = float(step_d)
    for _round in range(14):
        improved = False
        for d_dep, d_tof in ((step_h, 0.0), (-step_h, 0.0), (0.0, step_h),
                             (0.0, -step_h), (step_h, step_h), (step_h, -step_h),
                             (-step_h, step_h), (-step_h, -step_h)):
            cand_dep = b_dep + d_dep
            cand_tof = b_tof + d_tof
            if not (float(t0d) - 1e-9 <= cand_dep <= float(t1d) + 1e-9
                    and float(tof_min) - 1e-9 <= cand_tof <= float(tof_max) + 1e-9):
                continue
            res = evaluate(cand_dep, cand_tof)
            if res is not None and res[0] < best[0][0]:
                best = (res, cand_dep, cand_tof)
                improved = True
        if not improved:
            step_h *= 0.5
    (total, vi1, vi2, v1v, v2v), b_dep, b_tof = best
    return PorkchopResult(
        Decimal(str(b_dep)), Decimal(str(b_dep + b_tof)), Decimal(str(b_tof)),
        Decimal(str(vi1)), Decimal(str(vi2)), Decimal(str(total)),
        tuple(Decimal(str(v)) for v in v1v),
        tuple(Decimal(str(v)) for v in v2v), evaluations)
