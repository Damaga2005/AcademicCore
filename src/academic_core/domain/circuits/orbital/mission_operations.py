"""Simulador de operaciones de misión, co-simulación, Monte Carlo de disponibilidad y sensibilidad.

Capa 223: módulo extraído de spacecraft_systems.py por tema (ver AGENTS.md, «Module organization»).
"""

from __future__ import annotations

import math
import hashlib
import json
import random
from decimal import Decimal
from dataclasses import dataclass
from academic_core.domain.circuits.control.errors import ControlStatus
from .spacecraft_attitude import _inv3, _mv
from .spacecraft_common import _f, _fail, _nonneg, _pos
from .spacecraft_power import eps_orbit_power_profile

from academic_core.domain.circuits.satcom.link_problems import pointing_loss_db


@dataclass(frozen=True)
class MissionOpsResult:
    telemetry: tuple
    mode_transitions: tuple
    fault_events: tuple
    total_downlinked_bits: Decimal
    min_soc: float
    temp_min_k: float
    temp_max_k: float
    final_soc: float
    final_mode: str

def mission_operations_simulation(*, duration_s: object, step_s: object,
                                  orbital_period_s: object,
                                  eclipse_duration_s: object,
                                  array_power_w: object, load_nominal_w: object,
                                  load_safe_w: object,
                                  battery_capacity_wh: object,
                                  initial_soc: object,
                                  thermal_capacity_j_k: object,
                                  thermal_sink_k: object,
                                  thermal_k_w_k: object,
                                  heater_safe_w: object = 0,
                                  heat_fraction: object = 0.8,
                                  tau_pointing_s: object = 60,
                                  drift_rate_safe_rad_s: object = 0,
                                  drift_rate_fault_rad_s: object = 0.001,
                                  initial_pointing_error_rad: object = 0,
                                  soc_safe_threshold: object = 0.3,
                                  soc_recover_threshold: object = 0.4,
                                  pointing_limit_rad: object = 0.05,
                                  temp_min_k: object = 273,
                                  temp_max_k: object = 323,
                                  contacts: tuple = (),
                                  faults: tuple = (),
                                  telecommands: tuple = (),
                                  telemetry_interval_s: object = 600) -> MissionOpsResult:
    """Simulación de operaciones/misión virtual reproducible (Oleada 5 básico):
    bucle determinista que acopla batería (sol/eclipse con array y cargas por
    modo), térmica nodal única (calor = fracción de la carga eléctrica,
    sumidero como dato), error de apuntado (decaimiento de primer orden en
    nominal, deriva en safe/fallo) y enlace (contactos como datos). Los
    fallos inyectados (subsystem, t0, severidad, duración) degradan el
    subsistema indicado; la DETECCIÓN por umbrales (SOC, apuntado, T)
    entra en safe-mode (carga reducida + calefactor) y la recuperación
    exige condiciones normales con histéresis. Telecomandos como datos:
    enter_safe / exit_safe / reset_pointing. Telemetría periódica con
    bits descargados acumulados por contactos (con fallo de enlace)."""
    duration = _f(duration_s, "duración")
    step = _f(step_s, "paso")
    period = _f(orbital_period_s, "periodo orbital")
    eclipse = _f(eclipse_duration_s, "eclipse")
    array_w = _f(array_power_w, "potencia de array")
    load_nom = _f(load_nominal_w, "carga nominal")
    load_safe = _f(load_safe_w, "carga safe")
    cap_wh = _f(battery_capacity_wh, "capacidad de batería")
    soc = _f(initial_soc, "SOC inicial")
    c_th = _f(thermal_capacity_j_k, "capacidad térmica")
    t_sink = _f(thermal_sink_k, "T sumidero")
    k_sink = _f(thermal_k_w_k, "k sumidero")
    heater_safe = _f(heater_safe_w, "calefactor safe")
    heat_frac = _f(heat_fraction, "fracción de calor")
    tau_p = _f(tau_pointing_s, "tau de apuntado")
    drift_safe = _f(drift_rate_safe_rad_s, "deriva en safe")
    drift_fault = _f(drift_rate_fault_rad_s, "deriva por fallo de actitud")
    soc_safe = _f(soc_safe_threshold, "umbral SOC safe")
    soc_rec = _f(soc_recover_threshold, "umbral SOC recuperación")
    point_lim = _f(pointing_limit_rad, "límite de apuntado")
    t_min = _f(temp_min_k, "T mínima")
    t_max = _f(temp_max_k, "T máxima")
    tel_int = _f(telemetry_interval_s, "intervalo de telemetría")
    err0 = _f(initial_pointing_error_rad, "error de apuntado inicial")
    if min(duration, step, period, cap_wh, c_th, k_sink, tau_p, tel_int) <= 0 \
            or not (0.0 <= soc <= 1.0) or not (0.0 <= eclipse < period) \
            or min(array_w, load_nom, load_safe, heater_safe) < 0 \
            or not (0.0 < soc_safe < soc_rec <= 1.0) \
            or point_lim <= 0 or t_max <= t_min or drift_safe < 0 or drift_fault < 0 \
            or not (0.0 <= heat_frac <= 1.0):
        raise _fail(ControlStatus.INVALID, "parámetros de operaciones no válidos")
    parsed_contacts = []
    seen_c = set()
    for cid, station, sat, t0, t1, rate in contacts:
        if not isinstance(cid, str) or not cid.strip() or cid in seen_c:
            raise _fail(ControlStatus.INVALID, f"contacto duplicado o sin id: {cid!r}")
        seen_c.add(cid)
        start_v, end_v = _f(t0, "inicio de contacto"), _f(t1, "fin de contacto")
        if end_v <= start_v:
            raise _fail(ControlStatus.INVALID, "contacto con fin <= inicio")
        parsed_contacts.append((cid, station, sat, start_v, end_v,
                                _pos(rate, "tasa de contacto")))
    parsed_faults = []
    for t_inj, subsystem, severity, dur_f in faults:
        if subsystem not in ("battery", "attitude", "thermal", "link"):
            raise _fail(ControlStatus.INVALID,
                        f"subsistema de fallo desconocido: {subsystem!r}")
        sev = _f(severity, "severidad del fallo")
        if not (0.0 < sev <= 1.0):
            raise _fail(ControlStatus.INVALID, "severidad en (0, 1]")
        t0f = _f(t_inj, "instante de inyección")
        df = _f(dur_f, "duración del fallo")
        if t0f < 0 or df <= 0:
            raise _fail(ControlStatus.INVALID, "inyección/duración de fallo no válidas")
        parsed_faults.append((t0f, subsystem, sev, df))
    parsed_cmds = []
    for t_cmd, action in telecommands:
        if action not in ("enter_safe", "exit_safe", "reset_pointing"):
            raise _fail(ControlStatus.INVALID, f"telecomando desconocido: {action!r}")
        parsed_cmds.append((_f(t_cmd, "instante de telecomando"), action))
    e_wh = soc * cap_wh
    temp = t_sink + 20.0
    err = err0
    mode = "nominal"
    manual = False
    downlinked = 0.0
    telemetry = []
    transitions = []
    fault_events = []
    active = {}
    cmd_idx = 0
    parsed_cmds.sort()
    n_steps = int(math.ceil(duration / step)) if duration > 0 else 0
    if n_steps > 2_000_000:
        raise _fail(ControlStatus.UNSUPPORTED, "demasiados pasos de operaciones")
    min_soc = soc
    temp_min_seen = temp_max_seen = temp
    tel_next = 0.0
    for k in range(n_steps + 1):
        t = k * step
        if t > duration:
            t = duration
        # Telecomandos programados en este instante.
        while cmd_idx < len(parsed_cmds) and parsed_cmds[cmd_idx][0] <= t + 1e-12:
            _tc, action = parsed_cmds[cmd_idx]
            cmd_idx += 1
            if action == "enter_safe":
                if mode != "safe":
                    mode = "safe"
                    transitions.append((t, "safe", "telecomando"))
                manual = True
            elif action == "exit_safe":
                manual = False
                if mode != "nominal":
                    mode = "nominal"
                    transitions.append((t, "nominal", "telecomando"))
            elif action == "reset_pointing":
                err = 0.0
        # Fallos activos en este instante.
        active = {}
        for t0f, subsystem, sev, df in parsed_faults:
            if t0f <= t < t0f + df:
                active[subsystem] = max(active.get(subsystem, 0.0), sev)
        if k == 0 or t >= duration:
            pass
        else:
            in_sun = (t % period) >= eclipse if period > 0 else True
            arr = array_w if in_sun else 0.0
            if "battery" in active:
                arr *= (1.0 - active["battery"])
            load = load_safe if mode == "safe" else load_nom
            e_wh += (arr - load) * step / 3600.0
            e_wh = min(cap_wh, max(0.0, e_wh))
            k_eff = k_sink * (1.0 + active.get("thermal", 0.0))
            heater = heater_safe if mode == "safe" else 0.0
            dq = heat_frac * load + heater - k_eff * (temp - t_sink)
            temp += dq * step / c_th
            if mode == "safe":
                err += drift_safe * step
            else:
                err *= math.exp(-step / tau_p) if tau_p > 0 else 0.0
            if "attitude" in active:
                err += drift_fault * active["attitude"] * step
            for _cid, _st, _sat, t0c, t1c, rate in parsed_contacts:
                if t0c <= t < t1c:
                    eff_rate = float(rate) * (1.0 - active.get("link", 0.0))
                    downlinked += eff_rate * step
            soc_now = e_wh / cap_wh
            min_soc = min(min_soc, soc_now)
            temp_min_seen = min(temp_min_seen, temp)
            temp_max_seen = max(temp_max_seen, temp)
            # Detección / recuperación con histéresis (salvo manual).
            bad = (soc_now < soc_safe or err > point_lim
                   or temp < t_min or temp > t_max)
            if mode == "nominal" and bad:
                mode = "safe"
                transitions.append((t, "safe", "deteccion"))
                fault_events.append((t, "safe_mode", "detectado"))
            elif mode == "safe" and not manual:
                good = (soc_now > soc_rec and err < point_lim / 2.0
                        and t_min <= temp <= t_max)
                if good:
                    mode = "nominal"
                    transitions.append((t, "nominal", "recuperacion"))
                    fault_events.append((t, "safe_mode", "recuperado"))
        if t + 1e-12 >= tel_next:
            telemetry.append((t, e_wh / cap_wh, temp, err, mode, downlinked))
            tel_next = t + tel_int
        if t >= duration:
            break
    return MissionOpsResult(tuple(telemetry), tuple(transitions),
                            tuple(fault_events), Decimal(str(downlinked)),
                            min_soc, temp_min_seen, temp_max_seen,
                            e_wh / cap_wh, mode)

