"""Benchmarks de fidelidad de propagacion, ajuste balistico y rendimiento.

Capa 255: modulo extraido de advanced_orbit.py por tema (ver AGENTS.md, Module organization).
"""

from __future__ import annotations

import time
import math
from academic_core.domain.circuits.control.errors import ControlStatus
from academic_core.domain.circuits.math import decimal_atan2, decimal_pi, decimal_sqrt, make_context
from academic_core.domain.circuits.orbital.state_vector import propagate_state
from dataclasses import dataclass
from decimal import Decimal
from .collision_avoidance import collision_probability
from .constellations_tle import sgp4_propagate_tle_lines
from .fem_structures import fem_beam_analysis
from .orbit_common import D, _D, _cross, _dec, _dot, _fail, _nonneg, _norm, _pos, _sub, _vec3
from .orbit_perturbations import PerturbedAcceleration, rk4_propagate


@dataclass(frozen=True)
class FidelityBenchmarkResult:
    samples: int
    duration_s: Decimal
    step_s: Decimal
    kepler_final_r_m: tuple
    rk4_2body_final_r_m: tuple
    rk4_full_final_r_m: tuple
    div_kepler_rk42_final_km: Decimal
    div_kepler_rk42_max_km: Decimal
    div_kepler_rk42_rms_km: Decimal
    div_kepler_full_final_km: Decimal
    div_kepler_full_max_km: Decimal
    div_kepler_full_rms_km: Decimal
    div_full_vs_2body_final_km: Decimal

def propagation_fidelity_benchmark(*, r0_m: tuple, v0_m_s: tuple,
                                   mu_m3_s2: object, duration_s: object,
                                   step_s: object, j2: object = None,
                                   body_radius_m: object = None,
                                   ballistic_coefficient_kg_m2: object = None,
                                   density_reference_kg_m3: object = None,
                                   density_reference_altitude_m: object = None,
                                   density_scale_height_m: object = None,
                                   sample_every_steps: int = 10) -> FidelityBenchmarkResult:
    """Benchmark de fidelidad de propagación (Oleada 6): mismo estado inicial
    propagado con (a) Kepler analítico dos-cuerpos del motor, (b) RK4 con
    solo gravedad puntual y (c) RK4 con la pila de fuerzas completa
    (`PerturbedAcceleration`: J2/arrastre según datos). Divergencias en km
    (final/máxima/RMS sobre muestras) entre modelos: (a)-(b) aisla el error
    del integrador RK4 al paso dado; (a)-(c) mide el efecto físico de las
    perturbaciones. Determinista para paso/duración dados."""
    r0 = _vec3(r0_m, "r0")
    v0 = _vec3(v0_m_s, "v0")
    mu = _pos(mu_m3_s2, "mu")
    duration = _pos(duration_s, "duración")
    step = _pos(step_s, "paso")
    if isinstance(sample_every_steps, bool) or not isinstance(sample_every_steps, int) \
            or sample_every_steps < 1:
        raise _fail(ControlStatus.INVALID, "sample_every_steps: entero >= 1")
    j2_v = None if j2 is None else _nonneg(j2, "J2")
    radius_v = None if body_radius_m is None else _pos(body_radius_m, "radio del cuerpo")
    ballistic_v = None if ballistic_coefficient_kg_m2 is None else _pos(
        ballistic_coefficient_kg_m2, "coeficiente balístico")
    dens_v = None if density_reference_kg_m3 is None else _nonneg(
        density_reference_kg_m3, "densidad de referencia")
    dens_alt_v = None if density_reference_altitude_m is None else _dec(
        density_reference_altitude_m, "altitud de referencia")
    dens_h_v = None if density_scale_height_m is None else _pos(
        density_scale_height_m, "altura de escala")
    ctx = make_context()
    accel_2b = PerturbedAcceleration(mu_m3_s2=mu)
    accel_full = PerturbedAcceleration(
        mu_m3_s2=mu, j2=j2_v, body_radius_m=radius_v,
        ballistic_coefficient_kg_m2=ballistic_v,
        density_reference_kg_m3=dens_v,
        density_reference_altitude_m=dens_alt_v,
        density_scale_height_m=dens_h_v)
    seg_len = ctx.multiply(step, Decimal(sample_every_steps))
    n_seg = int(ctx.divide(duration, seg_len).to_integral_value(rounding="ROUND_CEILING"))
    if n_seg < 1:
        n_seg = 1
    seg = ctx.divide(duration, Decimal(n_seg))
    r_2b, v_2b = r0, v0
    r_fu, v_fu = r0, v0
    divs_2b = []
    divs_fu = []
    r_kep = r0
    for i in range(1, n_seg + 1):
        t_i = ctx.multiply(seg, Decimal(i))
        kep = propagate_state(r0, v0, t_i, mu)
        r_kep = _vec3(kep.r_vec, "r Kepler")
        t_start = ctx.multiply(seg, Decimal(i - 1))
        out_2b = rk4_propagate(accel_2b, r_2b, v_2b, seg, step, t_start)
        r_2b, v_2b = _vec3(out_2b.r_vec_m, "r RK4 2b"), _vec3(out_2b.v_vec_m_s, "v RK4 2b")
        out_fu = rk4_propagate(accel_full, r_fu, v_fu, seg, step, t_start)
        r_fu, v_fu = _vec3(out_fu.r_vec_m, "r RK4 full"), _vec3(out_fu.v_vec_m_s, "v RK4 full")
        divs_2b.append(_norm(ctx, _sub(ctx, r_2b, r_kep)))
        divs_fu.append(_norm(ctx, _sub(ctx, r_fu, r_kep)))

    def _metrics(divs):
        final = divs[-1]
        maxv = max(divs)
        rms = decimal_sqrt(ctx.divide(
            sum((ctx.multiply(d, d) for d in divs), _D(0)), Decimal(len(divs))))
        return (final, maxv, rms)

    f_2b, m_2b, r_2b_rms = _metrics(divs_2b)
    f_fu, m_fu, r_fu_rms = _metrics(divs_fu)
    km = Decimal(1000)
    return FidelityBenchmarkResult(
        n_seg, duration, step, r_kep, r_2b, r_fu,
        ctx.divide(f_2b, km), ctx.divide(m_2b, km), ctx.divide(r_2b_rms, km),
        ctx.divide(f_fu, km), ctx.divide(m_fu, km), ctx.divide(r_fu_rms, km),
        ctx.divide(_norm(ctx, _sub(ctx, r_fu, r_2b)), km))

