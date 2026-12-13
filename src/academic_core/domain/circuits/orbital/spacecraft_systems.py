# SPDX-License-Identifier: MIT
"""Sistemas de nave (Oleada 2): GNC bucle cerrado, EPS, térmico, modos, fiabilidad, entorno.

Kernels de diseño preliminar con hipótesis declaradas en cada docstring:

* GNC en float (declarado): cuerpo rígido con momentos principales, PD con
  saturación de par/momento de rueda y gyro con sesgo/ruido; el conocimiento
  de actitud para el control es ideal (la estimación completa es trabajo
  futuro, no se declara aquí).
* EPS en Decimal: balance de energía por órbita (sol/eclipse) con eficiencias
  de carga/descarga y límites de capacidad/DoD como datos.
* Térmico en Decimal: red nodal de capacidades concentradas con enlaces
  conductores y fronteras a temperatura fija (datos); transitorio RK4 y
  estacionario por sistema lineal.
* Modos FEM de viga en float (declarado): matrices consistentes de
  Euler-Bernoulli y problema generalizado de autovalores resuelto por
  Cholesky + Jacobi propio (sin dependencias nuevas).
* Fiabilidad: RBD serie/paralelo exponencial y árbol de fallos (conjuntos
  de corte mínimos y probabilidad exacta por enumeración, eventos pequeños).
* Entorno (AE-ENV-001, modelos como datos): dosis desde un espectro de
  fluencia y factores de dosis dados; presión de viento solar. Sin tablas
  AP8/AE8 embebidas: lo que no está como dato no se inventa.
* Mecanismo: bisagra de despliegue 1-GDL con muelle/amortiguador y latch.

Todo ORACULO de diseño: no cambia las puertas de certificación A-01…A-07.
"""

from __future__ import annotations

import hashlib
import itertools
import json
import math
import random
import sys
from dataclasses import dataclass
from decimal import Decimal

from academic_core.domain.circuits.control.errors import ControlError, ControlStatus
from academic_core.domain.circuits.math import decimal_sqrt, make_context

SPACECRAFT_SYSTEMS_VERSION = "ae-spacecraft-systems/1"
_MP_KG = Decimal("1.67262192369E-27")


def _fail(status: ControlStatus, message: str) -> ControlError:
    return ControlError(status, message)


def _dec(value: object, label: str) -> Decimal:
    if isinstance(value, bool) or not isinstance(value, (Decimal, int)):
        raise _fail(ControlStatus.INVALID, f"{label}: se espera Decimal o int")
    v = Decimal(value)
    if not v.is_finite():
        raise _fail(ControlStatus.INVALID, f"{label}: debe ser finito")
    return v


def _pos(value: object, label: str) -> Decimal:
    v = _dec(value, label)
    if v <= 0:
        raise _fail(ControlStatus.INVALID, f"{label}: debe ser > 0")
    return v


def _nonneg(value: object, label: str) -> Decimal:
    v = _dec(value, label)
    if v < 0:
        raise _fail(ControlStatus.INVALID, f"{label}: debe ser >= 0")
    return v


def _f(value: object, label: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (Decimal, int, float)):
        raise _fail(ControlStatus.INVALID, f"{label}: se espera número")
    v = float(value)
    if not math.isfinite(v):
        raise _fail(ControlStatus.INVALID, f"{label}: debe ser finito")
    return v


def _vec3f(value: object, label: str) -> tuple:
    try:
        out = tuple(_f(v, label) for v in value)
    except TypeError:
        raise _fail(ControlStatus.INVALID, f"{label}: vector de 3 componentes")
    if len(out) != 3:
        raise _fail(ControlStatus.INVALID, f"{label}: vector de 3 componentes")
    return out


def _steps(duration: float, step: float, label: str) -> tuple:
    if duration < 0:
        raise _fail(ControlStatus.INVALID, f"{label}: duración >= 0")
    if step <= 0:
        raise _fail(ControlStatus.INVALID, f"{label}: paso > 0")
    n = int(math.ceil(duration / step)) if duration > 0 else 0
    if n > 2_000_000:
        raise _fail(ControlStatus.UNSUPPORTED, f"{label}: demasiados pasos")
    return n, (duration / n if n else 0.0)


# --- GNC en bucle cerrado (float declarado) -------------------------------------

def _q_mul(a, b):
    aw, ax, ay, az = a
    bw, bx, by, bz = b
    return (aw * bw - ax * bx - ay * by - az * bz,
            aw * bx + ax * bw + ay * bz - az * by,
            aw * by - ax * bz + ay * bw + az * bx,
            aw * bz + ax * by - ay * bx + az * bw)


def _q_conj(q):
    return (q[0], -q[1], -q[2], -q[3])


def _q_norm(q):
    n = math.sqrt(sum(v * v for v in q))
    if n == 0:
        raise _fail(ControlStatus.INVALID, "cuaternión nulo")
    return tuple(v / n for v in q)


def _pointing_error_rad(q, q_target) -> float:
    err = _q_mul(_q_conj(q_target), q)
    return 2.0 * math.acos(min(1.0, abs(err[0])))


@dataclass(frozen=True)
class AttitudeClosedLoopResult:
    final_quaternion_wxyz: tuple
    final_angular_velocity_rad_s: tuple
    final_wheel_momentum_nms: tuple
    initial_pointing_error_rad: float
    final_pointing_error_rad: float
    max_applied_torque_n_m: float
    saturated_steps: int
    steps: int


def attitude_closed_loop_simulation(*, initial_quaternion_wxyz: tuple,
                                    initial_angular_velocity_rad_s: tuple,
                                    target_quaternion_wxyz: tuple,
                                    principal_moments_kg_m2: tuple,
                                    duration_s: object, step_s: object,
                                    kp_n_m_rad: object, kd_n_m_s_rad: object,
                                    wheel_torque_max_n_m: object,
                                    wheel_momentum_capacity_nms: object,
                                    gyro_bias_rad_s: tuple = (0, 0, 0),
                                    gyro_noise_std_rad_s: object = 0,
                                    external_torque_n_m: tuple = (0, 0, 0),
                                    seed: int = 0) -> AttitudeClosedLoopResult:
    """Simulación ADCS básica: cuerpo rígido (momentos principales), PD hacia el
    cuaternión objetivo con par saturado por rueda y capacidad de momento, y
    gyro con sesgo + ruido determinista (semilla) en el término derivativo.
    El conocimiento de actitud es ideal (declarado). RK4 en float."""
    q = _q_norm(tuple(_f(v, "q") for v in initial_quaternion_wxyz))
    if len(q) != 4:
        raise _fail(ControlStatus.INVALID, "cuaternión de 4 componentes")
    q_tgt = _q_norm(tuple(_f(v, "q objetivo") for v in target_quaternion_wxyz))
    if len(q_tgt) != 4:
        raise _fail(ControlStatus.INVALID, "cuaternión objetivo de 4 componentes")
    omega = list(_vec3f(initial_angular_velocity_rad_s, "ω inicial"))
    inertia = _vec3f(principal_moments_kg_m2, "momentos principales")
    if any(v <= 0 for v in inertia):
        raise _fail(ControlStatus.INVALID, "momentos principales > 0")
    bias = _vec3f(gyro_bias_rad_s, "sesgo de gyro")
    tau_ext = _vec3f(external_torque_n_m, "par exterior")
    duration = _f(duration_s, "duración")
    step = _f(step_s, "paso")
    kp, kd = _f(kp_n_m_rad, "kp"), _f(kd_n_m_s_rad, "kd")
    if kp < 0 or kd < 0:
        raise _fail(ControlStatus.INVALID, "ganancias PD >= 0")
    tau_max = _f(wheel_torque_max_n_m, "par máximo de rueda")
    mom_cap = _f(wheel_momentum_capacity_nms, "capacidad de momento")
    noise_std = _f(gyro_noise_std_rad_s, "σ de gyro")
    if tau_max <= 0 or mom_cap <= 0 or noise_std < 0:
        raise _fail(ControlStatus.INVALID, "límites de rueda > 0 y σ >= 0")
    if isinstance(seed, bool) or not isinstance(seed, int):
        raise _fail(ControlStatus.INVALID, "seed: entero")
    n_steps, h = _steps(duration, step, "ADCS")
    rng = random.Random(seed)
    wheel_h = [0.0, 0.0, 0.0]
    err0 = _pointing_error_rad(q, q_tgt)
    max_torque = 0.0
    saturated = 0

    def control_torque(qs, ws, meas_offset, hh):
        qerr = _q_mul(_q_conj(q_tgt), qs)
        sign = 1.0 if qerr[0] >= 0 else -1.0
        e_vec = tuple(2.0 * sign * qerr[i] for i in (1, 2, 3))
        w_meas = tuple(ws[i] + bias[i] + meas_offset[i] for i in range(3))
        tau = []
        sat = False
        for i in range(3):
            cmd = -kp * e_vec[i] - kd * w_meas[i]
            applied = max(-tau_max, min(tau_max, cmd))
            if applied != cmd:
                sat = True
            if hh > 0:
                h_new = wheel_h[i] - applied * hh
                if h_new > mom_cap:
                    applied = (wheel_h[i] - mom_cap) / hh
                    sat = True
                elif h_new < -mom_cap:
                    applied = (wheel_h[i] + mom_cap) / hh
                    sat = True
            tau.append(applied)
        return tuple(tau), sat

    def deriv(state, meas_offset, hh):
        qs, ws = state[:4], state[4:7]
        tau, _sat = control_torque(qs, ws, meas_offset, hh)
        qd = tuple(0.5 * v for v in _q_mul(qs, (0.0, ws[0], ws[1], ws[2])))
        iw = (inertia[0] * ws[0], inertia[1] * ws[1], inertia[2] * ws[2])
        cross = (ws[1] * iw[2] - ws[2] * iw[1],
                 ws[2] * iw[0] - ws[0] * iw[2],
                 ws[0] * iw[1] - ws[1] * iw[0])
        wd = tuple((tau[i] + tau_ext[i] - cross[i]) / inertia[i] for i in range(3))
        return list(qd) + list(wd)

    state = list(q) + omega
    for _ in range(n_steps):
        meas_offset = tuple(rng.gauss(0.0, noise_std) for _ in range(3)) if noise_std > 0 else (0.0, 0.0, 0.0)
        _tau0, sat0 = control_torque(tuple(state[:4]), tuple(state[4:7]), meas_offset, h)
        tau_first, _ = control_torque(tuple(state[:4]), tuple(state[4:7]), meas_offset, h)
        max_torque = max(max_torque, max(abs(v) for v in tau_first))
        if sat0:
            saturated += 1
        k1 = deriv(state, meas_offset, h)
        s2 = [state[i] + 0.5 * h * k1[i] for i in range(7)]
        k2 = deriv(s2, meas_offset, h)
        s3 = [state[i] + 0.5 * h * k2[i] for i in range(7)]
        k3 = deriv(s3, meas_offset, h)
        s4 = [state[i] + h * k3[i] for i in range(7)]
        k4 = deriv(s4, meas_offset, h)
        state = [state[i] + h * (k1[i] + 2 * k2[i] + 2 * k3[i] + k4[i]) / 6.0 for i in range(7)]
        state[:4] = list(_q_norm(tuple(state[:4])))
        for i in range(3):
            wheel_h[i] -= tau_first[i] * h
    q_final = _q_norm(tuple(state[:4]))
    return AttitudeClosedLoopResult(
        q_final, tuple(state[4:7]), tuple(wheel_h), err0,
        _pointing_error_rad(q_final, q_tgt), max_torque, saturated, n_steps)


# --- EPS: perfil de potencia por órbita (Decimal) ------------------------------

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


# --- Red térmica nodal (Decimal) -------------------------------------------------

def _thermal_links(links, n_nodes):
    out = []
    for i, j, g in links:
        if isinstance(i, bool) or isinstance(j, bool) \
                or not isinstance(i, int) or not isinstance(j, int):
            raise _fail(ControlStatus.INVALID, "enlaces: índices enteros de nodo")
        if not (0 <= i < n_nodes and 0 <= j < n_nodes) or i == j:
            raise _fail(ControlStatus.INVALID, "enlaces: nodo fuera de rango o autorreferencia")
        out.append((i, j, _pos(g, "conductancia")))
    return out


def _thermal_boundaries(boundaries, n_nodes):
    out = []
    for node, g, t_fixed in boundaries:
        if isinstance(node, bool) or not isinstance(node, int) or not (0 <= node < n_nodes):
            raise _fail(ControlStatus.INVALID, "fronteras: nodo fuera de rango")
        out.append((node, _pos(g, "conductancia de frontera"), _dec(t_fixed, "T frontera")))
    return out


@dataclass(frozen=True)
class ThermalNetworkResult:
    final_temperatures_k: tuple
    steps: int


def thermal_node_network_transient(*, node_heat_capacities_j_k: tuple, links: tuple,
                                   boundaries: tuple, external_power_w: tuple,
                                   temperatures0_k: tuple, duration_s: object,
                                   step_s: object) -> ThermalNetworkResult:
    """Transitorio de red térmica de nodos concentrados: cada nodo intercambia
    por conducción con sus vecinos y con fronteras a T fija, más potencia
    externa constante por nodo. RK4 Decimal con el paso dado (capacidad como
    dato; la estabilidad exige paso acorde a C/g, no se adapta solo)."""
    caps = [_pos(c, "capacidad térmica") for c in node_heat_capacities_j_k]
    n = len(caps)
    if n == 0:
        raise _fail(ControlStatus.INVALID, "se necesita al menos un nodo")
    ext = [_dec(p, "potencia externa") for p in external_power_w]
    temps = [_dec(t, "temperatura inicial") for t in temperatures0_k]
    if len(ext) != n or len(temps) != n:
        raise _fail(ControlStatus.INVALID, "una potencia y una T0 por nodo")
    lk = _thermal_links(links, n)
    bd = _thermal_boundaries(boundaries, n)
    duration = _dec(duration_s, "duración")
    if duration < 0:
        raise _fail(ControlStatus.INVALID, "duración >= 0")
    step = _pos(step_s, "paso")
    ctx = make_context()
    n_steps = int(ctx.divide(duration, step).to_integral_value(rounding="ROUND_CEILING")) \
        if duration > 0 else 0
    if n_steps > 200_000:
        raise _fail(ControlStatus.UNSUPPORTED, "demasiados pasos térmicos")
    h = ctx.divide(duration, n_steps) if n_steps else Decimal(0)

    def deriv(state):
        out = []
        for i in range(n):
            q = ext[i]
            for a, b, g in lk:
                if a == i:
                    q = ctx.add(q, ctx.multiply(g, ctx.subtract(state[b], state[a])))
                elif b == i:
                    q = ctx.add(q, ctx.multiply(g, ctx.subtract(state[a], state[b])))
            for node, g, t_fixed in bd:
                if node == i:
                    q = ctx.add(q, ctx.multiply(g, ctx.subtract(t_fixed, state[i])))
            out.append(ctx.divide(q, caps[i]))
        return out

    state = list(temps)
    for _ in range(n_steps):
        k1 = deriv(state)
        s2 = [ctx.add(state[i], ctx.multiply(ctx.divide(h, 2), k1[i])) for i in range(n)]
        k2 = deriv(s2)
        s3 = [ctx.add(state[i], ctx.multiply(ctx.divide(h, 2), k2[i])) for i in range(n)]
        k3 = deriv(s3)
        s4 = [ctx.add(state[i], ctx.multiply(h, k3[i])) for i in range(n)]
        k4 = deriv(s4)
        state = [ctx.add(state[i], ctx.multiply(
            ctx.divide(ctx.add(ctx.add(k1[i], ctx.multiply(2, k2[i])),
                               ctx.add(ctx.multiply(2, k3[i]), k4[i])), 6), h))
            for i in range(n)]
    return ThermalNetworkResult(tuple(state), n_steps)


@dataclass(frozen=True)
class ThermalSteadyResult:
    temperatures_k: tuple


def _solve_decimal(matrix, rhs):
    ctx = make_context()
    n = len(rhs)
    aug = [list(matrix[i]) + [rhs[i]] for i in range(n)]
    for col in range(n):
        piv = max(range(col, n), key=lambda r: ctx.abs(aug[r][col]))
        if aug[piv][col] == 0:
            raise _fail(ControlStatus.UNSUPPORTED, "sistema térmico singular (sin referencia a frontera)")
        aug[col], aug[piv] = aug[piv], aug[col]
        pv = aug[col][col]
        aug[col] = [ctx.divide(v, pv) for v in aug[col]]
        for row in range(n):
            if row != col and aug[row][col] != 0:
                factor = aug[row][col]
                aug[row] = [ctx.subtract(aug[row][j], ctx.multiply(factor, aug[col][j]))
                            for j in range(n + 1)]
    return [aug[i][n] for i in range(n)]


def thermal_node_network_steady_state(*, num_nodes: int, links: tuple, boundaries: tuple,
                                      external_power_w: tuple) -> ThermalSteadyResult:
    """Estacionario de la red térmica: A·T = P + Σ g·T_frontera. Singular sin
    ninguna frontera (la red flota): UNSUPPORTED, no se inventa referencia."""
    if isinstance(num_nodes, bool) or not isinstance(num_nodes, int) or num_nodes < 1:
        raise _fail(ControlStatus.INVALID, "num_nodes: entero >= 1")
    n = num_nodes
    ext = [_dec(p, "potencia externa") for p in external_power_w]
    if len(ext) != n:
        raise _fail(ControlStatus.INVALID, "una potencia externa por nodo")
    lk = _thermal_links(links, n)
    bd = _thermal_boundaries(boundaries, n)
    ctx = make_context()
    a_mat = [[Decimal(0)] * n for _ in range(n)]
    rhs = list(ext)
    for i, j, g in lk:
        a_mat[i][i] = ctx.add(a_mat[i][i], g)
        a_mat[j][j] = ctx.add(a_mat[j][j], g)
        a_mat[i][j] = ctx.subtract(a_mat[i][j], g)
        a_mat[j][i] = ctx.subtract(a_mat[j][i], g)
    for node, g, t_fixed in bd:
        a_mat[node][node] = ctx.add(a_mat[node][node], g)
        rhs[node] = ctx.add(rhs[node], ctx.multiply(g, t_fixed))
    return ThermalSteadyResult(tuple(_solve_decimal(a_mat, rhs)))


# --- Modos propios FEM de viga (float declarado) ---------------------------------

@dataclass(frozen=True)
class FemModalResult:
    frequencies_hz: tuple
    angular_frequencies_rad_s: tuple
    free_dofs: int


def _chol_lower(mat):
    n = len(mat)
    low = [[0.0] * n for _ in range(n)]
    for i in range(n):
        for j in range(i + 1):
            s = mat[i][j] - sum(low[i][k] * low[j][k] for k in range(j))
            if i == j:
                if s <= 0:
                    raise _fail(ControlStatus.UNSUPPORTED, "matriz de masa no definida positiva")
                low[i][j] = math.sqrt(s)
            else:
                low[i][j] = s / low[j][j]
    return low


def _solve_lower(low, rhs):
    n = len(low)
    y = [0.0] * n
    for i in range(n):
        y[i] = (rhs[i] - sum(low[i][k] * y[k] for k in range(i))) / low[i][i]
    return y


def _jacobi_eigenvalues(mat):
    n = len(mat)
    a = [row[:] for row in mat]
    for _ in range(100):
        off = math.sqrt(sum(a[i][j] ** 2 for i in range(n) for j in range(n) if i != j))
        if off < 1e-12 * (1.0 + max(abs(a[i][i]) for i in range(n))):
            break
        for p in range(n - 1):
            for q in range(p + 1, n):
                if a[p][q] == 0.0:
                    continue
                tau = (a[q][q] - a[p][p]) / (2.0 * a[p][q])
                t = (1.0 if tau >= 0 else -1.0) / (abs(tau) + math.sqrt(1.0 + tau * tau))
                c = 1.0 / math.sqrt(1.0 + t * t)
                s = t * c
                for k in range(n):
                    akp, akq = a[k][p], a[k][q]
                    a[k][p] = c * akp - s * akq
                    a[k][q] = s * akp + c * akq
                for k in range(n):
                    apk, aqk = a[p][k], a[q][k]
                    a[p][k] = c * apk - s * aqk
                    a[q][k] = s * apk + c * aqk
    return sorted(a[i][i] for i in range(n))