@dataclass(frozen=True)
class CosimulationResult:
    variables: tuple
    iterations: int
    converged: bool
    max_change_history: tuple
    sector_names: tuple

def coupled_cosimulation(*, initial, sectors, tol: object = 1e-9,
                         max_iterations: int = 100,
                         damping: object = 1.0) -> CosimulationResult:
    """Co-simulación general por iteración (AE-SIM-001, capa 80): los
    solvers sectoriales son externos —callables que reciben una copia
    del estado compartido (dict nombre->float) y devuelven los valores
    actualizados de las variables que poseen—. Barridos Gauss-Seidel
    en el orden dado con amortiguación `damping` en (0, 1]; convergencia
    cuando el cambio máximo de un barrido completo baja de `tol`
    (absoluto). Sin convergencia en `max_iterations` se devuelve
    `converged=False` con el histórico de cambios (nunca se declara
    convergido lo que no lo está). Claves desconocidas, salidas no
    finitas o solvers inválidos: INVALID."""
    try:
        items = list(initial.items())
    except AttributeError:
        raise _fail(ControlStatus.INVALID, "initial: mapping nombre->valor")
    if not items:
        raise _fail(ControlStatus.INVALID, "initial: hace falta alguna variable")
    shared = {}
    for name, value in items:
        if not isinstance(name, str) or not name.strip():
            raise _fail(ControlStatus.INVALID, "variable: nombre no vacío")
        v = _f(value, f"valor de {name}")
        if not math.isfinite(v):
            raise _fail(ControlStatus.INVALID, f"valor de {name} no finito")
        shared[name] = v
    if not sectors:
        raise _fail(ControlStatus.INVALID, "hace falta al menos un sector")
    sector_list = []
    seen_names = set()
    for entry in sectors:
        try:
            sname, solver = entry
        except (TypeError, ValueError):
            raise _fail(ControlStatus.INVALID, "sector: tupla (nombre, callable)")
        if not isinstance(sname, str) or not sname.strip() or sname in seen_names:
            raise _fail(ControlStatus.INVALID, "sector: nombre único no vacío")
        if not callable(solver):
            raise _fail(ControlStatus.INVALID, f"sector {sname}: no callable")
        seen_names.add(sname)
        sector_list.append((sname, solver))
    tol_v = _f(tol, "tol")
    damp = _f(damping, "amortiguación")
    if tol_v <= 0 or not math.isfinite(tol_v):
        raise _fail(ControlStatus.INVALID, "tol > 0")
    if not 0.0 < damp <= 1.0:
        raise _fail(ControlStatus.INVALID, "amortiguación en (0, 1]")
    if isinstance(max_iterations, bool) or not isinstance(max_iterations, int) \
            or max_iterations < 1:
        raise _fail(ControlStatus.INVALID, "max_iterations: entero >= 1")
    history = []
    converged = False
    iterations = 0
    for iterations in range(1, max_iterations + 1):
        max_change = 0.0
        for sname, solver in sector_list:
            out = solver(dict(shared))
            try:
                out_items = list(out.items())
            except AttributeError:
                raise _fail(ControlStatus.INVALID,
                            f"sector {sname}: debe devolver un mapping")
            for key, value in out_items:
                if key not in shared:
                    raise _fail(ControlStatus.INVALID,
                                f"sector {sname}: variable desconocida {key!r}")
                target = _f(value, f"salida de {sname}")
                if not math.isfinite(target):
                    raise _fail(ControlStatus.INVALID,
                                f"sector {sname}: salida no finita")
                new_val = shared[key] + damp * (target - shared[key])
                max_change = max(max_change, abs(new_val - shared[key]))
                shared[key] = new_val
        history.append(max_change)
        if max_change < tol_v:
            converged = True
            break
    return CosimulationResult(tuple(shared.items()), iterations, converged,
                              tuple(history),
                              tuple(n for n, _s in sector_list))