@dataclass(frozen=True)
class BallisticFitResult:
    ballistic_coefficient_kg_m2: Decimal
    initial_guess_kg_m2: Decimal
    rms_residual_m: Decimal
    max_residual_m: Decimal
    iterations: int
    converged: bool
    observations_used: int

def fit_ballistic_coefficient(*, r0_m: tuple, v0_m_s: tuple, mu_m3_s2: object,
                              observations: tuple, initial_guess_kg_m2: object,
                              body_radius_m: object,
                              density_reference_kg_m3: object,
                              density_reference_altitude_m: object,
                              density_scale_height_m: object,
                              step_s: object,
                              max_iterations: int = 25) -> BallisticFitResult:
    """Calibración del coeficiente balístico (Oleada 6) por Gauss-Newton
    sobre altitudes observadas: el modelo directo propaga con la pila de
    fuerzas del motor (gravedad + arrastre exponencial como datos) por
    segmentos entre observaciones; el parámetro único Bc se actualiza con
    jacobiano por diferencias finitas y búsqueda lineal amortiguada.
    Las observaciones (t_s, altitud_m sobre el radio del cuerpo) son datos;
    el ruido de observación lo pone el llamante (aquí no se inventa)."""
    r0 = _vec3(r0_m, "r0")
    v0 = _vec3(v0_m_s, "v0")
    mu = _pos(mu_m3_s2, "mu")
    radius = _pos(body_radius_m, "radio del cuerpo")
    step = _pos(step_s, "paso")
    bc = _pos(initial_guess_kg_m2, "Bc inicial")
    rho_ref = _pos(density_reference_kg_m3, "densidad de referencia")
    alt_ref = _dec(density_reference_altitude_m, "altitud de referencia")
    scale_h = _pos(density_scale_height_m, "altura de escala")
    if isinstance(max_iterations, bool) or not isinstance(max_iterations, int) \
            or max_iterations < 1:
        raise _fail(ControlStatus.INVALID, "max_iterations: entero >= 1")
    obs = []
    prev_t = None
    for t_obs, alt_obs in observations:
        t_v = _pos(t_obs, "tiempo de observación")
        a_v = _dec(alt_obs, "altitud observada")
        if prev_t is not None and t_v <= prev_t:
            raise _fail(ControlStatus.INVALID,
                        "tiempos de observación estrictamente crecientes")
        prev_t = t_v
        obs.append((t_v, a_v))
    if len(obs) < 3:
        raise _fail(ControlStatus.INVALID, "se necesitan >= 3 observaciones")
    ctx = make_context()

    def modeled_altitudes(bc_val):
        accel = PerturbedAcceleration(
            mu_m3_s2=mu, ballistic_coefficient_kg_m2=bc_val,
            density_reference_kg_m3=rho_ref,
            density_reference_altitude_m=alt_ref,
            density_scale_height_m=scale_h, body_radius_m=radius)
        r_cur, v_cur = r0, v0
        prev = Decimal(0)
        out = []
        for t_obs, _a in obs:
            seg = rk4_propagate(accel, r_cur, v_cur,
                                ctx.subtract(t_obs, prev), step, prev)
            r_cur = _vec3(seg.r_vec_m, "r de segmento")
            v_cur = _vec3(seg.v_vec_m_s, "v de segmento")
            r_norm = _norm(ctx, r_cur)
            out.append(ctx.subtract(r_norm, radius))
            prev = t_obs
        return out

    def residuals(bc_val):
        modeled = modeled_altitudes(bc_val)
        return [ctx.subtract(modeled[i], obs[i][1]) for i in range(len(obs))]

    def rms_of(res):
        return decimal_sqrt(ctx.divide(
            sum((ctx.multiply(v, v) for v in res), _D(0)), Decimal(len(res))))

    guess0 = bc
    res = residuals(bc)
    rms = rms_of(res)
    rms_initial = rms
    converged = False
    iterations = 0
    for iterations in range(1, max_iterations + 1):
        bc_pert = ctx.multiply(bc, _D("1.001"))
        res_p = residuals(bc_pert)
        delta_bc = ctx.subtract(bc_pert, bc)
        jac = [ctx.divide(ctx.subtract(res_p[i], res[i]), delta_bc)
               for i in range(len(obs))]
        denom = sum((ctx.multiply(j, j) for j in jac), _D(0))
        if denom == 0:
            break
        numer = sum((ctx.multiply(jac[i], res[i]) for i in range(len(obs))), _D(0))
        step_bc = ctx.minus(ctx.divide(numer, denom))
        scale = _D(1)
        accepted = False
        for _try in range(12):
            cand = ctx.add(bc, ctx.multiply(scale, step_bc))
            if cand <= 0:
                scale = ctx.divide(scale, 2)
                continue
            res_c = residuals(cand)
            rms_c = rms_of(res_c)
            if rms_c < rms:
                rel_change = ctx.abs(ctx.divide(
                    ctx.multiply(scale, step_bc), bc)) if bc != 0 else _D(1)
                bc, res, rms = cand, res_c, rms_c
                accepted = True
                if rel_change < _D("1E-10"):
                    converged = True
                break
            scale = ctx.divide(scale, 2)
        if converged:
            break
        if not accepted:
            converged = rms < rms_initial * _D("0.3")
            break
    return BallisticFitResult(bc, guess0, rms, max(ctx.abs(v) for v in res),
                              iterations, converged, len(obs))

