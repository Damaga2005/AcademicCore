"""Potencia EPS: perfil orbital con eclipses y red de distribución.

Capa 223: módulo extraído de spacecraft_systems.py por tema (ver AGENTS.md, «Module organization»).
"""

from __future__ import annotations

from decimal import Decimal
from dataclasses import dataclass
from academic_core.domain.circuits.math import make_context
from academic_core.domain.circuits.control.errors import ControlStatus
from .spacecraft_common import _dec, _fail, _nonneg, _pos


@dataclass(frozen=True)
class EpsOrbitProfileResult:
    initial_soc: Decimal
    final_soc: Decimal
    min_soc: Decimal
    max_soc: Decimal
    usable_capacity_wh: Decimal
    total_charged_wh: Decimal
    total_discharged_wh: Decimal
    orbits: int
    feasible: bool

def eps_orbit_power_profile(*, orbital_period_s: object, eclipse_duration_s: object,
                            solar_array_power_w: object, load_sun_w: object,
                            load_eclipse_w: object, battery_capacity_ah: object,
                            bus_voltage_v: object, depth_of_discharge_limit: object,
                            charge_efficiency: object, discharge_efficiency: object,
                            num_orbits: int, initial_soc: object) -> EpsOrbitProfileResult:
    """Balance orbital EPS: el array sirve las cargas en sol con el excedente
    cargando la batería (eficiencia de carga) y los déficits (sol o eclipse)
    descargan con eficiencia de descarga. Energía no almacenada por falta de
    capacidad se curta; el SOC nunca sale de [0, 1]. ``feasible`` exige
    SOC_min >= 1 − DoD en todo el horizonte."""
    period = _pos(orbital_period_s, "periodo orbital")
    t_ecl = _nonneg(eclipse_duration_s, "duración de eclipse")
    if t_ecl > period:
        raise _fail(ControlStatus.INVALID, "el eclipse no puede superar el periodo")
    p_array = _nonneg(solar_array_power_w, "potencia de array")
    load_sun = _nonneg(load_sun_w, "carga en sol")
    load_ecl = _nonneg(load_eclipse_w, "carga en eclipse")
    cap_ah = _pos(battery_capacity_ah, "capacidad (Ah)")
    volts = _pos(bus_voltage_v, "tensión de bus")
    dod = _dec(depth_of_discharge_limit, "DoD límite")
    eff_c = _dec(charge_efficiency, "eficiencia de carga")
    eff_d = _dec(discharge_efficiency, "eficiencia de descarga")
    if not (0 < dod <= 1) or not (0 < eff_c <= 1) or not (0 < eff_d <= 1):
        raise _fail(ControlStatus.INVALID, "DoD y eficiencias en (0, 1]")
    if isinstance(num_orbits, bool) or not isinstance(num_orbits, int) or num_orbits < 1:
        raise _fail(ControlStatus.INVALID, "num_orbits: entero >= 1")
    soc0 = _dec(initial_soc, "SOC inicial")
    if not (0 <= soc0 <= 1):
        raise _fail(ControlStatus.INVALID, "SOC inicial en [0, 1]")
    ctx = make_context()
    cap_wh = ctx.multiply(ctx.multiply(cap_ah, volts), 1)
    energy = ctx.multiply(soc0, cap_wh)
    t_sun_h = ctx.divide(ctx.subtract(period, t_ecl), 3600)
    t_ecl_h = ctx.divide(t_ecl, 3600)
    charged = Decimal(0)
    discharged = Decimal(0)
    min_soc, max_soc = soc0, soc0

    def apply(energy_in, net_w, hours):
        net_wh = ctx.multiply(net_w, hours)
        if net_wh >= 0:
            add = ctx.multiply(net_wh, eff_c)
            new = min(cap_wh, ctx.add(energy_in, add))
            return new, ctx.subtract(new, energy_in), Decimal(0)
        take = ctx.divide(ctx.minus(net_wh), eff_d)
        new = max(Decimal(0), ctx.subtract(energy_in, take))
        return new, Decimal(0), ctx.subtract(energy_in, new)

    for _ in range(num_orbits):
        energy, ch, dis = apply(energy, ctx.subtract(p_array, load_sun), t_sun_h)
        charged = ctx.add(charged, ch)
        discharged = ctx.add(discharged, dis)
        soc = ctx.divide(energy, cap_wh)
        min_soc, max_soc = min(min_soc, soc), max(max_soc, soc)
        energy, ch, dis = apply(energy, ctx.minus(load_ecl), t_ecl_h)
        charged = ctx.add(charged, ch)
        discharged = ctx.add(discharged, dis)
        soc = ctx.divide(energy, cap_wh)
        min_soc, max_soc = min(min_soc, soc), max(max_soc, soc)
    final_soc = ctx.divide(energy, cap_wh)
    feasible = min_soc >= ctx.subtract(1, dod)
    return EpsOrbitProfileResult(soc0, final_soc, min_soc, max_soc, cap_wh,
                                 charged, discharged, num_orbits, feasible)

