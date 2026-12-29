# SPDX-License-Identifier: MIT
"""Conversores universales SI, comprobaciones físicas fail-closed y auditoría Regla 11 (Mejoras 81-90)."""

from __future__ import annotations

import math
from dataclasses import dataclass

from academic_core.application.exam_solver import ExamSolution

_C0 = 299_792_458.0

_SI_PREFIXES: dict[str, float] = {
    "f": 1e-15, "p": 1e-12, "n": 1e-9, "u": 1e-6, "µ": 1e-6, "μ": 1e-6,
    "m": 1e-3, "c": 1e-2, "": 1.0, "k": 1e3, "M": 1e6, "G": 1e9, "T": 1e12,
}


def convert_si_prefix(value: float, from_prefix: str, to_prefix: str = "") -> float:
    """Mejora 81: convierte entre cualquier par de prefijos SI (f..T)."""
    if from_prefix not in _SI_PREFIXES or to_prefix not in _SI_PREFIXES:
        raise ValueError(f"Prefijo SI desconocido: {from_prefix!r} -> {to_prefix!r}")
    return value * (_SI_PREFIXES[from_prefix] / _SI_PREFIXES[to_prefix])


def convert_angle(value: float, from_unit: str, to_unit: str) -> float:
    """Mejora 82: convierte ángulos entre 'deg', 'rad' y 'grad'."""
    to_rad = {"deg": math.pi / 180.0, "°": math.pi / 180.0, "rad": 1.0, "grad": math.pi / 200.0}
    if from_unit not in to_rad or to_unit not in to_rad:
        raise ValueError(f"Unidad angular desconocida: {from_unit} -> {to_unit}")
    return value * to_rad[from_unit] / to_rad[to_unit]


def convert_temperature(value: float, from_unit: str, to_unit: str) -> float:
    """Mejora 83: convierte temperaturas entre 'C', 'K' y 'F' (fail-closed bajo 0 K)."""
    u1, u2 = from_unit.upper().lstrip("°"), to_unit.upper().lstrip("°")
    if u1 == "C":
        k = value + 273.15
    elif u1 == "K":
        k = value
    elif u1 == "F":
        k = (value - 32.0) * 5.0 / 9.0 + 273.15
    else:
        raise ValueError(f"Unidad de temperatura desconocida: {from_unit}")
    if k < 0.0:
        raise ValueError(f"Temperatura físicamente imposible: {k:.2f} K < 0 K")
    if u2 == "K":
        return k
    if u2 == "C":
        return k - 273.15
    if u2 == "F":
        return (k - 273.15) * 9.0 / 5.0 + 32.0
    raise ValueError(f"Unidad de temperatura desconocida: {to_unit}")


def convert_pressure(value: float, from_unit: str, to_unit: str) -> float:
    """Mejora 84: convierte presiones entre Pa, bar, atm, psi y mmHg."""
    to_pa = {"pa": 1.0, "kpa": 1e3, "bar": 1e5, "atm": 101325.0, "psi": 6894.757293, "mmhg": 133.322368}
    u1, u2 = from_unit.lower(), to_unit.lower()
    if u1 not in to_pa or u2 not in to_pa:
        raise ValueError(f"Unidad de presión desconocida: {from_unit} -> {to_unit}")
    return value * to_pa[u1] / to_pa[u2]


def convert_energy(value: float, from_unit: str, to_unit: str) -> float:
    """Mejora 85: convierte energías entre J, eV, Wh, kWh y cal."""
    to_j = {"j": 1.0, "kj": 1e3, "ev": 1.602176634e-19, "wh": 3600.0, "kwh": 3.6e6, "cal": 4.184}
    u1, u2 = from_unit.lower(), to_unit.lower()
    if u1 not in to_j or u2 not in to_j:
        raise ValueError(f"Unidad de energía desconocida: {from_unit} -> {to_unit}")
    return value * to_j[u1] / to_j[u2]


def convert_frequency(value: float, from_unit: str, to_unit: str) -> float:
    """Mejora 86: convierte entre Hz, rad/s y rpm."""
    to_hz = {"hz": 1.0, "rad/s": 1.0 / (2.0 * math.pi), "rpm": 1.0 / 60.0}
    u1, u2 = from_unit.lower(), to_unit.lower()
    if u1 not in to_hz or u2 not in to_hz:
        raise ValueError(f"Unidad de frecuencia desconocida: {from_unit} -> {to_unit}")
    return value * to_hz[u1] / to_hz[u2]


