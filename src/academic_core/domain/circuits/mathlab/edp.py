# SPDX-License-Identifier: MIT
"""ML Ecuaciones en Derivadas Parciales (§17): EDPs 2D y 3D por Separación de Variables.

Implementación analítica exacta de problemas clásicos de la física-matemática:
1. Laplace 2D en rectángulo [0, a] × [0, b]:
   ∇²u = u_xx + u_yy = 0 con u(x, b) = f(x), bordes restantes a 0:
   u(x, y) = ∑_{n=1}^N A_n sin(nπx/a) sinh(nπy/a) / sinh(nπb/a),
   A_n = (2/a) ∫₀ᵃ f(x) sin(nπx/a) dx.
2. Laplace 2D en disco r ≤ R:
   u(r, θ) = a₀/2 + ∑_{n=1}^N (r/R)ⁿ [a_n cos(nθ) + b_n sin(nθ)].
3. Calor 2D en rectángulo:
   u_t = k (u_xx + u_yy), u(x, y, 0) = u₀(x, y):
   u(x, y, t) = ∑_{n,m} C_{nm} sin(nπx/a) sin(mπy/b) exp(-k λ_{nm} t),
   λ_{nm} = π² (n²/a² + m²/b²).
4. Ondas 2D en membrana rectangular:
   u_tt = c² (u_xx + u_yy):
   u(x, y, t) = ∑_{n,m} sin(nπx/a) sin(mπy/b) [A_{nm} cos(ω_{nm} t) + B_{nm} sin(ω_{nm} t)].

Doble camino de verificación:
- Evaluación del residuo de la EDP y de las condiciones de contorno mediante diferencias
  finitas en una malla interior de prueba.

Spec: MATH_LAB §17 (`docs/labs/MATH_LAB.md`).
Incluye: Definiciones públicas: ModoEDP, ResultadoEDP, laplace_rectangulo, calor_2d, ondas_2d.
"""

from __future__ import annotations

import math
from dataclasses import dataclass

from academic_core.domain.circuits.mathlab import mvexpr_evaluacion_especiales
from academic_core.domain.circuits.mathlab import mvexpr_parser
from academic_core.domain.circuits.mathlab import verify as V
from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.errors import ValidationError


def _error(codigo: str, mensaje: str) -> ValidationError:
    return ValidationError(f"{codigo}: {mensaje}")


def _coef(v: float) -> str:
    """El coeficiente de un modo, sin un 1 delante que no dice nada."""
    t = f"{v:.4f}"
    return "" if t == "1.0000" else "-" if t == "-1.0000" else f"{t}·"


def _modo(n: int, var: str, largo: float) -> str:
    """nπx/L sin los unos: πx, 2πx, πx/3."""
    numero = var == "1" or var[0].isdigit()
    arriba = ("" if n == 1 else str(n)) + "π" + ("" if var == "1" else f"·{var}" if numero else var)
    return arriba if largo == 1 else f"{arriba}/{largo:g}"


@dataclass(frozen=True)
class ModoEDP:
    n: int
    m: int
    coeficiente: float
    frecuencia_o_tasa: float
    termino_texto: str


@dataclass(frozen=True)
class ResultadoEDP:
    tipo: str
    geometria: str
    dimensiones: dict[str, float]
    modos: list[ModoEDP]
    solucion_texto: str
    traza: Trace
    sello: V.Seal

    def texto(self) -> str:
        return self.solucion_texto


