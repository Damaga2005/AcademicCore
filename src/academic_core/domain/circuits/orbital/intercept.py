# SPDX-License-Identifier: MIT
"""AE intercepción a tiempo fijo: propagación del blanco + Lambert en forma de Lagrange (NUEVO).

Datos: el estado del interceptor (r1, v1) y el del blanco (r_t, v_t) en t1, y el tiempo de vuelo Δt. El motor:
1. propaga el blanco Δt con variables universales (``state_vector.propagate_state``) y obtiene r2 = r_t(t1 + Δt);
2. calcula la geometría: r1, r2, la cuerda c = |r2 − r1| y el semiperímetro s = (r1 + r2 + c)/2;
3. calcula el tiempo parabólico t_p = (1/3)·sqrt(2/μ)·(s^{3/2} ∓ (s − c)^{3/2}) (− si Δν < π, + si Δν > π) y la
   elipse de energía mínima a_m = s/2 con su tiempo t_m = sqrt(s³/(8μ))·(π − β_m + sin β_m);
4. resuelve Lambert con ``lambert.lambert_p_iteration`` (iteración en p, otro método) y toma a de ahí;
5. calcula los ángulos de Lagrange sin(α/2) = sqrt(s/(2a)), sin(β/2) = sqrt((s − c)/(2a)), con α → 2π − α si
   Δt > t_m y β → −β si Δν > π;
6. calcula A = sqrt(μ/(4a))·cot(α/2), B = sqrt(μ/(4a))·cot(β/2), los unitarios u1 = r1/|r1|, u2 = r2/|r2|,
   u_c = (r2 − r1)/c y las velocidades v(t1) = (B + A)u_c + (B − A)u1, v(t2) = (B + A)u_c − (B − A)u2;
7. da Δv = v(t1) − v1 y |Δv|.

Comprobaciones independientes: la ecuación de tiempo de Lagrange en a reproduce Δt; v(t1) y v(t2) de Lagrange
coinciden con las de la iteración en p (f y g de otro código); el blanco propagado conserva energía y h.

Fuera de dominio (UNSUPPORTED, sin resultado): transferencia hiperbólica o parabólica (Δt ≤ t_p, a ≤ 0), más de
una vuelta, Δν = 0° o 180° (lo rechaza Lambert).
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from academic_core.domain.circuits.control.errors import ControlError, ControlStatus
from academic_core.domain.circuits.math import decimal_sin, decimal_sqrt, make_context
from academic_core.domain.circuits.math.trig import decimal_cot, decimal_pi
from academic_core.domain.circuits.orbital import lambert as LB
from academic_core.domain.circuits.orbital import state_vector as SV
from academic_core.domain.circuits.orbital.transfers import asin, compare

INTERCEPT_VERSION = "ae-intercept/1"


def _vec(v: object, label: str) -> tuple:
    if not isinstance(v, tuple) or len(v) != 3:
        raise ControlError(ControlStatus.INVALID, f"{label}: se esperaban 3 componentes Decimal")
    for x in v:
        if isinstance(x, bool) or not isinstance(x, Decimal) or not x.is_finite():
            raise ControlError(ControlStatus.INVALID, f"{label}: componentes Decimal finitas")
    return v


def _k(x: Decimal) -> Decimal:
    return make_context().divide(x, Decimal(1000))


def _min(x: Decimal) -> Decimal:
    return make_context().divide(x, Decimal(60))


def _lagrange_time(a: Decimal, s: Decimal, c: Decimal, mu: Decimal, long_way: bool,
                   upper_alpha: bool) -> Decimal:
    """Δt(a) = sqrt(a³/μ)·(α − β − (sin α − sin β)) en la rama dada (elipse, menos de una vuelta)."""
    ctx = make_context()
    two = Decimal(2)
    alpha = ctx.multiply(two, asin(decimal_sqrt(ctx.divide(s, ctx.multiply(two, a)))))
    beta = ctx.multiply(two, asin(decimal_sqrt(ctx.divide(ctx.subtract(s, c), ctx.multiply(two, a)))))
    if upper_alpha:
        alpha = ctx.subtract(ctx.multiply(two, decimal_pi()), alpha)
    if long_way:
        beta = -beta
    k = decimal_sqrt(ctx.divide(ctx.multiply(ctx.multiply(a, a), a), mu))
    return ctx.multiply(k, ctx.subtract(ctx.subtract(alpha, beta),
                                        ctx.subtract(decimal_sin(alpha), decimal_sin(beta))))


@dataclass(frozen=True)
class Interception:
    mu_m3_s2: Decimal
    tof_s: Decimal
    r1_vec: tuple            # interceptor en t1
    v1_vec: tuple
    target: SV.PropagatedState
    lambert: LB.LambertSolution
    r1_m: Decimal
    r2_m: Decimal
    c_m: Decimal
    s_m: Decimal
    long_way: bool           # Δν > π
    upper_alpha: bool        # Δt > t_m
    t_parabolic_s: Decimal
    a_min_m: Decimal
    t_min_energy_s: Decimal
    a_m: Decimal
    alpha_rad: Decimal
    beta_rad: Decimal
    A_m_s: Decimal
    B_m_s: Decimal
    u1: tuple
    u2: tuple
    uc: tuple
    v_transfer_1: tuple      # Lagrange, en t1
    v_transfer_2: tuple      # Lagrange, en t2
    dv_vec: tuple
    dv_m_s: Decimal
    checks: tuple
    hypotheses: tuple = ("dos cuerpos", "transferencia elíptica de menos de una vuelta",
                         "Δν medido en el sentido directo (Lambert: z de r1 × r2 < 0 → Δν > 180°)",
                         "impulso instantáneo en t1")

    @property
    def verified(self) -> bool:
        return bool(self.checks) and all(c.passed for c in self.checks)

    # Vistas en km, km/s y minutos (las del enunciado).
    def target_r_km(self, k: int) -> Decimal:
        return _k(self.target.r_vec[k])

    @property
    def r1_km(self) -> Decimal:
        return _k(self.r1_m)

    @property
    def r2_km(self) -> Decimal:
        return _k(self.r2_m)

    @property
    def c_km(self) -> Decimal:
        return _k(self.c_m)

    @property
    def s_km(self) -> Decimal:
        return _k(self.s_m)

    @property
    def t_parabolic_min(self) -> Decimal:
        return _min(self.t_parabolic_s)

    @property
    def a_min_km(self) -> Decimal:
        return _k(self.a_min_m)

    @property
    def t_min_energy_min(self) -> Decimal:
        return _min(self.t_min_energy_s)

    @property
    def a_km(self) -> Decimal:
        return _k(self.a_m)

    @property
    def A_km_s(self) -> Decimal:
        return _k(self.A_m_s)

    @property
    def B_km_s(self) -> Decimal:
        return _k(self.B_m_s)

    def v_transfer_1_km_s(self, k: int) -> Decimal:
        return _k(self.v_transfer_1[k])

    def v_transfer_2_km_s(self, k: int) -> Decimal:
        return _k(self.v_transfer_2[k])

    def dv_km_s(self, k: int) -> Decimal:
        return _k(self.dv_vec[k])

    @property
    def dv_total_km_s(self) -> Decimal:
        return _k(self.dv_m_s)

    def time_of_flight_min(self, a_km: Decimal) -> Decimal:
        """Ecuación de tiempo de Lagrange en otro a (≥ a_m), en la misma rama de la solución."""
        if isinstance(a_km, bool) or not isinstance(a_km, Decimal) or not a_km.is_finite():
            raise ControlError(ControlStatus.INVALID, "a debe ser un Decimal finito")
        a = make_context().multiply(a_km, Decimal(1000))
        if a < self.a_min_m:
            raise ControlError(ControlStatus.INVALID, "a por debajo de a_m = s/2: no hay elipse")
        return _min(_lagrange_time(a, self.s_m, self.c_m, self.mu_m3_s2, self.long_way, self.upper_alpha))


def interception(r1_vec: tuple, v1_vec: tuple, rt_vec: tuple, vt_vec: tuple, tof_s: Decimal,
                 mu_m3_s2: Decimal) -> Interception:
    r1v, v1v = _vec(r1_vec, "r1"), _vec(v1_vec, "v1")
    rtv, vtv = _vec(rt_vec, "r blanco"), _vec(vt_vec, "v blanco")
    for x, label in ((tof_s, "tiempo de vuelo"), (mu_m3_s2, "mu")):
        if isinstance(x, bool) or not isinstance(x, Decimal) or not x.is_finite() or x <= 0:
            raise ControlError(ControlStatus.INVALID, f"{label} debe ser un Decimal finito > 0")
    ctx = make_context()
    two = Decimal(2)
    mu, tof = mu_m3_s2, tof_s
    target = SV.propagate_state(rtv, vtv, tof, mu)
    r2v = target.r_vec
    r1, r2 = LB.norm(r1v), LB.norm(r2v)
    if r1 == 0:
        raise ControlError(ControlStatus.INVALID, "r1 no puede ser nulo")
    chord = LB.sub(r2v, r1v)
    c = LB.norm(chord)
    s = ctx.divide(ctx.add(ctx.add(r1, r2), c), two)
    sol = LB.lambert_p_iteration(r1v, r2v, tof, mu)  # rechaza Δν = 0°/180° y el tiempo sin solución
    long_way = sol.delta_nu_rad > decimal_pi()
    s32 = ctx.multiply(s, decimal_sqrt(s))
    sc = ctx.subtract(s, c)
    sc32 = ctx.multiply(sc, decimal_sqrt(sc))
    tp = ctx.multiply(ctx.divide(decimal_sqrt(ctx.divide(two, mu)), Decimal(3)),
                      ctx.add(s32, sc32) if long_way else ctx.subtract(s32, sc32))
    if tof <= tp or sol.a_m <= 0:
        raise ControlError(ControlStatus.UNSUPPORTED,
                           "transferencia hiperbólica o parabólica: la forma elíptica de Lagrange no se aplica")
    a_min = ctx.divide(s, two)
    beta_m = ctx.multiply(two, asin(decimal_sqrt(ctx.divide(sc, s))))
    if long_way:
        beta_m = -beta_m
    pi = decimal_pi()
    t_m = ctx.multiply(decimal_sqrt(ctx.divide(ctx.multiply(ctx.multiply(s, s), s), ctx.multiply(Decimal(8), mu))),
                       ctx.add(ctx.subtract(pi, beta_m), decimal_sin(beta_m)))
    upper = tof > t_m
    a = sol.a_m
    alpha = ctx.multiply(two, asin(decimal_sqrt(ctx.divide(s, ctx.multiply(two, a)))))
    beta = ctx.multiply(two, asin(decimal_sqrt(ctx.divide(sc, ctx.multiply(two, a)))))
    if upper:
        alpha = ctx.subtract(ctx.multiply(two, pi), alpha)
    if long_way:
        beta = -beta
    q = decimal_sqrt(ctx.divide(mu, ctx.multiply(Decimal(4), a)))
    A = ctx.multiply(q, decimal_cot(ctx.divide(alpha, two)))
    B = ctx.multiply(q, decimal_cot(ctx.divide(beta, two)))
    u1 = LB.scale(ctx.divide(Decimal(1), r1), r1v)
    u2 = LB.scale(ctx.divide(Decimal(1), r2), r2v)
    uc = LB.scale(ctx.divide(Decimal(1), c), chord)
    bpa, bma = ctx.add(B, A), ctx.subtract(B, A)
    vt1 = LB.add(LB.scale(bpa, uc), LB.scale(bma, u1))
    vt2 = LB.sub(LB.scale(bpa, uc), LB.scale(bma, u2))
    dv = LB.sub(vt1, v1v)
    vref = LB.norm(sol.v1_vec)
    checks = (
        compare("Δt de Lagrange en a = Δt pedido", _lagrange_time(a, s, c, mu, long_way, upper), tof,
                Decimal("1E-20")),
        compare("|v(t1) Lagrange − v(t1) iteración en p| / |v1|",
                ctx.add(Decimal(1), ctx.divide(LB.norm(LB.sub(vt1, sol.v1_vec)), vref)), Decimal(1),
                Decimal("1E-20")),
        compare("|v(t2) Lagrange − v(t2) iteración en p| / |v2|",
                ctx.add(Decimal(1), ctx.divide(LB.norm(LB.sub(vt2, sol.v2_vec)), LB.norm(sol.v2_vec))),
                Decimal(1), Decimal("1E-20")),
    ) + tuple(target.checks) + tuple(sol.checks)
    return Interception(mu_m3_s2=mu, tof_s=tof, r1_vec=r1v, v1_vec=v1v, target=target, lambert=sol,
                        r1_m=r1, r2_m=r2, c_m=c, s_m=s, long_way=long_way, upper_alpha=upper,
                        t_parabolic_s=tp, a_min_m=a_min, t_min_energy_s=t_m, a_m=a, alpha_rad=alpha,
                        beta_rad=beta, A_m_s=A, B_m_s=B, u1=u1, u2=u2, uc=uc, v_transfer_1=vt1,
                        v_transfer_2=vt2, dv_vec=dv, dv_m_s=LB.norm(dv), checks=checks)