def ops_power_thermal_cosimulation(*, initial_payload_power_w: object,
                                   payload_power_floor_w: object,
                                   derate_per_k: object, temp_ref_k: object,
                                   duration_s: object, step_s: object,
                                   orbital_period_s: object,
                                   eclipse_duration_s: object,
                                   array_power_w: object,
                                   battery_capacity_wh: object,
                                   initial_soc: object,
                                   thermal_capacity_j_k: object,
                                   thermal_sink_k: object,
                                   thermal_k_w_k: object,
                                   safe_load_fraction: object = 0.5,
                                   tol: object = 1e-7,
                                   damping: object = 0.7,
                                   max_iterations: int = 60
                                   ) -> CosimulationResult:
    """Preset construido sobre sectores existentes (capa 80): el sector
    EPS/optera ejecuta `mission_operations_simulation` con la carga
    (nominal = potencia compartida, safe = fracción de ella) y publica
    SOC mínimo y T máxima; el sector térmico reduce la potencia de
    carga sobre la nominal cuando Tmax supera la referencia (derating
    por K como dato, con suelo de potencia). Itera hasta convergencia
    o agota `max_iterations` con `converged=False`."""
    nominal = _f(initial_payload_power_w, "potencia nominal de carga")
    floor_w = _f(payload_power_floor_w, "suelo de potencia")
    derate = float(_nonneg(derate_per_k, "derating por K"))
    t_ref = _f(temp_ref_k, "T de referencia")
    if floor_w < 0 or floor_w > nominal:
        raise _fail(ControlStatus.INVALID,
                    "suelo de potencia en [0, nominal]")
    frac_safe = _f(safe_load_fraction, "fracción de carga safe")
    if not 0.0 < frac_safe < 1.0:
        raise _fail(ControlStatus.INVALID, "fracción safe en (0, 1)")

    def ops_sector(shared):
        load = shared["payload_power_w"]
        r = mission_operations_simulation(
            duration_s=duration_s, step_s=step_s,
            orbital_period_s=orbital_period_s,
            eclipse_duration_s=eclipse_duration_s,
            array_power_w=array_power_w, load_nominal_w=load,
            load_safe_w=load * frac_safe,
            battery_capacity_wh=battery_capacity_wh,
            initial_soc=initial_soc,
            thermal_capacity_j_k=thermal_capacity_j_k,
            thermal_sink_k=thermal_sink_k, thermal_k_w_k=thermal_k_w_k)
        return {"min_soc": float(r.min_soc), "temp_max_k": float(r.temp_max_k)}

    def derate_sector(shared):
        excess = max(0.0, shared["temp_max_k"] - t_ref)
        factor = max(0.0, 1.0 - derate * excess)
        return {"payload_power_w": max(floor_w, nominal * factor)}

    return coupled_cosimulation(
        initial={"payload_power_w": nominal, "min_soc": float(initial_soc),
                 "temp_max_k": t_ref},
        sectors=(("ops", ops_sector), ("derate", derate_sector)),
        tol=tol, max_iterations=max_iterations, damping=damping)


