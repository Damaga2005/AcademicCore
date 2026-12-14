"""Enlace óptico PAT: presupuesto, dinámica, desvanecimiento atmosférico y seguimiento fino.

Capa 223: módulo extraído de spacecraft_systems.py por tema (ver AGENTS.md, «Module organization»).
"""

from __future__ import annotations

import math
import random
from decimal import Decimal
from dataclasses import dataclass
from academic_core.domain.circuits.math import decimal_sqrt, make_context
from academic_core.domain.circuits.control.errors import ControlStatus
from .spacecraft_common import _dec, _fail, _nonneg, _pos


@dataclass(frozen=True)
class OpticalPatResult:
    loss_db: Decimal
    total_pointing_error_rad: Decimal
    acquisition_positions: int
    acquisition_time_s: Decimal

def optical_pat_budget(*, beamwidth_3db_rad: object, pointing_bias_rad: object,
                       pointing_jitter_rss_rad: object,
                       uncertainty_cone_radius_rad: object, dwell_time_s: object,
                       overlap_factor: object = 1) -> OpticalPatResult:
    """Presupuesto PAT básico: pérdida de apuntamiento parabólica
    L = 12·(θ_total/θ_3dB)² dB con θ_total² = sesgo² + jitter² (datos), y
    tiempo de adquisición por barrido del cono de incertidumbre con dwell
    por posición de haz (solape como dato). Sin modelo de turbulencia ni
    lazo de seguimiento (eso queda fuera, declarado)."""
    beam = _pos(beamwidth_3db_rad, "anchura 3dB del haz")
    bias = _nonneg(pointing_bias_rad, "sesgo de apuntamiento")
    jitter = _nonneg(pointing_jitter_rss_rad, "jitter RSS de apuntamiento")
    cone = _nonneg(uncertainty_cone_radius_rad, "radio del cono de incertidumbre")
    dwell = _pos(dwell_time_s, "tiempo por posición")
    overlap = _pos(overlap_factor, "factor de solape")
    ctx = make_context()
    total = decimal_sqrt(ctx.add(ctx.multiply(bias, bias),
                                 ctx.multiply(jitter, jitter)))
    ratio = ctx.divide(total, beam)
    loss = ctx.multiply(12, ctx.multiply(ratio, ratio))
    positions_f = float(overlap) * (2.0 * float(cone) / float(beam)) ** 2
    positions = max(1, math.ceil(positions_f)) if cone > 0 else 1
    return OpticalPatResult(loss, total, positions,
                            ctx.multiply(Decimal(positions), dwell))

@dataclass(frozen=True)
class OpticalPatFineResult:
    open_result: object
    loop_gain: Decimal
    sensor_floor_rss_rad: Decimal
    suppressed_error_rad: Decimal
    closed_total_error_rad: Decimal
    closed_loss_db: Decimal
    improvement_db: Decimal

@dataclass(frozen=True)
class OpticalPatDynamicsResult:
    residual_rms_rad: Decimal
    residual_peak_rad: Decimal
    steady_amplitude_rad: Decimal
    final_estimate_rad: Decimal
    loss_db_from_rms: Decimal
    steps: int
    samples: tuple

