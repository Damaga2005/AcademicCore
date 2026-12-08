# SPDX-License-Identifier: MIT
"""AE vectores: problema de Lambert por iteración en p, elementos orbitales
desde (r, v), salida hiperbólica, aproximación con distancia de paso y
sobrevuelo plano no simétrico (NUEVO).

Lambert (Bate, Mueller y White, §5.4): con k = r1 r2 (1 - cos Δν),
ℓ = r1 + r2, m = r1 r2 (1 + cos Δν), cada p da

    a = m k p / ((2m - ℓ²) p² + 2kℓp - k²)

y el tiempo de vuelo t(p) = g + sqrt(a³/mu)(ΔE - sin ΔE) (elipse) o
g + sqrt((-a)³/mu)(sinh ΔF - ΔF) (hipérbola). Se resuelve t(p) = t por
bisección en el intervalo admisible de p (sin semilla del usuario). Solo
transferencias de menos de una vuelta y sentido directo.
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
from academic_core.domain.circuits.math.trig import decimal_asin, decimal_sinh
from academic_core.domain.circuits.orbital.transfers import acos, compare, compare_abs

LAMBERT_VERSION = "ae-lambert/4"


def _dec(value: object, label: str) -> Decimal:
    if isinstance(value, bool) or not isinstance(value, Decimal):
        raise ControlError(ControlStatus.INVALID, f"{label} debe ser Decimal")
    if not value.is_finite():
        raise ControlError(ControlStatus.INVALID, f"{label} debe ser finito")
    return value


def _vec(v: object, label: str) -> tuple:
    if not isinstance(v, (tuple, list)) or len(v) != 3:
        raise ControlError(ControlStatus.INVALID, f"{label}: se esperaba un vector de 3 componentes")
    return tuple(_dec(x, f"{label}[{k}]") for k, x in enumerate(v))


def _pos(value: object, label: str) -> Decimal:
    v = _dec(value, label)
    if v <= 0:
        raise ControlError(ControlStatus.INVALID, f"{label} debe ser > 0")
    return v


def _verified(checks: tuple) -> bool:
    return bool(checks) and all(c.passed for c in checks)


def _deg(rad: Decimal) -> Decimal:
    ctx = make_context()
    return ctx.divide(ctx.multiply(rad, Decimal(180)), decimal_pi())


def dot(a: tuple, b: tuple) -> Decimal:
    ctx = make_context()
    return ctx.add(ctx.add(ctx.multiply(a[0], b[0]), ctx.multiply(a[1], b[1])),
                   ctx.multiply(a[2], b[2]))


def cross(a: tuple, b: tuple) -> tuple:
    ctx = make_context()
    return (ctx.subtract(ctx.multiply(a[1], b[2]), ctx.multiply(a[2], b[1])),
            ctx.subtract(ctx.multiply(a[2], b[0]), ctx.multiply(a[0], b[2])),
            ctx.subtract(ctx.multiply(a[0], b[1]), ctx.multiply(a[1], b[0])))


def norm(a: tuple) -> Decimal:
    return decimal_sqrt(dot(a, a))


def scale(k: Decimal, a: tuple) -> tuple:
    ctx = make_context()
    return tuple(ctx.multiply(k, x) for x in a)


def add(a: tuple, b: tuple) -> tuple:
    ctx = make_context()
    return tuple(ctx.add(x, y) for x, y in zip(a, b))


def sub(a: tuple, b: tuple) -> tuple:
    ctx = make_context()
    return tuple(ctx.subtract(x, y) for x, y in zip(a, b))


def _clip1(x: Decimal) -> Decimal:
    return min(Decimal(1), max(Decimal(-1), x))


# -- elementos orbitales desde (r, v) ----------------------------------------------------

@dataclass(frozen=True)
class OrbitalElements:
    mu_m3_s2: Decimal
    r_m: Decimal
    v_m_s: Decimal
    h_vec: tuple
    node_vec: tuple
    e_vec: tuple
    a_m: Decimal
    e: Decimal
    inclination_rad: Decimal
    raan_rad: Decimal
    arg_perigee_rad: Decimal
    true_anomaly_rad: Decimal
    arg_latitude_rad: Decimal
    checks: tuple
    hypotheses: tuple = ("dos cuerpos", "marco inercial X, Y, Z del enunciado",
                         "órbita no ecuatorial y no circular (nodo y perigeo definidos)")
    radial_velocity_m_s: Decimal | None = None

    @property
    def verified(self) -> bool:
        return _verified(self.checks)

    @property
    def h(self) -> Decimal:
        return norm(self.h_vec)

    # -- presentación en km (la fuente de los datos es la misma) --------------------------

    @property
    def r_km(self) -> Decimal:
        return make_context().divide(self.r_m, Decimal(1000))

    @property
    def v_km_s(self) -> Decimal:
        return make_context().divide(self.v_m_s, Decimal(1000))

    @property
    def h_km2_s(self) -> Decimal:
        return make_context().divide(self.h, Decimal(1000000))

    def h_vec_km2_s(self, k: int) -> Decimal:
        return make_context().divide(self.h_vec[k], Decimal(1000000))

    def node_vec_km2_s(self, k: int) -> Decimal:
        """N = K × h (mismas unidades que h)."""
        return make_context().divide(self.node_vec[k], Decimal(1000000))

    def e_vec_component(self, k: int) -> Decimal:
        return self.e_vec[k]

    @property
    def radial_velocity_km_s(self) -> Decimal:
        """v_r = r·v/|r| (positiva alejándose del foco)."""
        if self.radial_velocity_m_s is None:
            raise ControlError(ControlStatus.INVALID, "v_r no disponible en este resultado")
        return make_context().divide(self.radial_velocity_m_s, Decimal(1000))

    @property
    def transverse_velocity_km_s(self) -> Decimal:
        """v_⊥ = h/|r|."""
        ctx = make_context()
        return ctx.divide(ctx.divide(self.h, self.r_m), Decimal(1000))

    @property
    def a_km(self) -> Decimal:
        return make_context().divide(self.a_m, Decimal(1000))

    @property
    def periapsis_km(self) -> Decimal:
        """r_p = a(1 − e) = h²/(mu(1 + e))."""
        ctx = make_context()
        return ctx.divide(ctx.divide(ctx.multiply(self.h, self.h),
                                     ctx.multiply(self.mu_m3_s2, ctx.add(Decimal(1), self.e))),
                          Decimal(1000))

    @property
    def n(self) -> Decimal:
        return norm(self.node_vec)

    @property
    def inclination_deg(self) -> Decimal:
        return _deg(self.inclination_rad)

    @property
    def raan_deg(self) -> Decimal:
        return _deg(self.raan_rad)

    @property
    def arg_perigee_deg(self) -> Decimal:
        return _deg(self.arg_perigee_rad)

    @property
    def true_anomaly_deg(self) -> Decimal:
        return _deg(self.true_anomaly_rad)

    @property
    def arg_latitude_deg(self) -> Decimal:
        return _deg(self.arg_latitude_rad)

    @property
    def longitude_of_perigee_deg(self) -> Decimal:
        ctx = make_context()
        return ctx.remainder(ctx.add(self.raan_deg, self.arg_perigee_deg), Decimal(360))

    @property
    def true_longitude_deg(self) -> Decimal:
        ctx = make_context()
        return ctx.remainder(ctx.add(ctx.add(self.raan_deg, self.arg_perigee_deg),
                                     self.true_anomaly_deg), Decimal(360))


def _angle_0_2pi(cos_val: Decimal, positive_branch: bool) -> Decimal:
    ctx = make_context()
    x = acos(_clip1(cos_val))
    return x if positive_branch else ctx.subtract(ctx.multiply(Decimal(2), decimal_pi()), x)


def elements_from_state(r_vec: tuple, v_vec: tuple, mu_m3_s2: Decimal) -> OrbitalElements:
    """Elementos clásicos desde el vector de estado (BMW, §2.4)."""
    r_v = _vec(r_vec, "r")
    v_v = _vec(v_vec, "v")
    mu = _pos(mu_m3_s2, "mu")
    ctx = make_context()
    r = norm(r_v)
    v = norm(v_v)
    if r == 0 or v == 0:
        raise ControlError(ControlStatus.INVALID, "r y v deben ser no nulos")
    h = cross(r_v, v_v)
    hn = norm(h)
    if hn == 0:
        raise ControlError(ControlStatus.INVALID, "r y v paralelos: trayectoria rectilínea")
    n = (ctx.minus(h[1]), h[0], Decimal(0))
    nn = norm(n)
    rv = dot(r_v, v_v)
    k = ctx.subtract(ctx.multiply(v, v), ctx.divide(mu, r))
    e_vec = scale(ctx.divide(Decimal(1), mu), sub(scale(k, r_v), scale(rv, v_v)))
    e = norm(e_vec)
    energy = ctx.subtract(ctx.divide(ctx.multiply(v, v), Decimal(2)), ctx.divide(mu, r))
    if energy == 0:
        raise ControlError(ControlStatus.UNSUPPORTED, "órbita parabólica")
    a = ctx.divide(Decimal(1), ctx.subtract(ctx.divide(Decimal(2), r), ctx.divide(ctx.multiply(v, v), mu)))
    if nn < Decimal("1E-30") * hn or e < Decimal("1E-30"):
        raise ControlError(ControlStatus.UNSUPPORTED,
                           "órbita ecuatorial o circular: nodo o perigeo no definidos")
    inc = acos(_clip1(ctx.divide(h[2], hn)))
    raan = _angle_0_2pi(ctx.divide(n[0], nn), n[1] >= 0)
    argp = _angle_0_2pi(ctx.divide(dot(n, e_vec), ctx.multiply(nn, e)), e_vec[2] >= 0)
    nu = _angle_0_2pi(ctx.divide(dot(e_vec, r_v), ctx.multiply(e, r)), rv >= 0)
    u = _angle_0_2pi(ctx.divide(dot(n, r_v), ctx.multiply(nn, r)), r_v[2] >= 0)
    p = ctx.divide(ctx.multiply(hn, hn), mu)
    vr = ctx.divide(rv, r)
    checks = (
        compare("p = a(1 - e²) = h²/mu", ctx.multiply(a, ctx.subtract(Decimal(1), ctx.multiply(e, e))), p),
        compare("r por la ecuación de la órbita",
                ctx.divide(p, ctx.add(Decimal(1), ctx.multiply(e, decimal_cos(nu)))), r),
        compare_abs("u = ω + ν (mód. 2π)",
                    decimal_cos(ctx.subtract(u, ctx.add(argp, nu))), Decimal(1), Decimal("1E-28")),
        compare("v² = v_r² + (h/r)²", ctx.multiply(v, v),
                ctx.add(ctx.multiply(vr, vr), ctx.power(ctx.divide(hn, r), 2))),
        compare("r_p = a(1 − e) = h²/(mu(1 + e))", ctx.multiply(a, ctx.subtract(Decimal(1), e)),
                ctx.divide(p, ctx.add(Decimal(1), e))),
    )
    return OrbitalElements(mu, r, v, h, n, e_vec, a, e, inc, raan, argp, nu, u, checks,
                           radial_velocity_m_s=vr)


# -- elementos desde (r, v) con casos especiales (ecuatorial / circular) -----------------

DEGENERATE_REL = Decimal("1E-30")


@dataclass(frozen=True)
class GeneralElements:
    """Elementos desde (r, v) incluidos los casos especiales (Lutze, AOE 4134, cap. 9).

    Un ángulo no definido vale ``None``: Ω y ω si n = 0 (ecuatorial); ω y ν si e = 0
    (circular). Sustitutos: ϖ (longitud del periapsis, ángulo geométrico de ``e`` desde X,
    ecuatorial no circular), u (argumento de latitud, n ≠ 0) y l (longitud verdadera,
    ángulo geométrico de ``r`` desde X, circular ecuatorial).
    """

    mu: Decimal
    r: Decimal
    v: Decimal
    energy: Decimal
    a: Decimal
    h_vec: tuple
    node_vec: tuple
    e_vec: tuple
    e: Decimal
    inclination_rad: Decimal
    equatorial: bool
    circular: bool
    raan_rad: Decimal | None
    arg_periapsis_rad: Decimal | None
    true_anomaly_rad: Decimal | None
    longitude_of_periapsis_rad: Decimal | None
    arg_latitude_rad: Decimal | None
    true_longitude_rad: Decimal | None
    checks: tuple
    hypotheses: tuple = ("dos cuerpos", "marco inercial X, Y, Z del enunciado",
                         f"n = 0 o e = 0 cuando |n|/h o e < {DEGENERATE_REL}")

    @property
    def verified(self) -> bool:
        return _verified(self.checks)

    @property
    def h(self) -> Decimal:
        return norm(self.h_vec)

    @property
    def n(self) -> Decimal:
        return norm(self.node_vec)

    @property
    def p(self) -> Decimal:
        """Semilatus rectum p = h²/μ (en las unidades de la entrada)."""
        ctx = make_context()
        return ctx.divide(ctx.multiply(self.h, self.h), self.mu)

    @property
    def retrograde(self) -> bool:
        return self.h_vec[2] < 0

    @staticmethod
    def _d(x: Decimal | None) -> Decimal | None:
        return None if x is None else _deg(x)

    @property
    def inclination_deg(self) -> Decimal:
        return _deg(self.inclination_rad)

    @property
    def raan_deg(self) -> Decimal | None:
        return self._d(self.raan_rad)

    @property
    def arg_periapsis_deg(self) -> Decimal | None:
        return self._d(self.arg_periapsis_rad)

    @property
    def true_anomaly_deg(self) -> Decimal | None:
        return self._d(self.true_anomaly_rad)

    @property
    def longitude_of_periapsis_deg(self) -> Decimal | None:
        return self._d(self.longitude_of_periapsis_rad)

    @property
    def arg_latitude_deg(self) -> Decimal | None:
        return self._d(self.arg_latitude_rad)

    @property
    def true_longitude_deg(self) -> Decimal | None:
        return self._d(self.true_longitude_rad)


def _pq(raan: Decimal, inc: Decimal, argp: Decimal) -> tuple:
    """Ejes P (periapsis) y Q del plano orbital, ec. (23) de Lutze."""
    ctx = make_context()
    co, so = decimal_cos(raan), decimal_sin(raan)
    cw, sw = decimal_cos(argp), decimal_sin(argp)
    ci, si = decimal_cos(inc), decimal_sin(inc)
    p = (ctx.subtract(ctx.multiply(co, cw), ctx.multiply(ctx.multiply(so, sw), ci)),
         ctx.add(ctx.multiply(so, cw), ctx.multiply(ctx.multiply(co, sw), ci)),
         ctx.multiply(sw, si))
    q = (ctx.subtract(ctx.minus(ctx.multiply(co, sw)), ctx.multiply(ctx.multiply(so, cw), ci)),
         ctx.add(ctx.minus(ctx.multiply(so, sw)), ctx.multiply(ctx.multiply(co, cw), ci)),
         ctx.multiply(cw, si))
    return p, q


def elements_from_state_general(r_vec: tuple, v_vec: tuple, mu: Decimal) -> GeneralElements:
    """Elementos desde (r, v) en cualquier caso no parabólico (unidades coherentes).

    Cuadrantes de Lutze: Ω por n_y, ω por e_z, ν por r·v, u por r_z, ϖ por e_y (46) y
    l por r_y (48). Comprobación: se reconstruyen r y v desde (p, e, ángulos) y se comparan
    con los datos.
    """
    r_v = _vec(r_vec, "r")
    v_v = _vec(v_vec, "v")
    mu = _pos(mu, "mu")
    ctx = make_context()
    r = norm(r_v)
    v = norm(v_v)
    if r == 0 or v == 0:
        raise ControlError(ControlStatus.INVALID, "r y v deben ser no nulos")
    h = cross(r_v, v_v)
    hn = norm(h)
    if hn == 0:
        raise ControlError(ControlStatus.INVALID, "r y v paralelos: trayectoria rectilínea")
    energy = ctx.subtract(ctx.divide(ctx.multiply(v, v), Decimal(2)), ctx.divide(mu, r))
    if energy.copy_abs() <= ctx.multiply(DEGENERATE_REL, ctx.divide(mu, r)):
        raise ControlError(ControlStatus.UNSUPPORTED,
                           "órbita parabólica (|En| ≤ 1E-30·mu/r): a y la elipse/hipérbola no definidas")
    a = ctx.minus(ctx.divide(mu, ctx.multiply(Decimal(2), energy)))
    n = (ctx.minus(h[1]), h[0], Decimal(0))
    nn = norm(n)
    rv = dot(r_v, v_v)
    k = ctx.subtract(ctx.multiply(v, v), ctx.divide(mu, r))
    e_vec = scale(ctx.divide(Decimal(1), mu), sub(scale(k, r_v), scale(rv, v_v)))
    e = norm(e_vec)
    equatorial = nn <= ctx.multiply(DEGENERATE_REL, hn)
    circular = e <= DEGENERATE_REL
    inc = acos(_clip1(ctx.divide(h[2], hn)))
    two_pi = ctx.multiply(Decimal(2), decimal_pi())
    raan = argp = nu = varpi = u = lon = None
    if not equatorial:
        raan = _angle_0_2pi(ctx.divide(n[0], nn), n[1] >= 0)
        u = _angle_0_2pi(ctx.divide(dot(n, r_v), ctx.multiply(nn, r)), r_v[2] >= 0)
    if not circular:
        nu = _angle_0_2pi(ctx.divide(dot(e_vec, r_v), ctx.multiply(e, r)), rv >= 0)
        if not equatorial:
            argp = _angle_0_2pi(ctx.divide(dot(n, e_vec), ctx.multiply(nn, e)), e_vec[2] >= 0)
        else:
            varpi = _angle_0_2pi(ctx.divide(e_vec[0], e), e_vec[1] >= 0)
    elif equatorial:
        lon = _angle_0_2pi(ctx.divide(r_v[0], r), r_v[1] >= 0)
    retro = h[2] < 0
    # Ángulos equivalentes para la reconstrucción con la ec. (23).
    if not equatorial and not circular:
        rot, anomaly = (raan, inc, argp), nu
    elif not equatorial:
        rot, anomaly = (raan, inc, Decimal(0)), u
    elif not circular:
        rot, anomaly = (Decimal(0), inc, ctx.minus(varpi) if retro else varpi), nu
    else:
        rot = (Decimal(0), inc, Decimal(0))
        anomaly = ctx.subtract(two_pi, lon) if retro else lon
    P, Q = _pq(*rot)
    p = ctx.divide(ctx.multiply(hn, hn), mu)
    cn, sn = decimal_cos(anomaly), decimal_sin(anomaly)
    rr = ctx.divide(p, ctx.add(Decimal(1), ctx.multiply(e, cn)))
    r_rec = add(scale(ctx.multiply(rr, cn), P), scale(ctx.multiply(rr, sn), Q))
    vk = decimal_sqrt(ctx.divide(mu, p))
    v_rec = add(scale(ctx.minus(ctx.multiply(vk, sn)), P),
                scale(ctx.multiply(vk, ctx.add(e if not circular else Decimal(0), cn)), Q))
    tol_r = ctx.multiply(Decimal("1E-25"), r)
    tol_v = ctx.multiply(Decimal("1E-25"), v)
    checks = tuple(
        [compare_abs(f"r[{j}] reconstruido desde los elementos", r_rec[j], r_v[j], tol_r)
         for j in range(3)]
        + [compare_abs(f"v[{j}] reconstruido desde los elementos", v_rec[j], v_v[j], tol_v)
           for j in range(3)]
        + [compare("p = a(1 − e²) = h²/mu",
                   ctx.multiply(a, ctx.subtract(Decimal(1), ctx.multiply(e, e))), p),
           compare_abs("e² = 1 + 2 h² En / mu²", ctx.multiply(e, e),
                       ctx.add(Decimal(1), ctx.divide(ctx.multiply(Decimal(2), ctx.multiply(
                           ctx.multiply(hn, hn), energy)), ctx.multiply(mu, mu))),
                       Decimal("1E-25"))])
    return GeneralElements(mu, r, v, energy, a, h, n, e_vec, e, inc, equatorial, circular,
                           raan, argp, nu, varpi, u, lon, checks)


# -- Lambert por iteración en p ----------------------------------------------------------

@dataclass(frozen=True)
class LambertSolution:
    mu_m3_s2: Decimal
    r1_vec: tuple
    r2_vec: tuple
    tof_s: Decimal
    r1_m: Decimal
    r2_m: Decimal
    delta_nu_rad: Decimal
    k_m: Decimal
    l_m: Decimal
    m_m: Decimal
    p_i_m: Decimal
    p_ii_m: Decimal | None
    p_m: Decimal
    a_m: Decimal
    f: Decimal
    g_s: Decimal
    fdot_1_s: Decimal
    gdot: Decimal
    v1_vec: tuple
    v2_vec: tuple
    checks: tuple
    hypotheses: tuple = ("dos cuerpos", "transferencia directa (prograde) de menos de una vuelta",
                         "Δν ≠ 0 y Δν ≠ 180° (plano de transferencia definido)")
    au_m: Decimal | None = None

    @property
    def verified(self) -> bool:
        return _verified(self.checks)

    def _au(self, value: Decimal, power: int = 1) -> Decimal:
        if self.au_m is None:
            raise ControlError(ControlStatus.INVALID, "sin UA fijada por el enunciado")
        return make_context().divide(value, make_context().power(self.au_m, power))

    @property
    def r1_au(self) -> Decimal:
        return self._au(self.r1_m)

    @property
    def r2_au(self) -> Decimal:
        return self._au(self.r2_m)

    @property
    def k_au2(self) -> Decimal:
        return self._au(self.k_m, 2)

    @property
    def l_au(self) -> Decimal:
        return self._au(self.l_m)

    @property
    def m_au2(self) -> Decimal:
        return self._au(self.m_m, 2)

    @property
    def p_i_au(self) -> Decimal:
        return self._au(self.p_i_m)

    @property
    def p_ii_au(self) -> Decimal:
        return self._au(self.p_ii_m)

    @property
    def p_au(self) -> Decimal:
        return self._au(self.p_m)

    @property
    def a_au(self) -> Decimal:
        return self._au(self.a_m)

    @property
    def delta_nu_deg(self) -> Decimal:
        return _deg(self.delta_nu_rad)


def _lambert_tof(p: Decimal, r1: Decimal, r2: Decimal, dnu: Decimal, k: Decimal, l: Decimal,
                 m: Decimal, mu: Decimal) -> tuple:
    ctx = make_context()
    den = ctx.add(ctx.subtract(ctx.multiply(ctx.subtract(ctx.multiply(Decimal(2), m),
                                                         ctx.multiply(l, l)), ctx.multiply(p, p)),
                               Decimal(0)),
                  ctx.subtract(ctx.multiply(ctx.multiply(Decimal(2), ctx.multiply(k, l)), p),
                               ctx.multiply(k, k)))
    a = ctx.divide(ctx.multiply(ctx.multiply(m, k), p), den)
    cdn, sdn = decimal_cos(dnu), decimal_sin(dnu)
    f = ctx.subtract(Decimal(1), ctx.multiply(ctx.divide(r2, p), ctx.subtract(Decimal(1), cdn)))
    g = ctx.divide(ctx.multiply(ctx.multiply(r1, r2), sdn), decimal_sqrt(ctx.multiply(mu, p)))
    tan_half = ctx.divide(ctx.subtract(Decimal(1), cdn), sdn)
    fdot = ctx.multiply(ctx.multiply(decimal_sqrt(ctx.divide(mu, p)), tan_half),
                        ctx.subtract(ctx.subtract(ctx.divide(ctx.subtract(Decimal(1), cdn), p),
                                                  ctx.divide(Decimal(1), r1)),
                                     ctx.divide(Decimal(1), r2)))
    if a > 0:
        cos_e = ctx.subtract(Decimal(1), ctx.multiply(ctx.divide(r1, a), ctx.subtract(Decimal(1), f)))
        sin_e = ctx.divide(ctx.multiply(ctx.minus(ctx.multiply(r1, r2)), fdot),
                           decimal_sqrt(ctx.multiply(mu, a)))
        de = decimal_atan2(sin_e, cos_e)
        if de < 0:
            de = ctx.add(de, ctx.multiply(Decimal(2), decimal_pi()))
        t = ctx.add(g, ctx.multiply(decimal_sqrt(ctx.divide(ctx.power(a, 3), mu)),
                                    ctx.subtract(de, decimal_sin(de))))
    else:
        cosh_f = ctx.add(Decimal(1), ctx.multiply(ctx.divide(r1, ctx.minus(a)),
                                                  ctx.subtract(Decimal(1), f)))
        df = ctx.ln(ctx.add(cosh_f, decimal_sqrt(ctx.subtract(ctx.multiply(cosh_f, cosh_f), Decimal(1)))))
        t = ctx.add(g, ctx.multiply(decimal_sqrt(ctx.divide(ctx.power(ctx.minus(a), 3), mu)),
                                    ctx.subtract(decimal_sinh(df), df)))
    return a, f, g, fdot, t


def lambert_p_iteration(r1_vec: tuple, r2_vec: tuple, tof_s: Decimal,
                        mu_m3_s2: Decimal) -> LambertSolution:
    """Órbita que une r1 y r2 en el tiempo t (Lambert, método de iteración en p)."""
    r1v = _vec(r1_vec, "r1")
    r2v = _vec(r2_vec, "r2")
    t_req = _pos(tof_s, "tiempo de vuelo")
    mu = _pos(mu_m3_s2, "mu")
    ctx = make_context()
    r1, r2 = norm(r1v), norm(r2v)
    if r1 == 0 or r2 == 0:
        raise ControlError(ControlStatus.INVALID, "r1 y r2 deben ser no nulos")
    pi = decimal_pi()
    dnu = acos(_clip1(ctx.divide(dot(r1v, r2v), ctx.multiply(r1, r2))))
    if cross(r1v, r2v)[2] < 0:
        dnu = ctx.subtract(ctx.multiply(Decimal(2), pi), dnu)
    if dnu < Decimal("1E-20") or ctx.abs(ctx.subtract(dnu, pi)) < Decimal("1E-20"):
        raise ControlError(ControlStatus.UNSUPPORTED, "Δν = 0° o 180°: plano no definido")
    cdn = decimal_cos(dnu)
    k = ctx.multiply(ctx.multiply(r1, r2), ctx.subtract(Decimal(1), cdn))
    l = ctx.add(r1, r2)
    m = ctx.multiply(ctx.multiply(r1, r2), ctx.add(Decimal(1), cdn))
    sq2m = decimal_sqrt(ctx.multiply(Decimal(2), m))
    p_i = ctx.divide(k, ctx.add(l, sq2m))
    p_ii = ctx.divide(k, ctx.subtract(l, sq2m))
    # Δν < π: p en (p_i, ∞); Δν > π: p en (0, p_ii). t(p) es monótona en cada intervalo.
    if dnu < pi:
        lo = ctx.multiply(p_i, ctx.add(Decimal(1), Decimal("1E-30")))
        hi = ctx.multiply(p_i, Decimal(2))
        for _ in range(200):
            if _lambert_tof(hi, r1, r2, dnu, k, l, m, mu)[4] <= t_req:
                break
            hi = ctx.multiply(hi, Decimal(2))
        else:
            raise ControlError(ControlStatus.MAX_ITERATIONS, "Lambert: no se acota p")
    else:
        lo = ctx.multiply(p_ii, Decimal("1E-12"))
        hi = ctx.multiply(p_ii, ctx.subtract(Decimal(1), Decimal("1E-30")))
    t_lo = _lambert_tof(lo, r1, r2, dnu, k, l, m, mu)[4]
    t_hi = _lambert_tof(hi, r1, r2, dnu, k, l, m, mu)[4]
    if not (min(t_lo, t_hi) <= t_req <= max(t_lo, t_hi)):
        raise ControlError(ControlStatus.UNSUPPORTED,
                           "Lambert: el tiempo pedido no tiene solución de menos de una vuelta")
    increasing = t_hi > t_lo
    for _ in range(400):
        mid = ctx.divide(ctx.add(lo, hi), Decimal(2))
        t_mid = _lambert_tof(mid, r1, r2, dnu, k, l, m, mu)[4]
        if (t_mid < t_req) == increasing:
            lo = mid
        else:
            hi = mid
        if ctx.subtract(hi, lo) <= ctx.multiply(mid, Decimal("1E-40")):
            break
    p = ctx.divide(ctx.add(lo, hi), Decimal(2))
    a, f, g, fdot, t = _lambert_tof(p, r1, r2, dnu, k, l, m, mu)
    gdot = ctx.subtract(Decimal(1), ctx.multiply(ctx.divide(r1, p), ctx.subtract(Decimal(1), cdn)))
    v1 = scale(ctx.divide(Decimal(1), g), sub(r2v, scale(f, r1v)))
    v2 = add(scale(fdot, r1v), scale(gdot, v1))
    # Segundo camino: vis-viva en cada extremo y conservación de h = r × v (vale también para
    # transferencias en el plano de referencia, donde el nodo no está definido).
    def vis_viva_a(rv: tuple, vv: tuple) -> Decimal:
        return ctx.divide(Decimal(1), ctx.subtract(ctx.divide(Decimal(2), norm(rv)),
                                                   ctx.divide(dot(vv, vv), mu)))

    h1, h2 = cross(r1v, v1), cross(r2v, v2)
    checks = (
        compare("t(p) = t pedido", t, t_req, Decimal("1E-25")),
        compare("a desde (r1, v1) por vis-viva", vis_viva_a(r1v, v1), a, Decimal("1E-25")),
        compare("a desde (r2, v2) por vis-viva", vis_viva_a(r2v, v2), a, Decimal("1E-25")),
        compare("f·ġ - ḟ·g = 1", ctx.subtract(ctx.multiply(f, gdot), ctx.multiply(fdot, g)),
                Decimal(1), Decimal("1E-25")),
        compare_abs("h = r1 × v1 = r2 × v2 (|Δh|/|h|)", ctx.divide(norm(sub(h1, h2)), norm(h1)),
                    Decimal(0), Decimal("1E-25")),
    )
    return LambertSolution(mu, r1v, r2v, t_req, r1, r2, dnu, k, l, m, p_i,
                           p_ii if p_ii > 0 else None, p, a, f, g, fdot, gdot, v1, v2, checks)


# -- salida hiperbólica desde una órbita de aparcamiento ------------------------------------

@dataclass(frozen=True)
class HyperbolicDeparture:
    v_inf_vec: tuple
    v_inf_m_s: Decimal
    v_injection_m_s: Decimal
    dv_m_s: Decimal
    zenith_asymptote_rad: Decimal
    checks: tuple
    hypotheses: tuple = ("cónicas acopladas", "inyección tangente desde aparcamiento circular",
                         "ángulo cenital: entre el vector posición heliocéntrico del planeta y V∞")

    @property
    def verified(self) -> bool:
        return _verified(self.checks)

    @property
    def zenith_asymptote_deg(self) -> Decimal:
        return _deg(self.zenith_asymptote_rad)


def hyperbolic_departure(v_sc_vec: tuple, v_planet_vec: tuple, r_planet_vec: tuple,
                         mu_planet: Decimal, r_park_m: Decimal) -> HyperbolicDeparture:
    vs = _vec(v_sc_vec, "V nave")
    vp = _vec(v_planet_vec, "V planeta")
    rp = _vec(r_planet_vec, "r planeta")
    mu = _pos(mu_planet, "mu del planeta")
    r0 = _pos(r_park_m, "radio de aparcamiento")
    ctx = make_context()
    vinf_vec = sub(vs, vp)
    vinf = norm(vinf_vec)
    v0 = decimal_sqrt(ctx.add(ctx.multiply(vinf, vinf), ctx.divide(ctx.multiply(Decimal(2), mu), r0)))
    vc = decimal_sqrt(ctx.divide(mu, r0))
    dv = ctx.subtract(v0, vc)
    zen = acos(_clip1(ctx.divide(dot(rp, vinf_vec), ctx.multiply(norm(rp), vinf))))
    energy = ctx.subtract(ctx.divide(ctx.multiply(v0, v0), Decimal(2)), ctx.divide(mu, r0))
    checks = (compare("energía en el pericentro = V∞²/2", energy,
                      ctx.divide(ctx.multiply(vinf, vinf), Decimal(2))),)
    return HyperbolicDeparture(vinf_vec, vinf, v0, dv, zen, checks)


# -- aproximación con distancia de paso (Braeunig 5.38–5.42) ---------------------------------

@dataclass(frozen=True)
class MissDistanceApproach:
    v_inf_vec: tuple
    v_inf_m_s: Decimal
    d_vec: tuple
    theta_rad: Decimal
    impact_parameter_m: Decimal
    a_m: Decimal
    e: Decimal
    checks: tuple
    hypotheses: tuple = (
        "distancia de paso d en el plano XY, perpendicular a la proyección del vector posición",
        "θ: ángulo entre d y la proyección XY de V∞ dividida por |V∞| completo (convención de la fuente)",
        "b = d·sin θ; a = -mu/V∞²; e = sqrt(1 + b²/a²)",
    )

    @property
    def verified(self) -> bool:
        return _verified(self.checks)

    @property
    def theta_deg(self) -> Decimal:
        return _deg(self.theta_rad)

    @property
    def impact_parameter_km(self) -> Decimal:
        return make_context().divide(self.impact_parameter_m, Decimal(1000))

    @property
    def a_km(self) -> Decimal:
        return make_context().divide(self.a_m, Decimal(1000))


def miss_distance_approach(v_sc_vec: tuple, v_planet_vec: tuple, r_planet_vec: tuple,
                           miss_distance_m: Decimal, mu_planet: Decimal) -> MissDistanceApproach:
    vs = _vec(v_sc_vec, "V nave")
    vp = _vec(v_planet_vec, "V planeta")
    rp = _vec(r_planet_vec, "r planeta")
    d = _dec(miss_distance_m, "distancia de paso")
    mu = _pos(mu_planet, "mu del planeta")
    ctx = make_context()
    vinf_vec = sub(vs, vp)
    vinf = norm(vinf_vec)
    rxy = decimal_sqrt(ctx.add(ctx.multiply(rp[0], rp[0]), ctx.multiply(rp[1], rp[1])))
    dx = ctx.divide(ctx.minus(ctx.multiply(d, rp[1])), rxy)
    dy = ctx.divide(ctx.multiply(d, rp[0]), rxy)
    cos_t = ctx.divide(ctx.add(ctx.multiply(dx, vinf_vec[0]), ctx.multiply(dy, vinf_vec[1])),
                       ctx.multiply(ctx.abs(d), vinf))
    theta = acos(_clip1(cos_t))
    b = ctx.multiply(d, decimal_sin(theta))
    a = ctx.divide(ctx.minus(mu), ctx.multiply(vinf, vinf))
    e = decimal_sqrt(ctx.add(Decimal(1), ctx.divide(ctx.multiply(b, b), ctx.multiply(a, a))))
    rp_ = ctx.multiply(a, ctx.subtract(Decimal(1), e))
    checks = (compare("b² = rp² + 2·mu·rp/V∞²", ctx.multiply(b, b),
                      ctx.add(ctx.multiply(rp_, rp_),
                              ctx.divide(ctx.multiply(ctx.multiply(Decimal(2), mu), rp_),
                                         ctx.multiply(vinf, vinf)))),
              compare("|d| = sqrt(dx² + dy²)", decimal_sqrt(ctx.add(ctx.multiply(dx, dx),
                                                                     ctx.multiply(dy, dy))),
                      ctx.abs(d)))
    return MissDistanceApproach(vinf_vec, vinf, (dx, dy, Decimal(0)), theta, b, a, e, checks)


# -- sobrevuelo plano no simétrico (Braeunig 5.44–5.54) ---------------------------------------

@dataclass(frozen=True)
class PlanarFlyby:
    v_inf_m_s: Decimal
    theta_in_rad: Decimal
    impact_parameter_m: Decimal
    a_m: Decimal
    e: Decimal
    turning_angle_rad: Decimal
    theta_out_rad: Decimal
    v_out_m_s: Decimal
    gamma_out_rad: Decimal
    v_out_vec: tuple
    checks: tuple
    hypotheses: tuple = (
        "sobrevuelo en el plano de la órbita del planeta", "cónicas acopladas",
        "ángulos de trayectoria desde la horizontal heliocéntrica; signo del giro = signo de d",
    )

    @property
    def verified(self) -> bool:
        return _verified(self.checks)

    @property
    def theta_in_deg(self) -> Decimal:
        return _deg(self.theta_in_rad)

    @property
    def turning_angle_deg(self) -> Decimal:
        return _deg(self.turning_angle_rad)

    @property
    def theta_out_deg(self) -> Decimal:
        return _deg(self.theta_out_rad)

    @property
    def gamma_out_deg(self) -> Decimal:
        return _deg(self.gamma_out_rad)

    @property
    def impact_parameter_km(self) -> Decimal:
        return make_context().divide(self.impact_parameter_m, Decimal(1000))

    @property
    def a_km(self) -> Decimal:
        return make_context().divide(self.a_m, Decimal(1000))


def planar_flyby(v_planet: Decimal, gamma_planet_rad: Decimal, v_sc_in: Decimal,
                 gamma_sc_in_rad: Decimal, miss_distance_m: Decimal,
                 mu_planet: Decimal) -> PlanarFlyby:
    vp = _pos(v_planet, "V planeta")
    gp = _dec(gamma_planet_rad, "ángulo del planeta")
    vs = _pos(v_sc_in, "V nave")
    gs = _dec(gamma_sc_in_rad, "ángulo de la nave")
    d = _dec(miss_distance_m, "distancia de paso")
    mu = _pos(mu_planet, "mu del planeta")
    if d == 0:
        raise ControlError(ControlStatus.INVALID, "distancia de paso nula: impacto")
    ctx = make_context()
    vpx, vpy = ctx.multiply(vp, decimal_cos(gp)), ctx.multiply(vp, decimal_sin(gp))
    vsx, vsy = ctx.multiply(vs, decimal_cos(gs)), ctx.multiply(vs, decimal_sin(gs))
    rx, ry = ctx.subtract(vsx, vpx), ctx.subtract(vsy, vpy)
    vinf = decimal_sqrt(ctx.add(ctx.multiply(rx, rx), ctx.multiply(ry, ry)))
    th_in = decimal_atan2(ry, rx)
    b = ctx.multiply(d, decimal_sin(th_in))
    a = ctx.divide(ctx.minus(mu), ctx.multiply(vinf, vinf))
    e = decimal_sqrt(ctx.add(Decimal(1), ctx.divide(ctx.multiply(b, b), ctx.multiply(a, a))))
    delta = ctx.multiply(Decimal(2), decimal_asin(ctx.divide(Decimal(1), e)))
    if d < 0:
        delta = ctx.minus(delta)
    th_out = ctx.add(th_in, delta)
    ox = ctx.add(ctx.multiply(vinf, decimal_cos(th_out)), vpx)
    oy = ctx.add(ctx.multiply(vinf, decimal_sin(th_out)), vpy)
    v_out = decimal_sqrt(ctx.add(ctx.multiply(ox, ox), ctx.multiply(oy, oy)))
    g_out = decimal_atan2(oy, ox)
    # Segundo camino: |V∞| se conserva y la energía heliocéntrica cambia en V_p·ΔV∞.
    dvx = ctx.subtract(ox, vsx)
    dvy = ctx.subtract(oy, vsy)
    dE = ctx.divide(ctx.subtract(ctx.multiply(v_out, v_out), ctx.multiply(vs, vs)), Decimal(2))
    checks = (
        compare("|V∞ salida| = |V∞ entrada|",
                decimal_sqrt(ctx.add(ctx.multiply(ctx.subtract(ox, vpx), ctx.subtract(ox, vpx)),
                                     ctx.multiply(ctx.subtract(oy, vpy), ctx.subtract(oy, vpy)))),
                vinf),
        compare("ΔE = V_p·ΔV", dE, ctx.add(ctx.multiply(vpx, dvx), ctx.multiply(vpy, dvy))),
    )
    return PlanarFlyby(vinf, th_in, b, a, e, delta, th_out, v_out, g_out, (ox, oy, Decimal(0)),
                       checks)