def fem_beam_modal_frequencies(*, elements: tuple, supports: tuple,
                               num_modes: int | None = None) -> FemModalResult:
    """Frecuencias propias de viga Euler-Bernoulli FEM (float declarado):
    elementos (E, I, ρA, L), apoyos (fix_v, fix_θ) por nodo, matriz de masa
    consistente y autovalores generalizados por Cholesky + Jacobi propios."""
    if not elements:
        raise _fail(ControlStatus.INVALID, "se necesita al menos un elemento")
    elems = []
    for e in elements:
        vals = tuple(_f(v, "elemento modal") for v in e)
        if len(vals) != 4 or any(v <= 0 for v in vals):
            raise _fail(ControlStatus.INVALID, "elementos (E, I, ρA, L) positivos")
        elems.append(vals)
    n_nodes = len(elems) + 1
    if len(supports) != n_nodes:
        raise _fail(ControlStatus.INVALID, "un apoyo por nodo")
    fixed = []
    for node, (fix_v, fix_t) in enumerate(supports):
        if not isinstance(fix_v, bool) or not isinstance(fix_t, bool):
            raise _fail(ControlStatus.INVALID, "apoyos: pares de booleanos (fix_v, fix_θ)")
        if fix_v:
            fixed.append(2 * node)
        if fix_t:
            fixed.append(2 * node + 1)
    ndof = 2 * n_nodes
    stiff = [[0.0] * ndof for _ in range(ndof)]
    mass = [[0.0] * ndof for _ in range(ndof)]
    for idx, (e_mod, inertia, rho_a, length) in enumerate(elems):
        b = 0.5 * length
        ei = e_mod * inertia
        ke = [[12 * ei / length ** 3, 6 * ei / length ** 2, -12 * ei / length ** 3, 6 * ei / length ** 2],
              [6 * ei / length ** 2, 4 * ei / length, -6 * ei / length ** 2, 2 * ei / length],
              [-12 * ei / length ** 3, -6 * ei / length ** 2, 12 * ei / length ** 3, -6 * ei / length ** 2],
              [6 * ei / length ** 2, 2 * ei / length, -6 * ei / length ** 2, 4 * ei / length]]
        c0 = rho_a * length / 420.0
        me = [[156, 22 * length, 54, -13 * length],
              [22 * length, 4 * length ** 2, 13 * length, -3 * length ** 2],
              [54, 13 * length, 156, -22 * length],
              [-13 * length, -3 * length ** 2, -22 * length, 4 * length ** 2]]
        dofs = (2 * idx, 2 * idx + 1, 2 * idx + 2, 2 * idx + 3)
        for a in range(4):
            for bb in range(4):
                stiff[dofs[a]][dofs[bb]] += ke[a][bb]
                mass[dofs[a]][dofs[bb]] += c0 * me[a][bb]
        _ = b
    free = [i for i in range(ndof) if i not in set(fixed)]
    if not free:
        raise _fail(ControlStatus.INVALID, "sin grados de libertad libres")
    nf = len(free)
    k_red = [[stiff[i][j] for j in free] for i in free]
    m_red = [[mass[i][j] for j in free] for i in free]
    low = _chol_lower(m_red)
    # A = L^{-1} K L^{-T}: columnas resolviendo L Y = K, filas con L^T.
    y_cols = [_solve_lower(low, [k_red[r][c] for r in range(nf)]) for c in range(nf)]
    y_mat = [[y_cols[c][r] for c in range(nf)] for r in range(nf)]
    # A = Y·L^{-T}: cada fila se resuelve con L (A^T = L^{-1}·Y^T).
    a_mat = [_solve_lower(low, y_mat[r]) for r in range(nf)]
    for i in range(nf):
        for j in range(i + 1, nf):
            v = 0.5 * (a_mat[i][j] + a_mat[j][i])
            a_mat[i][j] = a_mat[j][i] = v
    lambdas = _jacobi_eigenvalues(a_mat)
    omegas = tuple(math.sqrt(max(lam, 0.0)) for lam in lambdas)
    freqs = tuple(w / (2.0 * math.pi) for w in omegas)
    if num_modes is not None:
        if isinstance(num_modes, bool) or not isinstance(num_modes, int) or num_modes < 1:
            raise _fail(ControlStatus.INVALID, "num_modes: entero >= 1")
        omegas, freqs = omegas[:num_modes], freqs[:num_modes]
    return FemModalResult(freqs, omegas, nf)


# --- Fiabilidad: RBD y árbol de fallos -------------------------------------------

@dataclass(frozen=True)
class MissionReliabilityResult:
    reliability: Decimal
    component_reliabilities: tuple
    mode: str


def mission_reliability(*, failure_rates_per_hour: tuple, duration_h: object,
                        mode: str) -> MissionReliabilityResult:
    """Fiabilidad exponencial: R_i = exp(−λ_i·t); serie = ΠR_i, paralelo =
    1−Π(1−R_i) (redundancia activa perfecta, eventos independientes)."""
    if mode not in ("series", "parallel"):
        raise _fail(ControlStatus.INVALID, "mode: 'series' o 'parallel'")
    rates = [_nonneg(r, "tasa de fallo") for r in failure_rates_per_hour]
    if not rates:
        raise _fail(ControlStatus.INVALID, "se necesita al menos un componente")
    t = _nonneg(duration_h, "duración")
    ctx = make_context()
    comps = []
    for lam in rates:
        comps.append(ctx.exp(ctx.minus(ctx.multiply(lam, t))))
    if mode == "series":
        rel = Decimal(1)
        for c in comps:
            rel = ctx.multiply(rel, c)
    else:
        prod = Decimal(1)
        for c in comps:
            prod = ctx.multiply(prod, ctx.subtract(1, c))
        rel = ctx.subtract(1, prod)
    return MissionReliabilityResult(rel, tuple(comps), mode)


def _tree_events(tree, depth=0):
    if depth > 32:
        raise _fail(ControlStatus.INVALID, "árbol de fallos demasiado profundo")
    if isinstance(tree, str):
        if not tree.strip():
            raise _fail(ControlStatus.INVALID, "evento básico vacío")
        return {tree}
    if isinstance(tree, (tuple, list)) and len(tree) >= 2 and tree[0] in ("AND", "OR"):
        events = set()
        for child in tree[1:]:
            events |= _tree_events(child, depth + 1)
        return events
    raise _fail(ControlStatus.INVALID, "nodo de árbol no válido (hoja o AND/OR)")


def _prune_minimal(sets):
    ordered = sorted(sets, key=lambda s: (len(s), sorted(s)))
    kept = []
    for s in ordered:
        if not any(k <= s for k in kept):
            kept.append(s)
    return kept


def fault_tree_minimal_cut_sets(*, tree: tuple, max_events: int = 20,
                                max_sets: int = 10000) -> tuple:
    """Conjuntos de corte mínimos del árbol de fallos dado como tuplas
    anidadas ("AND"/"OR" + hojas con nombre de evento). Enumeración exacta
    con poda de superconjuntos; topes de trabajo fail-closed."""
    events = _tree_events(tree)
    if len(events) > max_events:
        raise _fail(ControlStatus.UNSUPPORTED, "demasiados eventos básicos para enumerar")
    if isinstance(max_sets, bool) or not isinstance(max_sets, int) or max_sets < 1:
        raise _fail(ControlStatus.INVALID, "max_sets: entero >= 1")

    def cuts(node):
        if isinstance(node, str):
            return [frozenset((node,))]
        child_sets = [cuts(c) for c in node[1:]]
        if node[0] == "OR":
            merged = [s for cs in child_sets for s in cs]
        else:
            merged = [frozenset((s1 | s2)) for s1 in child_sets[0] for s2 in child_sets[1]]
            for cs in child_sets[2:]:
                merged = [frozenset((s1 | s2)) for s1 in merged for s2 in cs]
                if len(merged) > max_sets:
                    raise _fail(ControlStatus.UNSUPPORTED, "explosión combinatoria en el árbol")
        if len(merged) > max_sets:
            raise _fail(ControlStatus.UNSUPPORTED, "explosión combinatoria en el árbol")
        return _prune_minimal(merged)

    result = _prune_minimal(cuts(tree))
    return tuple(tuple(sorted(s)) for s in sorted(result, key=lambda s: (len(s), sorted(s))))


def fault_tree_top_probability(*, tree: tuple, event_probabilities: tuple) -> Decimal:
    """Probabilidad exacta del evento tope (eventos independientes) por
    enumeración de los 2^n subconjuntos (n <= 16)."""
    events = sorted(_tree_events(tree))
    if len(events) > 16:
        raise _fail(ControlStatus.UNSUPPORTED, "demasiados eventos para enumerar (máx. 16)")
    probs = {}
    for name, p in event_probabilities:
        if not isinstance(name, str) or name in probs:
            raise _fail(ControlStatus.INVALID, "probabilidades: nombres únicos")
        pv = _dec(p, "probabilidad")
        if not (0 <= pv <= 1):
            raise _fail(ControlStatus.INVALID, "probabilidades en [0, 1]")
        probs[name] = pv
    if set(probs) != set(events):
        raise _fail(ControlStatus.INVALID, "una probabilidad por evento básico del árbol")
    ctx = make_context()

    def evaluate(node, failed):
        if isinstance(node, str):
            return node in failed
        if node[0] == "AND":
            return all(evaluate(c, failed) for c in node[1:])
        return any(evaluate(c, failed) for c in node[1:])

    total = Decimal(0)
    for mask in range(1 << len(events)):
        failed = {events[i] for i in range(len(events)) if mask & (1 << i)}
        if not evaluate(tree, failed):
            continue
        term = Decimal(1)
        for ev in events:
            term = ctx.multiply(term, probs[ev] if ev in failed else ctx.subtract(1, probs[ev]))
        total = ctx.add(total, term)
    return total


# --- Entorno espacial como datos (AE-ENV-001 básico) ------------------------------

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


# --- Mecanismo: bisagra de despliegue (float declarado) ---------------------------

@dataclass(frozen=True)
class HingeDeploymentResult:
    final_angle_rad: float
    final_rate_rad_s: float
    latched: bool
    steps: int


def hinge_deployment_simulation(*, moment_of_inertia_kg_m2: object,
                                spring_torque_n_m: object, damping_n_m_s_rad: object,
                                target_angle_rad: object, duration_s: object,
                                step_s: object, initial_angle_rad: object = 0,
                                initial_rate_rad_s: object = 0) -> HingeDeploymentResult:
    """Despliegue 1-GDL con muelle constante hacia el latch y amortiguador:
    I·θ¨ = τ_muelle·sign(θ_destino−θ) − c·θ˙, con topes [0, θ_destino] y latch
    al cruzar (sin rebote modelado: al latchear θ queda fijo)."""
    inertia = _f(moment_of_inertia_kg_m2, "inercia")
    if inertia <= 0:
        raise _fail(ControlStatus.INVALID, "inercia > 0")
    tau_s = _f(spring_torque_n_m, "par de muelle")
    damp = _f(damping_n_m_s_rad, "amortiguamiento")
    if tau_s < 0 or damp < 0:
        raise _fail(ControlStatus.INVALID, "par de muelle y amortiguamiento >= 0")
    target = _f(target_angle_rad, "ángulo destino")
    if target <= 0:
        raise _fail(ControlStatus.INVALID, "ángulo destino > 0")
    angle = _f(initial_angle_rad, "ángulo inicial")
    rate = _f(initial_rate_rad_s, "velocidad inicial")
    if not (0 <= angle <= target):
        raise _fail(ControlStatus.INVALID, "ángulo inicial fuera de [0, destino]")
    duration = _f(duration_s, "duración")
    step = _f(step_s, "paso")
    n_steps, h = _steps(duration, step, "bisagra")
    latched = angle >= target

    def deriv(a, r):
        if latched:
            return r, 0.0
        direction = 1.0 if target > a else (-1.0 if target < a else 0.0)
        return r, (tau_s * direction - damp * r) / inertia

    for _ in range(n_steps):
        if latched:
            break
        k1a, k1r = deriv(angle, rate)
        k2a, k2r = deriv(angle + 0.5 * h * k1a, rate + 0.5 * h * k1r)
        k3a, k3r = deriv(angle + 0.5 * h * k2a, rate + 0.5 * h * k2r)
        k4a, k4r = deriv(angle + h * k3a, rate + h * k3r)
        angle = angle + h * (k1a + 2 * k2a + 2 * k3a + k4a) / 6.0
        rate = rate + h * (k1r + 2 * k2r + 2 * k3r + k4r) / 6.0
        if angle >= target:
            angle, rate, latched = target, 0.0, True
        elif angle <= 0.0:
            angle, rate = 0.0, max(rate, 0.0)
    return HingeDeploymentResult(angle, rate, latched, n_steps)

# --- Estimación de actitud EKF (MEKF) en el bucle GNC (float declarado) ----------

def _mm(a, b):
    return [[sum(a[i][k] * b[k][j] for k in range(len(b))) for j in range(len(b[0]))]
            for i in range(len(a))]


def _mt(a):
    return [[a[j][i] for j in range(len(a))] for i in range(len(a[0]))]


def _mv(a, v):
    return [sum(a[i][k] * v[k] for k in range(len(v))) for i in range(len(a))]


def _inv3(m):
    aug = [list(m[i]) + [1.0 if i == j else 0.0 for j in range(3)] for i in range(3)]
    for col in range(3):
        piv = max(range(col, 3), key=lambda r: abs(aug[r][col]))
        if abs(aug[piv][col]) < 1e-300:
            raise _fail(ControlStatus.UNSUPPORTED, "matriz de medida singular en el EKF")
        aug[col], aug[piv] = aug[piv], aug[col]
        pv = aug[col][col]
        aug[col] = [v / pv for v in aug[col]]
        for row in range(3):
            if row != col and aug[row][col] != 0.0:
                factor = aug[row][col]
                aug[row] = [aug[row][j] - factor * aug[col][j] for j in range(6)]
    return [row[3:] for row in aug]


def _quat_exp(vec):
    angle = math.sqrt(sum(v * v for v in vec))
    if angle < 1e-12:
        return _q_norm((1.0, 0.5 * vec[0], 0.5 * vec[1], 0.5 * vec[2]))
    half = 0.5 * angle
    s = math.sin(half) / angle
    return (math.cos(half), s * vec[0], s * vec[1], s * vec[2])


def _skew(w):
    return [[0.0, -w[2], w[1]], [w[2], 0.0, -w[0]], [-w[1], w[0], 0.0]]


def _angle_between(qa, qb) -> float:
    dot = abs(sum(qa[i] * qb[i] for i in range(4)))
    return 2.0 * math.acos(min(1.0, dot))


@dataclass(frozen=True)
class AttitudeEkfResult:
    final_true_pointing_error_rad: float
    final_estimation_error_rad: float
    rms_estimation_error_rad: float
    final_bias_error_rad_s: float
    final_quaternion_true_wxyz: tuple
    final_quaternion_est_wxyz: tuple
    max_applied_torque_n_m: float
    saturated_steps: int
    steps: int




@dataclass(frozen=True)
class RigidBodyDecimalResult:
    final_quaternion_wxyz: tuple
    final_angular_velocity_rad_s: tuple
    angular_momentum_magnitude_kg_m2_s: Decimal
    kinetic_energy_j: Decimal
    steps: int
    hypotheses: tuple


def attitude_propagate_decimal(*, initial_quaternion_wxyz: tuple,
                               initial_angular_velocity_rad_s: tuple,
                               principal_moments_kg_m2: tuple,
                               torque_n_m: tuple = (0, 0, 0),
                               duration_s: object, step_s: object
                               ) -> RigidBodyDecimalResult:
    """Propagación Decimal del sólido rígido (AE-GNC-001, capa 90):
    cinemática de cuaternión q̇ = ½·q⊗ω y dinámica de Euler
    I·ω̇ = τ − ω×(Iω) con momentos principales y par constante en
    ejes cuerpo como datos; RK4 clásico con paso ajustado a
    duration/n y renormalización del cuaternión en cada paso.
    Camino Decimal frente al float del lazo cerrado existente:
    en torques libres conserva momento angular y energía (verificado
    en tests contra un RK4 float independiente)."""
    ctx = make_context()

    def _d3(value, label):
        try:
            items = tuple(value)
        except TypeError:
            raise _fail(ControlStatus.INVALID, f"{label}: tupla de 3")
        if len(items) != 3:
            raise _fail(ControlStatus.INVALID, f"{label}: tupla de 3")
        out = []
        for v in items:
            if isinstance(v, bool):
                raise _fail(ControlStatus.INVALID, f"{label}: valor no válido")
            if isinstance(v, Decimal):
                out.append(v)
            elif isinstance(v, int):
                out.append(Decimal(v))
            elif isinstance(v, float):
                out.append(Decimal(str(v)))
            else:
                raise _fail(ControlStatus.INVALID, f"{label}: valor no válido")
        return tuple(out)

    def _d4(value, label):
        try:
            items = tuple(value)
        except TypeError:
            raise _fail(ControlStatus.INVALID, f"{label}: tupla de 4")
        if len(items) != 4:
            raise _fail(ControlStatus.INVALID, f"{label}: tupla de 4")
        out = []
        for v in items:
            if isinstance(v, bool):
                raise _fail(ControlStatus.INVALID, f"{label}: valor no válido")
            if isinstance(v, Decimal):
                out.append(v)
            elif isinstance(v, int):
                out.append(Decimal(v))
            elif isinstance(v, float):
                out.append(Decimal(str(v)))
            else:
                raise _fail(ControlStatus.INVALID, f"{label}: valor no válido")
        return tuple(out)

    q0 = _d4(initial_quaternion_wxyz, "cuaternión inicial")
    w0 = _d3(initial_angular_velocity_rad_s, "ω inicial")
    moments = _d3(principal_moments_kg_m2, "momentos principales")
    torque = _d3(torque_n_m, "par")
    if any(m <= 0 for m in moments):
        raise _fail(ControlStatus.INVALID, "momentos principales > 0")
    try:

        dur = duration_s if isinstance(duration_s, Decimal) \
            else Decimal(str(duration_s))
        stp = step_s if isinstance(step_s, Decimal) else Decimal(str(step_s))
    except Exception:
        raise _fail(ControlStatus.INVALID, "duración/paso no válidos")
    if isinstance(duration_s, bool) or isinstance(step_s, bool) \
            or dur <= 0 or stp <= 0:
        raise _fail(ControlStatus.INVALID, "duración y paso > 0")
    norm0 = decimal_sqrt(sum((ctx.multiply(v, v) for v in q0), Decimal(0)))
    if norm0 <= 0:
        raise _fail(ControlStatus.INVALID, "cuaternión inicial nulo")
    q = [ctx.divide(v, norm0) for v in q0]
    w = list(w0)
    n_steps = max(1, math.ceil(float(dur) / float(stp)))
    dt = ctx.divide(dur, Decimal(n_steps))
    half = Decimal("0.5")

    def deriv(state):
        qq, ww = state[:4], state[4:]
        qd = [
            ctx.multiply(half, ctx.subtract(ctx.subtract(ctx.minus(ctx.multiply(qq[1], ww[0])), ctx.multiply(qq[2], ww[1])), ctx.multiply(qq[3], ww[2]))),
            ctx.multiply(half, ctx.add(ctx.subtract(ctx.add(ctx.multiply(qq[0], ww[0]), ctx.multiply(qq[2], ww[2])), ctx.multiply(qq[3], ww[1])), Decimal(0))),
            ctx.multiply(half, ctx.add(ctx.subtract(ctx.add(ctx.multiply(qq[0], ww[1]), ctx.multiply(qq[3], ww[0])), ctx.multiply(qq[1], ww[2])), Decimal(0))),
            ctx.multiply(half, ctx.subtract(ctx.add(ctx.multiply(qq[0], ww[2]), ctx.multiply(qq[1], ww[1])), ctx.multiply(qq[2], ww[0]))),
        ]
        iw = [ctx.multiply(moments[i], ww[i]) for i in range(3)]
        cross = [
            ctx.subtract(ctx.multiply(ww[1], iw[2]), ctx.multiply(ww[2], iw[1])),
            ctx.subtract(ctx.multiply(ww[2], iw[0]), ctx.multiply(ww[0], iw[2])),
            ctx.subtract(ctx.multiply(ww[0], iw[1]), ctx.multiply(ww[1], iw[0])),
        ]
        wd = [ctx.divide(ctx.subtract(torque[i], cross[i]), moments[i])
              for i in range(3)]
        return qd + wd

    state = q + w
    for _step in range(n_steps):
        k1 = deriv(state)
        s2 = [ctx.add(state[i], ctx.multiply(ctx.multiply(half, dt), k1[i]))
              for i in range(7)]
        k2 = deriv(s2)
        s3 = [ctx.add(state[i], ctx.multiply(ctx.multiply(half, dt), k2[i]))
              for i in range(7)]
        k3 = deriv(s3)
        s4 = [ctx.add(state[i], ctx.multiply(dt, k3[i])) for i in range(7)]
        k4 = deriv(s4)
        state = [ctx.add(state[i], ctx.multiply(dt, ctx.divide(
            ctx.add(ctx.add(k1[i], k4[i]),
                    ctx.multiply(2, ctx.add(k2[i], k3[i]))), 6)))
            for i in range(7)]
        qn = decimal_sqrt(sum((ctx.multiply(v, v) for v in state[:4]),
                              Decimal(0)))
        if qn <= 0:
            raise _fail(ControlStatus.UNSUPPORTED,
                        "cuaternión degenerado en la propagación")
        state[:4] = [ctx.divide(v, qn) for v in state[:4]]
    iw_f = [ctx.multiply(moments[i], state[4 + i]) for i in range(3)]
    l_mag = decimal_sqrt(sum((ctx.multiply(v, v) for v in iw_f), Decimal(0)))
    energy = ctx.multiply(half, sum(
        (ctx.multiply(moments[i], ctx.multiply(state[4 + i], state[4 + i]))
         for i in range(3)), Decimal(0)))
    return RigidBodyDecimalResult(
        tuple(state[:4]), tuple(state[4:]), l_mag, energy, n_steps,
        ("par constante en ejes cuerpo; RK4 Decimal con renormalización "
         "del cuaternión por paso; sin rueda de reacción ni control "
         "(eso es el lazo float existente)",))



@dataclass(frozen=True)
class AttitudeClosedLoopDecimalResult:
    final_quaternion_wxyz: tuple
    final_angular_velocity_rad_s: tuple
    final_wheel_momentum_nms: tuple
    initial_pointing_error_rad: Decimal
    final_pointing_error_rad: Decimal
    max_applied_torque_n_m: Decimal
    saturated_steps: int
    steps: int