def optical_pat_tracking_dynamics(*, beamwidth_3db_rad: object,
                                  disturbance_components: tuple,
                                  loop_bandwidth_hz: object,
                                  sensor_bias_rad: object = 0,
                                  sensor_noise_std_rad_s: object = 0,
                                  seed: int = 0,
                                  duration_s: object, step_s: object
                                  ) -> OpticalPatDynamicsResult:
    """Dinámica temporal del lazo PAT fino (AE-OPT-001, capa 95): un
    eje con perturbación de apuntamiento suma de senoides
    (freq, amplitud, fase como datos), lazo de primer orden
    dest/dt = ωc·((d(t)+sesgo+ruido) − est) con ωc = 2π·fc y ruido de
    medida retenido por paso (semilla determinista); residual =
    d(t) − est integrado en RK4 Decimal. Función de transferencia de
    error estacionaria: A·ωd/√(ωd²+ωc²) por seniode y residuo DC que
    decae como exp(−ωc·t) (verificado en tests). Sin fading
    atmosférico (declarado)."""
    from academic_core.domain.circuits.math import decimal_pi, decimal_sin

    ctx = make_context()
    beam = _pos(beamwidth_3db_rad, "anchura 3dB del haz")
    fc = _pos(loop_bandwidth_hz, "ancho de banda del lazo")
    bias = _dec(sensor_bias_rad, "sesgo del sensor")
    noise_std = _nonneg(sensor_noise_std_rad_s, "σ de ruido del sensor")
    dur = _dec(duration_s, "duración")
    stp = _dec(step_s, "paso")
    if dur <= 0 or stp <= 0:
        raise _fail(ControlStatus.INVALID, "duración y paso > 0")
    if isinstance(seed, bool) or not isinstance(seed, int):
        raise _fail(ControlStatus.INVALID, "seed: entero")
    comps = []
    for entry in disturbance_components:
        try:
            f_raw, a_raw, ph_raw = entry
        except (TypeError, ValueError):
            raise _fail(ControlStatus.INVALID,
                        "componente: tupla (freq, amplitud, fase)")
        freq = _nonneg(f_raw, "frecuencia")
        amp = _nonneg(a_raw, "amplitud")
        phase = _dec(ph_raw, "fase")
        comps.append((freq, amp, phase))
    n_steps = int(math.ceil(float(dur) / float(stp)))
    if n_steps > 2000000:
        raise _fail(ControlStatus.UNSUPPORTED, "demasiados pasos")
    dt = ctx.divide(dur, Decimal(n_steps))
    omega_c = ctx.multiply(ctx.multiply(2, decimal_pi()), fc)
    rng = random.Random(seed)
    half = Decimal("0.5")

    def disturbance(t):
        total = Decimal(0)
        for freq, amp, phase in comps:
            arg = ctx.add(ctx.multiply(ctx.multiply(ctx.multiply(2, decimal_pi()), freq), t), phase)
            total = ctx.add(total, ctx.multiply(amp, decimal_sin(arg)))
        return total

    est = Decimal(0)
    samples = []
    err_sq = Decimal(0)
    peak = Decimal(0)
    for k in range(n_steps):
        t0 = ctx.multiply(Decimal(k), dt)
        noise = Decimal(str(rng.gauss(0.0, float(noise_std)))) \
            if noise_std > 0 else Decimal(0)
        offset = ctx.add(bias, noise)

        def deriv(tt, ee):
            meas = ctx.add(disturbance(tt), offset)
            return ctx.multiply(omega_c, ctx.subtract(meas, ee))

        k1 = deriv(t0, est)
        k2 = deriv(ctx.add(t0, ctx.multiply(half, dt)),
                   ctx.add(est, ctx.multiply(ctx.multiply(half, dt), k1)))
        k3 = deriv(ctx.add(t0, ctx.multiply(half, dt)),
                   ctx.add(est, ctx.multiply(ctx.multiply(half, dt), k2)))
        k4 = deriv(ctx.add(t0, dt), ctx.add(est, ctx.multiply(dt, k3)))
        est = ctx.add(est, ctx.multiply(dt, ctx.divide(
            ctx.add(ctx.add(k1, k4), ctx.multiply(2, ctx.add(k2, k3))), 6)))
        t_end = ctx.add(t0, dt)
        resid = ctx.subtract(disturbance(t_end), est)
        samples.append((t_end, resid))
        err_sq = ctx.add(err_sq, ctx.multiply(resid, resid))
        if resid.copy_abs() > peak:
            peak = resid.copy_abs()
    rms = decimal_sqrt(ctx.divide(err_sq, Decimal(n_steps)))
    tail = samples[max(0, len(samples) - max(1, len(samples) // 10)):]
    steady_amp = ctx.multiply(
        Decimal("0.5"),
        ctx.subtract(max(v for _t, v in tail), min(v for _t, v in tail))) \
        if tail else Decimal(0)
    ratio = ctx.divide(rms, beam)
    loss = ctx.multiply(12, ctx.multiply(ratio, ratio))
    return OpticalPatDynamicsResult(rms, peak, steady_amp, est, loss,
                                    n_steps, tuple(samples))

@dataclass(frozen=True)
class OpticalFadingResult:
    extinction_loss_db: Decimal
    rytov_variance: Decimal
    scintillation_index: Decimal
    aperture_factor: Decimal
    log_amplitude_std: Decimal
    fade_margin_db: Decimal | None
    total_attenuation_db: Decimal
    weak_regime: bool

def optical_atmospheric_fading(*, wavelength_m: object,
                               path_length_m: object,
                               cn2_m_m23: object,
                               optical_depth: object = 0,
                               aperture_diameter_m: object = 0,
                               availability: object = None
                               ) -> OpticalFadingResult:
    """Fading atmosférico FSOC como modelo declarado (AE-OPT-001,
    capa 96): extinción Beer–Lambert con profundidad óptica como dato;
    turbulencia débil de onda plana: varianza de Rytov
    σR² = 1,23·Cn²·k^(7/6)·L^(11/6) con Cn², L y λ como datos, índice de
    scintilación σI² ≈ σR² atenuado por el factor de promediado de
    apertura de Andrews para onda esférica
    A = 1/(1+1,062·(kD²/4L)^(7/6)) (D=0 → receptor puntual), amplitud
    logarítmica χ∼N(−σχ², σχ²) con σχ² = σI²/4 y margen de desvanecimiento
    para la disponibilidad dada (cuantil normal). Régimen débil si
    σR²<1 (bandera, no rechazo). Sin datos de campaña: modelo, no
    validación oficial."""
    from statistics import NormalDist

    from academic_core.domain.circuits.math import decimal_pi

    lam = _pos(wavelength_m, "longitud de onda")
    length = _pos(path_length_m, "longitud de camino")
    cn2 = _nonneg(cn2_m_m23, "Cn²")
    tau = _nonneg(optical_depth, "profundidad óptica")
    diam = _nonneg(aperture_diameter_m, "diámetro de apertura")
    ctx = make_context()
    extinction = ctx.multiply(ctx.divide(10, ctx.ln(Decimal(10))), tau) \
        if hasattr(ctx, "ln") else None
    if extinction is None:
        extinction = ctx.multiply(Decimal("4.342944819032"), tau)
    k_wave = ctx.divide(ctx.multiply(2, decimal_pi()), lam)
    rytov = ctx.multiply(
        ctx.multiply(Decimal("1.23"), cn2),
        ctx.multiply(ctx.power(k_wave, ctx.divide(Decimal(7), Decimal(6))),
                     ctx.power(length, ctx.divide(Decimal(11), Decimal(6)))))
    if diam > 0:
        arg = ctx.divide(ctx.multiply(k_wave, ctx.multiply(diam, diam)),
                         ctx.multiply(4, length))
        aperture_factor = ctx.divide(
            Decimal(1),
            ctx.add(Decimal(1),
                    ctx.multiply(Decimal("1.062"),
                                 ctx.power(arg, ctx.divide(Decimal(7),
                                                            Decimal(6))))))
    else:
        aperture_factor = Decimal(1)
    scint = ctx.multiply(rytov, aperture_factor)
    sigma_chi = ctx.multiply(Decimal("0.5"), decimal_sqrt(scint))
    fade = None
    if availability is not None:
        avail = _dec(availability, "disponibilidad")
        if not (0 < avail < 1):
            raise _fail(ControlStatus.INVALID, "disponibilidad en (0, 1)")
        p_out = float(Decimal(1) - avail)
        z_p = Decimal(str(NormalDist().inv_cdf(p_out)))
        chi_p = ctx.add(ctx.minus(ctx.multiply(sigma_chi, sigma_chi)),
                        ctx.multiply(sigma_chi, z_p))
        fade = ctx.minus(ctx.multiply(
            ctx.divide(20, ctx.ln(Decimal(10))), chi_p))
    total = extinction if fade is None else ctx.add(extinction, fade)
    return OpticalFadingResult(extinction, rytov, scint, aperture_factor,
                               sigma_chi, fade, total, rytov < 1)

def optical_pat_fine_tracking(*, beamwidth_3db_rad: object,
                              pointing_bias_rad: object,
                              pointing_jitter_rss_rad: object,
                              uncertainty_cone_radius_rad: object,
                              dwell_time_s: object,
                              overlap_factor: object = 1,
                              loop_gain: object,
                              sensor_noise_rss_rad: object = 0,
                              sensor_bias_rad: object = 0
                              ) -> OpticalPatFineResult:
    """Lazo PAT fino tras la adquisición (AE-OPT-001, capa 75): modelo
    RSS estático declarado — la perturbación de apuntamiento abierta
    (sesgo+jitter del presupuesto base) se suprime por 1/(1+K) con la
    ganancia de lazo K como dato, y el error cerrado añade en RSS el
    suelo del sensor (ruido RSS y sesgo del sensor, datos); la pérdida
    usa la misma parábola 12·(θ/θ3dB)² del presupuesto base. Sin
    dinámica temporal del lazo ni fading atmosférico (declarado)."""
    gain = _nonneg(loop_gain, "ganancia de lazo")
    sens_noise = _nonneg(sensor_noise_rss_rad, "ruido RSS del sensor")
    sens_bias = _nonneg(sensor_bias_rad, "sesgo del sensor")
    open_r = optical_pat_budget(
        beamwidth_3db_rad=beamwidth_3db_rad,
        pointing_bias_rad=pointing_bias_rad,
        pointing_jitter_rss_rad=pointing_jitter_rss_rad,
        uncertainty_cone_radius_rad=uncertainty_cone_radius_rad,
        dwell_time_s=dwell_time_s, overlap_factor=overlap_factor)
    beam = _pos(beamwidth_3db_rad, "anchura 3dB del haz")
    ctx = make_context()
    suppressed = ctx.divide(open_r.total_pointing_error_rad,
                            ctx.add(Decimal(1), gain))
    floor = decimal_sqrt(ctx.add(ctx.multiply(sens_noise, sens_noise),
                                 ctx.multiply(sens_bias, sens_bias)))
    closed = decimal_sqrt(ctx.add(ctx.multiply(suppressed, suppressed),
                                  ctx.multiply(floor, floor)))
    ratio = ctx.divide(closed, beam)
    closed_loss = ctx.multiply(12, ctx.multiply(ratio, ratio))
    improvement = ctx.subtract(open_r.loss_db, closed_loss)
    return OpticalPatFineResult(open_r, gain, floor, suppressed, closed,
                                closed_loss, improvement)
