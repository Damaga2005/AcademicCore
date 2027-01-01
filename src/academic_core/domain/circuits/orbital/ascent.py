# SPDX-License-Identifier: MIT
"""AE ascenso por giro gravitatorio: pérdidas de gravedad, arrastre y guiado CALCULADAS.

Modelo plano en coordenadas cartesianas inerciales (x, y) con el centro del cuerpo en el origen:

    a = (T/m)·û − (D/m)·v̂_rel − μ·r/r³,   v_rel = v − ω×r,   D = ½·ρ(h)·|v_rel|²·Cd·A
    m = m_inicio_etapa − ṁ·(t − t_inicio_etapa),   ṁ = T/(Isp·g0)

* Empuje û: vertical (radial) hasta ``pitch_time``; en ese instante v_rel gira ``kick`` hacia
  el este conservando su módulo; después û = v̂_rel (giro gravitatorio respecto del aire).
* Rotación: la atmósfera y el sitio giran con ω_ef = ω·cos φ alrededor de la normal al plano
* Viento: vector constante inercial ``wind_m_s=(wx, wy)`` (dato, m/s; por defecto 0, que
  reproduce el modelo previo bit a bit): v_rel = v − ω×r − viento. No afecta a los
  tiempos/masas de staging (KMdot constante por etapa), solo a la trayectoria/pérdidas.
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
from academic_core.domain.circuits.orbital.rocket import (
    _standard_atmosphere_density,
    standard_atmosphere,
)
from academic_core.domain.circuits.orbital.us76_upper import upper_atmosphere
from academic_core.domain.circuits.orbital.transfers import compare, compare_abs

ASCENT_VERSION = "ae-ascent/4"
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


def _wind_at(profile, const_wind, h):
    """Viento en (h): perfil tabular (h, wx, wy) con interpolación lineal y
    saturación en los extremos si hay perfil; si no, el constante."""
    if not profile:
        return const_wind
    if h <= profile[0][0]:
        return profile[0][1], profile[0][2]
    if h >= profile[-1][0]:
        return profile[-1][1], profile[-1][2]
    ctx = make_context()
    for (h0, x0, y0), (h1, x1, y1) in zip(profile, profile[1:]):
        if h0 <= h <= h1:
            f = ctx.divide(ctx.subtract(h, h0), ctx.subtract(h1, h0))
            return (ctx.add(x0, ctx.multiply(f, ctx.subtract(x1, x0))),
                    ctx.add(y0, ctx.multiply(f, ctx.subtract(y1, y0))))
    return profile[-1][1], profile[-1][2]


def _integrate(p: dict, dt: Decimal) -> tuple:
    ctx = make_context()
    mu, rb, w = p["mu"], p["rb"], p["omega"]
    cda_half = ctx.multiply(Decimal("0.5"), ctx.multiply(p["cd"], p["area"]))
    wind_const = p.get("wind", (Decimal(0), Decimal(0)))
    wind_profile = p.get("wind_profile")
    no_wind_no_rot = (w == 0 and not wind_profile
                      and wind_const[0] == 0 and wind_const[1] == 0)
    zero_d = Decimal(0)
    one_d = Decimal(1)
    two_d = Decimal(2)
    six_d = Decimal(6)
    c_add, c_sub, c_mul, c_div = ctx.add, ctx.subtract, ctx.multiply, ctx.divide

    def unit(x, y):
        n = decimal_sqrt(c_add(c_mul(x, x), c_mul(y, y)), ctx)
        return (c_div(x, n), c_div(y, n), n) if n != 0 else (zero_d, zero_d, n)

    def deriv(t, s, seg):
        x, y, vx, vy = s[0], s[1], s[2], s[3]
        rx, ry, r = unit(x, y)
        h = c_sub(r, rb)
        if h < 0:
            raise ControlError(ControlStatus.INVALID, "el vehículo cae por debajo del suelo")
        m = c_sub(seg["m0"], c_mul(seg["mdot"], c_sub(t, seg["t0"])))
        if no_wind_no_rot:
            qx, qy, vrel = unit(vx, vy)
            ex, ey, v = qx, qy, vrel
        else:
            wind_x, wind_y = _wind_at(wind_profile, wind_const, h)
            wx, wy = (c_sub(c_add(vx, c_mul(w, y)), wind_x),
                      c_sub(c_sub(vy, c_mul(w, x)), wind_y))  # v_rel
            qx, qy, vrel = unit(wx, wy)
            ex, ey, v = unit(vx, vy)
        if seg["vertical"]:
            ux, uy = rx, ry
        elif "tan0" in seg:
            frac = c_div(c_sub(t, seg["ts"]), seg["span"])
            tn = c_add(seg["tan0"], c_mul(c_sub(seg["tan1"], seg["tan0"]), frac))
            cphi = c_div(one_d, decimal_sqrt(c_add(one_d, c_mul(tn, tn)), ctx))
            sphi = c_mul(tn, cphi)
            # horizontal local hacia el avance (+θ): (−r_y, r_x)
            ux = c_sub(c_mul(sphi, rx), c_mul(cphi, ry))
            uy = c_add(c_mul(sphi, ry), c_mul(cphi, rx))
        else:
            ux, uy = qx, qy
        if h <= _ATM_TOP:
            rho = _standard_atmosphere_density(h, ctx)
        elif h <= _UPPER_TOP:
            rho = upper_atmosphere(h).density_kg_m3
        else:
            rho = zero_d
        d_m = c_div(c_mul(c_mul(cda_half, rho), c_mul(vrel, vrel)), m) if rho else zero_d
        t_m = c_div(seg["thrust"], m)
        g = c_div(mu, c_mul(r, r))
        ax = c_sub(c_sub(c_mul(t_m, ux), c_mul(d_m, qx)), c_mul(g, rx))
        ay = c_sub(c_sub(c_mul(t_m, uy), c_mul(d_m, qy)), c_mul(g, ry))
        if v == 0:
            ex, ey = ux, uy
        dot_uv = c_add(c_mul(ux, ex), c_mul(uy, ey))
        return (vx, vy, ax, ay,
                c_mul(g, c_add(c_mul(rx, ex), c_mul(ry, ey))),
                c_mul(d_m, c_add(c_mul(qx, ex), c_mul(qy, ey))) if d_m else zero_d,
                c_mul(t_m, c_sub(one_d, dot_uv)),
                t_m)

    def rk4(t, s, hh, half, sixth, seg):
        k1 = deriv(t, s, seg)
        s2 = (c_add(s[0], c_mul(half, k1[0])), c_add(s[1], c_mul(half, k1[1])),
              c_add(s[2], c_mul(half, k1[2])), c_add(s[3], c_mul(half, k1[3])))
        t_mid = c_add(t, half)
        k2 = deriv(t_mid, s2, seg)
        s3 = (c_add(s[0], c_mul(half, k2[0])), c_add(s[1], c_mul(half, k2[1])),
              c_add(s[2], c_mul(half, k2[2])), c_add(s[3], c_mul(half, k2[3])))
        k3 = deriv(t_mid, s3, seg)
        s4 = (c_add(s[0], c_mul(hh, k3[0])), c_add(s[1], c_mul(hh, k3[1])),
              c_add(s[2], c_mul(hh, k3[2])), c_add(s[3], c_mul(hh, k3[3])))
        k4 = deriv(c_add(t, hh), s4, seg)
        return tuple(c_add(s[i], c_mul(sixth, c_add(c_add(k1[i], c_mul(two_d, k2[i])),
                                                     c_add(c_mul(two_d, k3[i]), k4[i]))))
                     for i in range(8))

    # Estado: x, y, vx, vy, ∫gravedad, ∫arrastre, ∫guiado, ∫T/m. Sitio en (R, 0), velocidad ω×r.
    s = (rb, Decimal(0), Decimal(0), ctx.multiply(w, rb), Decimal(0), Decimal(0), Decimal(0), Decimal(0))
    t, steps, kick_jump = Decimal(0), 0, Decimal(0)
    if p.get("start") is not None:  # vuelo desde un estado intermedio (reajuste en vuelo)
        s, t = p["start"]
    t_stop = p.get("stop")
    for seg in p["segments"]:
        if seg["t1"] <= t:
            continue
        if t_stop is not None and t >= t_stop:
            break
        if t_stop is not None and seg["t1"] > t_stop:
            seg = {**seg, "t1": t_stop}
        if seg.get("kick") and p.get("start") is not None:
            seg = {**seg, "kick": False}  # el desvío ya ocurrió antes del estado intermedio
        if seg.get("kick"):
            _rk = decimal_sqrt(ctx.add(ctx.multiply(s[0], s[0]), ctx.multiply(s[1], s[1])))
            wind_x, wind_y = _wind_at(wind_profile, wind_const, ctx.subtract(_rk, rb))
            wx, wy = (ctx.subtract(ctx.add(s[2], ctx.multiply(w, s[1])), wind_x),
                      ctx.subtract(ctx.subtract(s[3], ctx.multiply(w, s[0])), wind_y))
            ck, sk = decimal_cos(p["kick"]), decimal_sin(p["kick"])
            # gira v_rel +kick: de la vertical (+x en el sitio) hacia el este (+y, avance +θ)
            nx = ctx.subtract(ctx.multiply(ck, wx), ctx.multiply(sk, wy))
            ny = ctx.add(ctx.multiply(sk, wx), ctx.multiply(ck, wy))
            before = decimal_sqrt(ctx.add(ctx.multiply(s[2], s[2]), ctx.multiply(s[3], s[3])))
            s = (s[0], s[1], ctx.add(ctx.subtract(nx, ctx.multiply(w, s[1])), wind_x), ctx.add(ctx.add(ny, ctx.multiply(w, s[0])), wind_y)) + s[4:]
            after = decimal_sqrt(ctx.add(ctx.multiply(s[2], s[2]), ctx.multiply(s[3], s[3])))
            kick_jump = ctx.subtract(after, before)  # con rotación el desvío cambia |v| inercial
        span = c_sub(seg["t1"], t)
        n = int((span / dt).to_integral_value(rounding="ROUND_CEILING")) if span > 0 else 0
        if n:
            hh = c_div(span, Decimal(n))
            half = hh / 2
            sixth = c_div(hh, six_d)
            for _ in range(n):
                s = rk4(t, s, hh, half, sixth, seg)
                t = c_add(t, hh)
                steps += 1
        t = seg["t1"]
    return s, steps, t, kick_jump


def _prepare(stages, payload_kg: Decimal, cd: Decimal, area_m2: Decimal, pitch_time_s: Decimal,
           kick_rad: Decimal, mu_m3_s2: Decimal, body_radius_m: Decimal,
           rotation_rate_rad_s: Decimal = Decimal(0), latitude_rad: Decimal = Decimal(0),
           dt_s: Decimal = Decimal("0.5"), g0: Decimal = G0,
           guidance: LinearTangentGuidance | None = None,
           wind_m_s: tuple = (Decimal(0), Decimal(0)),
           wind_profile: tuple | None = None):
    """Valida y construye el modelo (segmentos, Δv ideal, masa final) sin integrar."""
    try:
        wind_raw = tuple(wind_m_s)
    except TypeError:
        raise ControlError(ControlStatus.INVALID, "viento: par (wx, wy) m/s")
    if len(wind_raw) != 2:
        raise ControlError(ControlStatus.INVALID, "viento: par (wx, wy) m/s")
    wind_norm = []
    for lab_w, val_w in (("viento x m/s", wind_raw[0]), ("viento y m/s", wind_raw[1])):
        if isinstance(val_w, bool):
            raise ControlError(ControlStatus.INVALID, f"{lab_w} debe ser un Decimal finito")
        if not isinstance(val_w, Decimal):
            try:
                val_w = Decimal(str(val_w))
            except Exception:
                raise ControlError(ControlStatus.INVALID, f"{lab_w} debe ser un Decimal finito")
        wind_norm.append(_dec(val_w, lab_w))
    wind = tuple(wind_norm)
    profile_norm = None
    if wind_profile is not None:
        try:
            prof_raw = tuple(wind_profile)
        except TypeError:
            raise ControlError(ControlStatus.INVALID,
                               "perfil de viento: tupla de nodos (h, wx, wy)")
        if not prof_raw:
            raise ControlError(ControlStatus.INVALID, "perfil de viento: al menos un nodo")
        nodes = []
        for k, node in enumerate(prof_raw):
            try:
                hh_raw, wx_raw, wy_raw = node
            except (TypeError, ValueError):
                raise ControlError(ControlStatus.INVALID,
                                   f"perfil de viento nodo {k}: (h, wx, wy)")
            vals = []
            for lab_v, val_v in ((f"perfil h nodo {k}", hh_raw),
                                 (f"perfil wx nodo {k}", wx_raw),
                                 (f"perfil wy nodo {k}", wy_raw)):
                if isinstance(val_v, bool):
                    raise ControlError(ControlStatus.INVALID, f"{lab_v}: debe ser Decimal finito")
                if not isinstance(val_v, Decimal):
                    try:
                        val_v = Decimal(str(val_v))
                    except Exception:
                        raise ControlError(ControlStatus.INVALID, f"{lab_v}: debe ser Decimal finito")
                vals.append(_dec(val_v, lab_v))
            if vals[0] < 0:
                raise ControlError(ControlStatus.INVALID, "perfil de viento: h >= 0")
            nodes.append(tuple(vals))
        if any(nodes[i][0] >= nodes[i + 1][0] for i in range(len(nodes) - 1)):
            raise ControlError(ControlStatus.INVALID,
                               "perfil de viento: altitudes estrictamente crecientes")
        profile_norm = tuple(nodes)
    ctx = make_context()
    if not isinstance(stages, (tuple, list)) or not stages:
        raise ControlError(ControlStatus.INVALID, "hace falta al menos una etapa")
    st = []
    for k, sg in enumerate(stages, start=1):
        if isinstance(sg, AscentStage):
            raw = (sg.thrust_n, sg.isp_s, sg.propellant_kg, sg.dry_kg)
        else:
            # Tuplas mesh/UI como en ascent_event_sequence: normalizar a Decimal
            if isinstance(sg, (str, bytes)):
                raise ControlError(ControlStatus.INVALID,
                                   f"etapa {k}: AscentStage o tupla de 4")
            try:
                raw = tuple(sg)
            except TypeError:
                raise ControlError(ControlStatus.INVALID,
                                   f"etapa {k}: AscentStage o tupla de 4")
            if len(raw) != 4:
                raise ControlError(ControlStatus.INVALID,
                                   f"etapa {k}: AscentStage o tupla de 4")
            norm = []
            for v in raw:
                if isinstance(v, bool):
                    raise ControlError(ControlStatus.INVALID,
                                       f"etapa {k}: valor no numérico")
                if isinstance(v, Decimal):
                    norm.append(v)
                else:
                    try:
                        norm.append(Decimal(str(v)))
                    except Exception:
                        raise ControlError(ControlStatus.INVALID,
                                           f"etapa {k}: valor no numérico")
            raw = tuple(norm)
        st.append((_pos(raw[0], f"empuje etapa {k}"), _pos(raw[1], f"Isp etapa {k}"),
                   _pos(raw[2], f"propulsante etapa {k}"), _dec(raw[3], f"masa seca etapa {k}")))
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
         "kick": kick, "segments": segments, "wind": wind, "wind_profile": profile_norm}
    return p, dt, ideal, final_mass, st, rb


def multistage_ascent(stages, payload_kg: Decimal, cd: Decimal, area_m2: Decimal, pitch_time_s: Decimal,
           kick_rad: Decimal, mu_m3_s2: Decimal, body_radius_m: Decimal,
           rotation_rate_rad_s: Decimal = Decimal(0), latitude_rad: Decimal = Decimal(0),
           dt_s: Decimal = Decimal("0.5"), g0: Decimal = G0,
           guidance: LinearTangentGuidance | None = None,
           wind_m_s: tuple = (Decimal(0), Decimal(0)),
           wind_profile: tuple | None = None) -> GravityTurn:
    """Ascenso de varias etapas con rotación del cuerpo (ver el módulo); ``guidance`` sustituye el
    giro gravitatorio por la ley de tangente lineal desde la etapa indicada;
    ``wind_m_s`` es el viento constante inercial (dato; 0 reproduce el modelo previo);
    ``wind_profile`` (capa 286) es un perfil tabular ((h, wx, wy), ...) con
    interpolación lineal y saturación en extremos: si se da, sustituye al
    constante a cada altitud (un nodo constante reproduce el modelo previo)."""
    p, dt, ideal, final_mass, st, rb = _prepare(stages, payload_kg, cd, area_m2, pitch_time_s, kick_rad,
                                                mu_m3_s2, body_radius_m, rotation_rate_rad_s, latitude_rad,
                                                dt_s, g0, guidance, wind_m_s, wind_profile)
    ctx = make_context()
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
    _wind_x, _wind_y = _wind_at(p.get("wind_profile"), p.get("wind", (Decimal(0), Decimal(0))), ctx.subtract(r, rb))
    wx, wy = (ctx.subtract(ctx.add(s[2], ctx.multiply(w, s[1])), _wind_x),
              ctx.subtract(ctx.subtract(s[3], ctx.multiply(w, s[0])), _wind_y))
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

@dataclass(frozen=True)
class AscentEvent:
    kind: str
    time_s: Decimal
    stage_index: int
    mass_after_kg: Decimal
    cumulative_ideal_dv_m_s: Decimal


@dataclass(frozen=True)
class AscentEventSequence:
    events: tuple
    stage_burn_times_s: tuple
    stage_ideal_dv_m_s: tuple
    total_ideal_dv_m_s: Decimal
    final_mass_kg: Decimal
    hypotheses: tuple


def ascent_event_sequence(stages, payload_kg: Decimal,
                          pitch_time_s: Decimal,
                          guidance: LinearTangentGuidance | None = None,
                          g0: Decimal = G0) -> AscentEventSequence:
    """Secuencia de eventos de staging/guiado (AE-LCH-001, capa 78):
    igniciones, kick de pitch (instante del giro de `_prepare`),
    cambio a tangente lineal (`guidance.from_stage`), burnouts y
    jettison de la masa seca de cada etapa salvo la última, con la
    misma secuencia de masas/tiempos del integrador multietapa
    (ṁ = T/(Isp·g0) constante por etapa) y Δv ideal de Tsiolkovsky por
    etapa. Sin trayectoria: las pérdidas de gravedad/arrastre/guiado
    las calcula `multistage_ascent`, cuyo Δv ideal total reproduce
    esta secuencia (verificado en tests). El viento (``multistage_ascent``) no
    altera tiempos ni masas de staging/Δv ideal (ṁ constante por etapa)."""
    ctx = make_context()
    if not isinstance(stages, (tuple, list)) or not stages:
        raise ControlError(ControlStatus.INVALID, "hace falta al menos una etapa")
    st = []
    for k, sg in enumerate(stages, start=1):
        if isinstance(sg, AscentStage):
            raw = (sg.thrust_n, sg.isp_s, sg.propellant_kg, sg.dry_kg)
        else:
            try:
                raw = tuple(sg)
            except TypeError:
                raise ControlError(ControlStatus.INVALID,
                                   f"etapa {k}: AscentStage o tupla de 4")
            if len(raw) != 4:
                raise ControlError(ControlStatus.INVALID,
                                   f"etapa {k}: AscentStage o tupla de 4")
            # Tuplas mesh/UI: normalizar numéricos a Decimal
            norm = []
            for v in raw:
                if isinstance(v, Decimal):
                    norm.append(v)
                else:
                    try:
                        norm.append(Decimal(str(v)))
                    except Exception:
                        raise ControlError(ControlStatus.INVALID,
                                           f"etapa {k}: valor no numérico")
            raw = tuple(norm)
        thrust = _pos(raw[0], f"empuje etapa {k}")
        isp = _pos(raw[1], f"Isp etapa {k}")
        prop = _pos(raw[2], f"propulsante etapa {k}")
        dry = _dec(raw[3], f"masa seca etapa {k}")
        if dry < 0:
            raise ControlError(ControlStatus.INVALID, f"masa seca etapa {k} >= 0")
        st.append((thrust, isp, prop, dry))
    payload = _dec(payload_kg, "carga útil")
    if payload < 0:
        raise ControlError(ControlStatus.INVALID, "carga útil >= 0")
    g0v = _pos(g0, "g0")
    t_pitch = _dec(pitch_time_s, "instante del giro")
    half_pi = ctx.divide(decimal_pi(), Decimal(2))
    if guidance is not None:
        if not isinstance(guidance, LinearTangentGuidance):
            raise ControlError(ControlStatus.INVALID,
                               "guiado: se esperaba LinearTangentGuidance")
        if isinstance(guidance.from_stage, bool) \
                or not isinstance(guidance.from_stage, int) \
                or not 2 <= guidance.from_stage <= len(st):
            raise ControlError(ControlStatus.INVALID,
                               "guiado: from_stage entre 2 y el número de etapas")
        for lab, ang in (("φ₀", guidance.pitch_start_rad),
                         ("φ₁", guidance.pitch_end_rad)):
            a_ = _dec(ang, f"guiado {lab}")
            if not -half_pi < a_ < half_pi:
                raise ControlError(ControlStatus.INVALID, f"guiado: |{lab}| < 90°")
    m = ctx.add(payload, sum((ctx.add(a[2], a[3]) for a in st), Decimal(0)))
    mdots = [ctx.divide(a[0], ctx.multiply(a[1], g0v)) for a in st]
    burns = [ctx.divide(a[2], mdots[k]) for k, a in enumerate(st)]
    if not 0 < t_pitch < burns[0]:
        raise ControlError(ControlStatus.INVALID,
                           "0 < instante del giro < fin de la 1.ª etapa")
    raw_events = []  # (tiempo, prioridad, evento)
    stage_dvs = []
    t = Decimal(0)
    cumulative = Decimal(0)
    for k, (thrust, isp, prop, dry) in enumerate(st):
        stage_no = k + 1
        m_before = m
        if guidance is not None and guidance.from_stage == stage_no:
            raw_events.append((t, 2, AscentEvent(
                "guidance_switch", t, stage_no, m_before, cumulative)))
        raw_events.append((t, 3, AscentEvent(
            "ignition", t, stage_no, m_before, cumulative)))
        if k == 0:
            m_pitch = ctx.subtract(m_before, ctx.multiply(mdots[0], t_pitch))
            dv_pitch = ctx.multiply(ctx.multiply(isp, g0v),
                                    ctx.ln(ctx.divide(m_before, m_pitch)))
            raw_events.append((t_pitch, 1, AscentEvent(
                "pitch_kick", t_pitch, stage_no, m_pitch, dv_pitch)))
        t_end = ctx.add(t, burns[k])
        mf = ctx.subtract(m_before, prop)
        dv_stage = ctx.multiply(ctx.multiply(isp, g0v),
                                ctx.ln(ctx.divide(m_before, mf)))
        stage_dvs.append(dv_stage)
        cumulative = ctx.add(cumulative, dv_stage)
        raw_events.append((t_end, 0, AscentEvent(
            "burnout", t_end, stage_no, mf, cumulative)))
        if stage_no < len(st):
            m_after = ctx.subtract(mf, dry)
            raw_events.append((t_end, 1, AscentEvent(
                "staging_jettison", t_end, stage_no, m_after, cumulative)))
            m = m_after
        else:
            raw_events.append((t_end, 4, AscentEvent(
                "final", t_end, stage_no, mf, cumulative)))
            m = mf
        t = t_end
    events = tuple(ev for _t, _p, ev in sorted(raw_events, key=lambda e: (e[0], e[1])))
    return AscentEventSequence(events, tuple(burns), tuple(stage_dvs),
                               cumulative, m,
                               ("misma secuencia de masas/tiempos que _prepare "
                                "(ṁ constante por etapa); Δv ideal sin pérdidas; "
                                "kick y cambio de guiado en los instantes de los "
                                "segmentos del integrador",))


def gravity_turn(m0_kg: Decimal, thrust_n: Decimal, isp_s: Decimal, burn_time_s: Decimal,
                 cd: Decimal, area_m2: Decimal, pitch_time_s: Decimal, kick_rad: Decimal,
                 mu_m3_s2: Decimal, body_radius_m: Decimal, dt_s: Decimal = Decimal("0.5"),
                 g0: Decimal = G0, wind_m_s: tuple = (Decimal(0), Decimal(0)),
                 wind_profile: tuple | None = None) -> GravityTurn:
    """Una etapa sin rotación (forma de ``ae-ascent/1``): masa inicial, empuje, Isp y duración."""
    ctx = make_context()
    m0, thrust = _pos(m0_kg, "m0"), _pos(thrust_n, "empuje")
    isp, burn, g0v = _pos(isp_s, "Isp"), _pos(burn_time_s, "tiempo de combustión"), _pos(g0, "g0")
    prop = ctx.multiply(ctx.divide(thrust, ctx.multiply(isp, g0v)), burn)
    if prop >= m0:
        raise ControlError(ControlStatus.INVALID, "el propulsante se agota antes del apagado (mf <= 0)")
    return multistage_ascent((AscentStage(thrust, isp, prop, Decimal(0)),), ctx.subtract(m0, prop), cd, area_m2,
                  pitch_time_s, kick_rad, mu_m3_s2, body_radius_m, dt_s=dt_s, g0=g0v,
                  wind_m_s=wind_m_s, wind_profile=wind_profile)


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


# -- guiado en lazo cerrado: re-guiado en vuelo frente a un empuje distinto del previsto -------------

def _apply_law(p: dict, from_stage: int, ts: Decimal, tb: Decimal, phi0: Decimal, phi1: Decimal) -> None:
    ctx = make_context()
    tan0 = ctx.divide(decimal_sin(phi0), decimal_cos(phi0))
    tan1 = ctx.divide(decimal_sin(phi1), decimal_cos(phi1))
    for sg in p["segments"]:
        if sg.get("stage", 0) >= from_stage:
            sg.update(ts=ts, span=ctx.subtract(tb, ts), tan0=tan0, tan1=tan1)


def _burnout(s: tuple) -> tuple:
    """(r, |v|, γ) de un estado (x, y, vx, vy, ...)."""
    ctx = make_context()
    r = decimal_sqrt(ctx.add(ctx.multiply(s[0], s[0]), ctx.multiply(s[1], s[1])))
    v = decimal_sqrt(ctx.add(ctx.multiply(s[2], s[2]), ctx.multiply(s[3], s[3])))
    sin_g = ctx.divide(ctx.add(ctx.multiply(s[0], s[2]), ctx.multiply(s[1], s[3])), ctx.multiply(r, v))
    cos_g = ctx.divide(ctx.subtract(ctx.multiply(s[0], s[3]), ctx.multiply(s[1], s[2])), ctx.multiply(r, v))
    return r, v, decimal_atan2(sin_g, cos_g)


def _newton2(fun, x0: list, max_iterations: int, tol: tuple) -> tuple:
    """Raíz de fun: R² → R² (residuos ya escalados) por Newton con Jacobiano por diferencias y Broyden."""
    ctx = make_context()
    x = list(x0)
    f = fun(x)
    eps = Decimal("0.001")
    cols = []
    for k in range(2):
        xk = list(x)
        xk[k] = ctx.add(xk[k], eps)
        fk = fun(xk)
        cols.append([ctx.divide(ctx.subtract(fk[i], f[i]), eps) for i in range(2)])
    J = [[cols[0][0], cols[1][0]], [cols[0][1], cols[1][1]]]
    half_pi = ctx.divide(decimal_pi(), Decimal(2))
    for it in range(max_iterations + 1):
        if f[0].copy_abs() <= tol[0] and f[1].copy_abs() <= tol[1]:
            return x, f, it
        if it == max_iterations:
            break
        det = ctx.subtract(ctx.multiply(J[0][0], J[1][1]), ctx.multiply(J[0][1], J[1][0]))
        if det == 0:
            raise ControlError(ControlStatus.SINGULAR, "re-guiado: Jacobiano singular")
        step = [ctx.minus(ctx.divide(ctx.subtract(ctx.multiply(J[1][1], f[0]), ctx.multiply(J[0][1], f[1])), det)),
                ctx.minus(ctx.divide(ctx.subtract(ctx.multiply(J[0][0], f[1]), ctx.multiply(J[1][0], f[0])), det))]
        big = max(step[0].copy_abs(), step[1].copy_abs())
        if big > Decimal("0.2"):
            step = [ctx.multiply(v, ctx.divide(Decimal("0.2"), big)) for v in step]
        x_new = [ctx.add(x[0], step[0]), ctx.add(x[1], step[1])]
        if any(v.copy_abs() >= half_pi for v in x_new):
            raise ControlError(ControlStatus.DIVERGED, "re-guiado: φ sale de (−90°, 90°)")
        f_new = fun(x_new)
        df = [ctx.subtract(f_new[i], f[i]) for i in range(2)]
        jd = [ctx.add(ctx.multiply(J[i][0], step[0]), ctx.multiply(J[i][1], step[1])) for i in range(2)]
        ss = ctx.add(ctx.multiply(step[0], step[0]), ctx.multiply(step[1], step[1]))
        for i in range(2):
            for k in range(2):
                J[i][k] = ctx.add(J[i][k], ctx.divide(ctx.multiply(ctx.subtract(df[i], jd[i]), step[k]), ss))
        x, f = x_new, f_new
    raise ControlError(ControlStatus.MAX_ITERATIONS, f"re-guiado: no converge en {max_iterations} iteraciones")


def _nav_state(s: tuple, dr: Decimal, dv: Decimal) -> tuple:
    """Estado con un sesgo de navegación: +dr en la dirección radial y +dv a lo largo de la velocidad."""
    if dr == 0 and dv == 0:
        return s
    ctx = make_context()
    r = decimal_sqrt(ctx.add(ctx.multiply(s[0], s[0]), ctx.multiply(s[1], s[1])))
    v = decimal_sqrt(ctx.add(ctx.multiply(s[2], s[2]), ctx.multiply(s[3], s[3])))
    return (ctx.add(s[0], ctx.multiply(dr, ctx.divide(s[0], r))), ctx.add(s[1], ctx.multiply(dr, ctx.divide(s[1], r))),
            ctx.add(s[2], ctx.multiply(dv, ctx.divide(s[2], v))), ctx.add(s[3], ctx.multiply(dv, ctx.divide(s[3], v)))) + s[4:]


def _sensed_acceleration(p: dict, t: Decimal) -> tuple:
    """Lectura de un acelerómetro ideal: (T/m en t, tramo propulsado que contiene t)."""
    ctx = make_context()
    for sg in p["segments"]:
        if sg["t0"] <= t < sg["t1"]:
            m = ctx.subtract(sg["m0"], ctx.multiply(sg["mdot"], ctx.subtract(t, sg["t0"])))
            return ctx.divide(sg["thrust"], m), sg
    raise ControlError(ControlStatus.INVALID, "acelerómetro: instante fuera del vuelo propulsado")


def _estimate_stage(p_true: dict, t_here: Decimal, sample_dt: Decimal, stages) -> dict | None:
    """Estima empuje y gasto de la etapa en curso con dos lecturas de acelerómetro y la masa nominal:
    1/a = m₀/T − (t − t₀)/v_e ⇒ v_e por la pendiente y T con m₀ nominal; t₁ = t₀ + m_prop·v_e/T.
    Devuelve None si las dos lecturas no caen en la misma etapa guiada."""
    ctx = make_context()
    t_a = ctx.subtract(t_here, sample_dt)
    t_b = ctx.subtract(t_here, Decimal("1E-9"))  # justo antes de t: dentro del tramo aunque t sea un corte
    a2, sg2 = _sensed_acceleration(p_true, t_b)
    if "stage" not in sg2 or t_a < sg2["t0"]:
        return None
    a1, sg1 = _sensed_acceleration(p_true, t_a)
    if sg1 is not sg2:
        return None
    inv_slope = ctx.subtract(ctx.divide(Decimal(1), a1), ctx.divide(Decimal(1), a2))
    if inv_slope <= 0:
        raise ControlError(ControlStatus.INCONSISTENT, "acelerómetro: la aceleración no crece en la etapa")
    ve = ctx.divide(ctx.subtract(t_b, t_a), inv_slope)
    return {"stage": sg2["stage"], "t0": sg2["t0"], "ve": ve, "a": a2, "t": t_b,
            "prop": stages[sg2["stage"] - 1].propellant_kg}


def _apply_estimate(p: dict, est: dict) -> Decimal:
    """Sustituye en el modelo nominal la etapa estimada (empuje, gasto, inicio y fin) y desplaza las
    siguientes; devuelve el apagado estimado."""
    ctx = make_context()
    shift = None
    for sg in p["segments"]:
        if sg.get("stage") == est["stage"]:
            m0 = sg["m0"]
            thrust = ctx.divide(m0, ctx.add(ctx.divide(Decimal(1), est["a"]),
                                            ctx.divide(ctx.subtract(est["t"], est["t0"]), est["ve"])))
            mdot = ctx.divide(thrust, est["ve"])
            t1 = ctx.add(est["t0"], ctx.divide(est["prop"], mdot))
            shift = ctx.subtract(t1, sg["t1"])
            sg.update(t0=est["t0"], t1=t1, thrust=thrust, mdot=mdot)
        elif shift is not None:
            sg.update(t0=ctx.add(sg["t0"], shift), t1=ctx.add(sg["t1"], shift))
    return p["segments"][-1]["t1"]


@dataclass(frozen=True)
class ClosedLoopAscent:
    planned: TargetedAscent
    updates: tuple                  # ((t, φ₀, φ₁, t_fin), ...) leyes vigentes desde t, normalizadas a t_fin
    open_loop_altitude_error_m: Decimal
    open_loop_gamma_error_rad: Decimal
    altitude_error_m: Decimal
    gamma_error_rad: Decimal
    burnout_speed_m_s: Decimal
    checks: tuple
    hypotheses: tuple = ("vehículo «real» con empuje × thrust_factor, Isp × isp_factor, Cd × cd_factor y carga "
                         "útil + payload_delta_kg; el guía no conoce estas diferencias",
                         "el guía re-planifica con el modelo nominal desde la posición y velocidad reales "
                         "(sin ruido de medida); la masa y los tiempos de etapa los toma del modelo nominal",
                         "ley de tangente lineal normalizada con los tiempos nominales; re-guiado en los "
                         "instantes dados o periódico hasta freeze_before_s antes del apagado nominal",
                         "navegación: sesgo fijo opcional (radial y de velocidad) en el estado que usa el guía; "
                         "acelerómetro ideal",
                         "con solo el acelerómetro, un error de empuje y uno de masa de la etapa con la misma v_e "
                         "dan las mismas lecturas: estimate_thrust supone la masa nominal")

    @property
    def verified(self) -> bool:
        return bool(self.checks) and all(c.passed for c in self.checks)


def closed_loop_linear_tangent(stages, payload_kg: Decimal, cd: Decimal, area_m2: Decimal, pitch_time_s: Decimal,
                               kick_rad: Decimal, mu_m3_s2: Decimal, body_radius_m: Decimal, *, from_stage: int,
                               target_altitude_m: Decimal, thrust_factor: Decimal = Decimal(1),
                               update_times_s: tuple | None = None, update_period_s: Decimal | None = None,
                               freeze_before_s: Decimal = Decimal(20), isp_factor: Decimal | None = None,
                               cd_factor: Decimal = Decimal(1), payload_delta_kg: Decimal = Decimal(0),
                               estimate_thrust: bool = False, sample_dt_s: Decimal = Decimal(10),
                               nav_radial_error_m: Decimal = Decimal(0), nav_speed_error_m_s: Decimal = Decimal(0),
                               target_gamma_rad: Decimal = Decimal(0),
                               rotation_rate_rad_s: Decimal = Decimal(0), latitude_rad: Decimal = Decimal(0),
                               dt_s: Decimal = Decimal(1), altitude_tol_m: Decimal = Decimal(2000),
                               gamma_tol_rad: Decimal = Decimal("0.002"), max_iterations: int = 20) -> ClosedLoopAscent:
    ctx = make_context()
    k = _pos(thrust_factor, "factor de empuje")
    k_isp = k if isp_factor is None else _pos(isp_factor, "factor de Isp")
    k_cd = _dec(cd_factor, "factor de Cd")
    if k_cd < 0:
        raise ControlError(ControlStatus.INVALID, "factor de Cd >= 0")
    payload_true = ctx.add(_dec(payload_kg, "carga útil"), _dec(payload_delta_kg, "Δ carga útil"))
    if payload_true < 0:
        raise ControlError(ControlStatus.INVALID, "carga útil real >= 0")
    if (update_times_s is None) == (update_period_s is None):
        raise ControlError(ControlStatus.INVALID, "re-guiado: da los instantes o el periodo (uno solo)")
    h_t, g_t = _pos(target_altitude_m, "altitud objetivo"), _dec(target_gamma_rad, "γ objetivo")
    common = (payload_kg, cd, area_m2, pitch_time_s, kick_rad, mu_m3_s2, body_radius_m, rotation_rate_rad_s,
              latitude_rad, dt_s)
    common_true = (payload_true, ctx.multiply(_dec(cd, "Cd"), k_cd)) + common[2:]
    planned = target_linear_tangent(stages, *common[:7], from_stage=from_stage, target_altitude_m=h_t,
                                    target_gamma_rad=g_t, rotation_rate_rad_s=rotation_rate_rad_s,
                                    latitude_rad=latitude_rad, dt_s=dt_s, max_iterations=max_iterations)
    true_stages = tuple(AscentStage(ctx.multiply(sg.thrust_n, k), ctx.multiply(sg.isp_s, k_isp), sg.propellant_kg,
                                    sg.dry_kg) for sg in stages)
    g_plan = planned.guidance
    # Tiempos de la ley: los del modelo nominal (el guía no conoce los del vehículo real).
    p_nom0, _, _, _, _, _ = _prepare(stages, *common, G0, g_plan)
    tb_law = p_nom0["segments"][-1]["t1"]
    ts_law = next(sg["t0"] for sg in p_nom0["segments"] if sg.get("stage") == from_stage)
    # Lazo abierto: el vehículo real vuela la ley planificada sin corregir.
    p_ol, dt, _, _, _, rb = _prepare(true_stages, *common_true, G0, g_plan)
    _apply_law(p_ol, from_stage, ts_law, tb_law, g_plan.pitch_start_rad, g_plan.pitch_end_rad)
    s_ol, _, _, _ = _integrate(p_ol, dt)
    r_ol, _, gam_ol = _burnout(s_ol)
    tb_true = p_ol["segments"][-1]["t1"]
    ts_true = next(sg["t0"] for sg in p_ol["segments"] if sg.get("stage") == from_stage)
    lo, hi = max(ts_law, ts_true), min(tb_law, tb_true)
    if update_period_s is not None:
        per, frz = _pos(update_period_s, "periodo de re-guiado"), _dec(freeze_before_s, "congelación")
        if frz < 0:
            raise ControlError(ControlStatus.INVALID, "congelación >= 0")
        times, u = [], ctx.add(lo, per)
        while u < ctx.subtract(tb_law, frz) and u < tb_true:
            times.append(u)
            u = ctx.add(u, per)
        if not times:
            raise ControlError(ControlStatus.INVALID, "re-guiado: el periodo no deja ningún instante")
    else:
        times = []
        for u in update_times_s:
            uu = _dec(u, "instante de re-guiado")
            if not lo < uu < hi:
                raise ControlError(ControlStatus.INVALID, "re-guiado: instantes dentro de la fase guiada")
            times.append(uu)
        if times != sorted(times) or len(set(times)) != len(times):
            raise ControlError(ControlStatus.INVALID, "re-guiado: instantes crecientes y distintos")
    # Lazo cerrado.
    p_true, _, _, _, _, _ = _prepare(true_stages, *common_true, G0, g_plan)
    law = (ts_law, g_plan.pitch_start_rad, g_plan.pitch_end_rad, tb_law)
    updates = [law]
    sdt = _pos(sample_dt_s, "intervalo del acelerómetro")
    dr_nav, dv_nav = _dec(nav_radial_error_m, "error radial de navegación"), _dec(nav_speed_error_m_s,
                                                                               "error de velocidad de navegación")
    s_true, t_now = None, Decimal(0)
    for u in times + [None]:
        p_true["start"] = None if s_true is None else (s_true, t_now)
        p_true["stop"] = u
        _apply_law(p_true, from_stage, law[0], law[3], law[1], law[2])
        s_true, _, t_now, _ = _integrate(p_true, dt)
        if u is None:
            break
        t_here = t_now
        here = _nav_state(s_true, dr_nav, dv_nav)  # lo que el guía cree (navegación con sesgo)
        est = _estimate_stage(p_true, t_here, sdt, stages) if estimate_thrust else None
        if est is not None:
            p_tmp, _, _, _, _, _ = _prepare(stages, *common, G0, g_plan)
            tb_cur = _apply_estimate(p_tmp, est)
        else:
            tb_cur = law[3]

        def fun(x, here=here, t_here=t_here, est=est, tb_cur=tb_cur):
            p_nom, _, _, _, _, _ = _prepare(stages, *common, G0, LinearTangentGuidance(from_stage, x[0], x[1]))
            if est is not None:
                _apply_estimate(p_nom, est)
            _apply_law(p_nom, from_stage, t_here, tb_cur, x[0], x[1])
            p_nom["start"] = (here, t_here)
            s_end, _, _, _ = _integrate(p_nom, dt)
            r_e, _, g_e = _burnout(s_end)
            return (ctx.divide(ctx.subtract(ctx.subtract(r_e, rb), h_t), Decimal(100000)), ctx.subtract(g_e, g_t))

        # Punto de partida: la ley vigente evaluada en este instante.
        frac = ctx.divide(ctx.subtract(t_here, law[0]), ctx.subtract(law[3], law[0]))
        tan_now = ctx.add(ctx.divide(decimal_sin(law[1]), decimal_cos(law[1])), ctx.multiply(frac, ctx.subtract(
            ctx.divide(decimal_sin(law[2]), decimal_cos(law[2])), ctx.divide(decimal_sin(law[1]), decimal_cos(law[1])))))
        x0 = [decimal_atan2(tan_now, Decimal(1)), law[2]]
        x, _, _ = _newton2(fun, x0, max_iterations, (Decimal("0.0001"), Decimal("1E-5")))
        law = (t_here, x[0], x[1], tb_cur)
        updates.append(law)
    r_f, v_f, gam_f = _burnout(s_true)
    h_err = ctx.subtract(ctx.subtract(r_f, rb), h_t)
    g_err = ctx.subtract(gam_f, g_t)
    ol_h = ctx.subtract(ctx.subtract(r_ol, rb), h_t)
    ol_g = ctx.subtract(gam_ol, g_t)
    checks = (compare_abs("altitud de apagado (lazo cerrado) = objetivo", h_err, Decimal(0), altitude_tol_m),
              compare_abs("γ de apagado (lazo cerrado) = objetivo", g_err, Decimal(0), gamma_tol_rad))
    return ClosedLoopAscent(planned, tuple(updates), ol_h, ol_g, h_err, g_err, v_f, checks)
