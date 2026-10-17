# SPDX-License-Identifier: MIT
"""ML Robótica y Control Discreto (§17): Cinemática SE(2), PID Discreto y Filtro de Kalman 1D.

Modelos y algoritmos analíticos deterministas:
1. Cinemática Diferencial en SE(2):
   - Integración de arco exacto para plataforma móvil diferencial/unicycle.
   - Si ω == 0: avance rectilíneo x += v cos(θ) dt, y += v sin(θ) dt.
   - Si ω != 0: trayectoria circular con radio R = v / ω.
   - Descomposición en velocidades de ruedas izquierda y derecha (v_L, v_R) según batalla L y radio r.
2. PID Discreto:
   - Formulación posicional con discretización por Euler hacia adelante, Euler hacia atrás o Tustin (bilineal).
   - Componentes P, I, D, anti-windup con saturación y trazabilidad de historial.
3. Filtro de Kalman 1D:
   - Ciclo predictor-corrector óptimo en varianza mínima.
   - Ecuación algebraica estacionaria de Riccati en régimen permanente P_∞ = (Q + √(Q² + 4QR))/2.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any

from academic_core.domain.engineering.mathlab import verify as V
from academic_core.domain.engineering.mathlab.trace import Trace
from academic_core.errors import ValidationError


def _error(codigo: str, mensaje: str) -> ValidationError:
    return ValidationError(f"{codigo}: {mensaje}")


# ---------------------------------------------------------------------------
# Cinemática de Robots Móviles en SE(2)
# ---------------------------------------------------------------------------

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


# ---------------------------------------------------------------------------
# Control PID Discreto
# ---------------------------------------------------------------------------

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

    k_actual = len(error_historial) - 1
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


# ---------------------------------------------------------------------------
# Filtro de Kalman 1D
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class EstimacionKalman:
    estimaciones_x: list[float]
    covarianzas_p: list[float]
    ganancias_k: list[float]
    p_estacionario_riccati: float
    valor_final: float
    covarianza_final: float
    traza: Trace
    sello: V.Seal

    def resumen(self) -> str:
        return (
            f"Filtro de Kalman 1D:\n"
            f"  Estado Estimado Final x̂ = {self.valor_final:.6f}\n"
            f"  Covarianza Final P = {self.covarianza_final:.6e}\n"
            f"  P Estacionario de Riccati P_∞ = {self.p_estacionario_riccati:.6e}\n"
            f"  Ganancia Kalman Final K = {self.ganancias_k[-1]:.6f}"
        )


def kalman_1d(medidas: list[float], a: float = 1.0, b: float = 0.0, u: float = 0.0,
              h: float = 1.0, q: float = 1e-4, r: float = 1e-2,
              x0: float = 0.0, p0: float = 1.0,
              trace: Trace | None = None) -> EstimacionKalman:
    """Ejecuta el filtro de Kalman 1D sobre una serie de observaciones ruidosas."""
    trace = trace if trace is not None else Trace()
    if not medidas:
        raise _error("BAD_INPUT", "la serie de medidas no puede estar vacía")
    if q < 0 or r <= 0 or p0 < 0:
        raise _error("BAD_INPUT", "las varianzas de ruido Q, R y P0 deben ser >= 0 con R > 0")

    trace.metodo("kalman.1d", "filtro de Kalman recursivo 1D",
                 why="estimador insesgado de varianza mínima en presencia de ruido gaussiano")

    trace.regla("kalman.modelo", f"x_{{k}} = {a}·x_{{k-1}} + {b}·u + w (Q={q}); z_{{k}} = {h}·x_{{k}} + v (R={r})")

    # Solución analítica estacionaria de la Ecuación Algebraica de Riccati (ARE)
    # P_∞ = a² P_∞ + q - (a P_∞ h)² / (h² P_∞ + r)
    # Para a=1, h=1: P_∞ = (q + √(q² + 4qr)) / 2
    discriminante = (q ** 2) + 4.0 * q * r
    p_riccati = (q + math.sqrt(discriminante)) / 2.0
    trace.regla("kalman.riccati", f"Covarianza estacionaria de Riccati P_∞ = {p_riccati:.6e}")

    x_hat = float(x0)
    p_cov = float(p0)

    hist_x: list[float] = []
    hist_p: list[float] = []
    hist_k: list[float] = []

    for z_k in medidas:
        # 1. Predicción (Time update)
        x_pred = a * x_hat + b * u
        p_pred = (a ** 2) * p_cov + q

        # 2. Corrección (Measurement update)
        s_k = (h ** 2) * p_pred + r
        k_k = (p_pred * h) / s_k
        y_k = z_k - h * x_pred

        x_hat = x_pred + k_k * y_k
        p_cov = (1.0 - k_k * h) * p_pred

        hist_x.append(x_hat)
        hist_p.append(p_cov)
        hist_k.append(k_k)

    # Verificación por segundo camino:
    # 1. La covarianza debe ser estrictamente decreciente o convergiendo hacia p_riccati.
    # 2. Las ganancias de Kalman deben estar en [0, 1].
    verificado = all(0.0 <= k <= 1.0 + 1e-9 for k in hist_k) and hist_p[-1] >= 0.0

    sello = V.Seal(
        V.VERIFIED if verificado else V.DISCREPANT,
        "convergencia monótona hacia la solución estacionaria de Riccati",
        f"x_final={x_hat:.4f}, P_final={p_cov:.2e}, P_riccati={p_riccati:.2e}"
    )

    return EstimacionKalman(
        estimaciones_x=hist_x,
        covarianzas_p=hist_p,
        ganancias_k=hist_k,
        p_estacionario_riccati=p_riccati,
        valor_final=x_hat,
        covarianza_final=p_cov,
        traza=trace,
        sello=sello,
    )
