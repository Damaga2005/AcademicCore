"""Fatiga y fractura: Basquin/Miner, rainflow, Paris y plastncidad ciclica 1D.

Capa 255: modulo extraido de advanced_orbit.py por tema (ver AGENTS.md, Module organization).
"""

from __future__ import annotations

from academic_core.domain.circuits.control.errors import ControlStatus
from academic_core.domain.circuits.math import decimal_cos, decimal_pi, decimal_sqrt, make_context
from dataclasses import dataclass
from decimal import Decimal
from .orbit_common import D, _D, _dec, _fail, _nonneg, _pos


def basquin_life_cycles(*, stress_amplitude_mpa: object, coefficient_a_mpa: object,
                        exponent_b: object) -> Decimal:
    """Vida Basquin N = (σa/A)^(1/b) con b < 0 (curva S-N σa = A·N^b como dato)."""
    sigma = _pos(stress_amplitude_mpa, "amplitud de tensión")
    coeff = _pos(coefficient_a_mpa, "coeficiente A")
    b_exp = _dec(exponent_b, "exponente b")
    if b_exp >= 0:
        raise _fail(ControlStatus.INVALID, "b debe ser < 0 en Basquin")
    ctx = make_context()
    return ctx.power(ctx.divide(sigma, coeff), ctx.divide(1, b_exp))

@dataclass(frozen=True)
class MinerResult:
    damage: Decimal
    life_fraction_percent: Decimal
    failed: bool

def miner_cumulative_damage(*, blocks: tuple, coefficient_a_mpa: object,
                            exponent_b: object) -> MinerResult:
    """Daño de Miner D = Σ n_i/N_i para bloques (ciclos, σa_MPa) con Basquin dado."""
    if not blocks:
        raise _fail(ControlStatus.INVALID, "sin bloques de carga")
    ctx = make_context()
    damage = _D(0)
    for cycles_raw, stress_raw in blocks:
        cycles = _nonneg(cycles_raw, "ciclos del bloque")
        stress = _pos(stress_raw, "amplitud del bloque")
        life = basquin_life_cycles(stress_amplitude_mpa=stress,
                                   coefficient_a_mpa=coefficient_a_mpa, exponent_b=exponent_b)
        damage = ctx.add(damage, ctx.divide(cycles, life))
    return MinerResult(damage, ctx.multiply(damage, 100), damage >= 1)

@dataclass(frozen=True)
class RainflowCycle:
    """Ciclo contado: rango, media (mismas unidades de la serie) y conteo (1 entero, 0.5 residuo)."""
    range_value: Decimal
    mean_value: Decimal
    count: Decimal

def _turning_points(series: tuple) -> tuple:
    pts = [_dec(v, "valor de la serie") for v in series]
    if len(pts) < 2:
        raise _fail(ControlStatus.INVALID, "serie de menos de 2 puntos")
    out = [pts[0]]
    for i in range(1, len(pts) - 1):
        d1 = pts[i] - pts[i - 1]
        d2 = pts[i + 1] - pts[i]
        if (d1 > 0 and d2 < 0) or (d1 < 0 and d2 > 0):
            out.append(pts[i])
        elif d1 == 0 and pts[i] != out[-1]:
            # Meseta: conservar un solo extremo (el último distinto).
            if len(out) < i + 1:
                out.append(pts[i])
    if pts[-1] != out[-1]:
        out.append(pts[-1])
    return tuple(out)

def rainflow_cycles(series: tuple) -> tuple:
    """Conteo rainflow de 3 puntos (Downling): ciclos completos interiores y medios
    ciclos residuales, sobre los puntos de inflexión de la serie."""
    ctx = make_context()
    stack = []
    cycles = []

    def record(a, b, count):
        cycles.append(RainflowCycle(ctx.abs(ctx.subtract(b, a)),
                                    ctx.divide(ctx.add(a, b), 2), count))

    for point in _turning_points(series):
        stack.append(point)
        while len(stack) >= 3:
            x_rng = ctx.abs(ctx.subtract(stack[-1], stack[-2]))
            y_rng = ctx.abs(ctx.subtract(stack[-2], stack[-3]))
            if x_rng < y_rng:
                break
            if len(stack) == 3:
                record(stack[0], stack[1], _D("0.5"))
                stack.pop(0)
            else:
                record(stack[-3], stack[-2], _D(1))
                last = stack.pop()
                stack.pop()
                stack.pop()
                stack.append(last)
    while len(stack) > 1:
        record(stack[0], stack[1], _D("0.5"))
        stack.pop(0)
    return tuple(cycles)