def attitude_closed_loop_decimal(*, initial_quaternion_wxyz: tuple,
                                 initial_angular_velocity_rad_s: tuple,
                                 target_quaternion_wxyz: tuple,
                                 principal_moments_kg_m2: tuple,
                                 duration_s: object, step_s: object,
                                 kp_n_m_rad: object, kd_n_m_s_rad: object,
                                 wheel_torque_max_n_m: object,
                                 wheel_momentum_capacity_nms: object,
                                 gyro_bias_rad_s: tuple = (0, 0, 0),
                                 gyro_noise_std_rad_s: object = 0,
                                 external_torque_n_m: tuple = (0, 0, 0),
                                 seed: int = 0
                                 ) -> AttitudeClosedLoopDecimalResult:
    """Lazo PD cerrado en Decimal (AE-GNC-001/002, capa 91): espejo
    Decimal de `attitude_closed_loop_simulation` — misma ley (error de
    cuaternión con signo, par saturado por rueda y capacidad de
    momento, gyro con sesgo y ruido determinista con la misma secuencia
    de sorteos), misma integración RK4 con renormalización por paso y
    conocimiento de actitud ideal declarado. El MEKF sigue en float."""
    from academic_core.domain.circuits.math import decimal_atan2

    ctx = make_context()

    def _dvals(value, label, count):
        try:
            items = tuple(value)
        except TypeError:
            raise _fail(ControlStatus.INVALID, f"{label}: tupla de {count}")
        if len(items) != count:
            raise _fail(ControlStatus.INVALID, f"{label}: tupla de {count}")
        out = []
        for v in items:
            if isinstance(v, bool):
                raise _fail(ControlStatus.INVALID, f"{label}: valor no válido")
            if isinstance(v, Decimal):
                out.append(v)
            elif isinstance(v, int):
                out.append(Decimal(v))
            elif isinstance(v, float):
                out.append(Decimal(str(v)))
            else:
                raise _fail(ControlStatus.INVALID, f"{label}: valor no válido")
        return tuple(out)

    def _d1(value, label):
        return _dvals((value,), label, 1)[0]

    def _q_norm(q):
        n = decimal_sqrt(sum((ctx.multiply(v, v) for v in q), Decimal(0)))
        if n <= 0:
            raise _fail(ControlStatus.INVALID, "cuaternión nulo")
        return tuple(ctx.divide(v, n) for v in q)

    def _q_mul(a, b):
        return (
            ctx.subtract(ctx.subtract(ctx.subtract(
                ctx.multiply(a[0], b[0]), ctx.multiply(a[1], b[1])),
                ctx.multiply(a[2], b[2])), ctx.multiply(a[3], b[3])),
            ctx.add(ctx.add(ctx.subtract(ctx.multiply(a[0], b[1]),
                                         ctx.multiply(a[3], b[2])),
                            ctx.multiply(a[1], b[0])),
                    ctx.multiply(a[2], b[3])),
            ctx.add(ctx.add(ctx.subtract(ctx.multiply(a[0], b[2]),
                                         ctx.multiply(a[1], b[3])),
                            ctx.multiply(a[2], b[0])),
                    ctx.multiply(a[3], b[1])),
            ctx.add(ctx.add(ctx.subtract(ctx.multiply(a[0], b[3]),
                                         ctx.multiply(a[1], b[2])),
                            ctx.multiply(a[3], b[0])),
                    ctx.multiply(a[2], b[1])),
        )

    def _q_conj(q):
        return (q[0], ctx.minus(q[1]), ctx.minus(q[2]), ctx.minus(q[3]))

    def _pointing_error(q, q_tgt):
        err = _q_mul(_q_conj(q_tgt), q)
        vec_n = decimal_sqrt(sum((ctx.multiply(err[i], err[i])
                                  for i in (1, 2, 3)), Decimal(0)))
        return ctx.multiply(2, decimal_atan2(vec_n, err[0].copy_abs()))

    q = _q_norm(_dvals(initial_quaternion_wxyz, "q", 4))
    q_tgt = _q_norm(_dvals(target_quaternion_wxyz, "q objetivo", 4))
    omega = list(_d3 := _dvals(initial_angular_velocity_rad_s, "ω inicial", 3))
    inertia = _dvals(principal_moments_kg_m2, "momentos principales", 3)
    if any(v <= 0 for v in inertia):
        raise _fail(ControlStatus.INVALID, "momentos principales > 0")
    bias = _dvals(gyro_bias_rad_s, "sesgo de gyro", 3)
    tau_ext = _dvals(external_torque_n_m, "par exterior", 3)
    dur = _d1(duration_s, "duración")
    stp = _d1(step_s, "paso")
    kp = _d1(kp_n_m_rad, "kp")
    kd = _d1(kd_n_m_s_rad, "kd")
    if kp < 0 or kd < 0:
        raise _fail(ControlStatus.INVALID, "ganancias PD >= 0")
    tau_max = _d1(wheel_torque_max_n_m, "par máximo de rueda")
    mom_cap = _d1(wheel_momentum_capacity_nms, "capacidad de momento")
    noise_std = _d1(gyro_noise_std_rad_s, "σ de gyro")
    if tau_max <= 0 or mom_cap <= 0 or noise_std < 0:
        raise _fail(ControlStatus.INVALID, "límites de rueda > 0 y σ >= 0")
    if isinstance(seed, bool) or not isinstance(seed, int):
        raise _fail(ControlStatus.INVALID, "seed: entero")
    if dur < 0 or stp <= 0:
        raise _fail(ControlStatus.INVALID, "duración >= 0 y paso > 0")
    n_steps = int(math.ceil(float(dur) / float(stp))) if dur > 0 else 0
    if n_steps > 2000000:
        raise _fail(ControlStatus.UNSUPPORTED, "ADCS: demasiados pasos")
    dt = ctx.divide(dur, Decimal(n_steps)) if n_steps else Decimal(0)
    rng = random.Random(seed)
    wheel_h = [Decimal(0), Decimal(0), Decimal(0)]
    err0 = _pointing_error(q, q_tgt)
    max_torque = Decimal(0)
    saturated = 0

    def control_torque(qs, ws, meas_offset):
        qerr = _q_mul(_q_conj(q_tgt), qs)
        sign = Decimal(1) if qerr[0] >= 0 else Decimal(-1)
        e_vec = tuple(ctx.multiply(ctx.multiply(2, sign), qerr[i])
                      for i in (1, 2, 3))
        w_meas = tuple(ctx.add(ws[i], ctx.add(bias[i], meas_offset[i]))
                       for i in range(3))
        tau = []
        sat = False
        for i in range(3):
            cmd = ctx.subtract(ctx.minus(ctx.multiply(kp, e_vec[i])),
                               ctx.multiply(kd, w_meas[i]))
            applied = max(-tau_max, min(tau_max, cmd))
            if applied != cmd:
                sat = True
            if dt > 0:
                h_new = ctx.subtract(wheel_h[i], ctx.multiply(applied, dt))
                if h_new > mom_cap:
                    applied = ctx.divide(ctx.subtract(wheel_h[i], mom_cap), dt)
                    sat = True
                elif h_new < -mom_cap:
                    applied = ctx.divide(ctx.add(wheel_h[i], mom_cap), dt)
                    sat = True
            tau.append(applied)
        return tuple(tau), sat

    def deriv(state, meas_offset):
        qs, ws = state[:4], state[4:7]
        tau, _sat = control_torque(qs, ws, meas_offset)
        qd = [ctx.multiply(Decimal("0.5"), v)
              for v in _q_mul(qs, (Decimal(0), ws[0], ws[1], ws[2]))]
        iw = [ctx.multiply(inertia[i], ws[i]) for i in range(3)]
        cross = [
            ctx.subtract(ctx.multiply(ws[1], iw[2]), ctx.multiply(ws[2], iw[1])),
            ctx.subtract(ctx.multiply(ws[2], iw[0]), ctx.multiply(ws[0], iw[2])),
            ctx.subtract(ctx.multiply(ws[0], iw[1]), ctx.multiply(ws[1], iw[0])),
        ]
        wd = [ctx.divide(ctx.subtract(ctx.add(tau[i], tau_ext[i]), cross[i]),
                         inertia[i]) for i in range(3)]
        return qd + wd

    state = list(q) + omega
    half = Decimal("0.5")
    for _step in range(n_steps):
        meas_offset = tuple(
            Decimal(str(rng.gauss(0.0, float(noise_std)))) for _ in range(3)) \
            if noise_std > 0 else (Decimal(0), Decimal(0), Decimal(0))
        tau_first, sat0 = control_torque(tuple(state[:4]),
                                         tuple(state[4:7]), meas_offset)
        max_torque = max(max_torque, max(abs(v) for v in tau_first))
        if sat0:
            saturated += 1
        k1 = deriv(state, meas_offset)
        s2 = [ctx.add(state[i], ctx.multiply(ctx.multiply(half, dt), k1[i]))
              for i in range(7)]
        k2 = deriv(s2, meas_offset)
        s3 = [ctx.add(state[i], ctx.multiply(ctx.multiply(half, dt), k2[i]))
              for i in range(7)]
        k3 = deriv(s3, meas_offset)
        s4 = [ctx.add(state[i], ctx.multiply(dt, k3[i])) for i in range(7)]
        k4 = deriv(s4, meas_offset)
        state = [ctx.add(state[i], ctx.multiply(dt, ctx.divide(
            ctx.add(ctx.add(k1[i], k4[i]),
                    ctx.multiply(2, ctx.add(k2[i], k3[i]))), 6)))
            for i in range(7)]
        state[:4] = list(_q_norm(tuple(state[:4])))
        for i in range(3):
            wheel_h[i] = ctx.subtract(wheel_h[i],
                                      ctx.multiply(tau_first[i], dt))
    q_final = _q_norm(tuple(state[:4]))
    return AttitudeClosedLoopDecimalResult(
        q_final, tuple(state[4:7]), tuple(wheel_h), err0,
        _pointing_error(q_final, q_tgt), max_torque, saturated, n_steps)

def attitude_ekf_closed_loop_simulation(*, initial_quaternion_wxyz: tuple,
                                        initial_angular_velocity_rad_s: tuple,
                                        target_quaternion_wxyz: tuple,
                                        principal_moments_kg_m2: tuple,
                                        duration_s: object, step_s: object,
                                        kp_n_m_rad: object, kd_n_m_s_rad: object,
                                        wheel_torque_max_n_m: object,
                                        wheel_momentum_capacity_nms: object,
                                        gyro_bias_true_rad_s: tuple = (0, 0, 0),
                                        gyro_noise_std_rad_s: object = 0,
                                        attitude_meas_std_rad: object = 0.001,
                                        attitude_meas_interval_s: object = None,
                                        bias_random_walk_std: object = 0,
                                        initial_bias_est_rad_s: tuple = (0, 0, 0),
                                        initial_estimation_error_rad: object = 0.05,
                                        initial_cov_theta_rad2: object = 0.0025,
                                        initial_cov_bias_rad2_s: object = 2.5e-5,
                                        external_torque_n_m: tuple = (0, 0, 0),
                                        seed: int = 0) -> AttitudeEkfResult:
    """Bucle ADCS cerrado con estimación MEKF (error-state [δθ, δb] 6D):
    el control PD usa el cuaternión ESTIMADO y el gyro corregido por el sesgo
    estimado; el EKF se alimenta del gyro (sesgo verdadero + ruido dados) y
    de medidas de actitud periódicas con ruido dado. Sin medidas
    (intervalo None) la estimación deriva por el error de sesgo: es el caso
    de comparación. Float declarado; semilla determinista."""
    q_true = _q_norm(tuple(_f(v, "q") for v in initial_quaternion_wxyz))
    if len(q_true) != 4:
        raise _fail(ControlStatus.INVALID, "cuaternión de 4 componentes")
    q_tgt = _q_norm(tuple(_f(v, "q objetivo") for v in target_quaternion_wxyz))
    if len(q_tgt) != 4:
        raise _fail(ControlStatus.INVALID, "cuaternión objetivo de 4 componentes")
    omega = list(_vec3f(initial_angular_velocity_rad_s, "ω inicial"))
    inertia = _vec3f(principal_moments_kg_m2, "momentos principales")
    if any(v <= 0 for v in inertia):
        raise _fail(ControlStatus.INVALID, "momentos principales > 0")
    bias_true = _vec3f(gyro_bias_true_rad_s, "sesgo verdadero")
    b_est = list(_vec3f(initial_bias_est_rad_s, "sesgo inicial estimado"))
    tau_ext = _vec3f(external_torque_n_m, "par exterior")
    duration = _f(duration_s, "duración")
    step = _f(step_s, "paso")
    kp, kd = _f(kp_n_m_rad, "kp"), _f(kd_n_m_s_rad, "kd")
    if kp < 0 or kd < 0:
        raise _fail(ControlStatus.INVALID, "ganancias PD >= 0")
    tau_max = _f(wheel_torque_max_n_m, "par máximo de rueda")
    mom_cap = _f(wheel_momentum_capacity_nms, "capacidad de momento")
    gyro_std = _f(gyro_noise_std_rad_s, "σ de gyro")
    att_std = _f(attitude_meas_std_rad, "σ de actitud")
    bias_rw = _f(bias_random_walk_std, "σ random walk de sesgo")
    init_err = _f(initial_estimation_error_rad, "error inicial de estimación")
    cov_theta = _f(initial_cov_theta_rad2, "Pθ inicial")
    cov_bias = _f(initial_cov_bias_rad2_s, "Pbias inicial")
    if tau_max <= 0 or mom_cap <= 0 or gyro_std < 0 or att_std <= 0 or bias_rw < 0 \
            or init_err < 0 or cov_theta <= 0 or cov_bias <= 0:
        raise _fail(ControlStatus.INVALID, "límites/covarianzas no válidos")
    if isinstance(seed, bool) or not isinstance(seed, int):
        raise _fail(ControlStatus.INVALID, "seed: entero")
    interval = None if attitude_meas_interval_s is None else _f(
        attitude_meas_interval_s, "intervalo de medida")
    if interval is not None and interval <= 0:
        raise _fail(ControlStatus.INVALID, "intervalo de medida > 0")
    n_steps, h = _steps(duration, step, "ADCS-EKF")
    rng = random.Random(seed)
    q_est = _q_norm(_q_mul(q_true, _quat_exp((init_err, 0.0, 0.0))))
    cov = [[0.0] * 6 for _ in range(6)]
    for i in range(3):
        cov[i][i] = cov_theta
        cov[3 + i][3 + i] = cov_bias
    wheel_h = [0.0, 0.0, 0.0]
    max_torque = 0.0
    saturated = 0
    err_sq = 0.0
    err_count = 0
    next_meas = 0.0

    def estimator_update(q_meas):
        nonlocal q_est, cov, b_est
        err_q = _q_mul(_q_conj(q_est), q_meas)
        if err_q[0] < 0:
            err_q = tuple(-v for v in err_q)
        resid = [2.0 * err_q[1], 2.0 * err_q[2], 2.0 * err_q[3]]
        s_mat = [[cov[i][j] + (att_std ** 2 if i == j else 0.0) for j in range(3)]
                 for i in range(3)]
        s_inv = _inv3(s_mat)
        gain = [[sum(cov[i][k] * s_inv[k][j] for k in range(3)) for j in range(3)]
                for i in range(6)]
        dx = _mv(gain, resid)
        q_est = _q_norm(_q_mul(q_est, _quat_exp(tuple(dx[:3]))))
        b_est = [b_est[i] + dx[3 + i] for i in range(3)]
        a_mat = [[(1.0 if i == j else 0.0) - (gain[i][j] if j < 3 else 0.0)
                  for j in range(6)] for i in range(6)]
        kr = [[gain[i][j] * att_std ** 2 for j in range(3)] for i in range(6)]
        joseph = _mm(a_mat, _mm(cov, _mt(a_mat)))
        krk = _mm(kr, _mt(gain))
        cov = [[0.5 * (joseph[i][j] + krk[i][j] + joseph[j][i] + krk[j][i])
                for j in range(6)] for i in range(6)]

    def plant_deriv(state, tau):
        qs, ws = state[:4], state[4:7]
        qd = tuple(0.5 * v for v in _q_mul(qs, (0.0, ws[0], ws[1], ws[2])))
        iw = (inertia[0] * ws[0], inertia[1] * ws[1], inertia[2] * ws[2])
        cross = (ws[1] * iw[2] - ws[2] * iw[1],
                 ws[2] * iw[0] - ws[0] * iw[2],
                 ws[0] * iw[1] - ws[1] * iw[0])
        wd = tuple((tau[i] + tau_ext[i] - cross[i]) / inertia[i] for i in range(3))
        return list(qd) + list(wd)

    state = list(q_true) + omega
    for k in range(n_steps):
        t_now = k * h
        gyro_meas = tuple(state[4 + i] + bias_true[i]
                          + (rng.gauss(0.0, gyro_std) if gyro_std > 0 else 0.0)
                          for i in range(3))
        if interval is not None:
            while t_now >= next_meas - 1e-12:
                noise_vec = tuple(rng.gauss(0.0, att_std) for _ in range(3))
                q_meas = _q_norm(_q_mul(tuple(state[:4]), _quat_exp(noise_vec)))
                estimator_update(q_meas)
                next_meas += interval
        err_now = _angle_between(q_est, tuple(state[:4]))
        err_sq += err_now ** 2
        err_count += 1
        qerr = _q_mul(_q_conj(q_tgt), q_est)
        sign = 1.0 if qerr[0] >= 0 else -1.0
        e_vec = tuple(2.0 * sign * qerr[i] for i in (1, 2, 3))
        w_est = tuple(gyro_meas[i] - b_est[i] for i in range(3))
        tau = []
        sat_any = False
        for i in range(3):
            cmd = -kp * e_vec[i] - kd * w_est[i]
            applied = max(-tau_max, min(tau_max, cmd))
            if applied != cmd:
                sat_any = True
            if h > 0:
                h_new = wheel_h[i] - applied * h
                if h_new > mom_cap:
                    applied = (wheel_h[i] - mom_cap) / h
                    sat_any = True
                elif h_new < -mom_cap:
                    applied = (wheel_h[i] + mom_cap) / h
                    sat_any = True
            tau.append(applied)
        tau = tuple(tau)
        max_torque = max(max_torque, max(abs(v) for v in tau))
        if sat_any:
            saturated += 1
        for i in range(3):
            wheel_h[i] -= tau[i] * h
        # Propagar estimador (nominal + covarianza) con el gyro del paso.
        q_est = _q_norm(_q_mul(q_est, _quat_exp(tuple(w_est[i] * h for i in range(3)))))
        sk = _skew(w_est)
        f_mat = [[0.0] * 6 for _ in range(6)]
        for i in range(3):
            for j in range(3):
                f_mat[i][j] = -sk[i][j]
            f_mat[i][3 + i] = -1.0
        f_dt = [[f_mat[i][j] * h for j in range(6)] for i in range(6)]
        f2 = _mm(f_dt, f_dt)
        phi = [[(1.0 if i == j else 0.0) + f_dt[i][j] + 0.5 * f2[i][j]
                for j in range(6)] for i in range(6)]
        cov = _mm(phi, _mm(cov, _mt(phi)))
        for i in range(3):
            cov[i][i] += gyro_std ** 2 * h * h
            cov[3 + i][3 + i] += bias_rw ** 2 * h
        cov = [[0.5 * (cov[i][j] + cov[j][i]) for j in range(6)] for i in range(6)]
        # Planta verdadera (RK4, par constante en el paso).
        k1 = plant_deriv(state, tau)
        s2 = [state[i] + 0.5 * h * k1[i] for i in range(7)]
        k2 = plant_deriv(s2, tau)
        s3 = [state[i] + 0.5 * h * k2[i] for i in range(7)]
        k3 = plant_deriv(s3, tau)
        s4 = [state[i] + h * k3[i] for i in range(7)]
        k4 = plant_deriv(s4, tau)
        state = [state[i] + h * (k1[i] + 2 * k2[i] + 2 * k3[i] + k4[i]) / 6.0
                 for i in range(7)]
        state[:4] = list(_q_norm(tuple(state[:4])))
    q_final_true = _q_norm(tuple(state[:4]))
    rms_est = math.sqrt(err_sq / err_count) if err_count else 0.0
    bias_err = math.sqrt(sum((b_est[i] - bias_true[i]) ** 2 for i in range(3)))
    return AttitudeEkfResult(
        _pointing_error_rad(q_final_true, q_tgt),
        _angle_between(q_est, q_final_true), rms_est, bias_err,
        q_final_true, q_est, max_torque, saturated, n_steps)

@dataclass(frozen=True)
class AttitudeEkfDecimalResult:
    final_true_pointing_error_rad: Decimal
    final_estimation_error_rad: Decimal
    rms_estimation_error_rad: Decimal
    final_bias_error_rad_s: Decimal
    final_quaternion_true_wxyz: tuple
    final_quaternion_est_wxyz: tuple
    max_applied_torque_n_m: Decimal
    saturated_steps: int
    steps: int