@dataclass(frozen=True)
class EpsLoadRow:
    name: str
    output_voltage_v: Decimal
    load_power_w: Decimal
    converter_efficiency: Decimal
    bus_input_power_w: Decimal
    output_current_a: Decimal

@dataclass(frozen=True)
class EpsDistributionResult:
    rows: tuple
    total_load_power_w: Decimal
    total_bus_input_power_w: Decimal
    bus_current_a: Decimal
    harness_resistance_ohm: Decimal
    voltage_drop_v: Decimal
    harness_loss_w: Decimal
    source_power_w: Decimal
    source_margin_w: Decimal | None

def eps_distribution_network(*, bus_voltage_v: object, loads: tuple,
                             harness_resistance_ohm: object = 0,
                             source_capacity_w: object = None) -> EpsDistributionResult:
    """Red de distribución de potencia: cargas en buses secundarios tras
    convertidores DC/DC (eficiencias como datos). El bus principal entrega
    Σ P_i/η_i; el arnés entre fuente y bus (resistencia como dato) disipa
    I²R con I = Σ(P_i/η_i)/V_bus y la fuente lo repone (los convertidores se
    suponen regulados: su potencia de entrada no cambia con la caída)."""
    vbus = _pos(bus_voltage_v, "tensión del bus principal")
    r_harness = _nonneg(harness_resistance_ohm, "resistencia del arnés")
    capacity = None if source_capacity_w is None else _pos(
        source_capacity_w, "capacidad de la fuente")
    if not loads:
        raise _fail(ControlStatus.INVALID, "se necesita al menos una carga")
    ctx = make_context()
    rows = []
    seen = set()
    total_load = Decimal(0)
    total_input = Decimal(0)
    for name, v_out, p_load, eff in loads:
        if not isinstance(name, str) or not name.strip():
            raise _fail(ControlStatus.INVALID, "carga: nombre no vacío")
        if name in seen:
            raise _fail(ControlStatus.INVALID, f"carga duplicada: {name}")
        seen.add(name)
        v_o = _pos(v_out, "tensión de salida")
        p_o = _nonneg(p_load, "potencia de carga")
        eta = _dec(eff, "eficiencia del convertidor")
        if not (0 < eta <= 1):
            raise _fail(ControlStatus.INVALID, "eficiencia del convertidor en (0, 1]")
        p_in = ctx.divide(p_o, eta)
        rows.append(EpsLoadRow(name, v_o, p_o, eta, p_in, ctx.divide(p_o, v_o)))
        total_load = ctx.add(total_load, p_o)
        total_input = ctx.add(total_input, p_in)
    i_bus = ctx.divide(total_input, vbus)
    drop = ctx.multiply(i_bus, r_harness)
    harness_loss = ctx.multiply(i_bus, drop)
    source_power = ctx.add(total_input, harness_loss)
    margin = ctx.subtract(capacity, source_power) if capacity is not None else None
    return EpsDistributionResult(tuple(rows), total_load, total_input, i_bus,
                                 r_harness, drop, harness_loss, source_power, margin)