def ops_eps_thermal_cosimulation(*, initial_payload_power_w: object,
                                   payload_power_floor_w: object,
                                   derate_per_k: object, temp_ref_k: object,
                                   soc_ref: object, soc_derate_per_unit: object,
                                   duration_s: object, step_s: object,
                                   orbital_period_s: object,
                                   eclipse_duration_s: object,
                                   array_power_w: object,
                                   battery_capacity_wh: object,
                                   initial_soc: object,
                                   bus_voltage_v: object, dod_limit: object,
                                   charge_efficiency: object,
                                   discharge_efficiency: object,
                                   thermal_capacity_j_k: object,
                                   thermal_sink_k: object,
                                   thermal_k_w_k: object,
                                   safe_load_fraction: object = 0.5,
                                   tol: object = 1e-7,
                                   damping: object = 0.7,
                                   max_iterations: int = 60
                                   ) -> CosimulationResult:
    """Preset multi-dominio ops+EPS+térmica (AE-SIM-001, capa 257):
    tres sectores sobre el estado compartido —ops
    (`mission_operations_simulation`: publica min_soc/temp_max_k),
    EPS (`eps_orbit_power_profile` con la carga compartida como
    carga en sol y en eclipse y la misma energía de batería
    Wh/bus_V: publica eps_min_soc) y derate (reduce la potencia de
    carga desde la nominal por exceso térmico sobre la referencia
    Y por déficit de SOC EPS bajo `soc_ref`, con suelo de potencia).
    Con `soc_ref=0` el factor SOC es 1 y el preset reproduce
    exactamente `ops_power_thermal_cosimulation` en payload/min_soc/
    temp_max."""
    nominal = _f(initial_payload_power_w, "potencia nominal de carga")
    floor_w = _f(payload_power_floor_w, "suelo de potencia")
    derate = float(_nonneg(derate_per_k, "derating por K"))
    t_ref = _f(temp_ref_k, "T de referencia")
    soc_ref_f = _f(soc_ref, "SOC de referencia EPS")
    soc_derate = float(_nonneg(soc_derate_per_unit, "derating por SOC"))
    if floor_w < 0 or floor_w > nominal:
        raise _fail(ControlStatus.INVALID,
                    "suelo de potencia en [0, nominal]")
    if not 0.0 <= soc_ref_f <= 1.0:
        raise _fail(ControlStatus.INVALID, "soc_ref en [0, 1]")
    frac_safe = _f(safe_load_fraction, "fracción de carga safe")
    if not 0.0 < frac_safe < 1.0:
        raise _fail(ControlStatus.INVALID, "fracción safe en (0, 1)")
    bus_v = _f(bus_voltage_v, "tensión de bus")
    cap_wh = _f(battery_capacity_wh, "capacidad de batería Wh")
    soc0 = _f(initial_soc, "SOC inicial")
    if bus_v <= 0 or cap_wh <= 0:
        raise _fail(ControlStatus.INVALID, "bus/capacidad EPS > 0")
    if not 0.0 <= soc0 <= 1.0:
        raise _fail(ControlStatus.INVALID, "SOC inicial en [0, 1]")
    dod_f = _f(dod_limit, "DoD límite EPS")
    eff_c = _f(charge_efficiency, "eficiencia de carga EPS")
    eff_d = _f(discharge_efficiency, "eficiencia de descarga EPS")
    if not (0.0 < dod_f <= 1.0) or not (0.0 < eff_c <= 1.0) \
            or not (0.0 < eff_d <= 1.0):
        raise _fail(ControlStatus.INVALID, "DoD/eficiencias EPS en (0, 1]")
    duration_f = _f(duration_s, "duración")
    period_f = _f(orbital_period_s, "periodo orbital")
    if duration_f <= 0 or period_f <= 0:
        raise _fail(ControlStatus.INVALID, "duración/periodo > 0")
    num_orbits = max(1, math.ceil(duration_f / period_f))
    cap_ah = Decimal(str(cap_wh / bus_v))

    def _decf(v):
        return Decimal(str(v))

    def ops_sector(shared):
        load = shared["payload_power_w"]
        r = mission_operations_simulation(
            duration_s=duration_s, step_s=step_s,
            orbital_period_s=orbital_period_s,
            eclipse_duration_s=eclipse_duration_s,
            array_power_w=array_power_w, load_nominal_w=load,
            load_safe_w=load * frac_safe,
            battery_capacity_wh=battery_capacity_wh,
            initial_soc=initial_soc,
            thermal_capacity_j_k=thermal_capacity_j_k,
            thermal_sink_k=thermal_sink_k, thermal_k_w_k=thermal_k_w_k)
        return {"min_soc": float(r.min_soc), "temp_max_k": float(r.temp_max_k)}

    def eps_sector(shared):
        load = shared["payload_power_w"]
        r = eps_orbit_power_profile(
            orbital_period_s=_decf(_f(orbital_period_s, "periodo orbital")),
            eclipse_duration_s=_decf(_f(eclipse_duration_s, "eclipse")),
            solar_array_power_w=_decf(_f(array_power_w, "potencia de array")),
            load_sun_w=_decf(load), load_eclipse_w=_decf(load),
            battery_capacity_ah=cap_ah, bus_voltage_v=_decf(bus_v),
            depth_of_discharge_limit=_decf(dod_f),
            charge_efficiency=_decf(eff_c),
            discharge_efficiency=_decf(eff_d),
            num_orbits=num_orbits, initial_soc=_decf(soc0))
        return {"eps_min_soc": float(r.min_soc)}

    def derate_sector(shared):
        excess_t = max(0.0, shared["temp_max_k"] - t_ref)
        factor_t = max(0.0, 1.0 - derate * excess_t)
        deficit_s = max(0.0, soc_ref_f - shared["eps_min_soc"])
        factor_s = max(0.0, 1.0 - soc_derate * deficit_s)
        return {"payload_power_w": max(floor_w, nominal * factor_t * factor_s)}

    return coupled_cosimulation(
        initial={"payload_power_w": nominal, "min_soc": soc0,
                 "temp_max_k": t_ref, "eps_min_soc": soc0},
        sectors=(("ops", ops_sector), ("eps", eps_sector),
                 ("derate", derate_sector)),
        tol=tol, max_iterations=max_iterations, damping=damping)