def attitude_ekf_decimal(*, initial_quaternion_wxyz: tuple,
                         initial_angular_velocity_rad_s: tuple,
                         target_quaternion_wxyz: tuple,
                         principal_moments_kg_m2: tuple,
                         duration_s: object, step_s: object,
                         kp_n_m_rad: object, kd_n_m_s_rad: object,
                         wheel_torque_max_n_m: object,
                         wheel_momentum_capacity_nms: object,
                         gyro_bias_true_rad_s: tuple = (0, 0, 0),
                         gyro_noise_std_rad_s: object = 0,
                         attitude_meas_std_rad: object = 0.001,
                         attitude_meas_interval_s: object = None,
                         bias_random_walk_std: object = 0,
                         initial_bias_est_rad_s: tuple = (0, 0, 0),
                         initial_estimation_error_rad: object = 0.05,
                         initial_cov_theta_rad2: object = 0.0025,
                         initial_cov_bias_rad2_s: object = 2.5e-05,
                         external_torque_n_m: tuple = (0, 0, 0),
                         seed: int = 0) -> AttitudeEkfDecimalResult:
    """MEKF en Decimal (AE-GNC-002, capa 92): espejo Decimal del
    `attitude_ekf_closed_loop_simulation` float —error-state [δθ, δb]
    6D, lazo PD sobre el cuaternión estimado y el gyro corregido,
    medidas de actitud periódicas con ruido y covarianza de Joseph,
    misma secuencia de sorteos (gyro por paso, medida por instante)—
    con matrices y propagación en Decimal. Sin medidas la estimación
    deriva por el sesgo (caso de comparación), como en el float."""
    from academic_core.domain.circuits.math import (
        decimal_atan2,
        decimal_cos,
        decimal_sin,
    )

    ctx = make_context()

    def _dvals(value, label, count):
        try:
            items = tuple(value)
        except TypeError:
            raise _fail(ControlStatus.INVALID, f"{label}: tupla de {count}")
        if len(items) != count:
            raise _fail(ControlStatus.INVALID, f"{label}: tupla de {count}")
        out = []
        for v in items:
            if isinstance(v, bool):
                raise _fail(ControlStatus.INVALID, f"{label}: valor no válido")
            if isinstance(v, Decimal):
                out.append(v)
            elif isinstance(v, int):
                out.append(Decimal(v))
            elif isinstance(v, float):
                out.append(Decimal(str(v)))
            else:
                raise _fail(ControlStatus.INVALID, f"{label}: valor no válido")
        return tuple(out)

    def _d1(value, label):
        return _dvals((value,), label, 1)[0]

    def _q_norm(q):
        n = decimal_sqrt(sum((ctx.multiply(v, v) for v in q), Decimal(0)))
        if n <= 0:
            raise _fail(ControlStatus.INVALID, "cuaternión nulo")
        return tuple(ctx.divide(v, n) for v in q)

    def _q_mul(a, b):
        return (
            ctx.subtract(ctx.subtract(ctx.subtract(
                ctx.multiply(a[0], b[0]), ctx.multiply(a[1], b[1])),
                ctx.multiply(a[2], b[2])), ctx.multiply(a[3], b[3])),
            ctx.add(ctx.add(ctx.subtract(ctx.multiply(a[0], b[1]),
                                         ctx.multiply(a[3], b[2])),
                            ctx.multiply(a[1], b[0])),
                    ctx.multiply(a[2], b[3])),
            ctx.add(ctx.add(ctx.subtract(ctx.multiply(a[0], b[2]),
                                         ctx.multiply(a[1], b[3])),
                            ctx.multiply(a[2], b[0])),
                    ctx.multiply(a[3], b[1])),
            ctx.add(ctx.add(ctx.subtract(ctx.multiply(a[0], b[3]),
                                         ctx.multiply(a[1], b[2])),
                            ctx.multiply(a[3], b[0])),
                    ctx.multiply(a[2], b[1])),
        )

    def _q_conj(q):
        return (q[0], ctx.minus(q[1]), ctx.minus(q[2]), ctx.minus(q[3]))

    def _quat_exp(vec):
        angle = decimal_sqrt(sum((ctx.multiply(v, v) for v in vec),
                                 Decimal(0)))
        if angle < Decimal("1E-12"):
            return _q_norm((Decimal(1), ctx.multiply(Decimal("0.5"), vec[0]),
                            ctx.multiply(Decimal("0.5"), vec[1]),
                            ctx.multiply(Decimal("0.5"), vec[2])))
        half = ctx.multiply(Decimal("0.5"), angle)
        s = ctx.divide(decimal_sin(half), angle)
        return (decimal_cos(half), ctx.multiply(s, vec[0]),
                ctx.multiply(s, vec[1]), ctx.multiply(s, vec[2]))

    def _angle_between(qa, qb):
        dot = sum((ctx.multiply(qa[i], qb[i]) for i in range(4)), Decimal(0))
        dot = dot.copy_abs()
        if dot > 1:
            dot = Decimal(1)
        rest = ctx.subtract(Decimal(1), ctx.multiply(dot, dot))
        if rest < 0:
            rest = Decimal(0)
        return ctx.multiply(2, decimal_atan2(decimal_sqrt(rest), dot))

    def _pointing_error(q, q_tgt):
        return _angle_between(q, q_tgt)

    def _mm(a, b):
        return [[sum((ctx.multiply(a[i][k], b[k][j])
                      for k in range(len(b))), Decimal(0))
                 for j in range(len(b[0]))] for i in range(len(a))]

    def _mt(a):
        return [[a[j][i] for j in range(len(a))] for i in range(len(a[0]))]

    def _mv(a, v):
        return [sum((ctx.multiply(a[i][k], v[k]) for k in range(len(v))),
                    Decimal(0)) for i in range(len(a))]

    def _inv3(m):
        aug = [list(m[i]) + [Decimal(1) if i == j else Decimal(0)
                             for j in range(3)] for i in range(3)]
        for col in range(3):
            piv = max(range(col, 3), key=lambda r: aug[r][col].copy_abs())
            if aug[piv][col] == 0:
                raise _fail(ControlStatus.UNSUPPORTED,
                            "matriz de medida singular en el EKF")
            aug[col], aug[piv] = aug[piv], aug[col]
            pv = aug[col][col]
            aug[col] = [ctx.divide(v, pv) for v in aug[col]]
            for row in range(3):
                if row != col and aug[row][col] != 0:
                    factor = aug[row][col]
                    aug[row] = [ctx.subtract(aug[row][j],
                                             ctx.multiply(factor, aug[col][j]))
                                for j in range(6)]
        return [row[3:] for row in aug]

    def _skew(w):
        z = Decimal(0)
        return [[z, ctx.minus(w[2]), w[1]],
                [w[2], z, ctx.minus(w[0])],
                [ctx.minus(w[1]), w[0], z]]

    q_true0 = _q_norm(_dvals(initial_quaternion_wxyz, "q", 4))
    q_tgt = _q_norm(_dvals(target_quaternion_wxyz, "q objetivo", 4))
    omega = list(_dvals(initial_angular_velocity_rad_s, "ω inicial", 3))
    inertia = _dvals(principal_moments_kg_m2, "momentos principales", 3)
    if any(v <= 0 for v in inertia):
        raise _fail(ControlStatus.INVALID, "momentos principales > 0")
    bias_true = _dvals(gyro_bias_true_rad_s, "sesgo verdadero", 3)
    b_est = list(_dvals(initial_bias_est_rad_s, "sesgo inicial estimado", 3))
    tau_ext = _dvals(external_torque_n_m, "par exterior", 3)
    dur = _d1(duration_s, "duración")
    stp = _d1(step_s, "paso")
    kp = _d1(kp_n_m_rad, "kp")
    kd = _d1(kd_n_m_s_rad, "kd")
    if kp < 0 or kd < 0:
        raise _fail(ControlStatus.INVALID, "ganancias PD >= 0")
    tau_max = _d1(wheel_torque_max_n_m, "par máximo de rueda")
    mom_cap = _d1(wheel_momentum_capacity_nms, "capacidad de momento")
    gyro_std = _d1(gyro_noise_std_rad_s, "σ de gyro")
    att_std = _d1(attitude_meas_std_rad, "σ de actitud")
    bias_rw = _d1(bias_random_walk_std, "σ random walk de sesgo")
    init_err = _d1(initial_estimation_error_rad,
                   "error inicial de estimación")
    cov_theta = _d1(initial_cov_theta_rad2, "Pθ inicial")
    cov_bias = _d1(initial_cov_bias_rad2_s, "Pbias inicial")
    if tau_max <= 0 or mom_cap <= 0 or gyro_std < 0 or att_std <= 0 \
            or bias_rw < 0 or init_err < 0 or cov_theta <= 0 or cov_bias <= 0:
        raise _fail(ControlStatus.INVALID, "límites/covarianzas no válidos")
    if isinstance(seed, bool) or not isinstance(seed, int):
        raise _fail(ControlStatus.INVALID, "seed: entero")
    interval = None if attitude_meas_interval_s is None \
        else _d1(attitude_meas_interval_s, "intervalo de medida")
    if interval is not None and interval <= 0:
        raise _fail(ControlStatus.INVALID, "intervalo de medida > 0")
    if dur < 0 or stp <= 0:
        raise _fail(ControlStatus.INVALID, "duración >= 0 y paso > 0")
    n_steps = int(math.ceil(float(dur) / float(stp))) if dur > 0 else 0
    if n_steps > 2000000:
        raise _fail(ControlStatus.UNSUPPORTED, "ADCS-EKF: demasiados pasos")
    dt = ctx.divide(dur, Decimal(n_steps)) if n_steps else Decimal(0)
    rng = random.Random(seed)
    q_est = _q_norm(_q_mul(q_true0, _quat_exp((init_err, Decimal(0),
                                                Decimal(0)))))
    cov = [[Decimal(0)] * 6 for _ in range(6)]
    for i in range(3):
        cov[i][i] = cov_theta
        cov[3 + i][3 + i] = cov_bias
    wheel_h = [Decimal(0), Decimal(0), Decimal(0)]
    max_torque = Decimal(0)
    saturated = 0
    err_sq = Decimal(0)
    err_count = 0
    next_meas = Decimal(0)

    def estimator_update(q_meas):
        nonlocal q_est, cov, b_est
        err_q = _q_mul(_q_conj(q_est), q_meas)
        if err_q[0] < 0:
            err_q = tuple(ctx.minus(v) for v in err_q)
        resid = [ctx.multiply(2, err_q[1]), ctx.multiply(2, err_q[2]),
                 ctx.multiply(2, err_q[3])]
        att2 = ctx.multiply(att_std, att_std)
        s_mat = [[ctx.add(cov[i][j], att2 if i == j else Decimal(0))
                  for j in range(3)] for i in range(3)]
        s_inv = _inv3(s_mat)
        gain = [[sum((ctx.multiply(cov[i][k], s_inv[k][j])
                      for k in range(3)), Decimal(0))
                 for j in range(3)] for i in range(6)]
        dx = _mv(gain, resid)
        q_est = _q_norm(_q_mul(q_est, _quat_exp(tuple(dx[:3]))))
        b_est = [ctx.add(b_est[i], dx[3 + i]) for i in range(3)]
        a_mat = [[ctx.subtract(Decimal(1) if i == j else Decimal(0),
                                gain[i][j] if j < 3 else Decimal(0))
                  for j in range(6)] for i in range(6)]
        kr = [[ctx.multiply(gain[i][j], att2) for j in range(3)]
              for i in range(6)]
        joseph = _mm(a_mat, _mm(cov, _mt(a_mat)))
        krk = _mm(kr, _mt(gain))
        cov = [[ctx.multiply(Decimal("0.5"), ctx.add(
            ctx.add(joseph[i][j], krk[i][j]),
            ctx.add(joseph[j][i], krk[j][i]))) for j in range(6)]
            for i in range(6)]

    def plant_deriv(state, tau):
        qs, ws = state[:4], state[4:7]
        qd = [ctx.multiply(Decimal("0.5"), v)
              for v in _q_mul(qs, (Decimal(0), ws[0], ws[1], ws[2]))]
        iw = [ctx.multiply(inertia[i], ws[i]) for i in range(3)]
        cross = [
            ctx.subtract(ctx.multiply(ws[1], iw[2]), ctx.multiply(ws[2], iw[1])),
            ctx.subtract(ctx.multiply(ws[2], iw[0]), ctx.multiply(ws[0], iw[2])),
            ctx.subtract(ctx.multiply(ws[0], iw[1]), ctx.multiply(ws[1], iw[0])),
        ]
        wd = [ctx.divide(ctx.subtract(ctx.add(tau[i], tau_ext[i]), cross[i]),
                         inertia[i]) for i in range(3)]
        return qd + wd

    state = list(q_true0) + omega
    half = Decimal("0.5")
    for k in range(n_steps):
        t_now = ctx.multiply(Decimal(k), dt)
        gyro_meas = tuple(
            ctx.add(state[4 + i], ctx.add(
                bias_true[i],
                Decimal(str(rng.gauss(0.0, float(gyro_std))))
                if gyro_std > 0 else Decimal(0))) for i in range(3))
        if interval is not None:
            while t_now >= ctx.subtract(next_meas, Decimal("1E-12")):
                noise_vec = tuple(
                    Decimal(str(rng.gauss(0.0, float(att_std))))
                    for _ in range(3))
                q_meas = _q_norm(_q_mul(tuple(state[:4]),
                                        _quat_exp(noise_vec)))
                estimator_update(q_meas)
                next_meas = ctx.add(next_meas, interval)
        err_now = _angle_between(q_est, tuple(state[:4]))
        err_sq = ctx.add(err_sq, ctx.multiply(err_now, err_now))
        err_count += 1
        qerr = _q_mul(_q_conj(q_tgt), q_est)
        sign = Decimal(1) if qerr[0] >= 0 else Decimal(-1)
        e_vec = tuple(ctx.multiply(ctx.multiply(2, sign), qerr[i])
                      for i in (1, 2, 3))
        w_est = tuple(ctx.subtract(gyro_meas[i], b_est[i]) for i in range(3))
        tau = []
        sat_any = False
        for i in range(3):
            cmd = ctx.subtract(ctx.minus(ctx.multiply(kp, e_vec[i])),
                               ctx.multiply(kd, w_est[i]))
            applied = max(-tau_max, min(tau_max, cmd))
            if applied != cmd:
                sat_any = True
            if dt > 0:
                h_new = ctx.subtract(wheel_h[i], ctx.multiply(applied, dt))
                if h_new > mom_cap:
                    applied = ctx.divide(ctx.subtract(wheel_h[i], mom_cap), dt)
                    sat_any = True
                elif h_new < -mom_cap:
                    applied = ctx.divide(ctx.add(wheel_h[i], mom_cap), dt)
                    sat_any = True
            tau.append(applied)
        tau = tuple(tau)
        max_torque = max(max_torque, max(abs(v) for v in tau))
        if sat_any:
            saturated += 1
        for i in range(3):
            wheel_h[i] = ctx.subtract(wheel_h[i], ctx.multiply(tau[i], dt))
        q_est = _q_norm(_q_mul(q_est, _quat_exp(tuple(
            ctx.multiply(w_est[i], dt) for i in range(3)))))
        sk = _skew(w_est)
        f_mat = [[Decimal(0)] * 6 for _ in range(6)]
        for i in range(3):
            for j in range(3):
                f_mat[i][j] = ctx.minus(sk[i][j])
            f_mat[i][3 + i] = Decimal(-1)
        f_dt = [[ctx.multiply(f_mat[i][j], dt) for j in range(6)]
                for i in range(6)]
        f2 = _mm(f_dt, f_dt)
        phi = [[ctx.add(ctx.add(Decimal(1) if i == j else Decimal(0),
                                f_dt[i][j]),
                        ctx.multiply(half, f2[i][j]))
                for j in range(6)] for i in range(6)]
        cov = _mm(phi, _mm(cov, _mt(phi)))
        for i in range(3):
            cov[i][i] = ctx.add(cov[i][i],
                                ctx.multiply(ctx.multiply(gyro_std, gyro_std),
                                             ctx.multiply(dt, dt)))
            cov[3 + i][3 + i] = ctx.add(cov[3 + i][3 + i],
                                        ctx.multiply(
                                            ctx.multiply(bias_rw, bias_rw), dt))
        cov = [[ctx.multiply(half, ctx.add(cov[i][j], cov[j][i]))
                for j in range(6)] for i in range(6)]
        k1 = plant_deriv(state, tau)
        s2 = [ctx.add(state[i], ctx.multiply(ctx.multiply(half, dt), k1[i]))
              for i in range(7)]
        k2 = plant_deriv(s2, tau)
        s3 = [ctx.add(state[i], ctx.multiply(ctx.multiply(half, dt), k2[i]))
              for i in range(7)]
        k3 = plant_deriv(s3, tau)
        s4 = [ctx.add(state[i], ctx.multiply(dt, k3[i])) for i in range(7)]
        k4 = plant_deriv(s4, tau)
        state = [ctx.add(state[i], ctx.multiply(dt, ctx.divide(
            ctx.add(ctx.add(k1[i], k4[i]),
                    ctx.multiply(2, ctx.add(k2[i], k3[i]))), 6)))
            for i in range(7)]
        state[:4] = list(_q_norm(tuple(state[:4])))
    q_final_true = _q_norm(tuple(state[:4]))
    rms_est = decimal_sqrt(ctx.divide(err_sq, Decimal(err_count))) \
        if err_count else Decimal(0)
    bias_err = decimal_sqrt(sum((ctx.multiply(
        ctx.subtract(b_est[i], bias_true[i]),
        ctx.subtract(b_est[i], bias_true[i])) for i in range(3)), Decimal(0)))
    return AttitudeEkfDecimalResult(
        _pointing_error(q_final_true, q_tgt),
        _angle_between(q_est, q_final_true), rms_est, bias_err,
        q_final_true, q_est, max_torque, saturated, n_steps)

# --- Red de distribución EPS (Decimal, datos como entrada) ----------------------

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


# --- FMEA tabular (SSOR clásicos 1–10, sin datos de campo inventados) ----------

@dataclass(frozen=True)
class FmeaRow:
    item: str
    function: str
    failure_mode: str
    effect: str
    severity: int
    occurrence: int
    detection: int
    rpn: int


@dataclass(frozen=True)
class FmeaResult:
    rows: tuple
    max_rpn: int


def _fmea_rating(value: object, label: str) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        # La UI entrega ints desde literales; Decimal entero también se acepta.
        if isinstance(value, Decimal) and value == value.to_integral_value():
            value = int(value)
        else:
            raise _fail(ControlStatus.INVALID, f"{label}: entero 1..10")
    if not (1 <= value <= 10):
        raise _fail(ControlStatus.INVALID, f"{label}: entero 1..10")
    return value


def fmea_table(*, failure_modes: tuple) -> FmeaResult:
    """FMEA tabular: cada fila (ítem, función, modo de fallo, efecto, S, O, D)
    con escalas 1–10 como datos (juicio de ingeniería del usuario, no campo);
    RPN = S·O·D y ordenación descendente por RPN (empates por ítem/modo)."""
    if not failure_modes:
        raise _fail(ControlStatus.INVALID, "se necesita al menos un modo de fallo")
    rows = []
    seen = set()
    for item, function, mode, effect, sev, occ, det in failure_modes:
        for label, txt in (("ítem", item), ("función", function),
                           ("modo de fallo", mode), ("efecto", effect)):
            if not isinstance(txt, str) or not txt.strip():
                raise _fail(ControlStatus.INVALID, f"{label}: texto no vacío")
        key = (item, mode)
        if key in seen:
            raise _fail(ControlStatus.INVALID, f"fila FMEA duplicada: {item} / {mode}")
        seen.add(key)
        s = _fmea_rating(sev, "severidad")
        o = _fmea_rating(occ, "ocurrencia")
        d = _fmea_rating(det, "detección")
        rows.append(FmeaRow(item, function, mode, effect, s, o, d, s * o * d))
    rows.sort(key=lambda r: (-r.rpn, r.item, r.failure_mode))
    return FmeaResult(tuple(rows), rows[0].rpn)


def fmea_critical_items(*, failure_modes: tuple, rpn_threshold: int) -> tuple:
    """Filas FMEA con RPN >= umbral (orden de la tabla: RPN descendente)."""
    if isinstance(rpn_threshold, bool):
        raise _fail(ControlStatus.INVALID, "umbral RPN: entero >= 1")
    if isinstance(rpn_threshold, Decimal) and rpn_threshold == rpn_threshold.to_integral_value():
        thr = int(rpn_threshold)
    elif isinstance(rpn_threshold, int):
        thr = rpn_threshold
    else:
        raise _fail(ControlStatus.INVALID, "umbral RPN: entero >= 1")
    if thr < 1:
        raise _fail(ControlStatus.INVALID, "umbral RPN: entero >= 1")
    return tuple(r for r in fmea_table(failure_modes=failure_modes).rows
                 if r.rpn >= thr)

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

# --- Planificación de contactos y DTN (Oleada 3, terrena/espacio) ----------------

@dataclass(frozen=True)
class ContactSegment:
    task_id: str
    window_id: str
    station: str
    satellite: str
    start_s: Decimal
    end_s: Decimal
    bits_transferred: Decimal


@dataclass(frozen=True)
class ContactScheduleResult:
    segments: tuple
    completion_times: tuple
    unscheduled: tuple
    total_bits_transferred: Decimal