def rainflow_miner_damage(*, series: tuple, coefficient_a_mpa: object,
                          exponent_b: object) -> MinerResult:
    """Daño de Miner directo desde la serie: ciclos rainflow con σa = rango/2."""
    cycles = rainflow_cycles(series)
    blocks = tuple((cyc.count, ctx_half(cyc.range_value)) for cyc in cycles if cyc.count > 0)
    return miner_cumulative_damage(blocks=blocks, coefficient_a_mpa=coefficient_a_mpa,
                                   exponent_b=exponent_b)

def ctx_half(v: Decimal) -> Decimal:
    return v / 2

@dataclass(frozen=True)
class ParisLifeResult:
    cycles: Decimal
    delta_k_initial_mpa_sqrt_m: Decimal
    delta_k_final_mpa_sqrt_m: Decimal
    final_crack_m: Decimal
    stopped_at_threshold: bool

def fatigue_paris_life(*, initial_crack_m: object, critical_crack_m: object,
                       stress_range_mpa: object, paris_coefficient: object,
                       paris_exponent: object, geometry_factor: object = _D(1),
                       threshold_delta_k_mpa_sqrt_m: object = None) -> ParisLifeResult:
    """Vida a propagación de París con Y constante (unidades MPa, MPa√m, m).

    Ley da/dN = C·(ΔK)^m con ΔK(a) = Y·Δσ·√(πa); integración analítica en a
    (equivalente a la numérica para Y constante). Si ΔK(ai) < ΔKth no hay
    crecimiento (cycles=0, stopped_at_threshold=True). Sin retardación ni
    Y(a) variable (declarado); ac suele venir de ``critical_crack_length_m``.
    """
    a_i = _pos(initial_crack_m, "grieta inicial")
    a_c = _pos(critical_crack_m, "grieta crítica")
    if a_c <= a_i:
        raise _fail(ControlStatus.INVALID, "la grieta crítica debe ser mayor que la inicial")
    d_sigma = _pos(stress_range_mpa, "rango de tensión Δσ")
    coef_c = _pos(paris_coefficient, "coeficiente de Paris C")
    exponent_m = _pos(paris_exponent, "exponente de Paris m")
    y_fac = _pos(geometry_factor, "factor geométrico Y")
    thr = (_nonneg(threshold_delta_k_mpa_sqrt_m, "umbral ΔKth")
           if threshold_delta_k_mpa_sqrt_m is not None else None)
    ctx = make_context()
    pi_v = decimal_pi()

    def delta_k(a):
        return ctx.multiply(ctx.multiply(y_fac, d_sigma),
                            decimal_sqrt(ctx.multiply(pi_v, a)))

    dk_i = delta_k(a_i)
    dk_f = delta_k(a_c)
    if thr is not None and dk_i < thr:
        return ParisLifeResult(_D(0), dk_i, dk_i, a_i, True)
    # da/dN = C·(Y·Δσ)^m·π^(m/2)·a^(m/2); integral analítica en a.
    coef = ctx.multiply(ctx.multiply(coef_c, ctx.power(ctx.multiply(y_fac, d_sigma), exponent_m)),
                        ctx.power(pi_v, ctx.divide(exponent_m, 2)))
    expo = ctx.subtract(1, ctx.divide(exponent_m, 2))
    if expo == 0:
        cycles = ctx.divide(ctx.ln(ctx.divide(a_c, a_i)), coef)
    else:
        cycles = ctx.divide(
            ctx.subtract(ctx.power(a_c, expo), ctx.power(a_i, expo)),
            ctx.multiply(expo, coef))
    if cycles <= 0:
        raise _fail(ControlStatus.UNSUPPORTED, "vida de Paris no positiva")
    return ParisLifeResult(cycles, dk_i, dk_f, a_c, False)

def critical_crack_length_m(*, fracture_toughness_mpa_sqrt_m: object,
                            max_stress_mpa: object,
                            geometry_factor: object = _D(1)) -> Decimal:
    """Longitud crítica de grieta desde Kc: ac = (1/π)·(Kc/(Y·σmax))²."""
    k_c = _pos(fracture_toughness_mpa_sqrt_m, "tenacidad Kc")
    s_max = _pos(max_stress_mpa, "tensión máxima")
    y_fac = _pos(geometry_factor, "factor geométrico Y")
    ctx = make_context()
    ratio = ctx.divide(k_c, ctx.multiply(y_fac, s_max))
    return ctx.divide(ctx.multiply(ratio, ratio), decimal_pi())

