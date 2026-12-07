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

STATE_VECTOR_VERSION = "ae-state-vector/1"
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


def state_from_elements(mu_m3_s2: Decimal, e: Decimal, inclination_rad: Decimal,
                        raan_rad: Decimal | None, arg_perigee_rad: Decimal | None,
                        true_anomaly_rad: Decimal | None, *, p_m: Decimal | None = None,
                        a_m: Decimal | None = None, arg_latitude_rad: Decimal | None = None,
                        true_longitude_of_perigee_rad: Decimal | None = None,
                        true_longitude_rad: Decimal | None = None) -> StateVector:
    """(r, v) desde elementos clásicos. Da p o a (uno de los dos).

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
    if (p_m is None) == (a_m is None):
        raise ControlError(ControlStatus.INVALID, "da p o a (uno de los dos)")
    if p_m is not None:
        p = _pos(p_m, "p")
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
    return StateVector(mu, r_vec, v_vec, p, ecc, tuple(checks))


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