def contact_schedule(*, windows: tuple, tasks: tuple) -> ContactScheduleResult:
    """Planificación greedy de contactos en orden de prioridad dado: cada
    tarea (id, satélite, volumen_bits, t_listo) se descarga por ventanas
    cronológicas sin solapar estación ni satélite (un solo enlace por
    recurso). Las ventanas vienen como datos (geometría en `ground`)."""
    parsed = []
    seen_w = set()
    for wid, station, sat, t0, t1, rate in windows:
        for label, txt in (("ventana", wid), ("estación", station), ("satélite", sat)):
            if not isinstance(txt, str) or not txt.strip():
                raise _fail(ControlStatus.INVALID, f"{label}: texto no vacío")
        if wid in seen_w:
            raise _fail(ControlStatus.INVALID, f"ventana duplicada: {wid}")
        seen_w.add(wid)
        start_v = _dec(t0, "inicio de ventana")
        end_v = _dec(t1, "fin de ventana")
        if end_v <= start_v:
            raise _fail(ControlStatus.INVALID, "ventana con fin <= inicio")
        parsed.append((wid, station, sat, start_v, end_v, _pos(rate, "tasa de ventana")))
    parsed.sort(key=lambda w: (w[3], w[1], w[2], w[0]))
    ctx = make_context()
    station_free = {}
    sat_free = {}
    segments = []
    completions = []
    unscheduled = []
    seen_t = set()
    for tid, sat, volume, ready in tasks:
        if not isinstance(tid, str) or not tid.strip() or tid in seen_t:
            raise _fail(ControlStatus.INVALID, f"tarea duplicada o sin id: {tid!r}")
        seen_t.add(tid)
        remaining = _nonneg(volume, "volumen de tarea")
        ready_v = _nonneg(ready, "instante listo de la tarea")
        total_task = remaining
        finish = Decimal(0) if remaining == 0 else None
        for wid, station, wsat, t0, t1, rate in parsed:
            if remaining <= 0:
                break
            if wsat != sat:
                continue
            start = max(t0, ready_v, station_free.get(station, Decimal(0)),
                        sat_free.get(sat, Decimal(0)))
            if start >= t1:
                continue
            cap = ctx.multiply(ctx.subtract(t1, start), rate)
            xfer = min(remaining, cap)
            end = ctx.add(start, ctx.divide(xfer, rate))
            segments.append(ContactSegment(tid, wid, station, sat, start, end, xfer))
            station_free[station] = end
            sat_free[sat] = end
            remaining = ctx.subtract(remaining, xfer)
            if remaining == 0:
                finish = end
        completions.append((tid, finish))
        if remaining > 0:
            unscheduled.append((tid, remaining))
        _ = total_task
    return ContactScheduleResult(tuple(segments), tuple(completions),
                                 tuple(unscheduled),
                                 sum((s.bits_transferred for s in segments), Decimal(0)))

@dataclass(frozen=True)
class ContactOptimalScheduleResult:
    schedule: object
    order: tuple
    permutations_evaluated: int


def contact_schedule_optimal(*, windows: tuple,
                             tasks: tuple) -> ContactOptimalScheduleResult:
    """Planificación exacta de contactos por permutaciones (AE-GND-001,
    capa 82): busca sobre todas las órdenes de prioridad de las tareas
    (≤ 8, si no UNSUPPORTED declarado) aplicando la misma regla de
    relleno por ventanas de `contact_schedule` (serialización estación/
    satélite idéntica) y elige la lexicográficamente mejor en
    (tareas completadas, bits totales), con desempate por la tupla de
    ids más pequeña. Óptimo exacto dentro de ese espacio de órdenes;
    objetivos con deadlines o > 8 tareas: no."""
    base = contact_schedule(windows=windows, tasks=tasks)
    _ = base
    if len(tasks) > 8:
        raise _fail(ControlStatus.UNSUPPORTED,
                    "óptimo exacto acotado a <= 8 tareas")
    by_id = {}
    for task in tasks:
        by_id[task[0]] = task
    best = None
    evaluated = 0
    for perm in itertools.permutations(by_id.keys()):
        evaluated += 1
        sched = contact_schedule(
            windows=windows, tasks=tuple(by_id[tid] for tid in perm))
        completed = sum(1 for _tid, fin in sched.completion_times
                        if fin is not None)
        key = (completed, sched.total_bits_transferred)
        if best is None or key > best[0] or (key == best[0] and perm < best[1]):
            best = (key, perm, sched)
    return ContactOptimalScheduleResult(best[2], best[1], evaluated)

@dataclass(frozen=True)
class ContactDeadlineOptimalResult:
    schedule: object
    order: tuple
    nodes_explored: int


def contact_schedule_deadlines_optimal(*, windows: tuple, tasks: tuple,
                                       node_budget: int = 550000
                                       ) -> ContactDeadlineOptimalResult:
    """Planificación exacta con deadlines por tarea (AE-GND-001,
    capa 83): cada tarea (id, satélite, bits, listo, deadline) solo
    puede transferirse en segmentos que acaban ≤ deadline (None = sin
    deadline); el relleno por tarea en una ordenación dada es el mismo
    de `contact_schedule` con ese tope. Búsqueda branch-and-bound sobre
    el orden de atención (≤ 1000 tareas; `node_budget` acota los nodos:
    si se excede, UNSUPPORTED —nunca se devuelve un subóptimo como
    óptimo—) con objetivo lexicográfico (completadas antes de deadline,
    bits totales) y desempate por tupla de ids."""
    ctx = make_context()
    parsed_w = []
    seen_w = set()
    for wid, station, sat, t0, t1, rate in windows:
        for label, txt in (("ventana", wid), ("estación", station),
                           ("satélite", sat)):
            if not isinstance(txt, str) or not txt.strip():
                raise _fail(ControlStatus.INVALID, f"{label}: texto no vacío")
        if wid in seen_w:
            raise _fail(ControlStatus.INVALID, f"ventana duplicada: {wid}")
        seen_w.add(wid)
        start_v = _dec(t0, "inicio de ventana")
        end_v = _dec(t1, "fin de ventana")
        if end_v <= start_v:
            raise _fail(ControlStatus.INVALID, "ventana con fin <= inicio")
        parsed_w.append((wid, station, sat, start_v, end_v,
                         _pos(rate, "tasa de ventana")))
    parsed_w.sort(key=lambda w: (w[3], w[1], w[2], w[0]))
    parsed_t = []
    seen_t = set()
    for tid, sat, volume, ready, deadline in tasks:
        if not isinstance(tid, str) or not tid.strip() or tid in seen_t:
            raise _fail(ControlStatus.INVALID, f"tarea duplicada o sin id: {tid!r}")
        seen_t.add(tid)
        if not isinstance(sat, str) or not sat.strip():
            raise _fail(ControlStatus.INVALID, "satélite: texto no vacío")
        vol = _nonneg(volume, "volumen de tarea")
        rdy = _nonneg(ready, "instante listo de la tarea")
        dl = None if deadline is None else _dec(deadline, "deadline")
        if dl is not None and dl < rdy:
            raise _fail(ControlStatus.INVALID, "deadline < instante listo")
        parsed_t.append((tid, sat, vol, rdy, dl))
    if len(parsed_t) > 1000:
        raise _fail(ControlStatus.UNSUPPORTED,
                    "óptimo exacto acotado a <= 1000 tareas")
    if isinstance(node_budget, bool) or not isinstance(node_budget, int) \
            or node_budget < 1:
        raise _fail(ControlStatus.INVALID, "node_budget: entero >= 1")
    # La búsqueda recursa por tarea pendiente: con cientos de
    # tareas el límite por defecto (1000) puede quedarse corto
    # bajo marcos profundos (p. ej. pytest); se eleva solo si hace
    # falta, con margen sobre el número de tareas.
    _needed_depth = len(parsed_t) + 2000
    if sys.getrecursionlimit() < _needed_depth:
        sys.setrecursionlimit(_needed_depth)
    by_id = {t[0]: t for t in parsed_t}
    input_ids = [t[0] for t in parsed_t]

    def fill(task, station_free, sat_free, segments):
        tid, sat, vol, rdy, dl = task
        remaining = vol
        finish = Decimal(0) if vol == 0 else None
        for wid, station, wsat, t0, t1, rate in parsed_w:
            if remaining <= 0:
                break
            if wsat != sat:
                continue
            start = max(t0, rdy, station_free.get(station, Decimal(0)),
                        sat_free.get(sat, Decimal(0)))
            limit = t1 if dl is None else min(t1, dl)
            if start >= limit:
                continue
            cap = ctx.multiply(ctx.subtract(limit, start), rate)
            xfer = min(remaining, cap)
            end = ctx.add(start, ctx.divide(xfer, rate))
            segments.append(ContactSegment(tid, wid, station, sat,
                                           start, end, xfer))
            station_free[station] = end
            sat_free[sat] = end
            remaining = ctx.subtract(remaining, xfer)
            if remaining == 0:
                finish = end
        return finish, remaining

    def build_result(segments, finishes, leftovers, total):
        return ContactScheduleResult(
            tuple(segments),
            tuple((tid, finishes.get(tid)) for tid in input_ids),
            tuple((tid, leftovers[tid]) for tid in input_ids
                  if leftovers[tid] > 0),
            total)

    def evaluate(order):
        station_free, sat_free, segments = {}, {}, []
        finishes, leftovers = {}, {}
        total = Decimal(0)
        for tid in order:
            fin, left = fill(by_id[tid], station_free, sat_free, segments)
            finishes[tid] = fin
            leftovers[tid] = left
            total = ctx.add(total, ctx.subtract(by_id[tid][2], left))
        completed = sum(1 for v in finishes.values() if v is not None)
        return (completed, total), build_result(segments, finishes,
                                                leftovers, total)

    best_key, best_sched = evaluate(tuple(input_ids))
    best_order = tuple(input_ids)
    by_deadline = tuple(t[0] for t in sorted(
        parsed_t, key=lambda t: (t[4] is None,
                                 t[4] if t[4] is not None else t[3], t[0])))
    by_volume = tuple(t[0] for t in sorted(
        parsed_t, key=lambda t: (t[2], t[4] is None,
                                 t[4] if t[4] is not None else t[3], t[0])))
    for heuristic in (by_deadline, by_volume):
        key_h, sched_h = evaluate(heuristic)
        if key_h > best_key or (key_h == best_key and heuristic < best_order):
            best_key, best_sched, best_order = key_h, sched_h, heuristic
    vol_of = {t[0]: t[2] for t in parsed_t}
    nodes = [0]
    memo = {}

    def dfs(prefix, remaining, station_free, sat_free, segments,
            finishes, leftovers, total, completed):
        nodes[0] += 1
        if nodes[0] > node_budget:
            raise _fail(ControlStatus.UNSUPPORTED,
                        "presupuesto de nodos B&B excedido")
        nonlocal best_key, best_sched, best_order
        cap_ub = Decimal(0)
        for _cid, _stu, _sau, _t0u, _t1u, _rateu in parsed_w:
            _startu = max(_t0u, station_free.get(_stu, Decimal(0)),
                          sat_free.get(_sau, Decimal(0)))
            if _t1u > _startu:
                cap_ub = ctx.add(cap_ub, ctx.multiply(_rateu,
                                                      ctx.subtract(_t1u, _startu)))
        vols_sorted = sorted(vol_of[tid] for tid in remaining)
        cum_vol = Decimal(0)
        extra_comp = 0
        for _v in vols_sorted:
            cum_vol = ctx.add(cum_vol, _v)
            if cum_vol <= cap_ub:
                extra_comp += 1
            else:
                break
        comp_ub = completed + extra_comp
        bits_ub = total + min(sum(vols_sorted, Decimal(0)), cap_ub)
        if comp_ub < best_key[0] or (comp_ub == best_key[0]
                                     and bits_ub < best_key[1]):
            return
        if comp_ub == best_key[0] and bits_ub == best_key[1] \
                and prefix > best_order[:len(prefix)]:
            return  # empate solo podría ganar con orden lexicográfico menor
        def _leq(d0, d1):
            return all(d0.get(k, Decimal(0)) <= d1.get(k, Decimal(0))
                       for k in set(d0) | set(d1))
        entries = memo.get(remaining, [])
        for sf0, pf0, comp0, bits0, pref0 in entries:
            if comp0 >= completed and bits0 >= total and pref0 <= prefix \
                    and _leq(sf0, station_free) and _leq(pf0, sat_free):
                return  # estado dominado: no puede mejorar el óptimo
        memo[remaining] = [
            e for e in entries
            if not (completed >= e[2] and total >= e[3] and prefix <= e[4]
                    and _leq(station_free, e[0]) and _leq(sat_free, e[1]))
        ] + [(dict(station_free), dict(sat_free), completed, total, prefix)]
        if not remaining:
            key = (completed, total)
            if key > best_key or (key == best_key and prefix < best_order):
                best_key = key
                best_order = prefix
                best_sched = build_result(list(segments), dict(finishes),
                                          dict(leftovers), total)
            return
        for tid in list(remaining):
            sf = dict(station_free)
            pf = dict(sat_free)
            segs = list(segments)
            fin, left = fill(by_id[tid], sf, pf, segs)
            fin2 = dict(finishes)
            left2 = dict(leftovers)
            fin2[tid] = fin
            left2[tid] = left
            dfs(prefix + (tid,), tuple(x for x in remaining if x != tid),
                sf, pf, segs, fin2, left2,
                ctx.add(total, ctx.subtract(vol_of[tid], left)),
                completed + (1 if fin is not None else 0))

    dfs((), tuple(input_ids), {}, {}, [], {}, {}, Decimal(0), 0)
    return ContactDeadlineOptimalResult(best_sched, best_order, nodes[0])


@dataclass(frozen=True)
class DtnDelivery:
    bundle_id: str
    delivered: bool
    arrival_s: Decimal | None
    hops: tuple


@dataclass(frozen=True)
class DtnResult:
    deliveries: tuple
    contact_busy_until: tuple
    undelivered: tuple


def dtn_route_bundles(*, contacts: tuple, bundles: tuple,
                      max_hops: int = 8) -> DtnResult:
    """Ruteo DTN store-and-forward greedy: por bundle en orden dado, camino de
    llegada más temprana (Dijkstra temporal con esperas) sobre contactos
    dirigidos datos, serializando cada contacto por su tiempo de ocupación.
    Cada salto transmite el bundle completo (store-and-forward); los bundles
    que no llegan antes de su TTL no se transmiten."""
    import heapq as _heapq

    if isinstance(max_hops, bool) or not isinstance(max_hops, int) or max_hops < 1:
        raise _fail(ControlStatus.INVALID, "max_hops: entero >= 1")
    ctx = make_context()
    by_id = {}
    adjacency = {}
    for cid, frm, to, t0, t1, rate in contacts:
        for label, txt in (("contacto", cid), ("nodo origen", frm), ("nodo destino", to)):
            if not isinstance(txt, str) or not txt.strip():
                raise _fail(ControlStatus.INVALID, f"{label}: texto no vacío")
        if cid in by_id:
            raise _fail(ControlStatus.INVALID, f"contacto duplicado: {cid}")
        start_v = _dec(t0, "inicio de contacto")
        end_v = _dec(t1, "fin de contacto")
        if end_v <= start_v:
            raise _fail(ControlStatus.INVALID, "contacto con fin <= inicio")
        rec = (cid, frm, to, start_v, end_v, _pos(rate, "tasa de contacto"))
        by_id[cid] = rec
        adjacency.setdefault(frm, []).append(rec)
    for lst in adjacency.values():
        lst.sort(key=lambda r: (r[3], r[0]))
    contact_free = {cid: Decimal(0) for cid in by_id}
    deliveries = []
    undelivered = []
    seen_b = set()
    for bid, src, dst, size, ready, ttl in bundles:
        for label, txt in (("bundle", bid), ("origen", src), ("destino", dst)):
            if not isinstance(txt, str) or not txt.strip():
                raise _fail(ControlStatus.INVALID, f"{label}: texto no vacío")
        if bid in seen_b:
            raise _fail(ControlStatus.INVALID, f"bundle duplicado: {bid}")
        seen_b.add(bid)
        sz = _pos(size, "tamaño del bundle")
        rd = _nonneg(ready, "instante listo del bundle")
        deadline = None if ttl is None else ctx.add(rd, _pos(ttl, "TTL"))
        if src == dst:
            deliveries.append(DtnDelivery(bid, True, rd, ()))
            continue
        dur = ctx.divide(sz, Decimal(1))  # se divide por contacto (tasa propia)
        _ = dur
        dist = {src: (rd, ())}
        heap = [(rd, 0, 0, src, ())]
        counter = 1
        best = None
        while heap:
            arr, hops, _, node, path = _heapq.heappop(heap)
            cur = dist.get(node)
            if cur is None or arr != cur[0] or path != cur[1]:
                continue
            if node == dst:
                best = (arr, path)
                break
            if hops >= max_hops:
                continue
            for cid, frm, to, t0, t1, rate in adjacency.get(node, ()):
                start = max(arr, t0, contact_free[cid])
                end = ctx.add(start, ctx.divide(sz, rate))
                if end > t1 or (deadline is not None and end > deadline):
                    continue
                prev = dist.get(to)
                if prev is None or end < prev[0]:
                    dist[to] = (end, path + ((cid, start, end),))
                    _heapq.heappush(heap, (end, hops + 1, counter, to,
                                           path + ((cid, start, end),)))
                    counter += 1
        if best is None:
            deliveries.append(DtnDelivery(bid, False, None, ()))
            undelivered.append(bid)
        else:
            arr, path = best
            for cid, _s, e in path:
                contact_free[cid] = e
            deliveries.append(DtnDelivery(
                bid, True, arr, tuple(cid for cid, _s, _e in path)))
    busy = tuple((cid, contact_free[cid]) for cid in sorted(contact_free)
                 if contact_free[cid] > 0)
    return DtnResult(tuple(deliveries), busy, tuple(undelivered))

def dtn_route_bundles_prioritized(*, contacts: tuple, bundles: tuple,
                                  max_hops: int = 8) -> DtnResult:
    """DTN store-and-forward con QoS por prioridad estática (capa 73).

    Los bundles traen un séptimo campo `priority` (entero >= 0; mayor =
    más urgente) y se planifican en ese orden —los bundles se conocen
    todos al planificar (offline)— en vez de en el orden dado, que es lo
    que hace `dtn_route_bundles`. Desempate dentro de la misma prioridad:
    plazo más temprano primero (ready+TTL; sin TTL = infinito), luego
    instante listo y luego id. Cada contacto sigue serializándose sin
    preempción y cada salto transmite el bundle completo, como en la
    base; un bundle prioritario que no cabe antes de su TTL no reserva
    nada y no bloquea a los demás. La salida (`deliveries`/`undelivered`)
    se devuelve en el orden de entrada. QoS dinámico/preemptivo y clases
    con garantía de tasa: no (declarado)."""
    ctx = make_context()
    parsed = []
    seen_b = set()
    for raw in bundles:
        try:
            bid, src, dst, size, ready, ttl, priority = raw
        except (TypeError, ValueError):
            raise _fail(ControlStatus.INVALID,
                        "bundle: tupla (id, origen, destino, tamaño, "
                        "listo, ttl, prioridad)")
        for label, txt in (("bundle", bid), ("origen", src),
                           ("destino", dst)):
            if not isinstance(txt, str) or not txt.strip():
                raise _fail(ControlStatus.INVALID, f"{label}: texto no vacío")
        if bid in seen_b:
            raise _fail(ControlStatus.INVALID, f"bundle duplicado: {bid}")
        seen_b.add(bid)
        if isinstance(priority, bool) or not isinstance(priority, int) \
                or priority < 0:
            raise _fail(ControlStatus.INVALID,
                        "prioridad: entero >= 0")
        rd = _nonneg(ready, "instante listo del bundle")
        deadline = None if ttl is None else ctx.add(rd, _pos(ttl, "TTL"))
        parsed.append(((-priority, deadline is None,
                        deadline if deadline is not None else rd, rd, bid),
                       (bid, src, dst, size, ready, ttl)))
    ordered = tuple(item for _key, item in sorted(parsed, key=lambda p: p[0]))
    result = dtn_route_bundles(contacts=contacts, bundles=ordered,
                                max_hops=max_hops)
    by_id = {d.bundle_id: d for d in result.deliveries}
    input_ids = [item[0] for _key, item in parsed]
    deliveries = tuple(by_id[bid] for bid in input_ids)
    undelivered = tuple(bid for bid in input_ids
                         if bid in set(result.undelivered))
    return DtnResult(deliveries, result.contact_busy_until, undelivered)

# --- PAT óptico y fusión GNSS/INS (Oleada 3, segunda parte) ----------------------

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


@dataclass(frozen=True)
class GnssInsResult:
    final_position_error_m: float
    rms_position_error_m: float
    ins_only_final_error_m: float
    bias_estimate_error_m_s2: float
    final_position_m: float
    final_bias_m_s2: float
    updates: int