def fatigue_paris_life_variable_y(*, initial_crack_m: object, critical_crack_m: object,
                                  stress_range_mpa: object, paris_coefficient: object,
                                  paris_exponent: object, y_coefficients: tuple,
                                  threshold_delta_k_mpa_sqrt_m: object = None,
                                  panels: int = 400) -> ParisLifeResult:
    """Vida de Paris con factor geométrico Y(a) polinómico dado como coeficientes.

    Y(a) = Σ_k c_k·a^k (a en metros, coeficientes ascendentes como datos);
    da/dN = C·(Y(a)·Δσ·√(πa))^m integrada numéricamente (Simpson Decimal en
    u = ln a, ``panels`` subintervalos pares). El umbral ΔKth se evalúa solo
    en a_i (declarado: Y(a) no se garantiza monótona). Con Y constante
    (un solo coeficiente) reproduce ``fatigue_paris_life`` salvo el error de
    cuadratura."""
    a_i = _pos(initial_crack_m, "grieta inicial")
    a_c = _pos(critical_crack_m, "grieta crítica")
    if a_c <= a_i:
        raise _fail(ControlStatus.INVALID, "la grieta crítica debe ser mayor que la inicial")
    d_sigma = _pos(stress_range_mpa, "rango de tensión Δσ")
    coef_c = _pos(paris_coefficient, "coeficiente de Paris C")
    exponent_m = _pos(paris_exponent, "exponente de Paris m")
    if not y_coefficients:
        raise _fail(ControlStatus.INVALID, "sin coeficientes de Y(a)")
    coeffs = [_dec(c, "coeficiente de Y(a)") for c in y_coefficients]
    if isinstance(panels, bool) or not isinstance(panels, int) or panels < 2 or panels % 2:
        raise _fail(ControlStatus.INVALID, "panels: entero par >= 2")
    thr = (_nonneg(threshold_delta_k_mpa_sqrt_m, "umbral ΔKth")
           if threshold_delta_k_mpa_sqrt_m is not None else None)
    ctx = make_context()
    pi_v = decimal_pi()

    def y_at(a):
        total = _D(0)
        power_a = _D(1)
        for c in coeffs:
            total = ctx.add(total, ctx.multiply(c, power_a))
            power_a = ctx.multiply(power_a, a)
        return total

    def delta_k_at(a):
        y_v = y_at(a)
        if y_v <= 0:
            raise _fail(ControlStatus.UNSUPPORTED, "Y(a) no positiva en el intervalo")
        return ctx.multiply(ctx.multiply(y_v, d_sigma),
                            decimal_sqrt(ctx.multiply(pi_v, a)))

    dk_i = delta_k_at(a_i)
    dk_f = delta_k_at(a_c)
    if thr is not None and dk_i < thr:
        return ParisLifeResult(_D(0), dk_i, dk_i, a_i, True)
    u_lo = ctx.ln(a_i)
    u_hi = ctx.ln(a_c)
    h = ctx.divide(ctx.subtract(u_hi, u_lo), panels)
    total = _D(0)
    for i in range(panels + 1):
        u_i = ctx.add(u_lo, ctx.multiply(h, i))
        a_i_pt = ctx.exp(u_i)
        dk = delta_k_at(a_i_pt)
        integrand = ctx.divide(a_i_pt, ctx.multiply(coef_c, ctx.power(dk, exponent_m)))
        weight = _D(1) if i in (0, panels) else (_D(4) if i % 2 else _D(2))
        total = ctx.add(total, ctx.multiply(weight, integrand))
    cycles = ctx.divide(ctx.multiply(total, h), 3)
    if cycles <= 0:
        raise _fail(ControlStatus.UNSUPPORTED, "vida de Paris no positiva")
    return ParisLifeResult(cycles, dk_i, dk_f, a_c, False)