@dataclass(frozen=True)
class Sgp4ComparisonResult:
    samples: int
    duration_days: int
    final_div_num_sgp4_km: Decimal
    max_div_num_sgp4_km: Decimal
    final_div_kep_sgp4_km: Decimal
    max_div_kep_sgp4_km: Decimal
    nodal_regression_num_deg: Decimal
    nodal_regression_analytic_deg: Decimal
    sample_divergences: tuple

def sgp4_numerical_comparison(*, line1: str, line2: str,
                              whichconst: str = "wgs72",
                              duration_days: int = 7,
                              step_s: object = 60,
                              sample_every_days: int = 1) -> Sgp4ComparisonResult:
    """Comparación de modelos contra SGP4 (Oleada 6): desde el estado epoch
    SGP4 del TLE dado, propaga (a) Kepler analítico y (b) RK4 con gravedad
    + J2 (sin arrastre: SGP4 sí lo incluye vía Bstar, diferencia declarada)
    usando las constantes del sistema SGP4 elegido, y mide la divergencia
    en km contra SGP4 por muestras diarias. La regresión nodal numérica se
    contrasta con la tasa secular J2 de primer orden."""
    if not isinstance(line1, str) or not isinstance(line2, str) \
            or not line1.strip() or not line2.strip():
        raise _fail(ControlStatus.INVALID, "TLE: líneas 1 y 2 requeridas")
    if isinstance(duration_days, bool) or not isinstance(duration_days, int) \
            or duration_days < 1:
        raise _fail(ControlStatus.INVALID, "duration_days: entero >= 1")
    if isinstance(sample_every_days, bool) or not isinstance(sample_every_days, int) \
            or sample_every_days < 1 or duration_days % sample_every_days:
        raise _fail(ControlStatus.INVALID,
                    "sample_every_days debe dividir a duration_days")
    step = _pos(step_s, "paso RK4")
    from academic_core.domain.circuits.orbital.sgp4 import gravity_constants

    gc = gravity_constants(whichconst)
    ctx = make_context()
    mu = ctx.multiply(gc.mu_km3_s2, _D(1000000000))
    radius = ctx.multiply(gc.radius_earth_km, _D(1000))
    j2v = gc.j2
    epoch = sgp4_propagate_tle_lines(line1=line1, line2=line2, dt_s=_D(0),
                                     whichconst=whichconst)
    if epoch.decayed:
        raise _fail(ControlStatus.UNSUPPORTED, "el TLE ya decayó en el epoch")
    r0 = _vec3(epoch.position_m, "r epoch SGP4")
    v0 = _vec3(epoch.velocity_m_s, "v epoch SGP4")
    accel = PerturbedAcceleration(mu_m3_s2=mu, j2=j2v, body_radius_m=radius)
    seg_s = _D(86400) * Decimal(sample_every_days)
    n_seg = duration_days // sample_every_days
    r_num, v_num = r0, v0
    divs_num = []
    divs_kep = []
    omega0 = None
    r_num_final = r0
    v_num_final = v0
    for i in range(1, n_seg + 1):
        t_i = ctx.multiply(seg_s, Decimal(i))
        out = rk4_propagate(accel, r_num, v_num, seg_s, step,
                            ctx.multiply(seg_s, Decimal(i - 1)))
        r_num = _vec3(out.r_vec_m, "r numérico")
        v_num = _vec3(out.v_vec_m_s, "v numérico")
        r_num_final, v_num_final = r_num, v_num
        sgp4_i = sgp4_propagate_tle_lines(line1=line1, line2=line2, dt_s=t_i,
                                          whichconst=whichconst)
        if sgp4_i.decayed:
            raise _fail(ControlStatus.UNSUPPORTED,
                        f"decayó antes de la muestra {i}")
        r_sgp4 = _vec3(sgp4_i.position_m, "r SGP4")
        kep = propagate_state(r0, v0, t_i, mu)
        r_kep = _vec3(kep.r_vec, "r Kepler")
        divs_num.append(ctx.divide(_norm(ctx, _sub(ctx, r_num, r_sgp4)), _D(1000)))
        divs_kep.append(ctx.divide(_norm(ctx, _sub(ctx, r_kep, r_sgp4)), _D(1000)))
        if i == 1:
            h0 = _cross(ctx, r0, v0)
            omega0 = decimal_atan2(h0[0], ctx.minus(h0[1]))
    # Regresión nodal numérica (desenvolvida con la estimación analítica).
    h0 = _cross(ctx, r0, v0)
    hf = _cross(ctx, r_num_final, v_num_final)
    if omega0 is None:
        omega0 = decimal_atan2(h0[0], ctx.minus(h0[1]))
    omega_f = decimal_atan2(hf[0], ctx.minus(hf[1]))
    # Elementos osculantes epoch para la tasa secular analítica.
    r_n = _norm(ctx, r0)
    v2 = _dot(ctx, v0, v0)
    energy = ctx.subtract(ctx.divide(v2, 2), ctx.divide(mu, r_n))
    if energy >= 0:
        raise _fail(ControlStatus.UNSUPPORTED, "estado epoch no elíptico")
    a_sma = ctx.minus(ctx.divide(mu, ctx.multiply(2, energy)))
    p_semi = ctx.divide(ctx.multiply(_norm(ctx, h0), _norm(ctx, h0)), mu)
    cos_i = ctx.divide(h0[2], _norm(ctx, h0))
    n_mean = decimal_sqrt(ctx.divide(mu, ctx.power(a_sma, 3)))
    # Ωdot = -(3/2) J2 (Re/p)^2 n cos(i)
    omega_dot = ctx.minus(ctx.multiply(
        ctx.multiply(ctx.multiply(_D("1.5"), j2v),
                     ctx.power(ctx.divide(radius, p_semi), 2)),
        ctx.multiply(n_mean, cos_i)))
    total_s = ctx.multiply(_D(86400), Decimal(duration_days))
    analytic_rad = ctx.multiply(omega_dot, total_s)
    raw_diff = ctx.subtract(omega_f, omega0)
    two_pi = ctx.multiply(2, decimal_pi())
    k_rev = int(ctx.divide(ctx.subtract(analytic_rad, raw_diff), two_pi)
                .to_integral_value(rounding="ROUND_HALF_EVEN"))
    numeric_rad = ctx.add(raw_diff, ctx.multiply(two_pi, Decimal(k_rev)))
    deg = Decimal(180) / decimal_pi()
    samples = tuple((Decimal(i * sample_every_days), divs_num[i - 1],
                     divs_kep[i - 1]) for i in range(1, n_seg + 1))
    return Sgp4ComparisonResult(
        n_seg, duration_days, divs_num[-1], max(divs_num),
        divs_kep[-1], max(divs_kep),
        ctx.multiply(numeric_rad, deg), ctx.multiply(analytic_rad, deg),
        samples)

