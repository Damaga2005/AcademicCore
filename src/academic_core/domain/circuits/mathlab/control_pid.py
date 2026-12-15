# SPDX-License-Identifier: MIT
"""Control pid discreto, en el bloque escindido de ``robotica_control.py`` (§17).

Spec: MATH_LAB §17, robótica y control discreto (`docs/labs/MATH_LAB.md`).
Procedencia: escisión por tema de ``robotica_control.py``; el código se mueve sin cambios.

Incluye: Definiciones públicas: AccionPID, pid_discreto.
"""

from __future__ import annotations

from dataclasses import dataclass

from academic_core.domain.circuits.mathlab import verify as V
from academic_core.domain.circuits.mathlab.robotica_control_base import _error
from academic_core.domain.circuits.mathlab.trace import Trace


@dataclass(frozen=True)
class AccionPID:
    u: float
    proporcional: float
    integral: float
    derivativo: float
    historial_u: list[float]
    saturado: bool
    traza: Trace
    sello: V.Seal

    def resumen(self) -> str:
        return (
            f"Control PID Discreto:\n"
            f"  Acción de Control u[k] = {self.u:.4f}" + (" (SATURADO)" if self.saturado else "") + "\n"
            f"  Desglose: P={self.proporcional:.4f}, I={self.integral:.4f}, D={self.derivativo:.4f}"
        )


def pid_discreto(error_historial: list[float], kp: float, ki: float, kd: float,
                 ts: float = 0.01, metodo: str = "tustin",
                 u_min: float | None = None, u_max: float | None = None,
                 trace: Trace | None = None) -> AccionPID:
    """Calcula la acción de control PID discreta aplicando integración y derivación numérica."""
    trace = trace if trace is not None else Trace()
    if not error_historial:
        raise _error("BAD_INPUT", "el historial de errores no puede estar vacío")
    if ts <= 0:
        raise _error("BAD_INPUT", f"el periodo de muestreo Ts debe ser > 0, recibido {ts}")

    met = metodo.lower()
    trace.metodo("pid.discreto", "control PID discretizado",
                 why="acción lineal ponderada con integración y derivación numérica")
    trace.regla("pid.formula", f"u[k] = Kp·e[k] + Ki·∫e dt + Kd·de/dt (método={met}, Ts={ts})")

    e_actual = error_historial[-1]
    e_prev = error_historial[-2] if len(error_historial) > 1 else e_actual

    # 1. Proporcional
    p_val = kp * e_actual

    # 2. Integral acumulado
    i_acum = 0.0
    for idx in range(len(error_historial)):
        if met in ("tustin", "trapezoidal"):
            if idx == 0:
                i_acum += 0.5 * error_historial[idx] * ts
            else:
                i_acum += 0.5 * (error_historial[idx] + error_historial[idx - 1]) * ts
        elif met in ("euler_adelante", "forward"):
            if idx > 0:
                i_acum += error_historial[idx - 1] * ts
        else:  # euler_atras / backward
            i_acum += error_historial[idx] * ts
    i_val = ki * i_acum

    # 3. Derivativo
    d_val = kd * (e_actual - e_prev) / ts

    u_raw = p_val + i_val + d_val
    u_clamped = u_raw
    saturado = False

    if u_max is not None and u_clamped > u_max:
        u_clamped = u_max
        saturado = True
    if u_min is not None and u_clamped < u_min:
        u_clamped = u_min
        saturado = True

    trace.regla("pid.accion", f"u = {u_clamped:.4f} (P={p_val:.4f}, I={i_val:.4f}, D={d_val:.4f})")

    # Verificación algebraica: P + I + D == u_raw
    verificado = abs((p_val + i_val + d_val) - u_raw) < 1e-9
    sello = V.Seal(
        V.VERIFIED if verificado else V.DISCREPANT,
        "consistencia algebraica de la suma lineal de componentes P, I, D",
        f"Kp={kp}, Ki={ki}, Kd={kd}"
    )

    return AccionPID(u_clamped, p_val, i_val, d_val, [u_clamped], saturado, trace, sello)