def gnss_ins_fusion(*, x0_m: object, v0_m_s: object, true_accel_m_s2: object,
                    bias_true_m_s2: object, accel_noise_std_m_s2: object,
                    gnss_std_m: object, gnss_every_steps: int, steps: int,
                    dt_s: object, seed: int = 0,
                    initial_cov_pos_m2: object = 1,
                    initial_cov_vel_m2_s2: object = 0.01,
                    initial_cov_bias_m2_s4: object = 0.01,
                    bias_random_walk_std: object = 0) -> GnssInsResult:
    """Fusión GNSS/INS 1D Kalman [posición, velocidad, sesgo de acelerómetro]:
    la INS propaga con la aceleración medida (sesgo verdadero + ruido dados,
    semilla determinista) y el GNSS corrige con fixes de posición periódicos
    ruidosos. Se devuelve también el error de la INS sola (misma secuencia
    de ruido) como oráculo de degradación sin fusión. Float declarado."""
    import random as _random

    x0 = _f(x0_m, "x0")
    v0 = _f(v0_m_s, "v0")
    a_true = _f(true_accel_m_s2, "aceleración verdadera")
    bias_true = _f(bias_true_m_s2, "sesgo verdadero")
    sa = _f(accel_noise_std_m_s2, "σ de acelerómetro")
    sg = _f(gnss_std_m, "σ GNSS")
    dt = _f(dt_s, "paso")
    if dt <= 0 or sa < 0 or sg <= 0:
        raise _fail(ControlStatus.INVALID, "paso > 0, σa >= 0, σGNSS > 0")
    if isinstance(steps, bool) or not isinstance(steps, int) or steps < 1:
        raise _fail(ControlStatus.INVALID, "steps: entero >= 1")
    if isinstance(gnss_every_steps, bool) or not isinstance(gnss_every_steps, int) \
            or gnss_every_steps < 1:
        raise _fail(ControlStatus.INVALID, "gnss_every_steps: entero >= 1")
    if isinstance(seed, bool) or not isinstance(seed, int):
        raise _fail(ControlStatus.INVALID, "seed: entero")
    rw = _f(bias_random_walk_std, "σ random walk de sesgo")
    if rw < 0:
        raise _fail(ControlStatus.INVALID, "σ random walk >= 0")
    p_cov = [_f(initial_cov_pos_m2, "P0 posición"),
             _f(initial_cov_vel_m2_s2, "P0 velocidad"),
             _f(initial_cov_bias_m2_s4, "P0 sesgo")]
    if any(v < 0 for v in p_cov):
        raise _fail(ControlStatus.INVALID, "covarianzas iniciales >= 0")
    rng = _random.Random(seed)
    accel_noise = [rng.gauss(0.0, sa) if sa > 0 else 0.0 for _ in range(steps)]
    # INS sola con la misma secuencia de ruido.
    xp, vp = x0, v0
    for k in range(steps):
        am = a_true + bias_true + accel_noise[k]
        xp += vp * dt + 0.5 * am * dt * dt
        vp += am * dt
    # Kalman fusionado.
    state = [x0, v0, 0.0]
    cov = [[p_cov[0] if i == j == 0 else p_cov[1] if i == j == 1 else
            p_cov[2] if i == j == 2 else 0.0 for j in range(3)] for i in range(3)]
    f_mat = [[1.0, dt, -0.5 * dt * dt], [0.0, 1.0, -dt], [0.0, 0.0, 1.0]]
    q_mat = [[0.0] * 3 for _ in range(3)]
    if sa > 0:
        q_mat[0][0] = sa * sa * dt ** 4 / 4.0
        q_mat[0][1] = q_mat[1][0] = sa * sa * dt ** 3 / 2.0
        q_mat[1][1] = sa * sa * dt * dt
    q_mat[2][2] = rw * rw * dt
    err_sq = 0.0
    updates = 0
    for k in range(1, steps + 1):
        am = a_true + bias_true + accel_noise[k - 1]
        a_corr = am - state[2]
        state[0] += state[1] * dt + 0.5 * a_corr * dt * dt
        state[1] += a_corr * dt
        prop = _mm(f_mat, _mm(cov, _mt(f_mat)))
        cov = [[prop[i][j] + q_mat[i][j] for j in range(3)] for i in range(3)]
        if k % gnss_every_steps == 0:
            t_now = k * dt
            x_true = x0 + v0 * t_now + 0.5 * a_true * t_now * t_now
            z = x_true + rng.gauss(0.0, sg)
            s_var = cov[0][0] + sg * sg
            if s_var <= 0:
                raise _fail(ControlStatus.UNSUPPORTED, "varianza GNSS no positiva")
            gain = [cov[i][0] / s_var for i in range(3)]
            resid = z - state[0]
            state = [state[i] + gain[i] * resid for i in range(3)]
            a_mat = [[(1.0 if i == j else 0.0) - gain[i] * (1.0 if j == 0 else 0.0)
                      for j in range(3)] for i in range(3)]
            joseph = _mm(a_mat, _mm(cov, _mt(a_mat)))
            kr = [[gain[i] * sg * sg] for i in range(3)]
            krk = [[kr[i][0] * gain[j] for j in range(3)] for i in range(3)]
            cov = [[0.5 * (joseph[i][j] + krk[i][j] + joseph[j][i] + krk[j][i])
                    for j in range(3)] for i in range(3)]
            updates += 1
        t_now = k * dt
        x_true = x0 + v0 * t_now + 0.5 * a_true * t_now * t_now
        err_sq += (state[0] - x_true) ** 2
    t_end = steps * dt
    x_true_end = x0 + v0 * t_end + 0.5 * a_true * t_end * t_end
    return GnssInsResult(abs(state[0] - x_true_end),
                         math.sqrt(err_sq / steps),
                         abs(xp - x_true_end),
                         abs(state[2] - bias_true),
                         state[0], state[2], updates)

@dataclass(frozen=True)
class GnssIns3dResult:
    final_position_error_m: tuple
    rms_position_error_m: tuple
    ins_only_final_error_m: tuple
    bias_estimate_error_m_s2: tuple
    final_position_m: tuple
    final_bias_m_s2: tuple
    updates: int




@dataclass(frozen=True)
class StrapdownResult:
    final_position_m: tuple
    final_velocity_m_s: tuple
    final_quaternion_wxyz: tuple
    steps: int




@dataclass(frozen=True)
class StrapdownGnssResult:
    final_position_error_m: float
    rms_position_error_m: float
    ins_only_final_error_m: float
    final_bias_error_m_s2: float
    final_position_m: tuple
    updates: int
    steps: int


def strapdown_gnss_ekf(*, initial_position_m: tuple,
                       initial_velocity_m_s: tuple,
                       initial_quaternion_wxyz: tuple,
                       gyro_true_rad_s: tuple, accel_true_body_m_s2: tuple,
                       bias_gyro_true_rad_s: tuple = (0, 0, 0),
                       bias_accel_true_m_s2: tuple = (0, 0, 0),
                       gyro_noise_std_rad_s: object = 0,
                       accel_noise_std_m_s2: object = 0,
                       gnss_std_m: object, gnss_every_steps: int,
                       duration_s: object, step_s: object,
                       mu_m3_s2: object = 0,
                       initial_bias_est_m_s2: tuple = (0, 0, 0),
                       initial_cov_pos_m2: object = 1,
                       initial_cov_vel_m2_s2: object = 0.01,
                       initial_cov_bias_m2_s4: object = 0.01,
                       bias_random_walk_std: object = 0,
                       seed: int = 0) -> StrapdownGnssResult:
    """Fusión strapdown+GNSS (AE-GNSS-001, capa 103): la nominal
    strapdown integra las medidas de gyro/accel con sesgos y ruido
    (semilla determinista; sorteos por paso gyro→accel→fix) y un
    error-state EKF [δpos, δvel, δbias_accel] 9D con Φ=I+F·dt+½(F·dt)²,
    F acoplando −R(q̂)·δb en velocidad y el gradiente gravitatorio
    puntual si mu>0, corrige posición/velocidad/sesgo con fixes GNSS
    de posición (Joseph). La actitud nominal viene del gyro (sin
    corrección de actitud ni sesgo de gyro estimado: declarado).
    Devuelve también el error de la strapdown sola (misma secuencia
    de ruido) como oráculo de degradación. Float declarado."""
    q0 = _q_norm(tuple(_f(v, "q") for v in initial_quaternion_wxyz))
    if len(q0) != 4:
        raise _fail(ControlStatus.INVALID, "cuaternión de 4 componentes")
    pos0 = _vec3f(initial_position_m, "posición inicial")
    vel0 = _vec3f(initial_velocity_m_s, "velocidad inicial")
    gyro_t = _vec3f(gyro_true_rad_s, "giro verdadero")
    accel_t = _vec3f(accel_true_body_m_s2, "aceleración verdadera")
    bias_g = _vec3f(bias_gyro_true_rad_s, "sesgo gyro verdadero")
    bias_a_t = _vec3f(bias_accel_true_m_s2, "sesgo accel verdadero")
    b_est = list(_vec3f(initial_bias_est_m_s2, "sesgo accel estimado inicial"))
    duration = _f(duration_s, "duración")
    step = _f(step_s, "paso")
    mu = _f(mu_m3_s2, "μ")
    g_std = _f(gyro_noise_std_rad_s, "σ de gyro")
    a_std = _f(accel_noise_std_m_s2, "σ de acelerómetro")
    gnss_std = _f(gnss_std_m, "σ GNSS")
    rw = _f(bias_random_walk_std, "σ random walk de sesgo")
    if duration < 0 or step <= 0 or mu < 0 or g_std < 0 or a_std < 0 \
            or gnss_std <= 0 or rw < 0:
        raise _fail(ControlStatus.INVALID,
                    "duración >= 0, paso/μ/σ válidos, σGNSS > 0")
    if isinstance(gnss_every_steps, bool) or not isinstance(gnss_every_steps, int) \
            or gnss_every_steps < 1:
        raise _fail(ControlStatus.INVALID, "gnss_every_steps: entero >= 1")
    if isinstance(seed, bool) or not isinstance(seed, int):
        raise _fail(ControlStatus.INVALID, "seed: entero")
    cov_p0 = _f(initial_cov_pos_m2, "P0 posición")
    cov_v0 = _f(initial_cov_vel_m2_s2, "P0 velocidad")
    cov_b0 = _f(initial_cov_bias_m2_s4, "P0 sesgo")
    if cov_p0 < 0 or cov_v0 < 0 or cov_b0 < 0:
        raise _fail(ControlStatus.INVALID, "covarianzas iniciales >= 0")
    n_steps, h = _steps(duration, step, "strapdown-EKF")
    rng = random.Random(seed)

    def _rot_vec(q, v):
        r = _q_mul(_q_mul(q, (0.0, v[0], v[1], v[2])), _q_conj(q))
        return (r[1], r[2], r[3])

    def _rot_mat(q):
        cols = [_rot_vec(q, e) for e in ((1.0, 0.0, 0.0), (0.0, 1.0, 0.0),
                                         (0.0, 0.0, 1.0))]
        return [[cols[j][i] for j in range(3)] for i in range(3)]

    def deriv(state, gyro, accel_b):
        qq, pp, vv = state[:4], state[4:7], state[7:10]
        qd = list(0.5 * v for v in _q_mul(qq, (0.0, gyro[0], gyro[1], gyro[2])))
        acc = list(_rot_vec(qq, accel_b))
        if mu > 0:
            rn = math.sqrt(sum(v * v for v in pp))
            if rn <= 0:
                raise _fail(ControlStatus.INVALID, "posición nula con gravedad")
            gfac = -mu / (rn ** 3)
            acc = [acc[i] + gfac * pp[i] for i in range(3)]
        return qd + list(vv) + acc

    def rk4_step(state, gyro, accel_b):
        k1 = deriv(state, gyro, accel_b)
        s2 = [state[i] + 0.5 * h * k1[i] for i in range(10)]
        k2 = deriv(s2, gyro, accel_b)
        s3 = [state[i] + 0.5 * h * k2[i] for i in range(10)]
        k3 = deriv(s3, gyro, accel_b)
        s4 = [state[i] + h * k3[i] for i in range(10)]
        k4 = deriv(s4, gyro, accel_b)
        out = [state[i] + h * (k1[i] + 2 * k2[i] + 2 * k3[i] + k4[i]) / 6.0
               for i in range(10)]
        out[:4] = list(_q_norm(tuple(out[:4])))
        return out

    cov = [[0.0] * 9 for _ in range(9)]
    for i in range(3):
        cov[i][i] = cov_p0
        cov[3 + i][3 + i] = cov_v0
        cov[6 + i][6 + i] = cov_b0
    true_state = list(q0) + list(pos0) + list(vel0)
    est_state = list(q0) + list(pos0) + list(vel0)
    ins_state = list(q0) + list(pos0) + list(vel0)
    err_sq = 0.0
    updates = 0
    for k in range(1, n_steps + 1):
        gyro_meas = tuple(gyro_t[i] + bias_g[i]
                          + (rng.gauss(0.0, g_std) if g_std > 0 else 0.0)
                          for i in range(3))
        accel_meas = tuple(accel_t[i] + bias_a_t[i]
                            + (rng.gauss(0.0, a_std) if a_std > 0 else 0.0)
                            for i in range(3))
        # Propagar covarianza con la actitud nominal del paso.
        rot = _rot_mat(tuple(est_state[:4]))
        f_mat = [[0.0] * 9 for _ in range(9)]
        for i in range(3):
            f_mat[i][3 + i] = 1.0
            for j in range(3):
                f_mat[3 + i][6 + j] = -rot[i][j]
        if mu > 0:
            pp = est_state[4:7]
            rn = math.sqrt(sum(v * v for v in pp))
            if rn > 0:
                gfac = mu / (rn ** 3)
                for i in range(3):
                    for j in range(3):
                        delta = 1.0 if i == j else 0.0
                        f_mat[3 + i][j] = gfac * (
                            3.0 * pp[i] * pp[j] / (rn * rn) - delta)
        f_dt = [[f_mat[i][j] * h for j in range(9)] for i in range(9)]
        f2 = _mm(f_dt, f_dt)
        phi = [[(1.0 if i == j else 0.0) + f_dt[i][j] + 0.5 * f2[i][j]
                for j in range(9)] for i in range(9)]
        cov = _mm(phi, _mm(cov, _mt(phi)))
        q_pp = a_std ** 2 * h ** 4 / 4.0
        q_pv = a_std ** 2 * h ** 3 / 2.0
        q_vv = a_std ** 2 * h * h
        for i in range(3):
            cov[i][i] += q_pp
            cov[i][3 + i] += q_pv
            cov[3 + i][i] += q_pv
            cov[3 + i][3 + i] += q_vv
            cov[6 + i][6 + i] += rw * rw * h
        cov = [[0.5 * (cov[i][j] + cov[j][i]) for j in range(9)]
               for i in range(9)]
        # Nominal (medidas corregidas del sesgo estimado) y verdad.
        accel_corr = tuple(accel_meas[i] - b_est[i] for i in range(3))
        est_state = rk4_step(est_state, gyro_meas, accel_corr)
        true_state = rk4_step(true_state, gyro_t, accel_t)
        ins_state = rk4_step(ins_state, gyro_meas, accel_meas)
        if k % gnss_every_steps == 0:
            z = tuple(true_state[4 + i] + rng.gauss(0.0, gnss_std)
                      for i in range(3))
            s_mat = [[cov[i][j] + (gnss_std ** 2 if i == j else 0.0)
                      for j in range(3)] for i in range(3)]
            s_inv = _inv3(s_mat)
            p_ht = [[cov[i][j] for j in range(3)] for i in range(9)]
            gain = _mm(p_ht, s_inv)
            resid = [z[i] - est_state[4 + i] for i in range(3)]
            dx = _mv(gain, resid)
            for i in range(3):
                est_state[4 + i] += dx[i]
                est_state[7 + i] += dx[3 + i]
                b_est[i] += dx[6 + i]
            a_mat = [[(1.0 if i == j else 0.0)
                      - (gain[i][j] if j < 3 else 0.0)
                      for j in range(9)] for i in range(9)]
            kr = [[gain[i][j] * gnss_std ** 2 for j in range(3)]
                  for i in range(9)]
            joseph = _mm(a_mat, _mm(cov, _mt(a_mat)))
            krk = _mm(kr, _mt(gain))
            cov = [[0.5 * (joseph[i][j] + krk[i][j] + joseph[j][i] + krk[j][i])
                    for j in range(9)] for i in range(9)]
            updates += 1
        err_sq += sum((est_state[4 + i] - true_state[4 + i]) ** 2
                      for i in range(3))
    final_err = math.sqrt(sum((est_state[4 + i] - true_state[4 + i]) ** 2
                              for i in range(3)))
    ins_err = math.sqrt(sum((ins_state[4 + i] - true_state[4 + i]) ** 2
                            for i in range(3)))
    rms = math.sqrt(err_sq / n_steps) if n_steps else 0.0
    bias_err = math.sqrt(sum((b_est[i] - bias_a_t[i]) ** 2 for i in range(3)))
    return StrapdownGnssResult(final_err, rms, ins_err, bias_err,
                               tuple(est_state[4:7]), updates, n_steps)



@dataclass(frozen=True)
class StrapdownAttitudeGnssResult:
    final_position_error_m: float
    rms_position_error_m: float
    ins_only_final_error_m: float
    final_attitude_error_rad: float
    ins_only_final_attitude_error_rad: float
    rms_attitude_error_rad: float
    final_bias_accel_error_m_s2: float
    final_bias_gyro_error_rad_s: float
    final_position_m: tuple
    updates: int
    steps: int