def convert_power_level(value: float, from_unit: str, to_unit: str) -> float:
    """Mejora 87: convierte entre W, mW, dBm y dBW."""
    u1, u2 = from_unit.lower(), to_unit.lower()
    if u1 == "w":
        w = value
    elif u1 == "mw":
        w = value / 1000.0
    elif u1 == "dbw":
        w = 10.0 ** (value / 10.0)
    elif u1 == "dbm":
        w = 10.0 ** ((value - 30.0) / 10.0)
    else:
        raise ValueError(f"Unidad de potencia desconocida: {from_unit}")
    if u2 == "w":
        return w
    if u2 == "mw":
        return w * 1000.0
    if w <= 0.0:
        raise ValueError("No se puede pasar potencia <= 0 a escala logarítmica dB.")
    if u2 == "dbw":
        return 10.0 * math.log10(w)
    if u2 == "dbm":
        return 10.0 * math.log10(w * 1000.0)
    raise ValueError(f"Unidad de potencia desconocida: {to_unit}")


def check_physical_bounds(sol: ExamSolution) -> tuple[bool, tuple[str, ...]]:
    """Mejora 88: comprueba plausibilidad física fail-closed de todas las magnitudes resueltas."""
    alerts: list[str] = []
    for p in sol.parts:
        if not p.solved:
            continue
        for q in p.values:
            if not isinstance(q.value, (int, float)):
                continue
            v = float(q.value)
            if math.isnan(v) or math.isinf(v):
                alerts.append(f"{q.label}: valor no finito ({v}).")
                continue
            k = q.key.lower()
            u = q.unit.lower()
            if u == "m/s" and abs(v) > _C0 * 1.0001:
                alerts.append(f"{q.label} = {v:.3g} m/s supera la velocidad de la luz c.")
            if u == "k" and v < 0.0:
                alerts.append(f"{q.label} = {v:.3g} K < 0 K.")
            if k in ("p_b", "p_a_b", "p_x_k", "p_pois_k", "p_norm_le", "p_exp_gt") and not (0.0 <= v <= 1.0 + 1e-9):
                alerts.append(f"{q.label} = {v:.4g} fuera de [0, 1].")
            if k == "gamma_l" and abs(v) > 1.0 + 1e-9:
                alerts.append(f"|Γ_L| = {abs(v):.4g} > 1 en carga pasiva.")
            if k == "roe" and v < 1.0 - 1e-9:
                alerts.append(f"ROE = {v:.4g} < 1.")
            if k in ("eta_carnot", "eta") and not (0.0 <= v <= 1.0 + 1e-9):
                alerts.append(f"Rendimiento {q.label} = {v:.4g} fuera de [0, 1].")
    return (len(alerts) == 0), tuple(alerts)


def check_conservation(p_in: float, p_out: float, p_loss: float = 0.0, rel_tol: float = 1e-3) -> tuple[bool, float]:
    """Mejora 89: verifica conservación de potencia/energía |P_in - (P_out + P_loss)| / |P_in| <= tol."""
    if p_in == 0:
        err = abs(p_out + p_loss)
        return err <= rel_tol, err
    rel_err = abs(p_in - (p_out + p_loss)) / abs(p_in)
    return rel_err <= rel_tol, rel_err


@dataclass(frozen=True)
class AuditReport:
    domain: str
    solved_count: int
    total_count: int
    pre_steps_count: int
    verified_quantities: int
    physically_plausible: bool
    alerts: tuple[str, ...]


def audit_solution_report(sol: ExamSolution) -> AuditReport:
    """Mejora 90: genera un informe trazable de auditoría (Regla 11) sobre una resolución."""
    ok_phys, alerts = check_physical_bounds(sol)
    pre_n = sum(1 for p in sol.parts for st in p.steps if st.source == "cálculo previo")
    qty_n = sum(len(p.values) for p in sol.parts if p.solved)
    return AuditReport(
        domain=sol.domain,
        solved_count=sol.solved_count,
        total_count=len(sol.parts),
        pre_steps_count=pre_n,
        verified_quantities=qty_n,
        physically_plausible=ok_phys,
        alerts=alerts,
    )


__all__ = [
    "AuditReport",
    "audit_solution_report",
    "check_conservation",
    "check_physical_bounds",
    "convert_angle",
    "convert_energy",
    "convert_frequency",
    "convert_power_level",
    "convert_pressure",
    "convert_si_prefix",
    "convert_temperature",
]
