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

MANEUVERS_VERSION = "ae-maneuvers/1"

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

    @property
    def verified(self) -> bool:
        return _verified(self.checks)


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

    @property
    def verified(self) -> bool:
        return _verified(self.checks)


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

    @property
    def verified(self) -> bool:
        return _verified(self.checks)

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

    def departure_phase_angle_rad(self, target_angular_velocity_rad_s: Decimal) -> Decimal:
        """Ángulo de fase en la salida: γ = Δν - ω_destino·TOF (destino en órbita circular)."""
        w = _pos(target_angular_velocity_rad_s, "velocidad angular del destino")
        ctx = make_context()
        return ctx.subtract(self.true_anomaly_rad, ctx.multiply(w, self.time_of_flight_s))

    def departure_phase_angle_deg(self, target_angular_velocity_rad_s: Decimal) -> Decimal:
        ctx = make_context()
        return ctx.divide(ctx.multiply(self.departure_phase_angle_rad(target_angular_velocity_rad_s),
                                       Decimal(180)), decimal_pi())


def one_tangent_burn(r_a_m: Decimal, r_b_m: Decimal, a_transfer_m: Decimal,
                     mu_m3_s2: Decimal) -> OneTangentBurn:
    """Transferencia de un impulso tangente de rA (pericentro) a rB > rA."""
    ra = _pos(r_a_m, "rA")
    rb = _pos(r_b_m, "rB")
    a = _pos(a_transfer_m, "a de transferencia")
    mu = _pos(mu_m3_s2, "mu")
    if rb <= ra:
        raise ControlError(ControlStatus.UNSUPPORTED,
                           "un impulso tangente: solo se trata rA < rB (salida en el pericentro)")
    if a <= ra:
        raise ControlError(ControlStatus.INVALID,
                           "a de transferencia debe ser > rA para salir en el pericentro")
    ctx = make_context()
    apo = ctx.subtract(ctx.multiply(Decimal(2), a), ra)
    if apo < rb:
        raise ControlError(ControlStatus.INVALID,
                           "la elipse de transferencia no llega a rB (apocentro < rB)")
    e = ctx.subtract(Decimal(1), ctx.divide(ra, a))
    p = ctx.multiply(a, ctx.subtract(Decimal(1), ctx.multiply(e, e)))
    cos_nu = ctx.divide(ctx.subtract(ctx.divide(p, rb), Decimal(1)), e)
    cos_nu = max(Decimal(-1), cos_nu)
    nu = acos(cos_nu)
    sin_nu = decimal_sin(nu)
    one_e_cos = ctx.add(Decimal(1), ctx.multiply(e, cos_nu))
    phi = decimal_atan2(ctx.multiply(e, sin_nu), one_e_cos)

    vi = circular_velocity_m_s(ra, mu)
    vf = circular_velocity_m_s(rb, mu)
    vta = vis_viva_velocity_m_s(ra, a, mu)
    vtb = vis_viva_velocity_m_s(rb, a, mu)
    dva = ctx.subtract(vta, vi)
    dvb = _law_of_cosines(vtb, vf, phi)

    big_e = eccentric_from_true_rad(nu, e)
    mean = mean_from_eccentric_rad(big_e, e)
    tof = ctx.multiply(mean, decimal_sqrt(ctx.divide(ctx.power(a, 3), mu)))

    # Segundos caminos.
    r_at_nu = ctx.divide(p, one_e_cos)
    e_alt = acos(ctx.divide(ctx.add(e, cos_nu), one_e_cos))
    checks = (
        compare("r(ν) por la ecuación de la órbita = rB", r_at_nu, rb),
        compare("momento angular rA·vA = rB·vB·cos φ",
                ctx.multiply(ra, vta), ctx.multiply(ctx.multiply(rb, vtb), decimal_cos(phi))),
        compare_abs("E por acos((e + cos ν)/(1 + e cos ν))", big_e, e_alt, Decimal("1E-24")),
        compare_abs("ν recuperada desde E", true_from_eccentric_rad(big_e, e), nu,
                    Decimal("1E-24")),
        compare_abs("Δv_B por construcción vectorial", dvb, _vector_difference(vtb, vf, phi),
                    ctx.multiply(vf, Decimal("1E-24"))),
    )
    return OneTangentBurn(mu, ra, rb, a, e, nu, phi, vi, vf, vta, vtb, dva, dvb,
                          ctx.add(dva, dvb), big_e, tof, checks)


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
    hypotheses: tuple = IMPULSIVE_HYPOTHESES + (
        "órbitas inicial y final circulares y coplanarias",
        "dos semielipses tangentes con apocentro común rb >= max(r1, r2)",
    )

    @property
    def verified(self) -> bool:
        return _verified(self.checks)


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
                              ctx.add(ctx.add(dv1, dv2), dv3), t, checks)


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
