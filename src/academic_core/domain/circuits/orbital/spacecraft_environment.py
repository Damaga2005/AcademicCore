"""Entorno: dosis de radiación, presión de viento solar y espectro atrapado como datos.

Capa 223: módulo extraído de spacecraft_systems.py por tema (ver AGENTS.md, «Module organization»).
"""

from __future__ import annotations

import math
from decimal import Decimal
from dataclasses import dataclass
from academic_core.domain.circuits.math import make_context
from academic_core.domain.circuits.control.errors import ControlStatus
from .spacecraft_common import _MP_KG, _dec, _fail, _nonneg, _pos


@dataclass(frozen=True)
class RadiationDoseResult:
    dose_gy: Decimal
    bins: int

def radiation_dose_gy(*, bin_fluences_cm2: tuple, dose_factors_gy_cm2: tuple,
                      shielding_attenuation: object = 1) -> RadiationDoseResult:
    """Dosis absorbida desde un espectro dado como datos: D = f_blindaje·Σ Φ_i·k_i.
    Sin modelo de entorno embebido: fluencias y factores entran como datos."""
    fluences = [_nonneg(v, "fluencia por bin") for v in bin_fluences_cm2]
    factors = [_nonneg(v, "factor de dosis por bin") for v in dose_factors_gy_cm2]
    if not fluences or len(fluences) != len(factors):
        raise _fail(ControlStatus.INVALID, "un factor de dosis por bin (no vacío)")
    shield = _dec(shielding_attenuation, "atenuación de blindaje")
    if not (0 < shield <= 1):
        raise _fail(ControlStatus.INVALID, "atenuación de blindaje en (0, 1]")
    ctx = make_context()
    total = Decimal(0)
    for flu, fac in zip(fluences, factors):
        total = ctx.add(total, ctx.multiply(flu, fac))
    return RadiationDoseResult(ctx.multiply(total, shield), len(fluences))

def solar_wind_pressure_pa(*, density_cm3: object, speed_m_s: object) -> Decimal:
    """Presión dinámica del viento solar: P = n·m_p·v² (n como dato)."""
    n = _pos(density_cm3, "densidad (cm^-3)")
    v = _pos(speed_m_s, "velocidad (m/s)")
    ctx = make_context()
    rho = ctx.multiply(ctx.multiply(n, Decimal(1000000)), _MP_KG)
    return ctx.multiply(rho, ctx.multiply(v, v))

@dataclass(frozen=True)
class TrappedSpectrumResult:
    dose_gy: Decimal
    interpolated_fluences_cm2: tuple
    target_energies_mev: tuple

def trapped_dose_from_spectrum_table(*, table_energies_mev: tuple,
                                     table_fluences_cm2: tuple,
                                     target_energies_mev: tuple,
                                     dose_factors_gy_cm2: tuple,
                                     shielding_attenuation: object = 1) -> TrappedSpectrumResult:
    """Dosis de radiación atrapada desde una tabla de espectro SUMINISTRADA
    (formato AP8/AE8 o cualquier tabla del usuario: los coeficientes no se
    embeben ni se inventan). Interpolación log-log entre nodos de la tabla
    (extrapolación prohibida: fuera del rango -> UNSUPPORTED), suma
    ΣΦ(E_i)·k_i con factores de dosis dados y atenuación de blindaje."""
    energies = [_pos(e, "energía de tabla") for e in table_energies_mev]
    fluences = [_pos(f, "fluencia de tabla") for f in table_fluences_cm2]
    if len(energies) < 2 or len(energies) != len(fluences):
        raise _fail(ControlStatus.INVALID, "tabla de espectro: >= 2 nodos coherentes")
    if any(energies[i] >= energies[i + 1] for i in range(len(energies) - 1)):
        raise _fail(ControlStatus.INVALID, "energías de tabla estrictamente crecientes")
    targets = [_pos(t, "energía destino") for t in target_energies_mev]
    factors = [_nonneg(k, "factor de dosis") for k in dose_factors_gy_cm2]
    if not targets or len(targets) != len(factors):
        raise _fail(ControlStatus.INVALID, "un factor de dosis por energía destino")
    shield = _dec(shielding_attenuation, "atenuación de blindaje")
    if not (0 < shield <= 1):
        raise _fail(ControlStatus.INVALID, "atenuación de blindaje en (0, 1]")
    ctx = make_context()
    e_min, e_max = energies[0], energies[-1]
    interp = []
    for tgt in targets:
        if tgt < e_min or tgt > e_max:
            raise _fail(ControlStatus.UNSUPPORTED,
                        "energía destino fuera de la tabla (extrapolación prohibida)")
        exact = next((fluences[i] for i, e in enumerate(energies) if e == tgt), None)
        if exact is not None:
            interp.append(exact)
            continue
        for i in range(len(energies) - 1):
            if energies[i] < tgt < energies[i + 1]:
                frac = ((math.log(float(tgt)) - math.log(float(energies[i])))
                        / (math.log(float(energies[i + 1]))
                           - math.log(float(energies[i]))))
                ln_f = (math.log(float(fluences[i]))
                        + frac * (math.log(float(fluences[i + 1]))
                                  - math.log(float(fluences[i]))))
                interp.append(Decimal(str(math.exp(ln_f))))
                break
    total = Decimal(0)
    for flu, fac in zip(interp, factors):
        total = ctx.add(total, ctx.multiply(flu, fac))
    return TrappedSpectrumResult(ctx.multiply(total, shield), tuple(interp),
                                 tuple(targets))
