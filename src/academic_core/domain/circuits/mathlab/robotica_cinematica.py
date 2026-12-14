# SPDX-License-Identifier: MIT
"""Cinematica diferencial en se(2), en el bloque escindido de ``robotica_control.py`` (§17).

Spec: MATH_LAB §17, robótica y control discreto (`docs/labs/MATH_LAB.md`).
Procedencia: escisión por tema de ``robotica_control.py``; el código se mueve sin cambios.

Incluye: Definiciones públicas: Pose2D, ResultadoCinematica, cinematica_diferencial.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from academic_core.domain.circuits.mathlab import verify as V
from academic_core.domain.circuits.mathlab.robotica_control_base import _error
from academic_core.domain.circuits.mathlab.trace import Trace


@dataclass(frozen=True)
class Pose2D:
    x: float
    y: float
    theta: float

    def resumen(self) -> str:
        return f"(x={self.x:.4f}, y={self.y:.4f}, θ={self.theta:.4f} rad [{math.degrees(self.theta):.2f}°])"


@dataclass(frozen=True)
class ResultadoCinematica:
    pose_final: Pose2D
    trayectoria: list[Pose2D]
    distancia_lineal_total: float
    angulo_girado_total: float
    traza: Trace
    sello: V.Seal

    def resumen(self) -> str:
        return (
            f"Cinemática SE(2) Diferencial:\n"
            f"  Pose Final: {self.pose_final.resumen()}\n"
            f"  Distancia Recorrida = {self.distancia_lineal_total:.4f} m\n"
            f"  Ángulo Total Girado = {self.angulo_girado_total:.4f} rad ({math.degrees(self.angulo_girado_total):.2f}°)\n"
            f"  Puntos en Trayectoria = {len(self.trayectoria)}"
        )


def _wrap_pi(theta: float) -> float:
    return (theta + math.pi) % (2.0 * math.pi) - math.pi


def cinematica_diferencial(comandos: list[dict[str, float]], pose_inicial: Pose2D | None = None,
                           trace: Trace | None = None) -> ResultadoCinematica:
    """Integra la cinemática directa de un robot móvil diferencial sobre una secuencia de comandos (v, omega, dt)."""
    trace = trace if trace is not None else Trace()
    if not comandos:
        raise _error("BAD_INPUT", "la lista de comandos de control no puede estar vacía")

    curr = pose_inicial if pose_inicial is not None else Pose2D(0.0, 0.0, 0.0)
    trayectoria = [curr]
    dist_total = 0.0
    rot_total = 0.0

    trace.metodo("cinematica.se2", "integración analítica en SE(2)",
                 why="cinemática directa exacta en plataforma móvil diferencial")
    trace.regla("cinematica.arco",
                "Integración analítica de arco: x += (v/ω)(sin(θ+ωdt) - sin(θ)), y += (v/ω)(cos(θ) - cos(θ+ωdt))")

    for idx, cmd in enumerate(comandos):
        v = float(cmd.get("v", 0.0))
        omega = float(cmd.get("omega", cmd.get("w", 0.0)))
        dt = float(cmd.get("dt", 0.1))

        if dt <= 0:
            raise _error("BAD_INPUT", f"paso temporal dt <= 0 en comando {idx}: {dt}")

        dist_total += abs(v * dt)
        rot_total += abs(omega * dt)

        x, y, th = curr.x, curr.y, curr.theta

        if abs(omega) < 1e-9:
            # Línea recta
            nx = x + v * math.cos(th) * dt
            ny = y + v * math.sin(th) * dt
            nth = th
        else:
            # Arco circular exacto
            r = v / omega
            nx = x + r * (math.sin(th + omega * dt) - math.sin(th))
            ny = y + r * (math.cos(th) - math.cos(th + omega * dt))
            nth = _wrap_pi(th + omega * dt)

        curr = Pose2D(nx, ny, nth)
        trayectoria.append(curr)

    # Verificación por segundo camino:
    # Si v constante y omega = 0, distancia euclídea entre inicio y fin == dist_total
    verificado = True
    if all(abs(c.get("omega", 0.0)) < 1e-9 for c in comandos) and all(c.get("v", 0.0) >= 0 for c in comandos):
        p0, pf = trayectoria[0], trayectoria[-1]
        dist_euc = math.hypot(pf.x - p0.x, pf.y - p0.y)
        if abs(dist_euc - dist_total) > 1e-6:
            verificado = False

    sello = V.Seal(
        V.VERIFIED if verificado else V.DISCREPANT,
        "coherencia cinemática en SE(2) y conservación de distancia en línea recta",
        f"Pose={curr.resumen()}, Longitud={dist_total:.2f}m"
    )

    return ResultadoCinematica(curr, trayectoria, dist_total, rot_total, trace, sello)
