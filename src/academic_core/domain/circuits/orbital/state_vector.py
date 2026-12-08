# SPDX-License-Identifier: MIT
"""AE vector de estado: elementos → (r, v) y propagación de (r, v) en el tiempo (NUEVO).

* ``state_from_elements``: (p o a, e, i, Ω, ω, ν) → (r, v) por el marco perifocal y la
  matriz de rotación 3-1-3 (Vallado, alg. COE2RV). Elipse e hipérbola. Para órbitas
  circulares o ecuatoriales se usan los ángulos alternativos del propio algoritmo:
  argumento de latitud u (circular inclinada), longitud del perigeo verdadera ϖ
  (elíptica ecuatorial) y longitud verdadera λ (circular ecuatorial).
* ``propagate_state``: (r0, v0, Δt) → (r, v) con variables universales y funciones de
  Stumpff (Vallado, alg. KEPLER; Curtis §3.7), válido para elipse, parábola e hipérbola.
  Newton en χ con tolerancia y presupuesto explícitos.

Segundo camino (comprobaciones internas): |r| por la ecuación de la órbita, energía,
dirección y módulo de h, y en la propagación conservación de energía y h y f·ġ − ḟ·g = 1.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from academic_core.domain.circuits.control.errors import ControlError, ControlStatus
from academic_core.domain.circuits.math import (
    decimal_cos,
    decimal_sin,
    decimal_sqrt,
    make_context,
)
from academic_core.domain.circuits.math.trig import decimal_cosh, decimal_pi, decimal_sinh
from academic_core.domain.circuits.orbital.lambert import add, cross, dot, norm, scale, sub
from academic_core.domain.circuits.orbital.transfers import compare, compare_abs

STATE_VECTOR_VERSION = "ae-state-vector/3"
_TINY = Decimal("1E-30")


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


def _vec(v: object, label: str) -> tuple:
    if not isinstance(v, (tuple, list)) or len(v) != 3:
        raise ControlError(ControlStatus.INVALID, f"{label}: se esperaba un vector de 3 componentes")
    return tuple(_dec(x, f"{label}[{k}]") for k, x in enumerate(v))


def _verified(checks: tuple) -> bool:
    return bool(checks) and all(c.passed for c in checks)


@dataclass(frozen=True)
class StateVector:
    mu_m3_s2: Decimal
    r_vec: tuple
    v_vec: tuple
    p_m: Decimal
    e: Decimal
    checks: tuple
    hypotheses: tuple = ("dos cuerpos", "marco inercial del enunciado (X hacia el punto de referencia)",
                         "rotación 3-1-3: Ω, i, ω (o los ángulos alternativos si e = 0 o i = 0)")
    r_perifocal: tuple | None = None
    v_perifocal: tuple | None = None
    units: str = "SI"      # "canonical": longitudes en DU, velocidades en DU/TU (campos *_m sin convertir)

    @property
    def verified(self) -> bool:
        return _verified(self.checks)

    def _si(self, what: str) -> None:
        if self.units != "SI":
            raise ControlError(ControlStatus.INVALID, f"{what}: resultado en unidades canónicas")

    # -- vistas en las unidades de entrada (SI o canónicas)
    @property
    def p(self) -> Decimal:
        return self.p_m

    @property
    def h(self) -> Decimal:
        return decimal_sqrt(make_context().multiply(self.mu_m3_s2, self.p_m))

    @property
    def r(self) -> Decimal:
        return norm(self.r_vec)

    @property
    def v(self) -> Decimal:
        return norm(self.v_vec)

    def r_component(self, k: int) -> Decimal:
        return self.r_vec[k]

    def v_component(self, k: int) -> Decimal:
        return self.v_vec[k]

    def r_perifocal_component(self, k: int) -> Decimal:
        return self.r_perifocal[k]

    def v_perifocal_component(self, k: int) -> Decimal:
        return self.v_perifocal[k]

    def r_perifocal_km(self, k: int) -> Decimal:
        """Componente k (0 = p̂, 1 = q̂) de r en el marco perifocal."""
        self._si("km")
        return make_context().divide(self.r_perifocal[k], Decimal(1000))

    def v_perifocal_km_s(self, k: int) -> Decimal:
        self._si("km/s")
        return make_context().divide(self.v_perifocal[k], Decimal(1000))

    @property
    def h_km2_s(self) -> Decimal:
        self._si("km²/s")
        ctx = make_context()
        return ctx.divide(decimal_sqrt(ctx.multiply(self.mu_m3_s2, self.p_m)), Decimal(1000000))

    @property
    def r_m(self) -> Decimal:
        return norm(self.r_vec)

    @property
    def v_m_s(self) -> Decimal:
        return norm(self.v_vec)

    def r_km(self, k: int) -> Decimal:
        self._si("km")
        return make_context().divide(self.r_vec[k], Decimal(1000))

    def v_km_s(self, k: int) -> Decimal:
        self._si("km/s")
        return make_context().divide(self.v_vec[k], Decimal(1000))


def state_from_elements(mu_m3_s2: Decimal, e: Decimal, inclination_rad: Decimal,
                        raan_rad: Decimal | None, arg_perigee_rad: Decimal | None,
                        true_anomaly_rad: Decimal | None, *, p_m: Decimal | None = None,
                        a_m: Decimal | None = None, h_m2_s: Decimal | None = None,
                        arg_latitude_rad: Decimal | None = None,
                        true_longitude_of_perigee_rad: Decimal | None = None,
                        true_longitude_rad: Decimal | None = None) -> StateVector:
    """(r, v) desde elementos clásicos. Da p, a o h (uno de los tres; p = h²/mu).

    Casos especiales (como COE2RV): circular inclinada → ``arg_latitude_rad`` en lugar de ω y ν
    (ω = 0, ν = u); elíptica ecuatorial → ``true_longitude_of_perigee_rad`` (Ω = 0, ω = ϖ);
    circular ecuatorial → ``true_longitude_rad`` (Ω = ω = 0, ν = λ).
    """
    mu = _pos(mu_m3_s2, "mu")
    ecc = _dec(e, "e")
    inc = _dec(inclination_rad, "i")
    ctx = make_context()
    if ecc < 0:
        raise ControlError(ControlStatus.INVALID, "e debe ser >= 0")
    if sum(x is not None for x in (p_m, a_m, h_m2_s)) != 1:
        raise ControlError(ControlStatus.INVALID, "da p, a o h (uno de los tres)")
    if p_m is not None:
        p = _pos(p_m, "p")
    elif h_m2_s is not None:
        hh = _pos(h_m2_s, "h")
        p = ctx.divide(ctx.multiply(hh, hh), mu)
    else:
        a = _dec(a_m, "a")
        if ecc == 1:
            raise ControlError(ControlStatus.INVALID, "parábola: da p, no a")
        if (ecc < 1 and a <= 0) or (ecc > 1 and a >= 0):
            raise ControlError(ControlStatus.INVALID, "a > 0 si e < 1; a < 0 si e > 1")
        p = ctx.multiply(a, ctx.subtract(Decimal(1), ctx.multiply(ecc, ecc)))
    circular = ecc < _TINY
    equatorial = inc.copy_abs() < _TINY or (inc - decimal_pi()).copy_abs() < _TINY
    if circular and equatorial:
        lam = _dec(true_longitude_rad, "longitud verdadera λ")
        omega, w, nu = Decimal(0), Decimal(0), lam
    elif circular:
        u = _dec(arg_latitude_rad, "argumento de latitud u")
        omega, w, nu = _dec(raan_rad, "Ω"), Decimal(0), u
    elif equatorial:
        wt = _dec(true_longitude_of_perigee_rad, "longitud del perigeo verdadera ϖ")
        omega, w, nu = Decimal(0), wt, _dec(true_anomaly_rad, "ν")
    else:
        omega, w, nu = _dec(raan_rad, "Ω"), _dec(arg_perigee_rad, "ω"), _dec(true_anomaly_rad, "ν")
    cn, sn = decimal_cos(nu), decimal_sin(nu)
    den = ctx.add(Decimal(1), ctx.multiply(ecc, cn))
    if den <= 0:
        raise ControlError(ControlStatus.INVALID, "ν fuera de las asíntotas de la hipérbola")
    r = ctx.divide(p, den)
    k = decimal_sqrt(ctx.divide(mu, p))
    rp = (ctx.multiply(r, cn), ctx.multiply(r, sn))
    vp = (ctx.minus(ctx.multiply(k, sn)), ctx.multiply(k, ctx.add(ecc, cn)))
    co, so = decimal_cos(omega), decimal_sin(omega)
    ci, si = decimal_cos(inc), decimal_sin(inc)
    cw, sw = decimal_cos(w), decimal_sin(w)
    # Dos primeras columnas de R3(−Ω)·R1(−i)·R3(−ω): la tercera solo multiplicaría la
    # componente z perifocal, que es 0.
    m = ((ctx.subtract(ctx.multiply(co, cw), ctx.multiply(ctx.multiply(so, sw), ci)),
          ctx.subtract(ctx.minus(ctx.multiply(co, sw)), ctx.multiply(ctx.multiply(so, cw), ci))),
         (ctx.add(ctx.multiply(so, cw), ctx.multiply(ctx.multiply(co, sw), ci)),
          ctx.add(ctx.minus(ctx.multiply(so, sw)), ctx.multiply(ctx.multiply(co, cw), ci))),
         (ctx.multiply(sw, si), ctx.multiply(cw, si)))

    def rot(x):
        return tuple(ctx.add(ctx.multiply(m[i][0], x[0]), ctx.multiply(m[i][1], x[1])) for i in range(3))

    r_vec, v_vec = rot(rp), rot(vp)
    h_vec = cross(r_vec, v_vec)
    h_dir = (ctx.multiply(so, si), ctx.minus(ctx.multiply(co, si)), ci)
    hn = decimal_sqrt(ctx.multiply(mu, p))
    checks = [
        compare("|r| = p/(1 + e cos ν)", norm(r_vec), r),
        compare("|h| = sqrt(mu p)", norm(h_vec), hn),
        compare_abs("h en la dirección (sin Ω sin i, −cos Ω sin i, cos i)",
                    norm(sub(scale(ctx.divide(Decimal(1), hn), h_vec), h_dir)), Decimal(0),
                    Decimal("1E-30")),
    ]
    if ecc != 1:
        a_val = ctx.divide(p, ctx.subtract(Decimal(1), ctx.multiply(ecc, ecc)))
        energy = ctx.subtract(ctx.divide(dot(v_vec, v_vec), Decimal(2)), ctx.divide(mu, norm(r_vec)))
        checks.append(compare("energía = −mu/(2a)", energy,
                              ctx.minus(ctx.divide(mu, ctx.multiply(Decimal(2), a_val)))))
    return StateVector(mu, r_vec, v_vec, p, ecc, tuple(checks), r_perifocal=rp, v_perifocal=vp)


# -- propagación con variables universales ------------------------------------------------

def _stumpff(z: Decimal) -> tuple:
    """C(z), S(z). Serie para |z| pequeño; formas cerradas en otro caso."""
    ctx = make_context()
    if z.copy_abs() < Decimal("0.1"):
        c = s = Decimal(0)
        term_c, term_s = Decimal(1) / 2, Decimal(1) / 6
        k = 0
        while True:
            c = ctx.add(c, term_c)
            s = ctx.add(s, term_s)
            k += 1
            term_c = ctx.divide(ctx.multiply(ctx.minus(term_c), z), Decimal((2 * k + 1) * (2 * k + 2)))
            term_s = ctx.divide(ctx.multiply(ctx.minus(term_s), z), Decimal((2 * k + 2) * (2 * k + 3)))
            if term_c.copy_abs() < Decimal("1E-60") and term_s.copy_abs() < Decimal("1E-60"):
                return c, s
    if z > 0:
        sz = decimal_sqrt(z)
        return (ctx.divide(ctx.subtract(Decimal(1), decimal_cos(sz)), z),
                ctx.divide(ctx.subtract(sz, decimal_sin(sz)), ctx.power(sz, 3)))
    sz = decimal_sqrt(ctx.minus(z))
    return (ctx.divide(ctx.subtract(decimal_cosh(sz), Decimal(1)), ctx.minus(z)),
            ctx.divide(ctx.subtract(decimal_sinh(sz), sz), ctx.power(sz, 3)))


@dataclass(frozen=True)
class PropagatedState:
    mu_m3_s2: Decimal
    r0_vec: tuple
    v0_vec: tuple
    dt_s: Decimal
    chi: Decimal
    alpha: Decimal
    f: Decimal
    g_s: Decimal
    fdot: Decimal
    gdot: Decimal
    r_vec: tuple
    v_vec: tuple
    iterations: int
    checks: tuple
    hypotheses: tuple = ("dos cuerpos", "variables universales (cualquier cónica)",
                         "Newton en χ: |Δχ| <= 1E-40·max(1, |χ|), como mucho 200 iteraciones")

    @property
    def verified(self) -> bool:
        return _verified(self.checks)

    @property
    def r_m(self) -> Decimal:
        return norm(self.r_vec)

    @property
    def v_m_s(self) -> Decimal:
        return norm(self.v_vec)

    def r_km(self, k: int) -> Decimal:
        return make_context().divide(self.r_vec[k], Decimal(1000))

    def v_km_s(self, k: int) -> Decimal:
        return make_context().divide(self.v_vec[k], Decimal(1000))

    @property
    def r_magnitude_km(self) -> Decimal:
        return make_context().divide(self.r_m, Decimal(1000))

    @property
    def v_magnitude_km_s(self) -> Decimal:
        return make_context().divide(self.v_m_s, Decimal(1000))

    @property
    def r0_km(self) -> Decimal:
        return make_context().divide(norm(self.r0_vec), Decimal(1000))

    @property
    def radial_velocity_0_km_s(self) -> Decimal:
        ctx = make_context()
        return ctx.divide(ctx.divide(dot(self.r0_vec, self.v0_vec), norm(self.r0_vec)), Decimal(1000))

    @property
    def periapsis_km(self) -> Decimal:
        """r_p = h²/(mu(1 + e)) de la cónica de (r0, v0) (e por el vector excentricidad)."""
        ctx = make_context()
        h = cross(self.r0_vec, self.v0_vec)
        r0 = norm(self.r0_vec)
        k = ctx.subtract(dot(self.v0_vec, self.v0_vec), ctx.divide(self.mu_m3_s2, r0))
        e = norm(scale(ctx.divide(Decimal(1), self.mu_m3_s2),
                       sub(scale(k, self.r0_vec), scale(dot(self.r0_vec, self.v0_vec), self.v0_vec))))
        return ctx.divide(ctx.divide(dot(h, h), ctx.multiply(self.mu_m3_s2, ctx.add(Decimal(1), e))),
                          Decimal(1000))

    @property
    def chi_sqrt_km(self) -> Decimal:
        """χ en √km (el motor trabaja en √m: χ_km = χ_m/√1000)."""
        return make_context().divide(self.chi, decimal_sqrt(Decimal(1000)))

    @property
    def alpha_1_km(self) -> Decimal:
        """α = 1/a en 1/km."""
        return make_context().multiply(self.alpha, Decimal(1000))


def propagate_state(r0_vec: tuple, v0_vec: tuple, dt_s: Decimal, mu_m3_s2: Decimal,
                    max_iter: int = 200) -> PropagatedState:
    r0v = _vec(r0_vec, "r0")
    v0v = _vec(v0_vec, "v0")
    dt = _dec(dt_s, "Δt")
    mu = _pos(mu_m3_s2, "mu")
    ctx = make_context()
    r0 = norm(r0v)
    if r0 == 0:
        raise ControlError(ControlStatus.INVALID, "r0 no puede ser nulo")
    if norm(cross(r0v, v0v)) == 0:
        raise ControlError(ControlStatus.UNSUPPORTED, "trayectoria rectilínea (h = 0)")
    v0sq = dot(v0v, v0v)
    alpha = ctx.subtract(ctx.divide(Decimal(2), r0), ctx.divide(v0sq, mu))  # 1/a
    smu = decimal_sqrt(mu)
    vr0 = ctx.divide(dot(r0v, v0v), r0)
    chi = ctx.multiply(ctx.multiply(smu, alpha.copy_abs()), dt)
    if chi == 0:
        chi = ctx.divide(ctx.multiply(smu, dt), r0)
    a1 = ctx.divide(ctx.multiply(r0, vr0), smu)
    b1 = ctx.subtract(Decimal(1), ctx.multiply(alpha, r0))
    it = 0
    for it in range(1, max_iter + 1):
        z = ctx.multiply(alpha, ctx.multiply(chi, chi))
        c, s = _stumpff(z)
        chi2 = ctx.multiply(chi, chi)
        fx = ctx.subtract(ctx.add(ctx.add(ctx.multiply(ctx.multiply(a1, chi2), c),
                                          ctx.multiply(ctx.multiply(b1, ctx.multiply(chi2, chi)), s)),
                                  ctx.multiply(r0, chi)), ctx.multiply(smu, dt))
        dfx = ctx.add(ctx.add(ctx.multiply(ctx.multiply(a1, chi),
                                           ctx.subtract(Decimal(1), ctx.multiply(z, s))),
                              ctx.multiply(ctx.multiply(b1, chi2), c)), r0)
        step = ctx.divide(fx, dfx)
        chi = ctx.subtract(chi, step)
        if step.copy_abs() <= ctx.multiply(Decimal("1E-40"), max(Decimal(1), chi.copy_abs())):
            break
    else:
        raise ControlError(ControlStatus.MAX_ITERATIONS, f"Kepler universal sin converger en {max_iter}")
    z = ctx.multiply(alpha, ctx.multiply(chi, chi))
    c, s = _stumpff(z)
    chi2 = ctx.multiply(chi, chi)
    f = ctx.subtract(Decimal(1), ctx.multiply(ctx.divide(chi2, r0), c))
    g = ctx.subtract(dt, ctx.multiply(ctx.divide(ctx.multiply(chi2, chi), smu), s))
    r_vec = add(scale(f, r0v), scale(g, v0v))
    r = norm(r_vec)
    fdot = ctx.multiply(ctx.divide(smu, ctx.multiply(r, r0)),
                        ctx.multiply(ctx.subtract(ctx.multiply(z, s), Decimal(1)), chi))
    gdot = ctx.subtract(Decimal(1), ctx.multiply(ctx.divide(chi2, r), c))
    v_vec = add(scale(fdot, r0v), scale(gdot, v0v))
    e0 = ctx.subtract(ctx.divide(v0sq, Decimal(2)), ctx.divide(mu, r0))
    e1 = ctx.subtract(ctx.divide(dot(v_vec, v_vec), Decimal(2)), ctx.divide(mu, r))
    h0, h1 = cross(r0v, v0v), cross(r_vec, v_vec)
    checks = (
        compare_abs("energía conservada (relativa)", ctx.divide(ctx.subtract(e1, e0), ctx.add(
            ctx.divide(v0sq, Decimal(2)), ctx.divide(mu, r0))), Decimal(0), Decimal("1E-30")),
        compare_abs("h = r × v conservado (|Δh|/|h|)", ctx.divide(norm(sub(h1, h0)), norm(h0)),
                    Decimal(0), Decimal("1E-30")),
        compare("f·ġ − ḟ·g = 1", ctx.subtract(ctx.multiply(f, gdot), ctx.multiply(fdot, g)), Decimal(1)),
    )
    return PropagatedState(mu, r0v, v0v, dt, chi, alpha, f, g, fdot, gdot, r_vec, v_vec, it, checks)


# -- estado tras un cambio de anomalía verdadera Δν (funciones f y g de Lagrange) ------------

@dataclass(frozen=True)
class TrueAnomalyStep:
    """(r, v) tras Δν desde (r0, v0) con f y g en forma de anomalía verdadera (Lutze cap. 10, Curtis §2.11).

    ``anomaly_0_rad``/``anomaly_rad`` son E (elipse) o F (hipérbola); en una circular, el ángulo
    de referencia (u o l) y E = ese ángulo. ``dt`` es el tiempo de vuelo de ν0 a ν0 + Δν (con signo).
    """

    mu: Decimal
    r0_vec: tuple
    v0_vec: tuple
    delta_nu_rad: Decimal
    h: Decimal
    energy: Decimal
    a: Decimal
    e: Decimal
    nu0_rad: Decimal | None
    nu_rad: Decimal | None
    r: Decimal
    f: Decimal
    g: Decimal
    fdot: Decimal
    gdot: Decimal
    r_vec: tuple
    v_vec: tuple
    anomaly_0_rad: Decimal
    anomaly_rad: Decimal
    dt: Decimal
    checks: tuple
    hypotheses: tuple = ("dos cuerpos", "elipse o hipérbola (parábola no soportada)",
                         "0 < |Δν| < 360°; en la hipérbola ν queda entre las asíntotas")

    @property
    def verified(self) -> bool:
        return _verified(self.checks)

    @property
    def v(self) -> Decimal:
        return norm(self.v_vec)

    @property
    def h_vec(self) -> tuple:
        """h = r0 × v0."""
        return cross(self.r0_vec, self.v0_vec)

    @property
    def flight_path_0_rad(self) -> Decimal:
        from academic_core.domain.circuits.math import decimal_atan2
        ctx = make_context()
        r0 = norm(self.r0_vec)
        vr = ctx.divide(dot(self.r0_vec, self.v0_vec), r0)
        return decimal_atan2(vr, ctx.divide(self.h, r0))

    @property
    def nu_deg(self) -> Decimal | None:
        if self.nu_rad is None:
            return None
        return make_context().divide(make_context().multiply(self.nu_rad, Decimal(180)), decimal_pi())

    @property
    def nu0_deg(self) -> Decimal | None:
        if self.nu0_rad is None:
            return None
        return make_context().divide(make_context().multiply(self.nu0_rad, Decimal(180)), decimal_pi())


def state_after_true_anomaly_change(r0_vec: tuple, v0_vec: tuple, delta_nu_rad: Decimal,
                                    mu: Decimal) -> TrueAnomalyStep:
    """(r, v) tras Δν. ḟ por la forma sin singularidad (μ/h)[(v_r0/h)(1 − cos Δν) − sen Δν / r0].

    Comprobaciones: f·ġ − ḟ·g = 1; conservación de h (3 componentes) y de la energía;
    |r| por la ecuación de la órbita con (p, e, ν); f y g por la forma de anomalía excéntrica o
    hiperbólica con el tiempo de Kepler (segundo camino independiente de la forma en Δν).
    """
    from academic_core.domain.circuits.orbital import orbit_state as OS
    from academic_core.domain.circuits.orbital.lambert import elements_from_state_general

    r0v = _vec(r0_vec, "r0")
    v0v = _vec(v0_vec, "v0")
    mu = _pos(mu, "mu")
    dnu = _dec(delta_nu_rad, "Δν")
    ctx = make_context()
    two_pi = ctx.multiply(Decimal(2), decimal_pi())
    if dnu.copy_abs() <= Decimal("1E-40") or dnu.copy_abs() >= ctx.subtract(two_pi, Decimal("1E-40")):
        raise ControlError(ControlStatus.INVALID, "Δν debe cumplir 0 < |Δν| < 360°")
    el = elements_from_state_general(r0v, v0v, mu)
    if not el.verified:
        raise ControlError(ControlStatus.INCONSISTENT, "elementos de (r0, v0) no verificados")
    r0 = el.r
    h = el.h
    hh = ctx.multiply(h, h)
    vr0 = ctx.divide(dot(r0v, v0v), r0)
    c, s = decimal_cos(dnu), decimal_sin(dnu)
    one_c = ctx.subtract(Decimal(1), c)
    den = ctx.subtract(ctx.add(Decimal(1), ctx.multiply(ctx.subtract(ctx.divide(hh, ctx.multiply(mu, r0)),
                                                                     Decimal(1)), c)),
                       ctx.multiply(ctx.divide(ctx.multiply(h, vr0), mu), s))
    if den <= 0:
        raise ControlError(ControlStatus.INVALID, "ν0 + Δν fuera de las asíntotas de la hipérbola")
    r = ctx.divide(ctx.divide(hh, mu), den)
    f = ctx.subtract(Decimal(1), ctx.multiply(ctx.divide(ctx.multiply(mu, r), hh), one_c))
    g = ctx.divide(ctx.multiply(ctx.multiply(r, r0), s), h)
    fdot = ctx.multiply(ctx.divide(mu, h),
                        ctx.subtract(ctx.multiply(ctx.divide(vr0, h), one_c), ctx.divide(s, r0)))
    gdot = ctx.subtract(Decimal(1), ctx.multiply(ctx.divide(ctx.multiply(mu, r0), hh), one_c))
    r_vec = add(scale(f, r0v), scale(g, v0v))
    v_vec = add(scale(fdot, r0v), scale(gdot, v0v))
    # Tiempo de vuelo y anomalía E/F (Kepler, otro módulo).
    a, e = el.a, el.e
    if el.circular:
        ref = el.arg_latitude_rad if el.arg_latitude_rad is not None else el.true_longitude_rad
        x0, x1 = ref, ctx.add(ref, dnu)
        dt = ctx.multiply(dnu, decimal_sqrt(ctx.divide(ctx.power(a, 3), mu)))
        dx = dnu
        nu0 = nu1 = None
    else:
        nu0 = el.true_anomaly_rad
        nu1 = ctx.add(nu0, dnu)
        if a > 0:
            fwd = dnu > 0
            kt = OS.time_between_true_anomalies(a, e, nu0 if fwd else nu1, nu1 if fwd else nu0, mu)
            dmean = ctx.multiply(kt.mean_motion_rad_s, kt.dt_s)
            de = ctx.add(dmean, ctx.multiply(e, ctx.subtract(decimal_sin(kt.eccentric_rad),
                                                             decimal_sin(kt.eccentric_0_rad))))
            x0, x1 = (kt.eccentric_0_rad, kt.eccentric_rad) if fwd else (kt.eccentric_rad, kt.eccentric_0_rad)
            dx = de if fwd else ctx.minus(de)
            dt = kt.dt_s if fwd else ctx.minus(kt.dt_s)
        else:
            def sym(x):
                x = ctx.remainder(x, two_pi)
                return ctx.subtract(x, two_pi) if x > decimal_pi() else (
                    ctx.add(x, two_pi) if x < ctx.minus(decimal_pi()) else x)
            ht = OS.hyperbolic_time(a, e, sym(nu0), sym(nu1), mu)
            x0, x1, dt = ht.f0, ht.f1, ht.dt_s
            dx = ctx.subtract(x1, x0)
        nu1 = ctx.remainder(nu1, two_pi)
        nu1 = ctx.add(nu1, two_pi) if nu1 < 0 else nu1
    # Segundo camino: f y g por anomalía excéntrica / hiperbólica.
    if a > 0:
        sq = decimal_sqrt(ctx.divide(ctx.power(a, 3), mu))
        f2 = ctx.subtract(Decimal(1), ctx.multiply(ctx.divide(a, r0), ctx.subtract(Decimal(1), decimal_cos(dx))))
        g2 = ctx.subtract(dt, ctx.multiply(sq, ctx.subtract(dx, decimal_sin(dx))))
    else:
        am = ctx.minus(a)
        sq = decimal_sqrt(ctx.divide(ctx.power(am, 3), mu))
        f2 = ctx.add(Decimal(1), ctx.multiply(ctx.divide(am, r0), ctx.subtract(Decimal(1), decimal_cosh(dx))))
        g2 = ctx.subtract(dt, ctx.multiply(sq, ctx.subtract(decimal_sinh(dx), dx)))
    hv = cross(r_vec, v_vec)
    vv = norm(v_vec)
    en1 = ctx.subtract(ctx.divide(ctx.multiply(vv, vv), Decimal(2)), ctx.divide(mu, norm(r_vec)))
    p = ctx.divide(hh, mu)
    r_orbit = (ctx.divide(p, ctx.add(Decimal(1), ctx.multiply(e, decimal_cos(nu1))))
               if nu1 is not None else a)
    scale_h = ctx.multiply(Decimal("1E-25"), h)
    checks = tuple(
        [compare_abs("f·ġ − ḟ·g = 1", ctx.subtract(ctx.multiply(f, gdot), ctx.multiply(fdot, g)),
                     Decimal(1), Decimal("1E-25")),
         compare("|r| = |f r0 + g v0|", norm(r_vec), r),
         compare("|r| por la ecuación de la órbita", r, r_orbit),
         compare_abs("energía conservada", en1, el.energy,
                     ctx.multiply(Decimal("1E-25"), ctx.divide(mu, r0))),
         compare_abs("f por anomalía excéntrica/hiperbólica", f2, f, Decimal("1E-20")),
         compare_abs("g por anomalía excéntrica/hiperbólica y Kepler", g2, g,
                     ctx.multiply(Decimal("1E-20"), ctx.add(sq, g.copy_abs())))]
        + [compare_abs(f"h[{j}] conservado", hv[j], el.h_vec[j], scale_h) for j in range(3)])
    return TrueAnomalyStep(mu, r0v, v0v, dnu, h, el.energy, a, e, nu0, nu1, r, f, g, fdot, gdot,
                           r_vec, v_vec, x0, x1, dt, checks)