def strapdown_gnss_ekf_attitude(*, initial_position_m: tuple,
                                initial_velocity_m_s: tuple,
                                initial_quaternion_wxyz: tuple,
                                gyro_true_rad_s: tuple,
                                accel_true_body_m_s2: tuple,
                                bias_gyro_true_rad_s: tuple = (0, 0, 0),
                                bias_accel_true_m_s2: tuple = (0, 0, 0),
                                gyro_noise_std_rad_s: object = 0,
                                accel_noise_std_m_s2: object = 0,
                                gnss_std_m: object, gnss_every_steps: int,
                                duration_s: object, step_s: object,
                                mu_m3_s2: object = 0,
                                initial_bias_accel_est_m_s2: tuple = (0, 0, 0),
                                initial_bias_gyro_est_rad_s: tuple = (0, 0, 0),
                                initial_cov_pos_m2: object = 1,
                                initial_cov_vel_m2_s2: object = 0.01,
                                initial_cov_theta_rad2: object = 0.0025,
                                initial_cov_bias_m2_s4: object = 0.01,
                                initial_cov_gyro_bias_rad2_s: object = 2.5e-05,
                                bias_random_walk_std: object = 0,
                                gyro_bias_random_walk_std: object = 0,
                                seed: int = 0) -> StrapdownAttitudeGnssResult:
    """Fusión strapdown+GNSS con actitud (AE-GNSS-001, capa 104):
    error-state EKF 15D [δpos, δvel, δθ, δb_accel, δb_gyro] sobre la
    misma nominal strapdown corregida por ambos sesgos estimados.
    δvel se acopla a δθ vía R(q̂)·[a_corr]× y a δb_accel vía −R(q̂);
    δθ sigue −[ω̂]×δθ − δb_gyro (patrón MEKF). Fixes GNSS de posición
    (Joseph genérico); la actitud se corrige q̂←q̂⊗exp(δθ). Sin
    medidas de actitud directas: la actitud es observable solo a
    través del acoplamiento con la aceleración (declarado)."""
    q0 = _q_norm(tuple(_f(v, "q") for v in initial_quaternion_wxyz))
    if len(q0) != 4:
        raise _fail(ControlStatus.INVALID, "cuaternión de 4 componentes")
    pos0 = _vec3f(initial_position_m, "posición inicial")
    vel0 = _vec3f(initial_velocity_m_s, "velocidad inicial")
    gyro_t = _vec3f(gyro_true_rad_s, "giro verdadero")
    accel_t = _vec3f(accel_true_body_m_s2, "aceleración verdadera")
    bias_g_t = _vec3f(bias_gyro_true_rad_s, "sesgo gyro verdadero")
    bias_a_t = _vec3f(bias_accel_true_m_s2, "sesgo accel verdadero")
    b_a = list(_vec3f(initial_bias_accel_est_m_s2, "sesgo accel estimado inicial"))
    b_g = list(_vec3f(initial_bias_gyro_est_rad_s, "sesgo gyro estimado inicial"))
    duration = _f(duration_s, "duración")
    step = _f(step_s, "paso")
    mu = _f(mu_m3_s2, "μ")
    g_std = _f(gyro_noise_std_rad_s, "σ de gyro")
    a_std = _f(accel_noise_std_m_s2, "σ de acelerómetro")
    gnss_std = _f(gnss_std_m, "σ GNSS")
    rw_a = _f(bias_random_walk_std, "σ random walk sesgo accel")
    rw_g = _f(gyro_bias_random_walk_std, "σ random walk sesgo gyro")
    if duration < 0 or step <= 0 or mu < 0 or g_std < 0 or a_std < 0 \
            or gnss_std <= 0 or rw_a < 0 or rw_g < 0:
        raise _fail(ControlStatus.INVALID,
                    "duración >= 0, paso/μ/σ válidos, σGNSS > 0")
    if isinstance(gnss_every_steps, bool) or not isinstance(gnss_every_steps, int) \
            or gnss_every_steps < 1:
        raise _fail(ControlStatus.INVALID, "gnss_every_steps: entero >= 1")
    if isinstance(seed, bool) or not isinstance(seed, int):
        raise _fail(ControlStatus.INVALID, "seed: entero")
    cov_p0 = _f(initial_cov_pos_m2, "P0 posición")
    cov_v0 = _f(initial_cov_vel_m2_s2, "P0 velocidad")
    cov_t0 = _f(initial_cov_theta_rad2, "P0 actitud")
    cov_b0 = _f(initial_cov_bias_m2_s4, "P0 sesgo accel")
    cov_g0 = _f(initial_cov_gyro_bias_rad2_s, "P0 sesgo gyro")
    if min(cov_p0, cov_v0, cov_b0, cov_g0) < 0 or cov_t0 <= 0:
        raise _fail(ControlStatus.INVALID, "covarianzas iniciales no válidas")
    n_steps, h = _steps(duration, step, "strapdown-EKF-att")
    rng = random.Random(seed)

    def _rot_vec(q, v):
        r = _q_mul(_q_mul(q, (0.0, v[0], v[1], v[2])), _q_conj(q))
        return (r[1], r[2], r[3])

    def _rot_mat(q):
        cols = [_rot_vec(q, e) for e in ((1.0, 0.0, 0.0), (0.0, 1.0, 0.0),
                                         (0.0, 0.0, 1.0))]
        return [[cols[j][i] for j in range(3)] for i in range(3)]

    def deriv(state, gyro, accel_b):
        qq, pp, vv = state[:4], state[4:7], state[7:10]
        qd = list(0.5 * v for v in _q_mul(qq, (0.0, gyro[0], gyro[1], gyro[2])))
        acc = list(_rot_vec(qq, accel_b))
        if mu > 0:
            rn = math.sqrt(sum(v * v for v in pp))
            if rn <= 0:
                raise _fail(ControlStatus.INVALID, "posición nula con gravedad")
            gfac = -mu / (rn ** 3)
            acc = [acc[i] + gfac * pp[i] for i in range(3)]
        return qd + list(vv) + acc

    def rk4_step(state, gyro, accel_b):
        k1 = deriv(state, gyro, accel_b)
        s2 = [state[i] + 0.5 * h * k1[i] for i in range(10)]
        k2 = deriv(s2, gyro, accel_b)
        s3 = [state[i] + 0.5 * h * k2[i] for i in range(10)]
        k3 = deriv(s3, gyro, accel_b)
        s4 = [state[i] + h * k3[i] for i in range(10)]
        k4 = deriv(s4, gyro, accel_b)
        out = [state[i] + h * (k1[i] + 2 * k2[i] + 2 * k3[i] + k4[i]) / 6.0
               for i in range(10)]
        out[:4] = list(_q_norm(tuple(out[:4])))
        return out

    cov = [[0.0] * 15 for _ in range(15)]
    for i in range(3):
        cov[i][i] = cov_p0
        cov[3 + i][3 + i] = cov_v0
        cov[6 + i][6 + i] = cov_t0
        cov[9 + i][9 + i] = cov_b0
        cov[12 + i][12 + i] = cov_g0
    true_state = list(q0) + list(pos0) + list(vel0)
    est_state = list(q0) + list(pos0) + list(vel0)
    ins_state = list(q0) + list(pos0) + list(vel0)
    err_sq = 0.0
    att_sq = 0.0
    updates = 0
    for k in range(1, n_steps + 1):
        gyro_meas = tuple(gyro_t[i] + bias_g_t[i]
                          + (rng.gauss(0.0, g_std) if g_std > 0 else 0.0)
                          for i in range(3))
        accel_meas = tuple(accel_t[i] + bias_a_t[i]
                            + (rng.gauss(0.0, a_std) if a_std > 0 else 0.0)
                            for i in range(3))
        gyro_corr = tuple(gyro_meas[i] - b_g[i] for i in range(3))
        accel_corr = tuple(accel_meas[i] - b_a[i] for i in range(3))
        rot = _rot_mat(tuple(est_state[:4]))
        f_mat = [[0.0] * 15 for _ in range(15)]
        for i in range(3):
            f_mat[i][3 + i] = 1.0
            for j in range(3):
                f_mat[3 + i][9 + j] = -rot[i][j]
        vel_theta = _mm(rot, _skew(accel_corr))
        for i in range(3):
            for j in range(3):
                # signo fijado empíricamente: con δθ definido por q_true=q_est⊗exp(δθ)
                f_mat[3 + i][6 + j] = -vel_theta[i][j]
        sk_w = _skew(gyro_corr)
        for i in range(3):
            for j in range(3):
                f_mat[6 + i][6 + j] = -sk_w[i][j]
            f_mat[6 + i][12 + i] = 1.0
        if mu > 0:
            pp = est_state[4:7]
            rn = math.sqrt(sum(v * v for v in pp))
            if rn > 0:
                gfac = mu / (rn ** 3)
                for i in range(3):
                    for j in range(3):
                        delta = 1.0 if i == j else 0.0
                        f_mat[3 + i][j] = gfac * (
                            3.0 * pp[i] * pp[j] / (rn * rn) - delta)
        f_dt = [[f_mat[i][j] * h for j in range(15)] for i in range(15)]
        f2 = _mm(f_dt, f_dt)
        phi = [[(1.0 if i == j else 0.0) + f_dt[i][j] + 0.5 * f2[i][j]
                for j in range(15)] for i in range(15)]
        cov = _mm(phi, _mm(cov, _mt(phi)))
        for i in range(3):
            cov[i][i] += a_std ** 2 * h ** 4 / 4.0
            cov[i][3 + i] += a_std ** 2 * h ** 3 / 2.0
            cov[3 + i][i] += a_std ** 2 * h ** 3 / 2.0
            cov[3 + i][3 + i] += a_std ** 2 * h * h
            cov[6 + i][6 + i] += g_std ** 2 * h * h
            cov[9 + i][9 + i] += rw_a ** 2 * h
            cov[12 + i][12 + i] += rw_g ** 2 * h
        cov = [[0.5 * (cov[i][j] + cov[j][i]) for j in range(15)]
               for i in range(15)]
        est_state = rk4_step(est_state, gyro_corr, accel_corr)
        true_state = rk4_step(true_state, gyro_t, accel_t)
        ins_state = rk4_step(ins_state, gyro_meas, accel_meas)
        if k % gnss_every_steps == 0:
            z = tuple(true_state[4 + i] + rng.gauss(0.0, gnss_std)
                      for i in range(3))
            s_mat = [[cov[i][j] + (gnss_std ** 2 if i == j else 0.0)
                      for j in range(3)] for i in range(3)]
            s_inv = _inv3(s_mat)
            p_ht = [[cov[i][j] for j in range(3)] for i in range(15)]
            gain = _mm(p_ht, s_inv)
            resid = [z[i] - est_state[4 + i] for i in range(3)]
            dx = _mv(gain, resid)
            for i in range(3):
                est_state[4 + i] += dx[i]
                est_state[7 + i] += dx[3 + i]
                b_a[i] += dx[9 + i]
                b_g[i] += dx[12 + i]
            est_state[:4] = list(_q_norm(_q_mul(
                tuple(est_state[:4]), _quat_exp(tuple(dx[6:9])))))
            a_mat = [[(1.0 if i == j else 0.0)
                      - (gain[i][j] if j < 3 else 0.0)
                      for j in range(15)] for i in range(15)]
            kr = [[gain[i][j] * gnss_std ** 2 for j in range(3)]
                  for i in range(15)]
            joseph = _mm(a_mat, _mm(cov, _mt(a_mat)))
            krk = _mm(kr, _mt(gain))
            cov = [[0.5 * (joseph[i][j] + krk[i][j] + joseph[j][i] + krk[j][i])
                    for j in range(15)] for i in range(15)]
            updates += 1
        err_sq += sum((est_state[4 + i] - true_state[4 + i]) ** 2
                      for i in range(3))
        att_sq += _angle_between(tuple(est_state[:4]),
                                 tuple(true_state[:4])) ** 2
    final_err = math.sqrt(sum((est_state[4 + i] - true_state[4 + i]) ** 2
                              for i in range(3)))
    ins_err = math.sqrt(sum((ins_state[4 + i] - true_state[4 + i]) ** 2
                            for i in range(3)))
    att_final = _angle_between(tuple(est_state[:4]), tuple(true_state[:4]))
    att_ins = _angle_between(tuple(ins_state[:4]), tuple(true_state[:4]))
    rms = math.sqrt(err_sq / n_steps) if n_steps else 0.0
    rms_att = math.sqrt(att_sq / n_steps) if n_steps else 0.0
    bias_a_err = math.sqrt(sum((b_a[i] - bias_a_t[i]) ** 2 for i in range(3)))
    bias_g_err = math.sqrt(sum((b_g[i] - bias_g_t[i]) ** 2 for i in range(3)))
    return StrapdownAttitudeGnssResult(
        final_err, rms, ins_err, att_final, att_ins, rms_att,
        bias_a_err, bias_g_err, tuple(est_state[4:7]), updates, n_steps)



@dataclass(frozen=True)
class StrapdownObservabilityResult:
    final_std_pos_m: tuple
    final_std_vel_m_s: tuple
    final_std_theta_rad: tuple
    final_std_bias_accel_m_s2: tuple
    final_std_bias_gyro_rad_s: tuple
    initial_std_theta_rad: float
    attitude_observable: bool
    updates: int
    steps: int


def strapdown_observability(*, initial_position_m: tuple,
                            initial_velocity_m_s: tuple,
                            initial_quaternion_wxyz: tuple,
                            gyro_true_rad_s: tuple,
                            accel_true_body_m_s2: tuple,
                            bias_gyro_true_rad_s: tuple = (0, 0, 0),
                            bias_accel_true_m_s2: tuple = (0, 0, 0),
                            gyro_noise_std_rad_s: object = 0,
                            accel_noise_std_m_s2: object = 0,
                            gnss_std_m: object, gnss_every_steps: int,
                            duration_s: object, step_s: object,
                            mu_m3_s2: object = 0,
                            initial_bias_accel_est_m_s2: tuple = (0, 0, 0),
                            initial_bias_gyro_est_rad_s: tuple = (0, 0, 0),
                            initial_cov_pos_m2: object = 1,
                            initial_cov_vel_m2_s2: object = 0.01,
                            initial_cov_theta_rad2: object = 0.0025,
                            initial_cov_bias_m2_s4: object = 0.01,
                            initial_cov_gyro_bias_rad2_s: object = 2.5e-05,
                            bias_random_walk_std: object = 0,
                            gyro_bias_random_walk_std: object = 0
                            ) -> StrapdownObservabilityResult:
    """Diagnóstico de observabilidad del EKF strapdown+GNSS 15D
    (AE-GNSS-001, capa 105): propaga solo la covarianza del filtro de
    la capa 104 sobre la nominal sin ruido (gyro/accel nominales =
    verdad + sesgos verdaderos − estimados iniciales) con updates de
    Joseph en los fixes, sin sorteos ni correcciones de estado. σ por
    bloque al final; `attitude_observable` si la norma σθ final es
    menor que la mitad de la inicial (criterio declarado del
    diagnóstico, no una garantía física)."""
    q0 = _q_norm(tuple(_f(v, "q") for v in initial_quaternion_wxyz))
    if len(q0) != 4:
        raise _fail(ControlStatus.INVALID, "cuaternión de 4 componentes")
    pos0 = _vec3f(initial_position_m, "posición inicial")
    vel0 = _vec3f(initial_velocity_m_s, "velocidad inicial")
    gyro_t = _vec3f(gyro_true_rad_s, "giro verdadero")
    accel_t = _vec3f(accel_true_body_m_s2, "aceleración verdadera")
    bias_g_t = _vec3f(bias_gyro_true_rad_s, "sesgo gyro verdadero")
    bias_a_t = _vec3f(bias_accel_true_m_s2, "sesgo accel verdadero")
    b_a0 = _vec3f(initial_bias_accel_est_m_s2, "sesgo accel estimado inicial")
    b_g0 = _vec3f(initial_bias_gyro_est_rad_s, "sesgo gyro estimado inicial")
    duration = _f(duration_s, "duración")
    step = _f(step_s, "paso")
    mu = _f(mu_m3_s2, "μ")
    g_std = _f(gyro_noise_std_rad_s, "σ de gyro")
    a_std = _f(accel_noise_std_m_s2, "σ de acelerómetro")
    gnss_std = _f(gnss_std_m, "σ GNSS")
    rw_a = _f(bias_random_walk_std, "σ random walk sesgo accel")
    rw_g = _f(gyro_bias_random_walk_std, "σ random walk sesgo gyro")
    if duration < 0 or step <= 0 or mu < 0 or g_std < 0 or a_std < 0 \
            or gnss_std <= 0 or rw_a < 0 or rw_g < 0:
        raise _fail(ControlStatus.INVALID,
                    "duración >= 0, paso/μ/σ válidos, σGNSS > 0")
    if isinstance(gnss_every_steps, bool) or not isinstance(gnss_every_steps, int) \
            or gnss_every_steps < 1:
        raise _fail(ControlStatus.INVALID, "gnss_every_steps: entero >= 1")
    cov_p0 = _f(initial_cov_pos_m2, "P0 posición")
    cov_v0 = _f(initial_cov_vel_m2_s2, "P0 velocidad")
    cov_t0 = _f(initial_cov_theta_rad2, "P0 actitud")
    cov_b0 = _f(initial_cov_bias_m2_s4, "P0 sesgo accel")
    cov_g0 = _f(initial_cov_gyro_bias_rad2_s, "P0 sesgo gyro")
    if min(cov_p0, cov_v0, cov_b0, cov_g0) < 0 or cov_t0 <= 0:
        raise _fail(ControlStatus.INVALID, "covarianzas iniciales no válidas")
    n_steps, h = _steps(duration, step, "observabilidad")
    gyro_nom = tuple(gyro_t[i] + bias_g_t[i] - b_g0[i] for i in range(3))
    accel_nom = tuple(accel_t[i] + bias_a_t[i] - b_a0[i] for i in range(3))

    def _rot_vec(q, v):
        r = _q_mul(_q_mul(q, (0.0, v[0], v[1], v[2])), _q_conj(q))
        return (r[1], r[2], r[3])

    def _rot_mat(q):
        cols = [_rot_vec(q, e) for e in ((1.0, 0.0, 0.0), (0.0, 1.0, 0.0),
                                         (0.0, 0.0, 1.0))]
        return [[cols[j][i] for j in range(3)] for i in range(3)]

    def deriv(state):
        qq, pp, vv = state[:4], state[4:7], state[7:10]
        qd = list(0.5 * v for v in _q_mul(qq, (0.0, gyro_nom[0],
                                                gyro_nom[1], gyro_nom[2])))
        acc = list(_rot_vec(qq, accel_nom))
        if mu > 0:
            rn = math.sqrt(sum(v * v for v in pp))
            if rn <= 0:
                raise _fail(ControlStatus.INVALID, "posición nula con gravedad")
            gfac = -mu / (rn ** 3)
            acc = [acc[i] + gfac * pp[i] for i in range(3)]
        return qd + list(vv) + acc

    cov = [[0.0] * 15 for _ in range(15)]
    for i in range(3):
        cov[i][i] = cov_p0
        cov[3 + i][3 + i] = cov_v0
        cov[6 + i][6 + i] = cov_t0
        cov[9 + i][9 + i] = cov_b0
        cov[12 + i][12 + i] = cov_g0
    state = list(q0) + list(pos0) + list(vel0)
    updates = 0
    for k in range(1, n_steps + 1):
        rot = _rot_mat(tuple(state[:4]))
        f_mat = [[0.0] * 15 for _ in range(15)]
        for i in range(3):
            f_mat[i][3 + i] = 1.0
            for j in range(3):
                f_mat[3 + i][9 + j] = -rot[i][j]
        vel_theta = _mm(rot, _skew(accel_nom))
        for i in range(3):
            for j in range(3):
                f_mat[3 + i][6 + j] = -vel_theta[i][j]
        sk_w = _skew(gyro_nom)
        for i in range(3):
            for j in range(3):
                f_mat[6 + i][6 + j] = -sk_w[i][j]
            f_mat[6 + i][12 + i] = 1.0
        if mu > 0:
            pp = state[4:7]
            rn = math.sqrt(sum(v * v for v in pp))
            if rn > 0:
                gfac = mu / (rn ** 3)
                for i in range(3):
                    for j in range(3):
                        delta = 1.0 if i == j else 0.0
                        f_mat[3 + i][j] = gfac * (
                            3.0 * pp[i] * pp[j] / (rn * rn) - delta)
        f_dt = [[f_mat[i][j] * h for j in range(15)] for i in range(15)]
        f2 = _mm(f_dt, f_dt)
        phi = [[(1.0 if i == j else 0.0) + f_dt[i][j] + 0.5 * f2[i][j]
                for j in range(15)] for i in range(15)]
        cov = _mm(phi, _mm(cov, _mt(phi)))
        for i in range(3):
            cov[i][i] += a_std ** 2 * h ** 4 / 4.0
            cov[i][3 + i] += a_std ** 2 * h ** 3 / 2.0
            cov[3 + i][i] += a_std ** 2 * h ** 3 / 2.0
            cov[3 + i][3 + i] += a_std ** 2 * h * h
            cov[6 + i][6 + i] += g_std ** 2 * h * h
            cov[9 + i][9 + i] += rw_a ** 2 * h
            cov[12 + i][12 + i] += rw_g ** 2 * h
        cov = [[0.5 * (cov[i][j] + cov[j][i]) for j in range(15)]
               for i in range(15)]
        if k % gnss_every_steps == 0:
            s_mat = [[cov[i][j] + (gnss_std ** 2 if i == j else 0.0)
                      for j in range(3)] for i in range(3)]
            s_inv = _inv3(s_mat)
            p_ht = [[cov[i][j] for j in range(3)] for i in range(15)]
            gain = _mm(p_ht, s_inv)
            a_mat = [[(1.0 if i == j else 0.0)
                      - (gain[i][j] if j < 3 else 0.0)
                      for j in range(15)] for i in range(15)]
            kr = [[gain[i][j] * gnss_std ** 2 for j in range(3)]
                  for i in range(15)]
            joseph = _mm(a_mat, _mm(cov, _mt(a_mat)))
            krk = _mm(kr, _mt(gain))
            cov = [[0.5 * (joseph[i][j] + krk[i][j] + joseph[j][i] + krk[j][i])
                    for j in range(15)] for i in range(15)]
            updates += 1
        k1 = deriv(state)
        s2 = [state[i] + 0.5 * h * k1[i] for i in range(10)]
        k2 = deriv(s2)
        s3 = [state[i] + 0.5 * h * k2[i] for i in range(10)]
        k3 = deriv(s3)
        s4 = [state[i] + h * k3[i] for i in range(10)]
        k4 = deriv(s4)
        state = [state[i] + h * (k1[i] + 2 * k2[i] + 2 * k3[i] + k4[i]) / 6.0
                 for i in range(10)]
        state[:4] = list(_q_norm(tuple(state[:4])))

    def _stds(offset):
        return tuple(math.sqrt(max(0.0, cov[offset + i][offset + i]))
                     for i in range(3))

    theta_std = _stds(6)
    theta_norm = math.sqrt(sum(v * v for v in theta_std))
    initial_norm = math.sqrt(3.0 * cov_t0)
    return StrapdownObservabilityResult(
        _stds(0), _stds(3), theta_std, _stds(9), _stds(12),
        math.sqrt(cov_t0), theta_norm < 0.5 * initial_norm,
        updates, n_steps)

def strapdown_ins_propagate(*, initial_position_m: tuple,
                            initial_velocity_m_s: tuple,
                            initial_quaternion_wxyz: tuple,
                            gyro_rate_body_rad_s: tuple,
                            accel_body_m_s2: tuple,
                            duration_s: object, step_s: object,
                            mu_m3_s2: object = 0) -> StrapdownResult:
    """Mecanización strapdown INS (AE-GNSS-001, capa 102): tasas de
    giro y aceleraciones constantes en ejes cuerpo (tramo único
    declarado) integradas en RK4 float —la actitud sigue
    q̇ = ½·q⊗ω con renormalización, la aceleración de medida rota a
    inercial con R(q) y, si mu > 0, se resta la gravedad puntual
    −μ·r/|r|³—. Sin modelo de errores de sensor ni fusión (eso es el
    MEKF/GNSS existente); entrada para verificar la mecanización."""
    q = _q_norm(tuple(_f(v, "q") for v in initial_quaternion_wxyz))
    if len(q) != 4:
        raise _fail(ControlStatus.INVALID, "cuaternión de 4 componentes")
    pos = list(_vec3f(initial_position_m, "posición inicial"))
    vel = list(_vec3f(initial_velocity_m_s, "velocidad inicial"))
    gyro = _vec3f(gyro_rate_body_rad_s, "tasas de giro")
    accel_b = _vec3f(accel_body_m_s2, "aceleración en cuerpo")
    duration = _f(duration_s, "duración")
    step = _f(step_s, "paso")
    mu = _f(mu_m3_s2, "μ")
    if duration < 0 or step <= 0 or mu < 0:
        raise _fail(ControlStatus.INVALID, "duración >= 0, paso y μ > 0")
    n_steps, h = _steps(duration, step, "strapdown")

    def deriv(state):
        qq, pp, vv = state[:4], state[4:7], state[7:10]
        qd = list(0.5 * v for v in _q_mul(qq, (0.0, gyro[0], gyro[1], gyro[2])))
        rotated = _q_mul(_q_mul(qq, (0.0, accel_b[0], accel_b[1], accel_b[2])),
                         _q_conj(qq))
        acc = [rotated[1], rotated[2], rotated[3]]
        if mu > 0:
            r_norm = math.sqrt(sum(v * v for v in pp))
            if r_norm <= 0:
                raise _fail(ControlStatus.INVALID, "posición nula con gravedad")
            gfac = -mu / (r_norm ** 3)
            acc = [acc[i] + gfac * pp[i] for i in range(3)]
        return qd + list(vv) + acc

    state = list(q) + pos + vel
    for _ in range(n_steps):
        k1 = deriv(state)
        s2 = [state[i] + 0.5 * h * k1[i] for i in range(10)]
        k2 = deriv(s2)
        s3 = [state[i] + 0.5 * h * k2[i] for i in range(10)]
        k3 = deriv(s3)
        s4 = [state[i] + h * k3[i] for i in range(10)]
        k4 = deriv(s4)
        state = [state[i] + h * (k1[i] + 2 * k2[i] + 2 * k3[i] + k4[i]) / 6.0
                 for i in range(10)]
        state[:4] = list(_q_norm(tuple(state[:4])))
    return StrapdownResult(tuple(state[4:7]), tuple(state[7:10]),
                           tuple(state[:4]), n_steps)