@dataclass(frozen=True)
class PerformanceRow:
    name: str
    size: int
    seconds_per_batch: float
    seconds_per_op: float

@dataclass(frozen=True)
class PerformanceBenchmarkResult:
    repeats: int
    rows: tuple
    kepler_scaling: float
    rk4_scaling: float
    fem_scaling: float

def engine_performance_benchmark(*, repeats: int = 5) -> PerformanceBenchmarkResult:
    """Benchmarks de rendimiento/escalabilidad del motor (Oleada 6): tiempos
    mínimo-de-reps (perf_counter) de cargas representativas — propagación
    Kepler Decimal, RK4 dos-cuerpos al duplicar pasos, integral de Pc y
    FEM de viga a dos tamaños — con ratios de escalado al duplicar trabajo.
    Los tiempos absolutos dependen de la máquina; los ratios son la señal
    (lineal ~2 al duplicar pasos, ~1 por llamada Kepler)."""
    if isinstance(repeats, bool) or not isinstance(repeats, int) or repeats < 1:
        raise _fail(ControlStatus.INVALID, "repeats: entero >= 1")
    mu = D("398600441800000")
    r0 = (D(7000000), D(0), D(0))
    v0 = (D(0), D(7546), D(0))

    def timed(fn):
        best = math.inf
        for _ in range(repeats):
            t0 = time.perf_counter()
            fn()
            best = min(best, time.perf_counter() - t0)
        return best

    def kepler_batch(n):
        def run():
            for _ in range(n):
                propagate_state(r0, v0, D(5000), mu)
        return run

    accel_2b = PerturbedAcceleration(mu_m3_s2=mu)

    def rk4_batch(step):
        def run():
            rk4_propagate(accel_2b, r0, v0, D(5000), step)
        return run

    cov3 = tuple(tuple(D(1000000) if i == j else D(0) for j in range(3))
                 for i in range(3))

    def pc_batch():
        for _ in range(10):
            collision_probability(
                relative_position_m=(D(0), D(3000), D(100000)),
                relative_velocity_m_s=(D(0), D(0), D(-10000)),
                covariance_primary_m2=cov3, covariance_secondary_m2=cov3,
                hard_body_radius_m=D(10))

    def fem_batch(n_elem):
        elems = tuple((D(200000000000), D("8E-6"), D(1)) for _ in range(n_elem))
        loads = tuple((D(0), D(-1000)) if i == n_elem else (D(0), D(0))
                      for i in range(n_elem + 1))
        supports = ((True, True),) + ((False, False),) * n_elem

        def run():
            fem_beam_analysis(elements=elems, nodal_loads=loads,
                              supports=supports)
        return run

    rows = []
    specs = [
        ("kepler_propagate", 200, kepler_batch(200)),
        ("kepler_propagate", 400, kepler_batch(400)),
        ("rk4_2body_1000steps", 1000, rk4_batch(D(5))),
        ("rk4_2body_2000steps", 2000, rk4_batch(D("2.5"))),
        ("collision_probability", 10, pc_batch),
        ("fem_beam_5elem", 5, fem_batch(5)),
        ("fem_beam_20elem", 20, fem_batch(20)),
    ]
    for name, size, fn in specs:
        total = timed(fn)
        rows.append(PerformanceRow(name, size, total, total / size))

    return PerformanceBenchmarkResult(
        repeats, tuple(rows), rows[1].seconds_per_op / rows[0].seconds_per_op,
        rows[3].seconds_per_batch / rows[2].seconds_per_batch,
        rows[6].seconds_per_op / rows[5].seconds_per_op)
