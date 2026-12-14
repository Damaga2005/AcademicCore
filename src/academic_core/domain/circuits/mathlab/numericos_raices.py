# SPDX-License-Identifier: MIT
"""Metodos de raices: secante, regula falsi, brent, en el bloque escindido de ``numericos.py``.

Spec: MATH_LAB ML-4 (`docs/labs/MATH_LAB.md`).
Procedencia: escisión por tema de ``numericos_raices.py``; el código se mueve sin cambios.

Incluye: Definiciones públicas: Tabla, secante, regula_falsi, Raices, todas_las_raices.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from fractions import Fraction

from academic_core.domain.circuits.mathlab import (
    expresiones_ast,
    mvexpr_evaluacion_especiales,
    mvexpr_presentacion,
    mvexpr_valor_exacto,
    mvexpr_walk,
)
from academic_core.domain.circuits.mathlab.numericos_base import _d, _error, _f, leer
from academic_core.domain.circuits.mathlab.trace import Trace


@dataclass(frozen=True)
class Tabla:
    metodo: str
    cabecera: tuple[str, ...]
    filas: tuple[tuple, ...]
    resultado: object
    nota: str = ""

    def texto(self) -> str:
        r = self.resultado
        rt = (f"{r:.12g}" if isinstance(r, float) else
              ", ".join(f"{v:.12g}" for v in r) if isinstance(r, (list, tuple)) else str(r))
        return f"{self.metodo}: {rt}" + (f"; {self.nota}" if self.nota else "")


def secante(f, var: str, x0: float, x1: float, tol: float = 1e-12, max_it: int = 100) -> Tabla:
    f = leer(f)
    filas = []
    f0, f1 = _f(f, {var: x0}), _f(f, {var: x1})
    for k in range(max_it):
        if f0 is None or f1 is None:
            raise _error("DOMAIN", "f no se evalúa en un iterado")
        if f1 == f0:
            raise _error("DIVERGES", "f(xₙ) = f(xₙ₋₁): la secante es horizontal")
        x2 = x1 - f1 * (x1 - x0) / (f1 - f0)
        filas.append((k + 1, x0, x1, f1, x2))
        if abs(x2 - x1) < tol * max(1.0, abs(x2)):
            return Tabla("secante", ("k", "xₙ₋₁", "xₙ", "f(xₙ)", "xₙ₊₁"), tuple(filas), x2,
                         f"{k + 1} iteraciones; orden de convergencia ≈ 1,618 (raíz simple)")
        x0, f0, x1, f1 = x1, f1, x2, _f(f, {var: x2})
    raise _error("DIVERGES", f"la secante no converge en {max_it} iteraciones")


def regula_falsi(f, var: str, a: float, b: float, tol: float = 1e-12,
                 max_it: int = 500) -> Tabla:
    f = leer(f)
    fa, fb = _f(f, {var: a}), _f(f, {var: b})
    if fa is None or fb is None or fa * fb > 0:
        raise _error("HYPOTHESIS", "Bolzano: hace falta f(a)·f(b) < 0")
    filas = []
    c_ant = None
    lado = 0
    for k in range(max_it):
        c = (a * fb - b * fa) / (fb - fa)
        fc = _f(f, {var: c})
        filas.append((k + 1, a, b, c, fc))
        if fc == 0 or (c_ant is not None and abs(c - c_ant) < tol * max(1.0, abs(c))):
            return Tabla("regula falsi (Illinois)", ("k", "a", "b", "c", "f(c)"),
                         tuple(filas), c, f"{k + 1} iteraciones; Illinois evita que un "
                         "extremo se quede fijo")
        if fc * fb < 0:
            a, fa = b, fb
            if lado == -1:
                pass
            lado = -1
        else:
            fa /= 2                     # Illinois
            lado = 1
        b, fb = c, fc
        c_ant = c
    raise _error("DIVERGES", "regula falsi no converge")


@dataclass(frozen=True)
class Raices:
    raices: tuple[tuple[object, float, int], ...]   # (exacta o None, valor, multiplicidad)
    metodo: str
    nota: str

    def texto(self) -> str:
        if not self.raices:
            return f"ninguna raíz en el intervalo ({self.metodo})"
        partes = []
        for ex, v, m in self.raices:
            t = mvexpr_presentacion.pretty(ex) if ex is not None else f"≈ {v:.12g}"
            partes.append(t + (f" (multiplicidad {m})" if m > 1 else ""))
        return ", ".join(partes) + f" ({self.metodo}; {self.nota})"


def todas_las_raices(f, var: str, a, b, trace: Trace | None = None) -> Raices:
    """Todas las raíces reales de f en [a, b]."""
    from academic_core.domain.circuits.mathlab import raices as RZ

    trace = trace if trace is not None else Trace()
    f = leer(f)
    fa_, fb_ = float(mvexpr_evaluacion_especiales.valor_real(leer(a), {})), float(mvexpr_evaluacion_especiales.valor_real(leer(b), {}))
    if not fa_ < fb_:
        raise _error("BAD_INPUT", "hace falta a < b")
    pol = RZ._polinomio_de(f, var)
    if pol is not None and len(RZ._recorta(pol)) > 1:
        ceros = RZ.raices_polinomio(pol)
        out = tuple((r.valor if r.exacta else None, r.x, r.multiplicidad)
                    for r in ceros.raices if fa_ - 1e-12 <= r.x <= fb_ + 1e-12)
        trace.regla("raices.sturm", f"f polinómica: {len(out)} raíces en el intervalo",
                    why="cadena de Sturm: cuenta exacta de raíces reales, nada se escapa")
        return Raices(out, "Sturm (exacto)", "todas, certificadas")
    fc = _compila(f, var)
    dfc = _compila(_d(f, var), var)
    raices: list[float] = []
    N = 4000
    xs = [fa_ + (fb_ - fa_) * i / N for i in range(N + 1)]
    ys = [_seguro(fc, x) for x in xs]
    escala = max([abs(y) for y in ys if y is not None] + [1.0])
    tol_f = 1e-10 * escala
    for i in range(N):
        x0, x1, y0, y1 = xs[i], xs[i + 1], ys[i], ys[i + 1]
        if y0 is None or y1 is None:
            continue
        if y0 == 0:
            raices.append(x0)
            continue
        if y0 * y1 < 0:
            r = _brent(fc, x0, x1, y0, y1)
            yr = _seguro(fc, r)
            if yr is not None and abs(yr) <= 1e-6 * escala:          # descarta polos
                raices.append(r)
        elif dfc is not None:
            # raíz doble: |f| mínimo sin cambio de signo; se mira f′ en la celda y
            # en sus vecinas (el mínimo puede caer en un nodo)
            d0, d1 = _seguro(dfc, x0), _seguro(dfc, x1)
            if d0 is not None and d1 is not None and d0 * d1 < 0:
                c = _brent(dfc, x0, x1, d0, d1)
                yc = _seguro(fc, c)
                if yc is not None and abs(yc) <= tol_f:
                    raices.append(c)
    if ys[-1] == 0:
        raices.append(xs[-1])
    raices = sorted(set(round(r, 13) for r in raices))
    limpias: list[float] = []
    for r in raices:
        if not limpias or abs(r - limpias[-1]) > 1e-9 * max(1.0, abs(r)):
            limpias.append(r)
    out = []
    for r in limpias:
        m = _multiplicidad_num(f, var, r)
        out.append((_exacta(f, var, r), r, m))
    trace.regla("raices.barrido", f"{N} subintervalos: cambios de signo → Brent; mínimos de "
                "|f| con f′ = 0 → raíces dobles", why="Bolzano en cada celda y, donde f no "
                "cambia de signo, una raíz de f′ con f ≈ 0")
    trace.verificacion("raices.residuo", "|f(r)| ≈ 0 en cada raíz: " + ", ".join(
        f"{(_seguro(fc, r) if _seguro(fc, r) is not None else float('nan')):.1e}"
        for _, r, _ in out))
    return Raices(tuple(out), "barrido + Brent",
                  f"celdas de ancho {(fb_ - fa_) / N:.2g}: dos raíces más juntas que eso se "
                  "separan solo si f′ cambia de signo entre ellas")


def _compila(e: expresiones_ast.Expr, var: str):
    from academic_core.domain.circuits.mathlab import multiple_cuadratura

    c = multiple_cuadratura.compilar(e, [var])
    if c is None:
        return lambda x: _f(e, {var: x})
    return lambda x: c([x])


def _seguro(fn, x):
    try:
        v = fn(x)
        if isinstance(v, complex) or v is None or not math.isfinite(v):
            return None
        return v
    except (ValueError, ZeroDivisionError, OverflowError, TypeError):
        return None


def _brent(fn, a, b, fa, fb, tol=1e-15):
    """Bisección con interpolación inversa (robusta y rápida)."""
    for _ in range(200):
        m = (a + b) / 2
        c = b - fb * (b - a) / (fb - fa) if fb != fa else m
        if not (min(a, b) < c < max(a, b)):
            c = m
        fc = _seguro(fn, c)
        if fc is None:
            c, fc = m, _seguro(fn, m)
            if fc is None:
                return m
        if fc == 0 or abs(b - a) < tol * max(1.0, abs(c)):
            return c
        if fa * fc < 0:
            b, fb = c, fc
        else:
            a, fa = c, fc
        if abs(b - a) > 0.5 * abs(b - a) and _ % 3 == 2:
            mm = (a + b) / 2
            fm = _seguro(fn, mm)
            if fm is not None:
                if fa * fm < 0:
                    b, fb = mm, fm
                else:
                    a, fa = mm, fm
    return (a + b) / 2


def _multiplicidad_num(f, var, r) -> int:
    m, g = 1, _d(f, var)
    while m < 6:
        v = _f(g, {var: r})
        sig = _f(_d(g, var), {var: r})
        if v is None or abs(v) > 1e-6 * max(1.0, abs(sig) if sig is not None else 1.0):
            return m
        m += 1
        g = _d(g, var)
    return m


def _exacta(f, var, r):
    """Forma exacta si r es racional sencillo o múltiplo racional de π y f se anula
    exactamente ahí (comprobado simbólicamente)."""
    from academic_core.domain.circuits.mathlab import multiple_base, multiple_integrando

    cands = []
    q = Fraction(r).limit_denominator(1000)
    if abs(float(q) - r) < 1e-11:
        cands.append(multiple_base.leer(q))
    qp = Fraction(r / math.pi).limit_denominator(48)
    if abs(float(qp) * math.pi - r) < 1e-11 and qp != 0:
        cands.append(multiple_integrando._limpio(expresiones_ast.Mul(multiple_base.leer(qp), expresiones_ast.Const("pi"))))
    for c in cands:
        v = multiple_integrando._limpio(mvexpr_walk.substitute(f, var, c))
        if mvexpr_valor_exacto.exact_value(v) == 0:
            return c
    return None
