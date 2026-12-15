"""Dimensionado de bateria, panel solar, placa plana y decaimiento circular.

Capa 255: modulo extraido de advanced_orbit.py por tema (ver AGENTS.md, Module organization).
"""

from __future__ import annotations

from academic_core.domain.circuits.control.errors import ControlStatus
from academic_core.domain.circuits.math import decimal_sqrt, make_context
from dataclasses import dataclass
from decimal import Decimal
from .orbit_common import _D, _SIGMA_SB, _dec, _fail, _nonneg, _pos
from .orbit_perturbations import _steps_for, exponential_density_kg_m3


def battery_capacity_ah(*, load_w: object, eclipse_duration_s: object,
                        depth_of_discharge: object, discharge_efficiency: object,
                        bus_voltage_v: object) -> Decimal:
    """Capacidad de batería (Ah) para sostener la carga en eclipse: P·t/(DoD·η·V·3600)."""
    power = _nonneg(load_w, "carga")
    t = _nonneg(eclipse_duration_s, "duración del eclipse")
    dod = _dec(depth_of_discharge, "profundidad de descarga")
    eff = _dec(discharge_efficiency, "eficiencia de descarga")
    volts = _pos(bus_voltage_v, "tensión del bus")
    if not (0 < dod <= 1) or not (0 < eff <= 1):
        raise _fail(ControlStatus.INVALID, "DoD y eficiencia en (0, 1]")
    ctx = make_context()
    return ctx.divide(ctx.multiply(ctx.multiply(power, t), 1),
                      ctx.multiply(ctx.multiply(ctx.multiply(dod, eff), volts), 3600))

def solar_array_area_m2(*, required_power_w: object, cell_efficiency: object,
                        packing_factor: object = 1, pointing_cos: object = 1,
                        degradation_factor: object = 1,
                        solar_constant_w_m2: object = _D("1361")) -> Decimal:
    """Área de panel (m²) para la potencia requerida: P/(S·η·f_pack·cos·f_deg)."""
    power = _pos(required_power_w, "potencia requerida")
    eff = _dec(cell_efficiency, "eficiencia de célula")
    pack = _dec(packing_factor, "factor de empaquetado")
    cosi = _dec(pointing_cos, "coseno de incidencia")
    degr = _dec(degradation_factor, "factor de degradación")
    solar = _pos(solar_constant_w_m2, "constante solar")
    if not (0 < eff <= 1 and 0 < pack <= 1 and 0 < cosi <= 1 and 0 < degr <= 1):
        raise _fail(ControlStatus.INVALID, "factores en (0, 1]")
    ctx = make_context()
    return ctx.divide(power, ctx.multiply(ctx.multiply(ctx.multiply(solar, eff), pack),
                                          ctx.multiply(cosi, degr)))

def flat_plate_temperature_k(*, absorptivity: object, emissivity: object,
                             absorbed_flux_w_m2: object,
                             emitting_sides: int = 2) -> Decimal:
    """Equilibrio radiativo de placa plana: T = [α·S/(ε·σ·N_p_caras)]^{1/4} (K)."""
    alpha = _dec(absorptivity, "absortividad")
    eps = _dec(emissivity, "emisividad")
    flux = _nonneg(absorbed_flux_w_m2, "flujo absorbido")
    if isinstance(emitting_sides, bool) or emitting_sides not in (1, 2):
        raise _fail(ControlStatus.INVALID, "emitting_sides: 1 o 2")
    if not (0 < alpha <= 1) or not (0 < eps <= 1):
        raise _fail(ControlStatus.INVALID, "α y ε en (0, 1]")
    ctx = make_context()
    ratio = ctx.divide(ctx.multiply(alpha, flux),
                       ctx.multiply(ctx.multiply(eps, _SIGMA_SB), emitting_sides))
    return ctx.power(ratio, _D("0.25"))

@dataclass(frozen=True)
class CircularDecayResult:
    final_altitude_m: Decimal
    final_semimajor_m: Decimal
    steps: int

def circular_orbit_decay(*, initial_altitude_m: object, duration_s: object,
                         ballistic_coefficient_kg_m2: object,
                         density_reference_kg_m3: object,
                         density_reference_altitude_m: object,
                         density_scale_height_m: object, mu_m3_s2: object,
                         body_radius_m: object, step_s: object) -> CircularDecayResult:
    """Decaimiento circular numérico (RK4 sobre a): ȧ = −ρ·v³·a²/(μ·B), v = √(μ/a), con
    atmósfera exponencial de referencia dada. Complementa a ``drag_decay`` (por vuelta)."""
    alt = _dec(initial_altitude_m, "altitud inicial")
    duration = _nonneg(duration_s, "duración")
    bcoef = _pos(ballistic_coefficient_kg_m2, "coeficiente balístico")
    mu = _pos(mu_m3_s2, "mu")
    rb = _pos(body_radius_m, "radio del cuerpo")
    h = _pos(step_s, "paso")
    ctx = make_context()
    a = ctx.add(rb, alt)

    def deriv(aa: Decimal) -> Decimal:
        rho = exponential_density_kg_m3(
            altitude_m=ctx.subtract(aa, rb),
            reference_altitude_m=density_reference_altitude_m,
            reference_density_kg_m3=density_reference_kg_m3,
            scale_height_m=density_scale_height_m)
        v = decimal_sqrt(ctx.divide(mu, aa))
        return ctx.minus(ctx.divide(
            ctx.multiply(ctx.multiply(rho, ctx.power(v, 3)), ctx.multiply(aa, aa)),
            ctx.multiply(mu, bcoef)))

    if duration == 0:
        return CircularDecayResult(alt, a, 0)
    steps = _steps_for(duration, h)
    if steps > 2_000_000:
        raise _fail(ControlStatus.UNSUPPORTED, "demasiados pasos de decaimiento")
    hh = ctx.divide(duration, steps)
    for _ in range(steps):
        k1 = deriv(a)
        k2 = deriv(ctx.add(a, ctx.multiply(ctx.divide(hh, 2), k1)))
        k3 = deriv(ctx.add(a, ctx.multiply(ctx.divide(hh, 2), k2)))
        k4 = deriv(ctx.add(a, ctx.multiply(hh, k3)))
        a = ctx.add(a, ctx.multiply(hh, ctx.divide(
            ctx.add(ctx.add(k1, ctx.multiply(2, k2)), ctx.add(ctx.multiply(2, k3), k4)), 6)))
        if a <= rb:
            raise _fail(ControlStatus.UNSUPPORTED, "la órbita alcanza la superficie en el intervalo")
    return CircularDecayResult(ctx.subtract(a, rb), a, steps)
