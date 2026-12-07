# SPDX-License-Identifier: MIT
"""AE ascenso por giro gravitatorio: pérdidas de gravedad, arrastre y guiado CALCULADAS.

Modelo plano en coordenadas cartesianas inerciales (x, y) con el centro del cuerpo en el origen:

    a = (T/m)·û − (D/m)·v̂_rel − μ·r/r³,   v_rel = v − ω×r,   D = ½·ρ(h)·|v_rel|²·Cd·A
    m = m_inicio_etapa − ṁ·(t − t_inicio_etapa),   ṁ = T/(Isp·g0)

* Empuje û: vertical (radial) hasta ``pitch_time``; en ese instante v_rel gira ``kick`` hacia
  el este conservando su módulo; después û = v̂_rel (giro gravitatorio respecto del aire).
* Rotación: la atmósfera y el sitio giran con ω_ef = ω·cos φ alrededor de la normal al plano
  (lanzamiento hacia el este). Exacto en el ecuador; en otra latitud ignora la componente del
  giro contenida en el plano. Con ω = 0 se recupera el modelo sin rotación.
* Etapas en serie: cada una con (T, Isp, propulsante, masa seca); al agotarse se suelta su masa
  seca y empieza la siguiente sin pausa. ρ: atmósfera estándar 1976 hasta 86 km, su parte superior (difusión) hasta 1000 km y vacío
  encima.

Pérdidas (proyectando la aceleración sobre la velocidad inercial v̂):
gravedad = ∫ g·(r̂·v̂) dt, arrastre = ∫ (D/m)·(v̂_rel·v̂) dt, guiado = ∫ (T/m)·(1 − û·v̂) dt;
de modo que |v_f| − |v_0| = Δv_ideal − gravedad − arrastre − guiado + salto del desvío. Con
rotación el guiado no es 0 (el empuje sigue al aire, no a v inercial) y el desvío instantáneo
(idealización) cambia |v| inercial: ese salto se informa aparte (``kick_jump_m_s``).

Comprobaciones (segundo camino): ∫T/m dt contra Σ Isp·g0·ln(m0/mf) de cada etapa; la identidad
de velocidades de arriba (el estado se integra en cartesianas y las pérdidas por separado); y el
mismo problema con paso mitad (convergencia). Fiel al MODELO; no a un lanzador real.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from academic_core.domain.circuits.control.errors import ControlError, ControlStatus
from academic_core.domain.circuits.math import (
    decimal_atan2,
    decimal_cos,
    decimal_sin,
    decimal_sqrt,
    make_context,
)
from academic_core.domain.circuits.math.trig import decimal_pi
from academic_core.domain.circuits.orbital.rocket import standard_atmosphere
from academic_core.domain.circuits.orbital.us76_upper import upper_atmosphere
from academic_core.domain.circuits.orbital.transfers import compare, compare_abs

ASCENT_VERSION = "ae-ascent/3"
G0 = Decimal("9.80665")
_ATM_TOP = Decimal(86000)
_UPPER_TOP = Decimal(1000000)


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
class AscentStage:
    """Una etapa: empuje (N), Isp (s), masa de propulsante y masa seca (kg)."""

    thrust_n: Decimal
    isp_s: Decimal
    propellant_kg: Decimal
    dry_kg: Decimal


@dataclass(frozen=True)
class LinearTangentGuidance:
    """Guiado programado de tangente lineal desde el inicio de la etapa ``from_stage`` (≥ 2) hasta
    el apagado final: tan φ(t) varía linealmente entre tan φ₀ y tan φ₁, con φ el ángulo del empuje
    sobre la horizontal local (hacia el avance). Es un programa fijo, no un guiado en lazo cerrado."""

    from_stage: int
    pitch_start_rad: Decimal
    pitch_end_rad: Decimal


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
    initial_speed_m_s: Decimal = Decimal(0)
    relative_speed_m_s: Decimal = Decimal(0)
    stage_count: int = 1
    kick_jump_m_s: Decimal = Decimal(0)
    hypotheses: tuple = ("plano, Tierra esférica; rotación con ω·cos φ (exacta en el ecuador)",
                         "etapas en serie, T e Isp constantes, sin pausas",
                         "giro gravitatorio respecto del aire tras un desvío instantáneo",
                         "atmósfera estándar 1976 hasta 1000 km (difusión por encima de 86 km); vacío por encima",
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
    mu, rb, w = p["mu"], p["rb"], p["omega"]
    cda_half = ctx.multiply(Decimal("0.5"), ctx.multiply(p["cd"], p["area"]))

    def unit(x, y):
        n = decimal_sqrt(ctx.add(ctx.multiply(x, x), ctx.multiply(y, y)))
        return (ctx.divide(x, n), ctx.divide(y, n), n) if n != 0 else (Decimal(0), Decimal(0), n)

    def deriv(t, s, seg):
        x, y, vx, vy = s[0], s[1], s[2], s[3]
        rx, ry, r = unit(x, y)
        h = ctx.subtract(r, rb)
        if h < 0:
            raise ControlError(ControlStatus.INVALID, "el vehículo cae por debajo del suelo")
        m = ctx.subtract(seg["m0"], ctx.multiply(seg["mdot"], ctx.subtract(t, seg["t0"])))
        wx, wy = ctx.add(vx, ctx.multiply(w, y)), ctx.subtract(vy, ctx.multiply(w, x))  # v_rel
        qx, qy, vrel = unit(wx, wy)
        if seg["vertical"]:
            ux, uy = rx, ry
        elif "tan0" in seg:
            frac = ctx.divide(ctx.subtract(t, seg["ts"]), seg["span"])
            tn = ctx.add(seg["tan0"], ctx.multiply(ctx.subtract(seg["tan1"], seg["tan0"]), frac))
            cphi = ctx.divide(Decimal(1), decimal_sqrt(ctx.add(Decimal(1), ctx.multiply(tn, tn))))
            sphi = ctx.multiply(tn, cphi)
            # horizontal local hacia el avance (+θ): (−r_y, r_x)
            ux = ctx.subtract(ctx.multiply(sphi, rx), ctx.multiply(cphi, ry))
            uy = ctx.add(ctx.multiply(sphi, ry), ctx.multiply(cphi, rx))
        else:
            ux, uy = qx, qy
        if h <= _ATM_TOP:
            rho = standard_atmosphere(h).density_kg_m3
        elif h <= _UPPER_TOP:
            rho = upper_atmosphere(h).density_kg_m3
        else:
            rho = Decimal(0)
        d_m = ctx.divide(ctx.multiply(ctx.multiply(cda_half, rho), ctx.multiply(vrel, vrel)), m)
        t_m = ctx.divide(seg["thrust"], m)
        g = ctx.divide(mu, ctx.multiply(r, r))
        ax = ctx.subtract(ctx.subtract(ctx.multiply(t_m, ux), ctx.multiply(d_m, qx)), ctx.multiply(g, rx))
        ay = ctx.subtract(ctx.subtract(ctx.multiply(t_m, uy), ctx.multiply(d_m, qy)), ctx.multiply(g, ry))
        ex, ey, v = unit(vx, vy)
        if v == 0:
            ex, ey = ux, uy
        dot_uv = ctx.add(ctx.multiply(ux, ex), ctx.multiply(uy, ey))
        return (vx, vy, ax, ay,
                ctx.multiply(g, ctx.add(ctx.multiply(rx, ex), ctx.multiply(ry, ey))),
                ctx.multiply(d_m, ctx.add(ctx.multiply(qx, ex), ctx.multiply(qy, ey))),
                ctx.multiply(t_m, ctx.subtract(Decimal(1), dot_uv)),
                t_m)

    def rk4(t, s, hh, seg):
        def mix(k, c):
            return tuple(ctx.add(s[i], ctx.multiply(c, k[i])) for i in range(8))
        half = hh / 2
        k1 = deriv(t, s, seg)
        k2 = deriv(ctx.add(t, half), mix(k1, half), seg)
        k3 = deriv(ctx.add(t, half), mix(k2, half), seg)
        k4 = deriv(ctx.add(t, hh), mix(k3, hh), seg)
        sixth = ctx.divide(hh, Decimal(6))
        return tuple(ctx.add(s[i], ctx.multiply(sixth, ctx.add(ctx.add(k1[i], ctx.multiply(Decimal(2), k2[i])),
                                                                 ctx.add(ctx.multiply(Decimal(2), k3[i]), k4[i]))))
                     for i in range(8))

    # Estado: x, y, vx, vy, ∫gravedad, ∫arrastre, ∫guiado, ∫T/m. Sitio en (R, 0), velocidad ω×r.
    s = (rb, Decimal(0), Decimal(0), ctx.multiply(w, rb), Decimal(0), Decimal(0), Decimal(0), Decimal(0))
    t, steps, kick_jump = Decimal(0), 0, Decimal(0)
    for seg in p["segments"]:
        if seg.get("kick"):
            wx, wy = ctx.add(s[2], ctx.multiply(w, s[1])), ctx.subtract(s[3], ctx.multiply(w, s[0]))
            ck, sk = decimal_cos(p["kick"]), decimal_sin(p["kick"])
            # gira v_rel +kick: de la vertical (+x en el sitio) hacia el este (+y, avance +θ)
            nx = ctx.subtract(ctx.multiply(ck, wx), ctx.multiply(sk, wy))
            ny = ctx.add(ctx.multiply(sk, wx), ctx.multiply(ck, wy))
            before = decimal_sqrt(ctx.add(ctx.multiply(s[2], s[2]), ctx.multiply(s[3], s[3])))
            s = (s[0], s[1], ctx.subtract(nx, ctx.multiply(w, s[1])), ctx.add(ny, ctx.multiply(w, s[0]))) + s[4:]
            after = decimal_sqrt(ctx.add(ctx.multiply(s[2], s[2]), ctx.multiply(s[3], s[3])))
            kick_jump = ctx.subtract(after, before)  # con rotación el desvío cambia |v| inercial
        span = ctx.subtract(seg["t1"], t)
        n = int((span / dt).to_integral_value(rounding="ROUND_CEILING")) if span > 0 else 0
        for _ in range(n):
            hh = ctx.divide(span, Decimal(n))
            s = rk4(t, s, hh, seg)
            t = ctx.add(t, hh)
            steps += 1
        t = seg["t1"]
    return s, steps, t, kick_jump


def multistage_ascent(stages, payload_kg: Decimal, cd: Decimal, area_m2: Decimal, pitch_time_s: Decimal,
           kick_rad: Decimal, mu_m3_s2: Decimal, body_radius_m: Decimal,
           rotation_rate_rad_s: Decimal = Decimal(0), latitude_rad: Decimal = Decimal(0),
           dt_s: Decimal = Decimal("0.5"), g0: Decimal = G0,
           guidance: LinearTangentGuidance | None = None) -> GravityTurn:
    """Ascenso de varias etapas con rotación del cuerpo (ver el módulo); ``guidance`` sustituye el
    giro gravitatorio por la ley de tangente lineal desde la etapa indicada."""
    ctx = make_context()
    if not isinstance(stages, (tuple, list)) or not stages:
        raise ControlError(ControlStatus.INVALID, "hace falta al menos una etapa")
    st = []
    for k, sg in enumerate(stages, start=1):
        if not isinstance(sg, AscentStage):
            raise ControlError(ControlStatus.INVALID, f"etapa {k}: se esperaba AscentStage")
        st.append((_pos(sg.thrust_n, f"empuje etapa {k}"), _pos(sg.isp_s, f"Isp etapa {k}"),
                   _pos(sg.propellant_kg, f"propulsante etapa {k}"), _dec(sg.dry_kg, f"masa seca etapa {k}")))
        if st[-1][3] < 0:
            raise ControlError(ControlStatus.INVALID, f"masa seca etapa {k} >= 0")
    payload = _dec(payload_kg, "carga útil")
    cdv, area = _dec(cd, "Cd"), _dec(area_m2, "área")
    if payload < 0 or cdv < 0 or area < 0:
        raise ControlError(ControlStatus.INVALID, "carga útil, Cd y área deben ser >= 0")
    mu, rb = _pos(mu_m3_s2, "mu"), _pos(body_radius_m, "radio del cuerpo")
    t_pitch, kick = _dec(pitch_time_s, "instante del giro"), _dec(kick_rad, "desvío")
    omega, lat = _dec(rotation_rate_rad_s, "velocidad de rotación"), _dec(latitude_rad, "latitud")
    g0v, dt = _pos(g0, "g0"), _pos(dt_s, "paso")
    half_pi = ctx.divide(decimal_pi(), Decimal(2))
    if lat.copy_abs() >= half_pi:
        raise ControlError(ControlStatus.INVALID, "|latitud| < 90°")
    if not 0 < kick < half_pi:
        raise ControlError(ControlStatus.INVALID, "0 < desvío < 90°")
    if guidance is not None:
        if not isinstance(guidance, LinearTangentGuidance):
            raise ControlError(ControlStatus.INVALID, "guiado: se esperaba LinearTangentGuidance")
        if isinstance(guidance.from_stage, bool) or not isinstance(guidance.from_stage, int) \
                or not 2 <= guidance.from_stage <= len(st):
            raise ControlError(ControlStatus.INVALID, "guiado: from_stage entre 2 y el número de etapas")
        for lab, ang in (("φ₀", guidance.pitch_start_rad), ("φ₁", guidance.pitch_end_rad)):
            a_ = _dec(ang, f"guiado {lab}")
            if not -half_pi < a_ < half_pi:
                raise ControlError(ControlStatus.INVALID, f"guiado: |{lab}| < 90°")
    m = ctx.add(payload, sum((ctx.add(a[2], a[3]) for a in st), Decimal(0)))
    m0_total = m
    if st[0][0] <= ctx.multiply(m, ctx.divide(mu, ctx.multiply(rb, rb))):
        raise ControlError(ControlStatus.INVALID, "T <= m0·g: el vehículo no despega")
    segments, t, ideal = [], Decimal(0), Decimal(0)
    for k, (thrust, isp, prop, dry) in enumerate(st):
        mdot = ctx.divide(thrust, ctx.multiply(isp, g0v))
        t_end = ctx.add(t, ctx.divide(prop, mdot))
        mf = ctx.subtract(m, prop)
        ideal = ctx.add(ideal, ctx.multiply(ctx.multiply(isp, g0v), ctx.ln(ctx.divide(m, mf))))
        base = {"m0": m, "t0": t, "mdot": mdot, "thrust": thrust}
        if k == 0:
            if not 0 < t_pitch < t_end:
                raise ControlError(ControlStatus.INVALID, "0 < instante del giro < fin de la 1.ª etapa")
            segments.append({**base, "t1": t_pitch, "vertical": True})
            segments.append({**base, "t1": t_end, "vertical": False, "kick": True})
        else:
            segments.append({**base, "t1": t_end, "vertical": False, "stage": k + 1})
        m, t = ctx.subtract(mf, dry), t_end
    if guidance is not None:
        ts = next(sg["t0"] for sg in segments if sg.get("stage") == guidance.from_stage)
        tan0, tan1 = (ctx.divide(decimal_sin(a_), decimal_cos(a_))
                      for a_ in (guidance.pitch_start_rad, guidance.pitch_end_rad))
        for sg in segments:
            if sg.get("stage", 0) >= guidance.from_stage:
                sg.update(ts=ts, span=ctx.subtract(t, ts), tan0=tan0, tan1=tan1)
    final_mass = ctx.add(m, st[-1][3])  # sin soltar la última masa seca
    p = {"mu": mu, "rb": rb, "omega": ctx.multiply(omega, decimal_cos(lat)), "cd": cdv, "area": area,
         "kick": kick, "segments": segments}
    s, steps, t_b, kick_jump = _integrate(p, dt)
    s2, _, _, _ = _integrate(p, dt / 2)
    w = p["omega"]
    v0 = ctx.multiply(w, rb)
    vf = decimal_sqrt(ctx.add(ctx.multiply(s[2], s[2]), ctx.multiply(s[3], s[3])))
    vf2 = decimal_sqrt(ctx.add(ctx.multiply(s2[2], s2[2]), ctx.multiply(s2[3], s2[3])))
    r = decimal_sqrt(ctx.add(ctx.multiply(s[0], s[0]), ctx.multiply(s[1], s[1])))
    r2 = decimal_sqrt(ctx.add(ctx.multiply(s2[0], s2[0]), ctx.multiply(s2[1], s2[1])))
    sin_g = ctx.divide(ctx.add(ctx.multiply(s[0], s[2]), ctx.multiply(s[1], s[3])), ctx.multiply(r, vf))
    cos_g = ctx.divide(ctx.subtract(ctx.multiply(s[0], s[3]), ctx.multiply(s[1], s[2])), ctx.multiply(r, vf))
    gamma = decimal_atan2(sin_g, cos_g)
    theta = decimal_atan2(s[1], s[0])
    downrange = ctx.multiply(rb, ctx.subtract(theta, ctx.multiply(w, t_b)))
    wx, wy = ctx.add(s[2], ctx.multiply(w, s[1])), ctx.subtract(s[3], ctx.multiply(w, s[0]))
    vrel = decimal_sqrt(ctx.add(ctx.multiply(wx, wx), ctx.multiply(wy, wy)))
    tol = Decimal("1E-5")  # esquinas de la atmósfera 1976 (pendiente de ρ discontinua en 86 km)
    budget = ctx.add(ctx.subtract(ctx.subtract(ctx.subtract(s[7], s[4]), s[5]), s[6]), kick_jump)
    checks = (
        compare("∫T/m dt (RK4) = Σ Isp·g0·ln(m0/mf)", s[7], ideal, Decimal("1E-9")),
        compare("|v_f| − |v_0| = Δv ideal − gravedad − arrastre − guiado + salto del desvío", ctx.subtract(vf, v0), budget,
                Decimal("1E-9")),
        compare("v de apagado con paso mitad", vf2, vf, tol),
        compare("r de apagado con paso mitad", r2, r, tol),
        compare("pérdida de gravedad con paso mitad", s2[4], s[4], tol),
        compare("pérdida de arrastre con paso mitad", s2[5], s[5], tol) if s[5] != 0 else
        compare("sin arrastre: pérdida nula en ambos pasos", s2[5] + 1, Decimal(1)),
    )
    return GravityTurn(vf, gamma, ctx.subtract(r, rb), downrange, ideal, s[4], s[5], s[6],
                       final_mass, steps, checks, v0, vrel, len(st), kick_jump)


def gravity_turn(m0_kg: Decimal, thrust_n: Decimal, isp_s: Decimal, burn_time_s: Decimal,
                 cd: Decimal, area_m2: Decimal, pitch_time_s: Decimal, kick_rad: Decimal,
                 mu_m3_s2: Decimal, body_radius_m: Decimal, dt_s: Decimal = Decimal("0.5"),
                 g0: Decimal = G0) -> GravityTurn:
    """Una etapa sin rotación (forma de ``ae-ascent/1``): masa inicial, empuje, Isp y duración."""
    ctx = make_context()
    m0, thrust = _pos(m0_kg, "m0"), _pos(thrust_n, "empuje")
    isp, burn, g0v = _pos(isp_s, "Isp"), _pos(burn_time_s, "tiempo de combustión"), _pos(g0, "g0")
    prop = ctx.multiply(ctx.divide(thrust, ctx.multiply(isp, g0v)), burn)
    if prop >= m0:
        raise ControlError(ControlStatus.INVALID, "el propulsante se agota antes del apagado (mf <= 0)")
    return multistage_ascent((AscentStage(thrust, isp, prop, Decimal(0)),), ctx.subtract(m0, prop), cd, area_m2,
                  pitch_time_s, kick_rad, mu_m3_s2, body_radius_m, dt_s=dt_s, g0=g0v)


# -- guiado con objetivo: φ₀, φ₁ de la tangente lineal por disparo ---------------------------------

@dataclass(frozen=True)
class TargetedAscent:
    guidance: LinearTangentGuidance
    ascent: GravityTurn
    iterations: int
    altitude_error_m: Decimal
    gamma_error_rad: Decimal
    checks: tuple
    hypotheses: tuple = ("objetivo en el apagado: altitud y ángulo de trayectoria",
                         "disparo (Newton con Jacobiano por diferencias y actualización de Broyden) "
                         "sobre φ₀ y φ₁ de la ley de tangente lineal",
                         "guiado calculado antes del vuelo: sin perturbaciones el lazo cerrado daría lo mismo; "
                         "no se modela re-guiado en vuelo frente a perturbaciones")

    @property
    def verified(self) -> bool:
        return bool(self.checks) and all(c.passed for c in self.checks) and self.ascent.verified


def target_linear_tangent(stages, payload_kg: Decimal, cd: Decimal, area_m2: Decimal, pitch_time_s: Decimal,
                          kick_rad: Decimal, mu_m3_s2: Decimal, body_radius_m: Decimal, *,
                          from_stage: int, target_altitude_m: Decimal, target_gamma_rad: Decimal = Decimal(0),
                          initial_pitch_rad: tuple = (Decimal("0.5"), Decimal("0")),
                          rotation_rate_rad_s: Decimal = Decimal(0), latitude_rad: Decimal = Decimal(0),
                          dt_s: Decimal = Decimal(1), altitude_tol_m: Decimal = Decimal(10),
                          gamma_tol_rad: Decimal = Decimal("1E-5"), max_iterations: int = 20) -> TargetedAscent:
    ctx = make_context()
    h_t = _pos(target_altitude_m, "altitud objetivo")
    g_t = _dec(target_gamma_rad, "γ objetivo")

    def run(x):
        g = LinearTangentGuidance(from_stage, x[0], x[1])
        res = multistage_ascent(stages, payload_kg, cd, area_m2, pitch_time_s, kick_rad, mu_m3_s2, body_radius_m,
                                rotation_rate_rad_s=rotation_rate_rad_s, latitude_rad=latitude_rad, dt_s=dt_s,
                                guidance=g)
        # residuo escalado: altitud en unidades de 100 km para equilibrar con γ en radianes
        return res, (ctx.divide(ctx.subtract(res.burnout_altitude_m, h_t), Decimal(100000)),
                     ctx.subtract(res.burnout_gamma_rad, g_t))

    x = [_dec(initial_pitch_rad[0], "φ₀ inicial"), _dec(initial_pitch_rad[1], "φ₁ inicial")]
    res, f = run(x)
    eps = Decimal("0.001")
    jac = []
    for k in range(2):
        xk = list(x)
        xk[k] = ctx.add(xk[k], eps)
        _, fk = run(xk)
        jac.append([ctx.divide(ctx.subtract(fk[i], f[i]), eps) for i in range(2)])
    # jac[k][i] = ∂f_i/∂x_k → J = [[jac[0][0], jac[1][0]], [jac[0][1], jac[1][1]]]
    J = [[jac[0][0], jac[1][0]], [jac[0][1], jac[1][1]]]
    it = 0
    half_pi = ctx.divide(decimal_pi(), Decimal(2))
    while it < max_iterations:
        if (ctx.multiply(f[0], Decimal(100000)).copy_abs() <= altitude_tol_m and f[1].copy_abs() <= gamma_tol_rad):
            break
        det = ctx.subtract(ctx.multiply(J[0][0], J[1][1]), ctx.multiply(J[0][1], J[1][0]))
        if det == 0:
            raise ControlError(ControlStatus.SINGULAR, "guiado con objetivo: Jacobiano singular")
        dx0 = ctx.divide(ctx.subtract(ctx.multiply(J[1][1], f[0]), ctx.multiply(J[0][1], f[1])), det)
        dx1 = ctx.divide(ctx.subtract(ctx.multiply(J[0][0], f[1]), ctx.multiply(J[1][0], f[0])), det)
        step = [ctx.minus(dx0), ctx.minus(dx1)]
        # limita el paso a 0,2 rad para no salir del dominio |φ| < 90°
        big = max(step[0].copy_abs(), step[1].copy_abs())
        if big > Decimal("0.2"):
            step = [ctx.multiply(s_, ctx.divide(Decimal("0.2"), big)) for s_ in step]
        x_new = [ctx.add(x[0], step[0]), ctx.add(x[1], step[1])]
        if any(v.copy_abs() >= half_pi for v in x_new):
            raise ControlError(ControlStatus.DIVERGED, "guiado con objetivo: φ sale de (−90°, 90°)")
        res, f_new = run(x_new)
        df = [ctx.subtract(f_new[i], f[i]) for i in range(2)]
        jd = [ctx.add(ctx.multiply(J[i][0], step[0]), ctx.multiply(J[i][1], step[1])) for i in range(2)]
        ss = ctx.add(ctx.multiply(step[0], step[0]), ctx.multiply(step[1], step[1]))
        for i in range(2):
            for k in range(2):
                J[i][k] = ctx.add(J[i][k], ctx.divide(ctx.multiply(ctx.subtract(df[i], jd[i]), step[k]), ss))
        x, f = x_new, f_new
        it += 1
    h_err = ctx.subtract(res.burnout_altitude_m, h_t)
    g_err = ctx.subtract(res.burnout_gamma_rad, g_t)
    checks = (compare_abs("altitud de apagado = objetivo", h_err, Decimal(0), altitude_tol_m),
              compare_abs("γ de apagado = objetivo", g_err, Decimal(0), gamma_tol_rad))
    if not all(c.passed for c in checks):
        raise ControlError(ControlStatus.MAX_ITERATIONS,
                           f"guiado con objetivo: no converge en {max_iterations} iteraciones "
                           f"(Δh = {h_err} m, Δγ = {g_err} rad)")
    return TargetedAscent(LinearTangentGuidance(from_stage, x[0], x[1]), res, it, h_err, g_err, checks)