def gnss_ins_fusion_3d(*, x0_m: object, v0_m_s: object,
                       true_accel_m_s2: object, bias_true_m_s2: object,
                       accel_noise_std_m_s2: object, gnss_std_m: object,
                       gnss_every_steps: int, steps: int, dt_s: object,
                       seed: int = 0,
                       initial_cov_pos_m2: object = 1,
                       initial_cov_vel_m2_s2: object = 0.01,
                       initial_cov_bias_m2_s4: object = 0.01,
                       bias_random_walk_std: object = 0
                       ) -> GnssIns3dResult:
    """Fusión GNSS/INS 3D traslacional (AE-GNSS-001, capa 76): tres ejes
    [posición, velocidad, sesgo] independientes con la misma dinámica
    1D de `gnss_ins_fusion`, reutilizada por eje con streams de ruido
    separados (semilla del eje i: seed + i*1000003, declarado) y fixes
    GNSS vectoriales con la misma cadencia. INS de traslación por ejes:
    sin actitud, sin giroscopios ni errores de factor de escala
    (declarado); la salida es por eje y en el orden (x, y, z), sin
    velocidad estimada (el kernel 1D tampoco la devuelve)."""
    if isinstance(seed, bool) or not isinstance(seed, int):
        raise _fail(ControlStatus.INVALID, "seed: entero")

    def _vec3f(value, label):
        try:
            items = tuple(value)
        except TypeError:
            raise _fail(ControlStatus.INVALID, f"{label}: tupla de 3")
        if len(items) != 3:
            raise _fail(ControlStatus.INVALID, f"{label}: tupla de 3")
        return tuple(_f(v, label) for v in items)

    x0s = _vec3f(x0_m, "x0")
    v0s = _vec3f(v0_m_s, "v0")
    accs = _vec3f(true_accel_m_s2, "aceleración verdadera")
    biases = _vec3f(bias_true_m_s2, "sesgo verdadero")
    per_axis = []
    for axis in range(3):
        per_axis.append(gnss_ins_fusion(
            x0_m=x0s[axis], v0_m_s=v0s[axis], true_accel_m_s2=accs[axis],
            bias_true_m_s2=biases[axis],
            accel_noise_std_m_s2=accel_noise_std_m_s2,
            gnss_std_m=gnss_std_m, gnss_every_steps=gnss_every_steps,
            steps=steps, dt_s=dt_s, seed=seed + axis * 1000003,
            initial_cov_pos_m2=initial_cov_pos_m2,
            initial_cov_vel_m2_s2=initial_cov_vel_m2_s2,
            initial_cov_bias_m2_s4=initial_cov_bias_m2_s4,
            bias_random_walk_std=bias_random_walk_std))
    return GnssIns3dResult(
        tuple(r.final_position_error_m for r in per_axis),
        tuple(r.rms_position_error_m for r in per_axis),
        tuple(r.ins_only_final_error_m for r in per_axis),
        tuple(r.bias_estimate_error_m_s2 for r in per_axis),
        tuple(r.final_position_m for r in per_axis),
        tuple(r.final_bias_m_s2 for r in per_axis),
        per_axis[0].updates)

# --- Simulación integrada de operaciones (Oleada 5, float declarado) ------------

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

@dataclass(frozen=True)
class DtnPreemptiveResult:
    segments: tuple
    deliveries: tuple
    undelivered: tuple
    contact_busy_until: tuple


def dtn_preemptive_schedule(*, contacts: tuple, bundles: tuple) -> DtnPreemptiveResult:
    """QoS dinámico preemptivo por eventos (AE-NET-001, capa 97): los
    bundles (id, origen, destino, tamaño, listo, ttl, prioridad) llegan
    a su instante `listo` y transmiten por contactos dirigidos datos
    (id, estación, satélite, t0, t1, tasa) con serialización por
    estación y satélite. Un bundle de prioridad estrictamente mayor
    que se vuelve listo (o queda pendiente) preempta la transmisión en
    curso de su mismo contacto: el segmento en curso se cierra en ese
    instante (fragmento) y se reanuda después (mismo u otro contacto
    directo origen→destino, de ahí el modelo: un solo salto directo
    por bundle; el ruteo multi-salto sigue en las capas 57/73). Al
    expirar el TTL el segmento en curso se trunca y el resto queda sin
    entregar. Sin clases con garantía de tasa (declarado)."""
    ctx = make_context()
    parsed_c = []
    seen_c = set()
    for cid, station, sat, t0, t1, rate in contacts:
        for label, txt in (("contacto", cid), ("estación", station),
                           ("satélite", sat)):
            if not isinstance(txt, str) or not txt.strip():
                raise _fail(ControlStatus.INVALID, f"{label}: texto no vacío")
        if cid in seen_c:
            raise _fail(ControlStatus.INVALID, f"contacto duplicado: {cid}")
        seen_c.add(cid)
        start_v = _dec(t0, "inicio de contacto")
        end_v = _dec(t1, "fin de contacto")
        if end_v <= start_v:
            raise _fail(ControlStatus.INVALID, "contacto con fin <= inicio")
        parsed_c.append((cid, station, sat, start_v, end_v,
                         _pos(rate, "tasa de contacto")))
    parsed_c.sort(key=lambda c: (c[3], c[1], c[2], c[0]))
    bundles_state = {}
    input_order = []
    for bid, src, dst, size, ready, ttl, priority in bundles:
        for label, txt in (("bundle", bid), ("origen", src), ("destino", dst)):
            if not isinstance(txt, str) or not txt.strip():
                raise _fail(ControlStatus.INVALID, f"{label}: texto no vacío")
        if bid in bundles_state:
            raise _fail(ControlStatus.INVALID, f"bundle duplicado: {bid}")
        if isinstance(priority, bool) or not isinstance(priority, int) \
                or priority < 0:
            raise _fail(ControlStatus.INVALID, "prioridad: entero >= 0")
        rd = _nonneg(ready, "instante listo del bundle")
        sz = _nonneg(size, "tamaño del bundle")
        deadline = None if ttl is None else ctx.add(rd, _pos(ttl, "TTL"))
        bundles_state[bid] = {
            "src": src, "dst": dst, "size": sz, "ready": rd,
            "deadline": deadline, "priority": priority,
            "remaining": sz, "done": False, "finish": None,
            "expired": False, "segments": []}
        input_order.append(bid)
    if src_dst_zero := [b for b in input_order
                        if bundles_state[b]["size"] == 0]:
        for bid in src_dst_zero:
            bundles_state[bid]["done"] = True
            bundles_state[bid]["finish"] = bundles_state[bid]["ready"]
    segments = []
    active = {}  # cid -> [bid, seg_start, rate, station, sat, t1]
    busy_until = {}

    def _close_segment(cid, t):
        bid, seg_start, rate, station, sat, _t1 = active.pop(cid)
        bits = ctx.multiply(rate, ctx.subtract(t, seg_start))
        if bits > 0:
            segments.append(ContactSegment(bid, cid, station, sat,
                                           seg_start, t, bits))
            bundles_state[bid]["segments"].append(cid)
            bundles_state[bid]["remaining"] = ctx.subtract(
                bundles_state[bid]["remaining"], bits)
            busy_until[cid] = t
        return bid


    def _best_pending(contact):
        _cid, station, sat, t0, t1, rate = contact
        cands = []
        for bid in input_order:
            st = bundles_state[bid]
            if st["done"] or st["expired"] or st["remaining"] <= 0:
                continue
            if st["ready"] > now[0] or st["src"] != station:
                continue
            if any(a[0] == bid for a in active.values()):
                continue
            if st["dst"] != sat:
                continue
            cands.append(bid)
        if not cands:
            return None
        return min(cands, key=lambda b: (-bundles_state[b]["priority"],
                                         bundles_state[b]["deadline"]
                                         is None,
                                         bundles_state[b]["deadline"]
                                         or bundles_state[b]["ready"],
                                         bundles_state[b]["ready"], b))

    now = [Decimal(0)]

    event_times = sorted(
        {c[3] for c in parsed_c}
        | {bundles_state[b]["ready"] for b in input_order}
        | {bundles_state[b]["deadline"] for b in input_order
           if bundles_state[b]["deadline"] is not None})
    idx = 0
    guard = 0
    while idx < len(event_times) or active:
        guard += 1
        if guard > 1000000:
            raise _fail(ControlStatus.UNSUPPORTED,
                        "simulación preemptiva sin convergencia de eventos")
        if idx < len(event_times):
            now[0] = event_times[idx]
            idx += 1
        t = now[0]
        # 1) Cerrar segmentos que acaban en t (fin de contacto, deadline
        #    o transmisión completa calculada en el paso 5 anterior).
        for cid in list(active.keys()):
            bid, seg_start, rate, station, sat, t1 = active[cid]
            st = bundles_state[bid]
            seg_end = min(t1, st["deadline"] if st["deadline"] is not None
                          else t1)
            complete_at = ctx.add(seg_start,
                                  ctx.divide(st["remaining"], rate))
            if complete_at <= seg_end:
                seg_end = complete_at
            if seg_end <= t:
                _close_segment(cid, seg_end)
                if st["remaining"] == 0 and not st["done"]:
                    st["done"] = True
                    st["finish"] = seg_end
        # 2) Expirar bundles con deadline en t (los ya cerrados arriba
        #    con remaining>0 quedan expirados; los completos no).
        for bid in input_order:
            st = bundles_state[bid]
            if st["deadline"] is not None and st["deadline"] <= t \
                    and not st["done"] and not st["expired"] \
                    and st["remaining"] > 0:
                st["expired"] = True
        # 3) Preempción: bundle pendiente de mayor prioridad estricta
        #    en un contacto activo lo preempta.
        for cid in list(active.keys()):
            contact = next(c for c in parsed_c if c[0] == cid)
            cand = _best_pending(contact)
            if cand is not None and bundles_state[cand]["priority"] \
                    > bundles_state[active[cid][0]]["priority"]:
                _close_segment(cid, t)
        # 4) Asignar contactos libres en orden.
        for contact in parsed_c:
            cid, station, sat, t0, t1, rate = contact
            if cid in active or t < t0 or t >= t1:
                continue
            if any(a[3] == station or a[4] == sat for a in active.values()):
                continue
            cand = _best_pending(contact)
            if cand is not None:
                active[cid] = [cand, t, rate, station, sat, t1]
        # 5) Siguientes eventos estrictamente futuros.
        future = [et for et in event_times if et > t]
        for cid, (bid, seg_start, rate, station, sat, t1) in active.items():
            st = bundles_state[bid]
            complete_at = ctx.add(seg_start,
                                  ctx.divide(st["remaining"], rate))
            ends = [t1, complete_at]
            if st["deadline"] is not None:
                ends.append(st["deadline"])
            future.extend(e for e in ends if e > t)
        if not future:
            break
        event_times = sorted(set(event_times[idx:]) | set(future))
        idx = 0
    deliveries = []
    undelivered = []
    for bid in input_order:
        st = bundles_state[bid]
        if st["done"]:
            hops = []
            for cid in st["segments"]:
                if cid not in hops:
                    hops.append(cid)
            deliveries.append(DtnDelivery(bid, True, st["finish"],
                                          tuple(hops)))
        else:
            deliveries.append(DtnDelivery(bid, False, None, ()))
            undelivered.append(bid)
    busy = tuple((cid, busy_until[cid]) for cid in sorted(busy_until))
    return DtnPreemptiveResult(tuple(segments), tuple(deliveries),
                               tuple(undelivered), busy)

@dataclass(frozen=True)
class GuaranteedClassService:
    class_name: str
    served_bits: Decimal
    busy_s: Decimal
    achieved_rate_bps: Decimal
    guaranteed_rate_bps: Decimal


@dataclass(frozen=True)
class GuaranteedRateResult:
    completions: tuple
    class_stats: tuple
    makespan_s: Decimal
    overcommitted: bool


def dtn_guaranteed_rate_schedule(*, contacts: tuple, bundles: tuple,
                                 guaranteed_rates: tuple
                                 ) -> GuaranteedRateResult:
    """QoS con tasas garantizadas GPS fluido (AE-NET-001, capa 98):
    un solo cuello de botella directo (ventanas (id,t0,t1,tasa) no
    solapadas que serializan el enlace); cada clase tiene una tasa
    garantizada en bps como peso y, mientras varias clases están
    pendientes, el servicio se reparte proporcional a los pesos
    (generalized processor sharing fluido, trabajo-conservante: si la
    suma de pesos activos ≤ tasa, cada clase recibe al menos su
    garantizada; si la suma supera la tasa de la ventana hay
    sobrecompromiso y se marca `overcommitted`). Bundles
    (id, clase, bits, listo) con FIFO dentro de la clase; fuera de
    ventana el servidor está ocioso. Devuelve completions por bundle,
    servicio/tasa lograda por clase y makespan."""
    ctx = make_context()
    weights = {}
    for entry in guaranteed_rates:
        try:
            cname, rate_raw = entry
        except (TypeError, ValueError):
            raise _fail(ControlStatus.INVALID,
                        "tasa garantizada: tupla (clase, bps)")
        if not isinstance(cname, str) or not cname.strip() \
                or cname in weights:
            raise _fail(ControlStatus.INVALID, f"clase duplicada o sin nombre: {entry!r}")
        weights[cname] = _pos(rate_raw, f"tasa garantizada de {cname}")
    if not weights:
        raise _fail(ControlStatus.INVALID, "hace falta al menos una clase")
    parsed_c = []
    seen_c = set()
    for cid, t0, t1, rate in contacts:
        if not isinstance(cid, str) or not cid.strip() or cid in seen_c:
            raise _fail(ControlStatus.INVALID, f"contacto duplicado o sin id: {cid!r}")
        seen_c.add(cid)
        start_v = _dec(t0, "inicio de ventana")
        end_v = _dec(t1, "fin de ventana")
        if end_v <= start_v:
            raise _fail(ControlStatus.INVALID, "ventana con fin <= inicio")
        parsed_c.append((cid, start_v, end_v, _pos(rate, "tasa de ventana")))
    parsed_c.sort(key=lambda c: (c[1], c[0]))
    for prev, cur in zip(parsed_c, parsed_c[1:]):
        if cur[1] < prev[2]:
            raise _fail(ControlStatus.INVALID,
                        "ventanas solapadas en el cuello de botella único")
    state = {}
    input_order = []
    for bid, cls, bits, ready in bundles:
        if not isinstance(bid, str) or not bid.strip() or bid in state:
            raise _fail(ControlStatus.INVALID, f"bundle duplicado o sin id: {bid!r}")
        if cls not in weights:
            raise _fail(ControlStatus.INVALID, f"clase sin tasa garantizada: {cls!r}")
        state[bid] = {
            "cls": cls, "remaining": _nonneg(bits, "bits del bundle"),
            "ready": _nonneg(ready, "instante listo del bundle"),
            "finish": None}
        input_order.append(bid)
    for bid in input_order:
        if state[bid]["remaining"] == 0:
            state[bid]["finish"] = state[bid]["ready"]
    pending = {cls: [] for cls in weights}
    served = {cls: Decimal(0) for cls in weights}
    busy = {cls: Decimal(0) for cls in weights}
    t = min([c[1] for c in parsed_c]
            + [state[b]["ready"] for b in input_order] or [Decimal(0)])
    arrival_idx = sorted(input_order, key=lambda b: state[b]["ready"])
    arr_pos = 0
    overcommitted = False
    guard = 0
    while True:
        guard += 1
        if guard > 1000000:
            raise _fail(ControlStatus.UNSUPPORTED,
                        "simulación GPS sin convergencia de eventos")
        while arr_pos < len(arrival_idx) \
                and state[arrival_idx[arr_pos]]["ready"] <= t:
            pending[state[arrival_idx[arr_pos]]["cls"]].append(
                arrival_idx[arr_pos])
            arr_pos += 1
        for cls in list(pending):
            pending[cls] = [b for b in pending[cls]
                            if state[b]["remaining"] > 0]
        window = next((c for c in parsed_c if c[1] <= t < c[2]), None)
        active = [cls for cls, q in pending.items() if q]
        if window is None or not active:
            future = [c[1] for c in parsed_c if c[1] > t]
            if arr_pos < len(arrival_idx):
                future.append(state[arrival_idx[arr_pos]]["ready"])
            if not future:
                break
            t = min(future)
            continue
        _cid, t0, t1, rate = window
        total_w = sum((weights[cls] for cls in active), Decimal(0))
        if total_w > rate:
            overcommitted = True
        alloc = {cls: ctx.divide(ctx.multiply(rate, weights[cls]), total_w)
                 for cls in active}
        # siguiente evento: fin de ventana, próxima llegada o fin del
        # bundle cabeza de cada clase activa
        candidates = [t1]
        if arr_pos < len(arrival_idx):
            candidates.append(state[arrival_idx[arr_pos]]["ready"])
        for cls in active:
            head = pending[cls][0]
            candidates.append(ctx.add(
                t, ctx.divide(state[head]["remaining"], alloc[cls])))
        nxt = min(c for c in candidates if c > t)
        dt = ctx.subtract(nxt, t)
        for cls in active:
            bits = ctx.multiply(alloc[cls], dt)
            served[cls] = ctx.add(served[cls], bits)
            busy[cls] = ctx.add(busy[cls], dt)
            remaining_bits = bits
            while remaining_bits > 0 and pending[cls]:
                head = pending[cls][0]
                take = min(state[head]["remaining"], remaining_bits)
                state[head]["remaining"] = ctx.subtract(
                    state[head]["remaining"], take)
                remaining_bits = ctx.subtract(remaining_bits, take)
                if state[head]["remaining"] == 0:
                    state[head]["finish"] = nxt
                    pending[cls].pop(0)
        t = nxt
        if all(state[b]["finish"] is not None for b in input_order):
            break
    completions = tuple((bid, state[bid]["finish"]) for bid in input_order)
    finishes = [state[b]["finish"] for b in input_order
                if state[b]["finish"] is not None]
    makespan = max(finishes) if finishes else Decimal(0)
    stats = []
    for cls in sorted(weights):
        achieved = ctx.divide(served[cls], busy[cls]) if busy[cls] > 0 \
            else Decimal(0)
        stats.append(GuaranteedClassService(cls, served[cls], busy[cls],
                                            achieved, weights[cls]))
    return GuaranteedRateResult(completions, tuple(stats), makespan,
                                overcommitted)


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

# --- Monte Carlo de misión sobre la ops-sim y expediente replayable (Oleada 5) ---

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

# --- Ascenso vertical con arrastre: Max-Q y cargas (float declarado) ------------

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
                       max_duration_s: object = 3600) -> LaunchAscentResult:
    """Ascenso vertical 1-GDL con empuje constante hasta consumir el
    propelente (ṁ constante), arrastre D = ½ρ(h)v|v|·CdA con atmósfera
    exponencial ρ = ρ₀·exp(−h/H) como datos, gravedad μ/(R+h)² y costa
    tras el burnout hasta el apogeo. Reporta velocidad/altitud al burnout,
    apogeo, Max-Q (con refinado parabólico del muestreo), Mach máximo
    (atmósfera isoterma como dato) y carga axial máxima en el quemado.
    RK4 de paso fijo en float; sin viento ni giro (eso es AS-25/gravity-turn,
    modelo aparte)."""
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
    if min(m0, thrust, mdot, step, rho0, scale_h, r_earth, mu, temp,
           gamma, r_gas, max_dur) <= 0 or prop < 0 or h0 < 0 or cd_a < 0:
        raise _fail(ControlStatus.INVALID, "parámetros de ascenso no válidos")
    if prop > m0:
        raise _fail(ControlStatus.INVALID, "propelente mayor que la masa inicial")
    burn_time = prop / mdot if prop > 0 else 0.0
    g0_surface = mu / (r_earth + h0) ** 2
    if thrust <= m0 * g0_surface:
        return LaunchAscentResult(False, burn_time, 0.0, h0, h0, 0.0, 0.0, 0.0,
                                  h0, 0.0, thrust / (m0 * 9.80665), 0)
    sound = math.sqrt(gamma * r_gas * temp)

    def deriv(state, t):
        h, v, m = state
        rho = rho0 * math.exp(-h / scale_h)
        drag = 0.5 * rho * v * abs(v) * cd_a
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
        rho_now = rho0 * math.exp(-h_now / scale_h)
        q_now = 0.5 * rho_now * v_now * v_now
        drag_now = 0.5 * rho_now * v_now * abs(v_now) * cd_a
        thrust_now = thrust if t <= burn_time else 0.0
        load_now = (thrust_now - drag_now) / (m_now * 9.80665)
        samples.append((t, h_now, v_now, q_now, abs(v_now) / sound, load_now))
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
                              max_mach, max_load, steps)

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
                              cd_area_sigma_rel: object = 0.05
                              ) -> LaunchAscentMonteCarloResult:
    """Dispersión Monte Carlo del ascenso vertical (AE-LCH-002, capa 74):
    reutiliza `launch_ascent_maxq` muestreando factores gaussianos
    multiplicativos (media 1, sigmas relativas como datos) sobre empuje,
    ρ0 y Cd·A con semilla fija; el gasto másico queda nominal (declarado:
    el tiempo de quemado no se dispersa aquí) y no hay viento ni guiado
    (AE-LCH-001). Con sigmas 0 cada muestra es idéntica al determinista.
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
                max_duration_s=_f(max_duration_s, "duración máxima"))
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
        r = launch_ascent_maxq(**kw)
        liftoffs += 1 if r.liftoff else 0
        samples.append((f_t, f_r, f_c, r.apogee_m, r.max_q_pa,
                        r.burnout_speed_m_s, r.max_axial_load_g,
                        r.max_mach, r.liftoff))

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