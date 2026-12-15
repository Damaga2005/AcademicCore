"""Ascenso de lanzamiento: MaxQ determinista y Monte Carlo de dispersión.

Capa 223: módulo extraído de spacecraft_systems.py por tema (ver AGENTS.md, «Module organization»).
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass
from academic_core.domain.circuits.control.errors import ControlStatus
from .spacecraft_common import _f, _fail
from .rocket import standard_atmosphere
from .us76_upper import upper_atmosphere
from decimal import Decimal as _Decimal


@dataclass(frozen=True)
class LaunchAscentResult:
    liftoff: bool
    burn_time_s: float
    burnout_speed_m_s: float
    burnout_altitude_m: float
    apogee_m: float
    time_to_apogee_s: float
    max_q_pa: float
    max_q_time_s: float
    max_q_altitude_m: float
    max_mach: float
    max_axial_load_g: float
    steps: int
    atmosphere_model: str = "exponential"

def launch_ascent_maxq(*, initial_mass_kg: object, propellant_mass_kg: object,
                       thrust_n: object, mass_flow_kg_s: object,
                       cd_area_m2: object, step_s: object = 1.0,
                       initial_altitude_m: object = 0,
                       rho0_kg_m3: object = 1.225,
                       scale_height_m: object = 8500,
                       earth_radius_m: object = 6371000,
                       mu_m3_s2: object = 398600441800000,
                       temperature_k: object = 288.15,
                       gamma_atm: object = 1.4,
                       r_gas_j_kg_k: object = 287.05,
                       max_duration_s: object = 3600,
                       wind_vertical_m_s: object = 0.0,
                       wind_horizontal_m_s: object = 0.0,
                       atmosphere_model: object = "exponential") -> LaunchAscentResult:
    """Ascenso vertical 1-GDL con empuje constante hasta consumir el
    propelente (ṁ constante), arrastre D = ½ρ(h)v|v|·CdA con atmósfera
    exponencial ρ = ρ₀·exp(−h/H) como datos, gravedad μ/(R+h)² y costa
    tras el burnout hasta el apogeo. Reporta velocidad/altitud al burnout,
    apogeo, Max-Q (con refinado parabólico del muestreo), Mach máximo
    (atmósfera isoterma como dato) y carga axial máxima en el quemado.
    Atmósfera (AE-LCH-002, capa 283): "exponential" (defecto, bit a bit el
    modelo previo) o "us76" (densidad de la tabla US76 embebida en
    `rocket.standard_atmosphere` hasta 86 km y `us76_upper` hasta 1000 km,
    0 por encima; en este modo `rho0` actúa como factor de escala sobre
    la densidad estándar a nivel del mar de 1,225 kg/m³, declarado).
    RK4 de paso fijo en float; sin giro (eso es AS-25/gravity-turn,
    modelo aparte). Viento como dato (capa 261): componente vertical
    ``wind_vertical_m_s`` y horizontal ``wind_horizontal_m_s`` (aire en
    movimiento inercial constante); el arrastre axial usa v_rel =
    (v-vertical, -viento_horizontal), q y Mach se informan sobre
    |v_rel|; con viento cero se reproduce el modelo previo bit a bit."""
    m0 = _f(initial_mass_kg, "masa inicial")
    prop = _f(propellant_mass_kg, "masa de propelente")
    thrust = _f(thrust_n, "empuje")
    mdot = _f(mass_flow_kg_s, "gasto másico")
    cd_a = _f(cd_area_m2, "Cd·A")
    step = _f(step_s, "paso")
    h0 = _f(initial_altitude_m, "altitud inicial")
    rho0 = _f(rho0_kg_m3, "ρ0")
    scale_h = _f(scale_height_m, "altura de escala")
    r_earth = _f(earth_radius_m, "radio del cuerpo")
    mu = _f(mu_m3_s2, "μ")
    temp = _f(temperature_k, "temperatura")
    gamma = _f(gamma_atm, "γ atmosférico")
    r_gas = _f(r_gas_j_kg_k, "R gas")
    max_dur = _f(max_duration_s, "duración máxima")
    wind_v = _f(wind_vertical_m_s, "viento vertical")
    wind_h = _f(wind_horizontal_m_s, "viento horizontal")
    if atmosphere_model not in ("exponential", "us76"):
        raise _fail(ControlStatus.INVALID, "atmosphere_model: exponential o us76")
    if min(m0, thrust, mdot, step, rho0, scale_h, r_earth, mu, temp,
           gamma, r_gas, max_dur) <= 0 or prop < 0 or h0 < 0 or cd_a < 0:
        raise _fail(ControlStatus.INVALID, "parámetros de ascenso no válidos")
    if prop > m0:
        raise _fail(ControlStatus.INVALID, "propelente mayor que la masa inicial")
    burn_time = prop / mdot if prop > 0 else 0.0
    g0_surface = mu / (r_earth + h0) ** 2
    if thrust <= m0 * g0_surface:
        return LaunchAscentResult(False, burn_time, 0.0, h0, h0, 0.0, 0.0, 0.0,
                                  h0, 0.0, thrust / (m0 * 9.80665), 0, atmosphere_model)
    sound = math.sqrt(gamma * r_gas * temp)

    def _rho(h):
        if atmosphere_model == "exponential":
            return rho0 * math.exp(-h / scale_h)
        if h <= 0:
            base = float(standard_atmosphere(_Decimal(0)).density_kg_m3)
        elif h <= 86000:
            base = float(standard_atmosphere(_Decimal(str(h))).density_kg_m3)
        elif h <= 1000000:
            base = float(upper_atmosphere(_Decimal(str(h))).density_kg_m3)
        else:
            return 0.0
        return base * (rho0 / 1.225)

    def deriv(state, t):
        h, v, m = state
        rho = _rho(h)
        if wind_v == 0.0 and wind_h == 0.0:
            drag = 0.5 * rho * v * abs(v) * cd_a
        else:
            vrel_v = v - wind_v
            vrel_mag = math.sqrt(vrel_v * vrel_v + wind_h * wind_h)
            drag = 0.5 * rho * vrel_mag * vrel_v * cd_a
        burning = t < burn_time
        thrust_now = thrust if burning else 0.0
        mdot_now = mdot if burning else 0.0
        g = mu / (r_earth + h) ** 2
        return (v, (thrust_now - drag) / m - g, -mdot_now), drag, rho

    state = [h0, 0.0, m0]
    t = 0.0
    samples = [(0.0, h0, 0.0, 0.0, 0.0, thrust / (m0 * 9.80665))]
    burnout = None
    apogee = None
    steps = 0
    while t < max_dur and steps < 2_000_000:
        h_step = min(step, max_dur - t)
        k1, drag1, rho1 = deriv(state, t)
        s2 = [state[i] + 0.5 * h_step * k1[i] for i in range(3)]
        k2, _d2, _r2 = deriv(s2, t + 0.5 * h_step)
        s3 = [state[i] + 0.5 * h_step * k2[i] for i in range(3)]
        k3, _d3, _r3 = deriv(s3, t + 0.5 * h_step)
        s4 = [state[i] + h_step * k3[i] for i in range(3)]
        k4, _d4, _r4 = deriv(s4, t + h_step)
        prev_h, prev_v = state[0], state[1]
        state = [state[i] + h_step * (k1[i] + 2 * k2[i] + 2 * k3[i] + k4[i]) / 6.0
                 for i in range(3)]
        t += h_step
        steps += 1
        h_now, v_now, m_now = state
        rho_now = _rho(h_now)
        if wind_v == 0.0 and wind_h == 0.0:
            q_now = 0.5 * rho_now * v_now * v_now
            drag_now = 0.5 * rho_now * v_now * abs(v_now) * cd_a
            vrel_now = abs(v_now)
        else:
            vrel_v_now = v_now - wind_v
            vrel_now = math.sqrt(vrel_v_now * vrel_v_now + wind_h * wind_h)
            q_now = 0.5 * rho_now * vrel_now * vrel_now
            drag_now = 0.5 * rho_now * vrel_now * vrel_v_now * cd_a
        thrust_now = thrust if t <= burn_time else 0.0
        load_now = (thrust_now - drag_now) / (m_now * 9.80665)
        samples.append((t, h_now, v_now, q_now, vrel_now / sound, load_now))
        if burnout is None and t >= burn_time:
            burnout = (t, h_now, v_now)
        if burnout is not None and prev_v > 0 >= v_now and apogee is None:
            frac = prev_v / (prev_v - v_now)
            apogee = (samples[-2][0] + frac * h_step,
                      prev_h + frac * (h_now - prev_h))
            break
    if burnout is None:
        burnout = (samples[-1][0], samples[-1][1], samples[-1][2])
    if apogee is None:
        apogee = (samples[-1][0], samples[-1][1])
    # Max-Q con refinado parabólico sobre la muestra máxima.
    idx = max(range(len(samples)), key=lambda i: samples[i][3])
    t_q, h_q, q_max = samples[idx][0], samples[idx][1], samples[idx][3]
    if 0 < idx < len(samples) - 1:
        t0_, t1_, t2_ = samples[idx - 1][0], samples[idx][0], samples[idx + 1][0]
        q0_, q1_, q2_ = samples[idx - 1][3], samples[idx][3], samples[idx + 1][3]
        denom = (q0_ - 2 * q1_ + q2_)
        if denom != 0.0:
            delta = 0.5 * (q0_ - q2_) / denom * (t1_ - t0_)
            if t0_ <= t1_ + delta <= t2_:
                t_q = t1_ + delta
                q_max = q1_ - 0.25 * (q0_ - q2_) * delta / (t1_ - t0_)
    burn_samples = [s for s in samples if s[0] <= burn_time + step]
    max_load = max((s[5] for s in burn_samples), default=0.0)
    max_mach = max(s[4] for s in samples)
    return LaunchAscentResult(True, burn_time, burnout[2], burnout[1],
                              apogee[1], apogee[0], q_max, t_q, h_q,
                              max_mach, max_load, steps, atmosphere_model)

def _percentile_linear(sorted_vals, p):
    if not sorted_vals:
        raise _fail(ControlStatus.INVALID, "percentil sin muestras")
    if len(sorted_vals) == 1:
        return sorted_vals[0]
    pos = p * (len(sorted_vals) - 1)
    lo = int(math.floor(pos))
    hi = min(lo + 1, len(sorted_vals) - 1)
    frac = pos - lo
    return sorted_vals[lo] * (1.0 - frac) + sorted_vals[hi] * frac

@dataclass(frozen=True)
class LaunchAscentMonteCarloResult:
    num_samples: int
    seed: int
    liftoff_count: int
    deterministic: object
    apogee_mean_m: float
    apogee_min_m: float
    apogee_max_m: float
    apogee_std_m: float
    apogee_p05_m: float
    apogee_p95_m: float
    max_q_mean_pa: float
    max_q_min_pa: float
    max_q_max_pa: float
    max_q_std_pa: float
    max_q_p05_pa: float
    max_q_p95_pa: float
    burnout_speed_mean_m_s: float
    samples: tuple

def launch_ascent_monte_carlo(*, initial_mass_kg: object,
                              propellant_mass_kg: object,
                              thrust_n: object, mass_flow_kg_s: object,
                              cd_area_m2: object, step_s: object = 1.0,
                              initial_altitude_m: object = 0,
                              rho0_kg_m3: object = 1.225,
                              scale_height_m: object = 8500,
                              earth_radius_m: object = 6371000,
                              mu_m3_s2: object = 398600441800000,
                              temperature_k: object = 288.15,
                              gamma_atm: object = 1.4,
                              r_gas_j_kg_k: object = 287.05,
                              max_duration_s: object = 3600,
                              num_samples: int = 200, seed: int = 7,
                              thrust_sigma_rel: object = 0.02,
                              rho0_sigma_rel: object = 0.10,
                              cd_area_sigma_rel: object = 0.05,
                              wind_vertical_m_s: object = 0.0,
                              wind_horizontal_m_s: object = 0.0,
                              wind_horizontal_sigma_m_s: object = 0.0,
                              atmosphere_model: object = "exponential"
                              ) -> LaunchAscentMonteCarloResult:
    """Dispersión Monte Carlo del ascenso vertical (AE-LCH-002, capa 74):
    reutiliza `launch_ascent_maxq` muestreando factores gaussianos
    multiplicativos (media 1, sigmas relativas como datos) sobre empuje,
    ρ0 y Cd·A con semilla fija; el gasto másico queda nominal (declarado:
    el tiempo de quemado no se dispersa aquí); el viento es un escenario
    fijo como dato (vertical/horizontal, capa 261) más dispersión
    gaussiana opcional de la componente horizontal por muestra
    (`wind_horizontal_sigma_m_s`, registrada como 10.º componente de
    cada muestra, 0,0 si sigma es 0). El guiado es el vertical 1-GDL
    declarado. Con sigmas 0 cada muestra es idéntica al determinista
    con el mismo viento.
    Percentiles por interpolación lineal sobre la muestra ordenada."""
    if isinstance(num_samples, bool) or not isinstance(num_samples, int) \
            or not 1 <= num_samples <= 10000:
        raise _fail(ControlStatus.INVALID, "num_samples: entero en [1, 10000]")
    if isinstance(seed, bool) or not isinstance(seed, int):
        raise _fail(ControlStatus.INVALID, "seed: entero")
    sig_t = _f(thrust_sigma_rel, "sigma de empuje")
    sig_r = _f(rho0_sigma_rel, "sigma de rho0")
    sig_c = _f(cd_area_sigma_rel, "sigma de CdA")
    if not (0.0 <= sig_t < 0.5 and 0.0 <= sig_r < 0.5
            and 0.0 <= sig_c < 0.5):
        raise _fail(ControlStatus.INVALID, "sigmas relativas en [0, 0.5)")
    sig_wh = _f(wind_horizontal_sigma_m_s, "sigma de viento horizontal")
    if sig_wh < 0.0 or not math.isfinite(sig_wh):
        raise _fail(ControlStatus.INVALID, "sigma de viento horizontal >= 0")
    base = dict(initial_mass_kg=_f(initial_mass_kg, "masa inicial"),
                propellant_mass_kg=_f(propellant_mass_kg, "propelente"),
                thrust_n=_f(thrust_n, "empuje"),
                mass_flow_kg_s=_f(mass_flow_kg_s, "gasto másico"),
                cd_area_m2=_f(cd_area_m2, "Cd·A"), step_s=_f(step_s, "paso"),
                initial_altitude_m=_f(initial_altitude_m, "altitud inicial"),
                rho0_kg_m3=_f(rho0_kg_m3, "rho0"),
                scale_height_m=_f(scale_height_m, "altura de escala"),
                earth_radius_m=_f(earth_radius_m, "radio del cuerpo"),
                mu_m3_s2=_f(mu_m3_s2, "mu"),
                temperature_k=_f(temperature_k, "temperatura"),
                gamma_atm=_f(gamma_atm, "gamma atmosférico"),
                r_gas_j_kg_k=_f(r_gas_j_kg_k, "R gas"),
                max_duration_s=_f(max_duration_s, "duración máxima"),
                wind_vertical_m_s=_f(wind_vertical_m_s, "viento vertical"),
                wind_horizontal_m_s=_f(wind_horizontal_m_s, "viento horizontal"),
                atmosphere_model=atmosphere_model)
    deterministic = launch_ascent_maxq(**base)
    rng = random.Random(seed)

    def draw(sigma):
        for _try in range(1000):
            factor = rng.gauss(1.0, sigma)
            if factor > 0.05:
                return factor
        raise _fail(ControlStatus.INVALID, "factor de dispersión no válido")

    samples = []
    liftoffs = 0
    for _i in range(num_samples):
        f_t, f_r, f_c = draw(sig_t), draw(sig_r), draw(sig_c)
        kw = dict(base)
        kw["thrust_n"] = base["thrust_n"] * f_t
        kw["rho0_kg_m3"] = base["rho0_kg_m3"] * f_r
        kw["cd_area_m2"] = base["cd_area_m2"] * f_c
        wind_h_draw = rng.gauss(0.0, sig_wh) if sig_wh > 0.0 else 0.0
        kw["wind_horizontal_m_s"] = base["wind_horizontal_m_s"] + wind_h_draw
        r = launch_ascent_maxq(**kw)
        liftoffs += 1 if r.liftoff else 0
        samples.append((f_t, f_r, f_c, r.apogee_m, r.max_q_pa,
                        r.burnout_speed_m_s, r.max_axial_load_g,
                        r.max_mach, r.liftoff, wind_h_draw))

    def stats(idx):
        vals = sorted(s[idx] for s in samples)
        mean = sum(vals) / len(vals)
        var = sum((v - mean) ** 2 for v in vals) / len(vals)
        return (mean, vals[0], vals[-1], math.sqrt(var),
                _percentile_linear(vals, 0.05),
                _percentile_linear(vals, 0.95))

    a_mean, a_min, a_max, a_std, a_p05, a_p95 = stats(3)
    q_mean, q_min, q_max, q_std, q_p05, q_p95 = stats(4)
    v_mean = sum(s[5] for s in samples) / len(samples)
    return LaunchAscentMonteCarloResult(
        num_samples, seed, liftoffs, deterministic,
        a_mean, a_min, a_max, a_std, a_p05, a_p95,
        q_mean, q_min, q_max, q_std, q_p05, q_p95,
        v_mean, tuple(samples))