def ops_attitude_link_cosimulation(*, initial_payload_power_w: object,
                                   payload_power_floor_w: object,
                                   derate_per_k: object, temp_ref_k: object,
                                   pointing_error_deg: object, beamwidth_3db_deg: object,
                                   baseline_margin_db: object, required_margin_db: object,
                                   link_derate_per_db: object,
                                   duration_s: object, step_s: object,
                                   orbital_period_s: object,
                                   eclipse_duration_s: object,
                                   array_power_w: object,
                                   battery_capacity_wh: object,
                                   initial_soc: object,
                                   thermal_capacity_j_k: object,
                                   thermal_sink_k: object,
                                   thermal_k_w_k: object,
                                   safe_load_fraction: object = 0.5,
                                   tol: object = 1e-7,
                                   damping: object = 0.7,
                                   max_iterations: int = 60
                                   ) -> CosimulationResult:
    """Preset multi-dominio ops+actitud+enlace (AE-SIM-001, capa 282): cuatro
    sectores sobre el estado compartido —ops (`mission_operations_simulation`:
    publica min_soc/temp_max_k), actitud apuntamiento (`pointing_loss_db` del
    motor satcom, L=12·(θ/θ_3dB)², con el error de apuntamiento como dato
    exógeno declarado), enlace (margen = base − pérdida de apuntamiento −
    penalización por potencia de carga respecto de la nominal
    [−10·log10(min(payload,nominal)/nominal); la potencia de carga alimenta
    el transmisor, declarado] y derate (reduce la potencia desde la nominal
    por exceso térmico sobre la referencia Y por déficit de margen de enlace
    bajo el requerido como dato, con suelo de potencia). Modelo declarado:
    las relaciones de derate y de penalización son datos del preset, no
    constantes del motor."""
    nominal = _f(initial_payload_power_w, "potencia nominal de carga")
    floor_w = _f(payload_power_floor_w, "suelo de potencia")
    derate = float(_nonneg(derate_per_k, "derating por K"))
    t_ref = _f(temp_ref_k, "T de referencia")
    if floor_w < 0 or floor_w > nominal:
        raise _fail(ControlStatus.INVALID, "suelo de potencia en [0, nominal]")
    frac_safe = _f(safe_load_fraction, "fracción de carga safe")
    if not 0.0 < frac_safe < 1.0:
        raise _fail(ControlStatus.INVALID, "fracción safe en (0, 1)")
    loss_db = float(pointing_loss_db(
        off_axis_deg=Decimal(str(pointing_error_deg)),
        beamwidth_3db_deg=Decimal(str(beamwidth_3db_deg))))
    baseline_db = _f(baseline_margin_db, "margen base")
    required_db = _f(required_margin_db, "margen requerido")
    link_derate = float(_nonneg(link_derate_per_db, "derating por dB"))

    def ops_sector(shared):
        load = shared["payload_power_w"]
        r = mission_operations_simulation(
            duration_s=duration_s, step_s=step_s,
            orbital_period_s=orbital_period_s,
            eclipse_duration_s=eclipse_duration_s,
            array_power_w=array_power_w, load_nominal_w=load,
            load_safe_w=load * frac_safe,
            battery_capacity_wh=battery_capacity_wh,
            initial_soc=initial_soc,
            thermal_capacity_j_k=thermal_capacity_j_k,
            thermal_sink_k=thermal_sink_k, thermal_k_w_k=thermal_k_w_k)
        return {"min_soc": float(r.min_soc), "temp_max_k": float(r.temp_max_k)}

    def attitude_sector(shared):
        return {"pointing_loss_db": loss_db}

    def link_sector(shared):
        if nominal > 0:
            ratio = min(1.0, shared["payload_power_w"] / nominal)
            penalty = -10.0 * math.log10(ratio) if ratio > 0 else 0.0
        else:
            penalty = 0.0
        return {"link_margin_db": baseline_db - shared["pointing_loss_db"] - penalty}

    def derate_sector(shared):
        excess_t = max(0.0, shared["temp_max_k"] - t_ref)
        factor_t = max(0.0, 1.0 - derate * excess_t)
        deficit_m = max(0.0, required_db - shared["link_margin_db"])
        factor_l = max(0.0, 1.0 - link_derate * deficit_m)
        return {"payload_power_w": max(floor_w, nominal * factor_t * factor_l)}

    return coupled_cosimulation(
        initial={"payload_power_w": nominal, "min_soc": _f(initial_soc, "SOC inicial"),
                 "temp_max_k": t_ref, "pointing_loss_db": 0.0,
                 "link_margin_db": baseline_db},
        sectors=(("ops", ops_sector), ("attitude", attitude_sector),
                 ("link", link_sector), ("derate", derate_sector)),
        tol=tol, max_iterations=max_iterations, damping=damping)


