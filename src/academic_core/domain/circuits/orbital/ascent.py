# SPDX-License-Identifier: MIT
"""AE ascenso por giro gravitatorio: pérdidas de gravedad y arrastre CALCULADAS (NUEVO).

Modelo plano (2D) sobre Tierra esférica sin rotación, una etapa de empuje e Isp constantes,
empuje siempre a lo largo de la velocidad (giro gravitatorio puro):

    dv/dt = T/m − D/m − g·sin γ          g = μ/r², r = R + h
    dγ/dt = −(g − v²/r)·cos γ / v        (γ: ángulo de trayectoria desde la horizontal)
    dh/dt = v·sin γ,   dθ/dt = v·cos γ / r,   m = m0 − ṁ·t,   ṁ = T/(Isp·g0)
    D = ½·ρ(h)·v²·Cd·A,  ρ de la atmósfera estándar 1976 (0–86 km); por encima de 86 km ρ = 0.

Fases: ascenso vertical hasta ``pitch_time`` y desvío instantáneo de ``kick`` grados; después
giro gravitatorio hasta el apagado. Las pérdidas se integran junto al estado:
gravedad = ∫ g·sin γ dt, arrastre = ∫ D/m dt; la de guiado es 0 por construcción (empuje
alineado con v). Integrador RK4 de paso fijo en Decimal.

Comprobaciones (segundo camino):
* ∫ T/m dt integrada contra la forma cerrada Isp·g0·ln(m0/mf) (exactitud del integrador);
* el mismo problema con paso mitad: v, h y pérdidas finales deben coincidir (convergencia).
Que ambas se cumplan dice que la integración es fiel al MODELO, no que el modelo describa un
lanzador real (sin rotación terrestre, sin guiado, sin variación de Cd con Mach).
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from academic_core.domain.circuits.control.errors import ControlError, ControlStatus
from academic_core.domain.circuits.math import decimal_cos, decimal_sin, make_context
from academic_core.domain.circuits.math.trig import decimal_pi
from academic_core.domain.circuits.orbital.rocket import standard_atmosphere
from academic_core.domain.circuits.orbital.transfers import compare

ASCENT_VERSION = "ae-ascent/1"
G0 = Decimal("9.80665")
_ATM_TOP = Decimal(86000)


def _dec(value: object, label: str) -> Decimal:
    if isinstance(value, bool) or not isinstance(value, Decimal) or not value.is_finite():
        raise ControlError(ControlStatus.INVALID, f"{label} debe ser un Decimal finito")
    return value


def _pos(value: object, label: str) -> Decimal:
    v = _dec(value, label)
    if v <= 0:
        raise ControlError(ControlStatus.INVALID, f"{label} debe ser > 0")
    return v


@dataclass(frozen=True)
class GravityTurn:
    burnout_speed_m_s: Decimal
    burnout_gamma_rad: Decimal
    burnout_altitude_m: Decimal
    downrange_m: Decimal
    ideal_dv_m_s: Decimal
    gravity_loss_m_s: Decimal
    drag_loss_m_s: Decimal
    steering_loss_m_s: Decimal
    final_mass_kg: Decimal
    steps: int
    checks: tuple
    hypotheses: tuple = ("plano, Tierra esférica sin rotación", "una etapa, T e Isp constantes",
                         "giro gravitatorio puro (empuje a lo largo de v): pérdida de guiado 0",
                         "atmósfera estándar 1976 hasta 86 km; vacío por encima",
                         "Cd y área constantes", "RK4 de paso fijo")

    @property
    def verified(self) -> bool:
        return bool(self.checks) and all(c.passed for c in self.checks)

    @property
    def burnout_gamma_deg(self) -> Decimal:
        ctx = make_context()
        return ctx.divide(ctx.multiply(self.burnout_gamma_rad, Decimal(180)), decimal_pi())

    @property
    def total_loss_m_s(self) -> Decimal:
        return self.gravity_loss_m_s + self.drag_loss_m_s + self.steering_loss_m_s


def _integrate(p: dict, dt: Decimal) -> tuple:
    ctx = make_context()
    mu, rb, thrust, mdot = p["mu"], p["rb"], p["thrust"], p["mdot"]
    cda_half = ctx.multiply(Decimal("0.5"), ctx.multiply(p["cd"], p["area"]))
    half_pi = ctx.divide(decimal_pi(), Decimal(2))

    def deriv(t, y, vertical):
        v, gam, h = y[0], y[1], y[2]
        if h < 0:
            raise ControlError(ControlStatus.INVALID, "el vehículo cae por debajo del suelo")
        m = ctx.subtract(p["m0"], ctx.multiply(mdot, t))
        r = ctx.add(rb, h)
        g = ctx.divide(mu, ctx.multiply(r, r))
        rho = standard_atmosphere(h).density_kg_m3 if h <= _ATM_TOP else Decimal(0)
        drag = ctx.multiply(ctx.multiply(cda_half, rho), ctx.multiply(v, v))
        sg, cg = (Decimal(1), Decimal(0)) if vertical else (decimal_sin(gam), decimal_cos(gam))
        a_t, a_d, a_g = ctx.divide(thrust, m), ctx.divide(drag, m), ctx.multiply(g, sg)
        dv = ctx.subtract(ctx.subtract(a_t, a_d), a_g)
        if vertical or v == 0:
            dgam = Decimal(0)
        else:
            dgam = ctx.minus(ctx.divide(ctx.multiply(ctx.subtract(g, ctx.divide(ctx.multiply(v, v), r)), cg), v))
        return (dv, dgam, ctx.multiply(v, sg), ctx.divide(ctx.multiply(v, cg), r), a_g, a_d, a_t)

    def rk4(t, y, h, vertical):
        def mix(y0, k, c):
            return tuple(ctx.add(y0[i], ctx.multiply(c, k[i])) for i in range(7))
        k1 = deriv(t, y, vertical)
        k2 = deriv(ctx.add(t, h / 2), mix(y, k1, h / 2), vertical)
        k3 = deriv(ctx.add(t, h / 2), mix(y, k2, h / 2), vertical)
        k4 = deriv(ctx.add(t, h), mix(y, k3, h), vertical)
        return tuple(ctx.add(y[i], ctx.multiply(ctx.divide(h, Decimal(6)),
                                                 ctx.add(ctx.add(k1[i], ctx.multiply(Decimal(2), k2[i])),
                                                         ctx.add(ctx.multiply(Decimal(2), k3[i]), k4[i]))))
                     for i in range(7))

    y = (Decimal(0), half_pi, Decimal(0), Decimal(0), Decimal(0), Decimal(0), Decimal(0))
    t, steps = Decimal(0), 0
    for t_end, vertical in ((p["t_pitch"], True), (p["t_burn"], False)):
        span = ctx.subtract(t_end, t)
        n = int((span / dt).to_integral_value(rounding="ROUND_CEILING")) if span > 0 else 0
        if not vertical:
            y = (y[0], ctx.subtract(half_pi, p["kick"])) + y[2:]
        for _ in range(n):
            h = ctx.divide(span, Decimal(n))
            y = rk4(t, y, h, vertical)
            t = ctx.add(t, h)
            steps += 1
        t = t_end
    return y, steps


def gravity_turn(m0_kg: Decimal, thrust_n: Decimal, isp_s: Decimal, burn_time_s: Decimal,
                 cd: Decimal, area_m2: Decimal, pitch_time_s: Decimal, kick_rad: Decimal,
                 mu_m3_s2: Decimal, body_radius_m: Decimal, dt_s: Decimal = Decimal("0.5"),
                 g0: Decimal = G0) -> GravityTurn:
    ctx = make_context()
    p = {"m0": _pos(m0_kg, "m0"), "thrust": _pos(thrust_n, "empuje"), "mu": _pos(mu_m3_s2, "mu"),
         "rb": _pos(body_radius_m, "radio del cuerpo"), "t_burn": _pos(burn_time_s, "tiempo de combustión"),
         "t_pitch": _dec(pitch_time_s, "instante del giro"), "kick": _dec(kick_rad, "desvío"),
         "cd": _dec(cd, "Cd"), "area": _dec(area_m2, "área")}
    isp, g0v, dt = _pos(isp_s, "Isp"), _pos(g0, "g0"), _pos(dt_s, "paso")
    if p["cd"] < 0 or p["area"] < 0:
        raise ControlError(ControlStatus.INVALID, "Cd y área deben ser >= 0")
    if not 0 < p["t_pitch"] < p["t_burn"]:
        raise ControlError(ControlStatus.INVALID, "0 < instante del giro < tiempo de combustión")
    if not 0 < p["kick"] < ctx.divide(decimal_pi(), Decimal(2)):
        raise ControlError(ControlStatus.INVALID, "0 < desvío < 90°")
    p["mdot"] = ctx.divide(p["thrust"], ctx.multiply(isp, g0v))
    mf = ctx.subtract(p["m0"], ctx.multiply(p["mdot"], p["t_burn"]))
    if mf <= 0:
        raise ControlError(ControlStatus.INVALID, "el propulsante se agota antes del apagado (mf <= 0)")
    g_surface = ctx.divide(p["mu"], ctx.multiply(p["rb"], p["rb"]))
    if p["thrust"] <= ctx.multiply(p["m0"], g_surface):
        raise ControlError(ControlStatus.INVALID, "T <= m0·g: el vehículo no despega")
    y, steps = _integrate(p, dt)
    y2, _ = _integrate(p, dt / 2)
    ideal = ctx.multiply(ctx.multiply(isp, g0v), ctx.ln(ctx.divide(p["m0"], mf)))
    # 1E-5: la atmósfera 1976 tiene esquinas entre capas y ρ salta a 0 en 86 km; eso baja el
    # orden efectivo de RK4, y la diferencia entre pasos ronda 1E-7–1E-5 con el paso de 0,5 s.
    tol = Decimal("1E-5")
    checks = (
        compare("∫T/m dt (RK4) = Isp·g0·ln(m0/mf)", y[6], ideal, Decimal("1E-9")),
        compare("v de apagado con paso mitad", y2[0], y[0], tol),
        compare("h de apagado con paso mitad", y2[2], y[2], tol),
        compare("pérdida de gravedad con paso mitad", y2[4], y[4], tol),
        compare("pérdida de arrastre con paso mitad", y2[5], y[5], tol) if y[5] != 0 else
        compare("sin arrastre: pérdida nula en ambos pasos", y2[5] + 1, Decimal(1)),
    )
    steering = Decimal(0)  # empuje alineado con v: por construcción
    return GravityTurn(y[0], y[1], y[2], ctx.multiply(p["rb"], y[3]), ideal, y[4], y[5],
                       steering, mf, steps, checks)