def fatigue_walker_life(*, initial_crack_m: object, critical_crack_m: object,
                        stress_range_mpa: object, paris_coefficient: object,
                        paris_exponent: object, mean_stress_ratio: object,
                        walker_exponent: object, geometry_factor: object = _D(1),
                        threshold_delta_k_mpa_sqrt_m: object = None) -> ParisLifeResult:
    """Vida de Paris-Walker: da/dN = C·[ΔK·(1−R)^(γ−1)]^m, con Y constante.

    γ=1 recupera Paris plano; γ=0 usa ΔKmax (ΔK/(1−R)). Dominio declarado
    0 ≤ R < 1 y 0 ≤ γ ≤ 1 (sin cierre de grieta; el umbral, si se da, se
    aplica sobre el ΔK efectivo de Walker en a_i vía ``fatigue_paris_life``)."""
    ctx = make_context()
    ratio_r = _dec(mean_stress_ratio, "cociente R")
    if not (0 <= ratio_r < 1):
        raise _fail(ControlStatus.INVALID, "R debe estar en [0, 1) en este modelo")
    gamma_w = _dec(walker_exponent, "exponente de Walker γ")
    if not (0 <= gamma_w <= 1):
        raise _fail(ControlStatus.INVALID, "γ debe estar en [0, 1] en este modelo")
    d_sigma = _pos(stress_range_mpa, "rango de tensión Δσ")
    eff_sigma = ctx.multiply(
        d_sigma, ctx.power(ctx.subtract(1, ratio_r), ctx.subtract(gamma_w, 1)))
    return fatigue_paris_life(
        initial_crack_m=initial_crack_m, critical_crack_m=critical_crack_m,
        stress_range_mpa=eff_sigma, paris_coefficient=paris_coefficient,
        paris_exponent=paris_exponent, geometry_factor=geometry_factor,
        threshold_delta_k_mpa_sqrt_m=threshold_delta_k_mpa_sqrt_m)

def geometry_factor_center_crack_finite_width(*, crack_half_length_m: object,
                                              plate_width_m: object) -> Decimal:
    """Factor geométrico Y de grieta centrada en placa finita: Y = √(sec(π·a/W)).

    a = semilongitud de grieta, W = ancho de placa; válido para a/W < 0,5
    (aproximación clásica de Isida; declarada)."""
    a_crack = _pos(crack_half_length_m, "semilongitud de grieta")
    width = _pos(plate_width_m, "ancho de placa")
    ctx = make_context()
    ratio = ctx.divide(a_crack, width)
    if ratio >= _D("0.5"):
        raise _fail(ControlStatus.INVALID, "se exige a/W < 0.5")
    cos_v = decimal_cos(ctx.multiply(decimal_pi(), ratio))
    if cos_v <= 0:
        raise _fail(ControlStatus.UNSUPPORTED, "secante no positiva en el rango dado")
    return decimal_sqrt(ctx.divide(1, cos_v))

@dataclass(frozen=True)
class ElastoplasticBarResult:
    stresses_pa: tuple
    plastic_strains: tuple
    cumulative_plastic_strain: Decimal
    final_stress_pa: Decimal

def elastoplastic_bar_stress_history(*, youngs_modulus_pa: object,
                                     yield_stress_pa: object,
                                     hardening_modulus_pa: object,
                                     total_strains: tuple) -> ElastoplasticBarResult:
    """Historia tensión-deformación de una barra 1D elastoplástica (return radial).

    Deformación total impuesta por pasos; tensión de fluencia isótropa
    σ_y(κ) = σ_y0 + H·κ con κ la deformación plástica acumulada. Corrección
    plástica Δγ = (|σ_trial| − σ_y(κ_prev))/(E+H) cuando hay fluencia.
    Sin endurecimiento cinemático (el límite elástico inverso crece con κ)."""
    if not total_strains:
        raise _fail(ControlStatus.INVALID, "sin historia de deformación")
    e_mod = _pos(youngs_modulus_pa, "módulo de Young")
    sig_y0 = _pos(yield_stress_pa, "tensión de fluencia")
    hardening = _nonneg(hardening_modulus_pa, "módulo de endurecimiento")
    ctx = make_context()
    ep = _D(0)
    kappa = _D(0)
    stresses = []
    plastic = []
    for raw in total_strains:
        eps = _dec(raw, "deformación total")
        trial = ctx.multiply(e_mod, ctx.subtract(eps, ep))
        sig_y = ctx.add(sig_y0, ctx.multiply(hardening, kappa))
        if ctx.abs(trial) <= sig_y:
            sigma = trial
        else:
            sign = _D(1) if trial > 0 else _D(-1)
            d_gamma = ctx.divide(ctx.subtract(ctx.abs(trial), sig_y),
                                 ctx.add(e_mod, hardening))
            sigma = ctx.subtract(trial, ctx.multiply(sign, ctx.multiply(e_mod, d_gamma)))
            ep = ctx.add(ep, ctx.multiply(sign, d_gamma))
            kappa = ctx.add(kappa, d_gamma)
        stresses.append(sigma)
        plastic.append(ep)
    return ElastoplasticBarResult(tuple(stresses), tuple(plastic), kappa, stresses[-1])