@dataclass(frozen=True)
class MissionMcResult:
    num_samples: int
    success_fraction: float
    recovered_fraction: float
    mean_downlinked_bits: float
    mean_min_soc: float
    p5_min_soc: float
    worst_min_soc: float
    sample_summaries: tuple

def _decode_param(value):
    if isinstance(value, dict) and set(value) == {"__dec__"}:
        return Decimal(value["__dec__"])
    if isinstance(value, list):
        return tuple(_decode_param(v) for v in value)
    if isinstance(value, dict):
        return {k: _decode_param(v) for k, v in value.items()}
    return value

def _encode_param(value):
    if isinstance(value, Decimal):
        return {"__dec__": str(value)}
    if isinstance(value, tuple):
        return [_encode_param(v) for v in value]
    if isinstance(value, dict):
        return {k: _encode_param(v) for k, v in value.items()}
    if isinstance(value, (str, int, float)) or value is None:
        return value
    return str(value)

def _telemetry_digest(telemetry):
    rounded = [[round(float(v), 6) if isinstance(v, (int, float)) else v
                for v in frame] for frame in telemetry]
    raw = json.dumps(rounded, sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()

def mission_monte_carlo_availability(*, num_samples: int, seed: int,
                                     ops_params: dict,
                                     array_factor_range: tuple = (0.85, 1.0),
                                     load_scale_range: tuple = (0.9, 1.15),
                                     soc_jitter_std: float = 0.03,
                                     fault_probability: float = 0.0) -> MissionMcResult:
    """Monte Carlo de misión sobre `mission_operations_simulation`: muestrea
    factor de array, escala de carga, jitter de SOC inicial y (opcional)
    inyección aleatoria de un fallo de batería, con semilla determinista.
    Disponibilidad = fracción de runs sin entrada en safe-mode; recuperadas
    = fracción con safe pero nominal al final. `ops_params` es el dict de
    kwargs base de la ops-sim (sin faults de muestreo)."""
    import random as _random

    if isinstance(num_samples, bool) or not isinstance(num_samples, int) \
            or num_samples < 1:
        raise _fail(ControlStatus.INVALID, "num_samples: entero >= 1")
    if isinstance(seed, bool) or not isinstance(seed, int):
        raise _fail(ControlStatus.INVALID, "seed: entero")
    lo_a, hi_a = (float(array_factor_range[0]), float(array_factor_range[1]))
    lo_l, hi_l = (float(load_scale_range[0]), float(load_scale_range[1]))
    if not (0.0 < lo_a <= hi_a) or not (0.0 < lo_l <= hi_l) \
            or soc_jitter_std < 0 or not (0.0 <= fault_probability <= 1.0):
        raise _fail(ControlStatus.INVALID, "rangos de muestreo no válidos")
    rng = _random.Random(seed)
    summaries = []
    successes = 0
    recovered = 0
    downlinked_total = 0.0
    min_socs = []
    for idx in range(num_samples):
        params = dict(ops_params)
        params["array_power_w"] = float(params["array_power_w"]) * rng.uniform(lo_a, hi_a)
        params["load_nominal_w"] = float(params["load_nominal_w"]) * rng.uniform(lo_l, hi_l)
        params["load_safe_w"] = float(params["load_safe_w"]) * rng.uniform(lo_l, hi_l)
        soc0 = float(params.get("initial_soc", 0.8)) \
            + (rng.gauss(0.0, soc_jitter_std) if soc_jitter_std > 0 else 0.0)
        params["initial_soc"] = min(1.0, max(0.0, soc0))
        faults = list(params.get("faults", ()) or ())
        if fault_probability > 0 and rng.random() < fault_probability:
            dur = float(params.get("duration_s", 0))
            t_inj = rng.uniform(0.0, 0.5 * dur) if dur > 0 else 0.0
            faults.append((t_inj, "battery", rng.uniform(0.3, 0.7),
                           rng.uniform(600.0, 1800.0)))
        params["faults"] = tuple(faults)
        res = mission_operations_simulation(**params)
        entered_safe = any(m == "safe" for _t, m, _w in res.mode_transitions)
        if not entered_safe:
            successes += 1
        elif res.final_mode == "nominal":
            recovered += 1
        downlinked_total += float(res.total_downlinked_bits)
        min_socs.append(res.min_soc)
        summaries.append((res.min_soc, float(res.total_downlinked_bits),
                          res.final_mode, entered_safe))
    ordered = sorted(min_socs)
    p5 = ordered[int(0.05 * (len(ordered) - 1))]
    return MissionMcResult(
        num_samples, successes / num_samples, recovered / num_samples,
        downlinked_total / num_samples,
        sum(min_socs) / len(min_socs), p5, ordered[0], tuple(summaries))

def mission_evidence_export(*, ops_params: dict,
                            result: MissionOpsResult) -> dict:
    """Expediente replayable de una ejecución de operaciones: parámetros
    codificados, telemetría redondeada a 6 decimales y digest SHA256 de
    referencia para verificar el replay (`mission_replay_from_evidence`)."""
    telemetry = [[round(float(v), 6) if isinstance(v, (int, float)) else v
                  for v in frame] for frame in result.telemetry]
    return {
        "schema": "aero-mission-evidence/1",
        "params": _encode_param(dict(ops_params)),
        "telemetry": telemetry,
        "mode_transitions": [[round(float(t), 6), m, w]
                              for t, m, w in result.mode_transitions],
        "total_downlinked_bits": str(result.total_downlinked_bits),
        "digest_sha256": _telemetry_digest(result.telemetry),
    }

def mission_replay_from_evidence(evidence: dict) -> MissionOpsResult:
    """Re-ejecuta la ops-sim desde los parámetros del expediente y verifica
    que la telemetría reproducida coincide (redondeo a 6 decimales) con la
    exportada; si no, UNSUPPORTED (expediente manipulado o incompatible)."""
    if not isinstance(evidence, dict) or evidence.get("schema") != "aero-mission-evidence/1":
        raise _fail(ControlStatus.INVALID, "expediente de misión no válido")
    params = _decode_param(evidence["params"])
    result = mission_operations_simulation(**params)
    recomputed = [[round(float(v), 6) if isinstance(v, (int, float)) else v
                   for v in frame] for frame in result.telemetry]
    if recomputed != evidence.get("telemetry"):
        raise _fail(ControlStatus.UNSUPPORTED,
                    "la telemetría exportada no coincide con el replay")
    if _telemetry_digest(result.telemetry) != evidence.get("digest_sha256"):
        raise _fail(ControlStatus.UNSUPPORTED,
                    "el replay no reproduce la telemetría exportada (digest distinto)")
    return result

def _pearson(xs, ys):
    n = len(xs)
    if n < 2:
        return 0.0
    mx = sum(xs) / n
    my = sum(ys) / n
    cov = sum((xs[i] - mx) * (ys[i] - my) for i in range(n))
    vx = sum((x - mx) ** 2 for x in xs)
    vy = sum((y - my) ** 2 for y in ys)
    if vx <= 0.0 or vy <= 0.0:
        return 0.0
    return cov / math.sqrt(vx * vy)

def _ranks(vals):
    order = sorted(range(len(vals)), key=lambda i: vals[i])
    ranks = [0.0] * len(vals)
    i = 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and vals[order[j + 1]] == vals[order[i]]:
            j += 1
        avg = (i + j) / 2.0 + 1.0
        for k in range(i, j + 1):
            ranks[order[k]] = avg
        i = j + 1
    return ranks

def _spearman(xs, ys):
    return _pearson(_ranks(xs), _ranks(ys))

@dataclass(frozen=True)
class SensitivityResult:
    num_samples: int
    input_names: tuple
    pearson_min_soc: tuple
    spearman_min_soc: tuple
    pearson_downlinked: tuple
    regression_coeffs_min_soc: tuple
    sample_inputs: tuple

def monte_carlo_sensitivity(*, num_samples: int, seed: int, ops_params: dict,
                            array_factor_range: tuple = (0.85, 1.0),
                            load_scale_range: tuple = (0.9, 1.15),
                            soc_jitter_std: float = 0.03) -> SensitivityResult:
    """Sensibilidad Monte Carlo sobre la ops-sim (Oleada 6): muestrea factor
    de array, escala de carga y jitter de SOC inicial (sin inyección de
    fallos: sensibilidad paramétrica limpia, declarado), ejecuta el
    simulador y resume correlaciones de Pearson/Spearman de cada entrada
    contra SOC mínimo y bits descargados, más coeficientes de regresión
    lineal centrada sobre el SOC mínimo (3 entradas -> sistema 3x3)."""
    import random as _random

    if isinstance(num_samples, bool) or not isinstance(num_samples, int) \
            or num_samples < 4:
        raise _fail(ControlStatus.INVALID, "num_samples: entero >= 4")
    if isinstance(seed, bool) or not isinstance(seed, int):
        raise _fail(ControlStatus.INVALID, "seed: entero")
    lo_a, hi_a = (float(array_factor_range[0]), float(array_factor_range[1]))
    lo_l, hi_l = (float(load_scale_range[0]), float(load_scale_range[1]))
    if not (0.0 < lo_a <= hi_a) or not (0.0 < lo_l <= hi_l) or soc_jitter_std < 0:
        raise _fail(ControlStatus.INVALID, "rangos de muestreo no válidos")
    soc_jitter_std = float(soc_jitter_std)
    rng = _random.Random(seed)
    inputs = []
    min_socs = []
    downlinked = []
    base_soc0 = float(ops_params.get("initial_soc", 0.8))
    for _idx in range(num_samples):
        factor_a = rng.uniform(lo_a, hi_a)
        scale_l = rng.uniform(lo_l, hi_l)
        soc0 = base_soc0 + (rng.gauss(0.0, soc_jitter_std)
                            if soc_jitter_std > 0 else 0.0)
        soc0 = min(1.0, max(0.0, soc0))
        params = dict(ops_params)
        params["array_power_w"] = float(params["array_power_w"]) * factor_a
        params["load_nominal_w"] = float(params["load_nominal_w"]) * scale_l
        params["load_safe_w"] = float(params["load_safe_w"]) * scale_l
        params["initial_soc"] = soc0
        res = mission_operations_simulation(**params)
        inputs.append((factor_a, scale_l, soc0))
        min_socs.append(res.min_soc)
        downlinked.append(float(res.total_downlinked_bits))
    cols = [[row[k] for row in inputs] for k in range(3)]
    names = ("array_factor", "load_scale", "initial_soc")
    pearson_soc = tuple(_pearson(cols[k], min_socs) for k in range(3))
    spearman_soc = tuple(_spearman(cols[k], min_socs) for k in range(3))
    pearson_dl = tuple(_pearson(cols[k], downlinked) for k in range(3))
    n = num_samples
    means = [sum(c) / n for c in cols]
    mean_y = sum(min_socs) / n
    xtx = [[sum((cols[i][r] - means[i]) * (cols[j][r] - means[j])
                for r in range(n)) for j in range(3)] for i in range(3)]
    xty = [sum((cols[i][r] - means[i]) * (min_socs[r] - mean_y)
               for r in range(n)) for i in range(3)]
    try:
        coeffs = _mv(_inv3(xtx), xty)
    except Exception:
        coeffs = [0.0, 0.0, 0.0]
    return SensitivityResult(
        n, names, pearson_soc, spearman_soc, pearson_dl,
        tuple(coeffs), tuple(inputs))