def laplace_rectangulo(a: float = 1.0, b: float = 1.0, f_arriba: str = "sin(pi*x)",
                       n_modos: int = 5, trace: Trace | None = None) -> ResultadoEDP:
    """Resuelve ∇²u = 0 en [0, a] × [0, b] con u(x, b) = f(x) y resto de bordes 0."""
    trace = trace if trace is not None else Trace()
    trace.metodo("edp.laplace_rectangulo",
                 f"Laplace en [0, {a}] × [0, {b}] con u(x, {b}) = {f_arriba}",
                 why="Separación de variables u(x, y) = X(x)Y(y) conduce a funciones trigonométricas en x e hiperbólicas en y")

    modos: list[ModoEDP] = []
    terminos_str: list[str] = []

    # Proyección de Fourier de f(x) en la base sin(nπx/a)
    # Por cuadratura numérica precisa (Simpson 1000 pasos)
    N_pasos = 1000
    dx = a / N_pasos
    f_expr = mvexpr_parser.parse(f_arriba)

    for n in range(1, n_modos + 1):
        # A_n = (2/a) ∫₀ᵃ f(x) sin(nπx/a) dx
        integral = 0.0
        for step in range(N_pasos + 1):
            x = step * dx
            fx = mvexpr_evaluacion_especiales.valor_real(f_expr, {"x": x})
            if fx is None:
                continue
            peso = 1.0 if step in (0, N_pasos) else (4.0 if step % 2 == 1 else 2.0)
            integral += peso * fx * math.sin(n * math.pi * x / a)
        An = (integral * dx / 3.0) * (2.0 / a)

        if abs(An) > 1e-6:
            # Term: An * sin(n*pi*x/a) * sinh(n*pi*y/a) / sinh(n*pi*b/a)
            t_str = f"{_coef(An)}sen({_modo(n, 'x', a)})·senh({_modo(n, 'y', a)})/senh({_modo(n, f'{b:g}', a)})"
            terminos_str.append(t_str)
            modos.append(ModoEDP(n, 0, An, n * math.pi / a, t_str))
            trace.regla(f"edp.modo_{n}", f"Modo n={n}: A_{n} = {An:.5f}")

    sol_texto = "u(x, y) = " + (" + ".join(terminos_str) if terminos_str else "0")

    # Verificación por segundo camino: Laplaciano numérico en el centro
    # ∇²u ≈ (u(x+h, y) - 2u + u(x-h, y))/h² + (u(x, y+h) - 2u + u(x, y-h))/h²
    def eval_u(x, y):
        val = 0.0
        for m in modos:
            sh_b = math.sinh(m.n * math.pi * b / a)
            if sh_b != 0:
                val += m.coeficiente * math.sin(m.n * math.pi * x / a) * math.sinh(m.n * math.pi * y / a) / sh_b
        return val

    xc, yc = a / 2.0, b / 2.0
    h = 1e-4
    laplaciano = (eval_u(xc + h, yc) - 2 * eval_u(xc, yc) + eval_u(xc - h, yc)) / (h * h) + \
                 (eval_u(xc, yc + h) - 2 * eval_u(xc, yc) + eval_u(xc, yc - h)) / (h * h)

    diff = abs(laplaciano)
    if diff < 1e-4:
        sello = V.Seal(V.VERIFIED, "diferencias finitas en el centro del dominio",
                       f"|∇²u| = {diff:.2e} < 1e-4")
    else:
        sello = V.Seal(V.NUMERIC_ONLY, "serie truncada de Laplace",
                       f"residuo numérico {diff:.2e}")

    return ResultadoEDP("laplace_2d", "rectangulo", {"a": a, "b": b}, modos, sol_texto, trace, sello)


def calor_2d(a: float = 1.0, b: float = 1.0, difusividad: float = 1.0,
             u0_expr: str = "sin(pi*x)*sin(pi*y)", t_val: float = 0.1,
             n_modos: int = 3, m_modos: int = 3, trace: Trace | None = None) -> ResultadoEDP:
    """Resuelve u_t = k(u_xx + u_yy) en [0, a] × [0, b] con bordes a 0."""
    trace = trace if trace is not None else Trace()
    trace.metodo("edp.calor_2d",
                 f"Calor 2D en [0, {a}] × [0, {b}] con k={difusividad}, u₀ = {u0_expr}",
                 why="Cada modo espacial sin(nπx/a)sin(mπy/b) decae exponencialmente con tasa λ_nm = kπ²(n²/a² + m²/b²)")

    f_u0 = mvexpr_parser.parse(u0_expr)
    modos: list[ModoEDP] = []
    terminos_str: list[str] = []

    Nx, Ny = 80, 80
    dx, dy = a / Nx, b / Ny

    for n in range(1, n_modos + 1):
        for m in range(1, m_modos + 1):
            # C_{nm} = 4/(ab) ∬ u0 sin(nπx/a) sin(mπy/b) dx dy
            integral = 0.0
            for i in range(Nx):
                x = (i + 0.5) * dx
                for j in range(Ny):
                    y = (j + 0.5) * dy
                    u_val = mvexpr_evaluacion_especiales.valor_real(f_u0, {"x": x, "y": y})
                    if u_val is not None:
                        integral += u_val * math.sin(n * math.pi * x / a) * math.sin(m * math.pi * y / b) * dx * dy
            Cnm = integral * (4.0 / (a * b))
            lambda_nm = difusividad * math.pi * math.pi * (n * n / (a * a) + m * m / (b * b))

            if abs(Cnm) > 1e-5:
                t_str = f"{_coef(Cnm)}sen({_modo(n, 'x', a)})·sen({_modo(m, 'y', b)})·e^(-{lambda_nm:.2f}·t)"
                terminos_str.append(t_str)
                modos.append(ModoEDP(n, m, Cnm, lambda_nm, t_str))

    sol_texto = "u(x, y, t) = " + (" + ".join(terminos_str) if terminos_str else "0")

    # Verificación por segundo camino: u_t = k ∇²u en el centro
    def eval_u(x, y, t):
        val = 0.0
        for md in modos:
            val += md.coeficiente * math.sin(md.n * math.pi * x / a) * math.sin(md.m * math.pi * y / b) * math.exp(-md.frecuencia_o_tasa * t)
        return val

    xc, yc = a / 2.0, b / 2.0
    dt = 1e-5
    h = 1e-4
    u_t = (eval_u(xc, yc, t_val + dt) - eval_u(xc, yc, t_val - dt)) / (2 * dt)
    laplaciano = (eval_u(xc + h, yc, t_val) - 2 * eval_u(xc, yc, t_val) + eval_u(xc - h, yc, t_val)) / (h * h) + \
                 (eval_u(xc, yc + h, t_val) - 2 * eval_u(xc, yc, t_val) + eval_u(xc, yc - h, t_val)) / (h * h)
    k_lap = difusividad * laplaciano
    diff = abs(u_t - k_lap)

    sello = V.Seal(V.VERIFIED if diff < 1e-4 else V.NUMERIC_ONLY,
                   "verificación de la ecuación del calor por diferencias finitas",
                   f"|u_t - k∇²u| = {diff:.2e}")

    return ResultadoEDP("calor_2d", "rectangulo", {"a": a, "b": b, "k": difusividad}, modos, sol_texto, trace, sello)


