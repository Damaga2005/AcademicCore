# SPDX-License-Identifier: MIT
"""Metodos numericos para edo, en el bloque escindido de ``numericos.py``.

Spec: MATH_LAB ML-4 (`docs/labs/MATH_LAB.md`).
Procedencia: escisión por tema de ``numericos_edo.py``; el código se mueve sin cambios.

Incluye: Definiciones públicas: EDO, edo.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from fractions import Fraction

from academic_core.domain.circuits.mathlab import (
    mvexpr_evaluacion_especiales,
    mvexpr_valor_exacto,
    mvexpr_walk,
)
from academic_core.domain.circuits.mathlab.numericos_base import _d, _error, _no, leer
from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.errors import ValidationError


@dataclass
class EDO:
    metodo: str
    t: list[float]
    y: list[float]
    errores: list[float] | None = None
    orden_observado: float | None = None
    estabilidad: str = ""
    notas: list[str] = field(default_factory=list)

    def texto(self) -> str:
        t = f"{self.metodo}: y({self.t[-1]:.6g}) ≈ {self.y[-1]:.12g}"
        if self.errores:
            t += f"; error final {self.errores[-1]:.3g}"
        if self.orden_observado is not None:
            t += f"; orden observado ≈ {self.orden_observado:.2f}"
        if self.estabilidad:
            t += f"; {self.estabilidad}"
        return t


ORDENES = {"euler": 1, "heun": 2, "rk4": 4, "euler_implicito": 1, "trapecio": 2}


def _paso(metodo, f, dfy, t, y, h):
    if metodo == "euler":
        return y + h * f(t, y)
    if metodo == "heun":
        k1 = f(t, y)
        return y + h / 2 * (k1 + f(t + h, y + h * k1))
    if metodo == "rk4":
        k1 = f(t, y)
        k2 = f(t + h / 2, y + h / 2 * k1)
        k3 = f(t + h / 2, y + h / 2 * k2)
        k4 = f(t + h, y + h * k3)
        return y + h / 6 * (k1 + 2 * k2 + 2 * k3 + k4)
    # implícitos: Newton sobre g(z) = 0
    z = y + h * f(t, y)
    for _ in range(50):
        if metodo == "euler_implicito":
            g = z - y - h * f(t + h, z)
            dg = 1 - h * dfy(t + h, z)
        else:
            g = z - y - h / 2 * (f(t, y) + f(t + h, z))
            dg = 1 - h / 2 * dfy(t + h, z)
        if dg == 0:
            raise _error("SINGULAR", "Newton del paso implícito con derivada nula")
        dz = g / dg
        z -= dz
        if abs(dz) < 1e-14 * max(1.0, abs(z)):
            break
    return z


def edo(f, t0, y0, h, n: int, metodo: str = "rk4", exacta=None, t: str = "t",
        y: str = "y", trace: Trace | None = None) -> EDO:
    trace = trace if trace is not None else Trace()
    if metodo not in ORDENES:
        raise _error("BAD_INPUT", f"metodo = {', '.join(ORDENES)}")
    fe = leer(f)
    dfe = _d(fe, y)
    from academic_core.domain.circuits.mathlab import multiple_cuadratura

    fc = multiple_cuadratura.compilar(fe, [t, y])
    dc = multiple_cuadratura.compilar(dfe, [t, y])
    if fc is None or dc is None:
        raise _no("f(t, y) con funciones no compilables")

    def F(tt, yy):
        return fc([tt, yy])

    def DF(tt, yy):
        return dc([tt, yy])
    t0f, y0f, hf = float(Fraction(str(t0))), float(Fraction(str(y0))), float(Fraction(str(h)))

    def integra(hh, pasos):
        ts, ys = [t0f], [y0f]
        for _ in range(pasos):
            ys.append(_paso(metodo, F, DF, ts[-1], ys[-1], hh))
            ts.append(ts[-1] + hh)
            if not math.isfinite(ys[-1]):
                break
        return ts, ys
    try:
        ts, ys = integra(hf, n)
    except OverflowError:
        raise _error("DIVERGES", "la solución numérica explota (inestabilidad)") from None
    res = EDO(metodo, ts, ys)
    trace.regla("edo.metodo", f"{metodo} con h = {hf:g}, {n} pasos (orden teórico "
                f"{ORDENES[metodo]})", why={"euler": "yₙ₊₁ = yₙ + h·f(tₙ, yₙ)",
                                            "heun": "predictor Euler + corrector trapecio",
                                            "rk4": "cuatro pendientes ponderadas 1:2:2:1",
                                            "euler_implicito": "yₙ₊₁ = yₙ + h·f(tₙ₊₁, yₙ₊₁), "
                                            "Newton en cada paso",
                                            "trapecio": "media de las pendientes en tₙ y "
                                            "tₙ₊₁ (implícito)"}[metodo])
    for k in range(0, min(len(ts), 41)):
        trace.regla("edo.paso", f"t = {ts[k]:.6g}: y ≈ {ys[k]:.12g}")
    if exacta is not None:
        ex = leer(exacta)
        errs = [abs(yy - float(mvexpr_evaluacion_especiales.valor_real(ex, {t: tt}))) for tt, yy in zip(ts, ys)]
        res.errores = errs
        trace.regla("edo.error", f"error global en t = {ts[-1]:.6g}: {errs[-1]:.3g}",
                    why="comparado con la solución exacta dada")
    # orden observado (Richardson): h, h/2, h/4
    try:
        _, y1 = integra(hf, n)
        _, y2 = integra(hf / 2, 2 * n)
        _, y4 = integra(hf / 4, 4 * n)
        a, b = abs(y1[-1] - y2[-1]), abs(y2[-1] - y4[-1])
        p = math.log2(a / b) if a > 0 and b > 0 else None
        redondeo = 1e-10 * max(1.0, abs(y4[-1]))
        if b < redondeo:
            p = None
            res.notas.append("las diferencias entre h, h/2 y h/4 están al nivel del "
                             "redondeo: el orden no se puede medir así (el método ya es "
                             "exacto a precisión de máquina)")
            trace.regla("edo.orden", res.notas[-1])
        if p is not None and 0.5 <= p <= 8 and all(map(math.isfinite, (y1[-1], y2[-1], y4[-1]))):
            res.orden_observado = p
            trace.regla("edo.orden", f"orden observado log₂(|y_h − y_h/2| / |y_h/2 − y_h/4|) "
                        f"≈ {res.orden_observado:.2f}", why="Richardson: con orden p el "
                        "error se divide por 2^p al dividir h por 2")
    except (OverflowError, ValueError, ValidationError):
        pass
    # estabilidad absoluta si ∂f/∂y es constante (problema lineal y′ = λy + g(t))
    lam = mvexpr_valor_exacto.exact_value(dfe) if not mvexpr_walk.variables(dfe) else None
    if lam is not None:
        z = hf * float(lam)
        R = {"euler": 1 + z, "heun": 1 + z + z * z / 2,
             "rk4": 1 + z + z * z / 2 + z ** 3 / 6 + z ** 4 / 24,
             "euler_implicito": 1 / (1 - z) if z != 1 else math.inf,
             "trapecio": (1 + z / 2) / (1 - z / 2) if z != 2 else math.inf}[metodo]
        estable = abs(R) < 1 if float(lam) < 0 else None
        res.estabilidad = (f"hλ = {z:.4g}, |R(hλ)| = {abs(R):.4g}" +
                           ("" if estable is None else (" < 1: estable" if estable else
                                                        " ≥ 1: INESTABLE (reduce h o usa "
                                                        "un método implícito)")))
        trace.regla("edo.estabilidad", res.estabilidad,
                    why="estabilidad absoluta sobre y′ = λy: el método multiplica por R(hλ)")
        if float(lam) < 0 and abs(float(lam)) * (ts[-1] - ts[0]) > 50:
            res.notas.append("problema rígido (|λ|·T grande): los explícitos exigen h muy "
                             "pequeño; los implícitos son incondicionalmente estables")
            trace.aviso("edo.rigido", res.notas[-1])
    return res