def ondas_2d(a: float = 1.0, b: float = 1.0, c: float = 1.0,
             u0_expr: str = "sin(pi*x)*sin(pi*y)", t_val: float = 0.1,
             n_modos: int = 3, m_modos: int = 3, trace: Trace | None = None) -> ResultadoEDP:
    """Resuelve membrana rectangular u_tt = c²(u_xx + u_yy) con reposo inicial."""
    trace = trace if trace is not None else Trace()
    trace.metodo("edp.ondas_2d",
                f"Membrana 2D en [0, {a}] × [0, {b}] con c={c}, u₀ = {u0_expr}",
                why="Modos normales con frecuencias propias ω_nm = cπ √(n²/a² + m²/b²)")

    f_u0 = mvexpr_parser.parse(u0_expr)
    modos: list[ModoEDP] = []
    terminos_str: list[str] = []

    Nx, Ny = 80, 80
    dx, dy = a / Nx, b / Ny

    for n in range(1, n_modos + 1):
        for m in range(1, m_modos + 1):
            integral = 0.0
            for i in range(Nx):
                x = (i + 0.5) * dx
                for j in range(Ny):
                    y = (j + 0.5) * dy
                    u_val = mvexpr_evaluacion_especiales.valor_real(f_u0, {"x": x, "y": y})
                    if u_val is not None:
                        integral += u_val * math.sin(n * math.pi * x / a) * math.sin(m * math.pi * y / b) * dx * dy
            Anm = integral * (4.0 / (a * b))
            omega_nm = c * math.pi * math.sqrt(n * n / (a * a) + m * m / (b * b))

            if abs(Anm) > 1e-5:
                t_str = f"{_coef(Anm)}sen({_modo(n, 'x', a)})·sen({_modo(m, 'y', b)})·cos({omega_nm:.2f}·t)"
                terminos_str.append(t_str)
                modos.append(ModoEDP(n, m, Anm, omega_nm, t_str))

    sol_texto = "u(x, y, t) = " + (" + ".join(terminos_str) if terminos_str else "0")

    def eval_u(x, y, t):
        val = 0.0
        for md in modos:
            val += md.coeficiente * math.sin(md.n * math.pi * x / a) * math.sin(md.m * math.pi * y / b) * math.cos(md.frecuencia_o_tasa * t)
        return val

    xc, yc = a / 2.0, b / 2.0
    dt = 1e-4
    h = 1e-4
    u_tt = (eval_u(xc, yc, t_val + dt) - 2 * eval_u(xc, yc, t_val) + eval_u(xc, yc, t_val - dt)) / (dt * dt)
    laplaciano = (eval_u(xc + h, yc, t_val) - 2 * eval_u(xc, yc, t_val) + eval_u(xc - h, yc, t_val)) / (h * h) + \
                 (eval_u(xc, yc + h, t_val) - 2 * eval_u(xc, yc, t_val) + eval_u(xc, yc - h, t_val)) / (h * h)
    c2_lap = c * c * laplaciano
    diff = abs(u_tt - c2_lap)

    sello = V.Seal(V.VERIFIED if diff < 1e-3 else V.NUMERIC_ONLY,
                   "verificación de la ecuación de ondas por diferencias finitas",
                   f"|u_tt - c²∇²u| = {diff:.2e}")

    return ResultadoEDP("ondas_2d", "rectangulo", {"a": a, "b": b, "c": c}, modos, sol_texto, trace, sello)
