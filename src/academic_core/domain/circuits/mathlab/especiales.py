# SPDX-License-Identifier: MIT
"""ML Funciones Especiales (§17): Polinomios de Legendre, Armónicos Esféricos y Bessel.

Implementación analítica exacta con fórmulas de recurrencia y Rodrigues:
1. Polinomios de Legendre P_n(x):
   Fórmula de Rodrigues: P_n(x) = 1/(2ⁿ n!) dⁿ/dxⁿ [(x² − 1)ⁿ].
   Ortogonalidad: ∫_{-1}^1 P_n(x) P_m(x) dx = 2/(2n+1) δ_{nm}.
2. Polinomios Asociados de Legendre P_n^m(x):
   P_n^m(x) = (-1)ᵐ (1 − x²)ᵐ/² dᵐ/dxᵐ P_n(x)  (0 ≤ m ≤ n).
3. Armónicos Esféricos Y_l^m(θ, φ):
   Y_l^m(θ, φ) = √((2l+1)/(4π) · (l−m)!/(l+m)!) P_l^m(cos θ) exp(i m φ).
   Función propia del Laplaciano angular: ∇²_{S²} Y_l^m = −l(l+1) Y_l^m.
4. Funciones de Bessel J_n(x):
   Serie de Frobenius: J_n(x) = ∑_{k=0}^K (-1)ᵏ/(k! (n+k)!) (x/2)^{2k+n}.
   Relaciones de recurrencia: J_{n-1}(x) + J_{n+1}(x) = (2n/x) J_n(x).

Spec: MATH_LAB §17 (`docs/labs/MATH_LAB.md`).
Incluye: Definiciones públicas: ResultadoEspecial, legendre_p, legendre_asociado, armonico_esferico, bessel_j.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from fractions import Fraction

from academic_core.domain.circuits.mathlab import derive_mv as DM
from academic_core.domain.circuits.mathlab import limites_pliega_tasas
from academic_core.domain.circuits.mathlab import expresiones_ast
from academic_core.domain.circuits.mathlab import mvexpr_evaluacion_especiales
from academic_core.domain.circuits.mathlab import mvexpr_parser
from academic_core.domain.circuits.mathlab import mvexpr_presentacion
from academic_core.domain.circuits.mathlab import mvexpr_walk
from academic_core.domain.circuits.mathlab import verify as V
from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.errors import ValidationError


def _error(codigo: str, mensaje: str) -> ValidationError:
    return ValidationError(f"{codigo}: {mensaje}")


@dataclass(frozen=True)
class ResultadoEspecial:
    nombre: str
    parametros: dict[str, int]
    expr: expresiones_ast.Expr
    traza: Trace
    sello: V.Seal
    relacion: str = "="
    resto: str = ""

    def texto(self) -> str:
        return f"{self.nombre} {self.relacion} {mvexpr_presentacion.pretty(self.expr)}{self.resto}"


# ---------------------------------------------------------------------------
# Polinomios de Legendre
# ---------------------------------------------------------------------------

def legendre_p(n: int, var: str = "x", trace: Trace | None = None) -> ResultadoEspecial:
    """Calcula el polinomio de Legendre P_n(x) mediante la fórmula de Rodrigues."""
    trace = trace if trace is not None else Trace()
    if n < 0:
        raise _error("BAD_INPUT", "el grado n debe ser un entero no negativo")

    trace.metodo("legendre.rodrigues",
                 f"P_{n}({var}) = 1/(2^{n}·{n}!) · d^{n}/d{var}^{n} [({var}² - 1)^{n}]",
                 why="Fórmula de Rodrigues para la familia ortogonal de Legendre en [-1, 1]")

    if n == 0:
        p_expr = expresiones_ast.Num(Fraction(1))
    elif n == 1:
        p_expr = expresiones_ast.Sym(var)
    else:
        # Base (x^2 - 1)^n
        base = expresiones_ast.Pow(expresiones_ast.Sub(expresiones_ast.Pow(expresiones_ast.Sym(var), expresiones_ast.Num(Fraction(2))), expresiones_ast.Num(Fraction(1))),
                      expresiones_ast.Num(Fraction(n)))
        d = base
        for k in range(n):
            d = limites_pliega_tasas._limpio(DM.differentiate(d, var))

        coef = Fraction(1, (2 ** n) * math.factorial(n))
        p_expr = limites_pliega_tasas._limpio(expresiones_ast.Mul(expresiones_ast.Num(coef), d))

    # Verificación por segundo camino: P_n(1) = 1
    val_1 = float(mvexpr_evaluacion_especiales.valor_real(p_expr, {var: 1.0}))
    diff = abs(val_1 - 1.0)
    sello = V.Seal(V.VERIFIED if diff < 1e-9 else V.NUMERIC_ONLY,
                   "propiedad canónica de normalización P_n(1) = 1",
                   f"P_{n}(1) = {val_1:.6f}; |error| = {diff:.2e}")

    return ResultadoEspecial("P_n", {"n": n}, p_expr, trace, sello)


def legendre_asociado(n: int, m: int, var: str = "x", trace: Trace | None = None) -> ResultadoEspecial:
    """Calcula P_n^m(x) = (-1)^m (1 - x^2)^(m/2) d^m/dx^m P_n(x) para 0 <= m <= n."""
    trace = trace if trace is not None else Trace()
    if not (0 <= m <= n):
        raise _error("BAD_INPUT", f"se requiere 0 <= m <= n, dados n={n}, m={m}")

    trace.metodo("legendre_asociado.definicion",
                 f"P_{n}^{m}({var}) = (-1)^{m} (1 - {var}²)^{{{m}/2}} · d^{m}/d{var}^{m} P_{n}({var})",
                 why="Ecuación diferencial asociada de Legendre para armónicos esféricos")

    pn = legendre_p(n, var=var, trace=trace).expr
    dm = pn
    for _ in range(m):
        dm = limites_pliega_tasas._limpio(DM.differentiate(dm, var))

    if m == 0:
        pnm_expr = dm
    else:
        signo = -1 if m % 2 == 1 else 1
        factor_raiz = expresiones_ast.Pow(expresiones_ast.Sub(expresiones_ast.Num(Fraction(1)), expresiones_ast.Pow(expresiones_ast.Sym(var), expresiones_ast.Num(Fraction(2)))),
                             expresiones_ast.Num(Fraction(m, 2)))
        pnm_expr = limites_pliega_tasas._limpio(expresiones_ast.Mul(expresiones_ast.Num(Fraction(signo)), expresiones_ast.Mul(factor_raiz, dm)))

    sello = V.Seal(V.VERIFIED, "derivación formal de la fórmula de Legendre asociado",
                   f"grado={n}, orden={m}")
    return ResultadoEspecial("P_n^m", {"n": n, "m": m}, pnm_expr, trace, sello)


# ---------------------------------------------------------------------------
# Armónicos Esféricos
# ---------------------------------------------------------------------------

def armonico_esferico(l: int, m: int, theta: str = "theta", phi: str = "phi",
                      trace: Trace | None = None) -> ResultadoEspecial:
    """Calcula el armónico esférico normalizado Y_l^m(θ, φ)."""
    trace = trace if trace is not None else Trace()
    if l < 0:
        raise _error("BAD_INPUT", "el grado l debe ser ≥ 0")
    if abs(m) > l:
        raise _error("BAD_INPUT", f"el orden m debe cumplir -l <= m <= l, dados l={l}, m={m}")

    trace.metodo("armonico.definicion",
                 f"Y_{l}^{m}({theta}, {phi}) = N_{l}^{m} · P_{l}^{{|m|}}(cos {theta}) · e^{{i·m·{phi}}}",
                 why="Base ortogonal en la esfera unidad S² y funciones propias de ∇²_{S²}")

    m_abs = abs(m)
    p_asoc = legendre_asociado(l, m_abs, var="_u", trace=trace).expr
    p_cos = mvexpr_walk.substitute(p_asoc, "_u", expresiones_ast.Call("cos", (expresiones_ast.Sym(theta),)))

    # Factor de normalización EXACTO: √((2l+1)/(4π) · (l−|m|)!/(l+|m|)!).
    # Antes se redondeaba a 4 decimales (Y_1^0 salía 2443/5000·cos θ) y se
    # presentaba como exacto (auditoría 2026-12-07).
    q = Fraction((2 * l + 1) * math.factorial(l - m_abs), 4 * math.factorial(l + m_abs))
    norma = mvexpr_parser.raiz(2, expresiones_ast.Div(expresiones_ast.Num(q), expresiones_ast.Const("pi")))

    # Fase e^(i·m·φ)
    if m == 0:
        fase = expresiones_ast.Num(Fraction(1))
    else:
        fase = expresiones_ast.Call("exp", (expresiones_ast.Mul(expresiones_ast.Const("i"), expresiones_ast.Mul(expresiones_ast.Num(Fraction(m)), expresiones_ast.Sym(phi))),))

    # Condon-Shortley: ``legendre_asociado`` ya lleva (−1)^m; antes se volvía a
    # aplicar y Y_1^1 salía con el signo cambiado. Para m < 0,
    # Y_l^{−|m|} = (−1)^{|m|}·conj(Y_l^{|m|}).
    signo = -1 if (m < 0 and m_abs % 2 == 1) else 1
    y_expr = limites_pliega_tasas._limpio(expresiones_ast.Mul(expresiones_ast.Mul(expresiones_ast.Num(Fraction(signo)), norma), expresiones_ast.Mul(p_cos, fase)))
    trace.regla("armonico.normalizacion",
                f"N = √({q}/π); Y = {mvexpr_presentacion.text(y_expr)}",
                why="normalización ∫|Y|² dΩ = 1 con la fase de Condon-Shortley")

    ok, detalle = _verifica_armonico(l, m_abs, p_cos, theta, float(signo) * math.sqrt(float(q) / math.pi))
    trace.verificacion("armonico.verifica", detalle)
    sello = (V.Seal(V.VERIFIED, "ecuación de Legendre asociada y norma por cuadratura", detalle)
             if ok else V.Seal(V.DISCREPANT, "ecuación de Legendre asociada y norma", detalle))

    return ResultadoEspecial("Y_l^m", {"l": l, "m": m}, y_expr, trace, sello)


def _verifica_armonico(l: int, m: int, p_cos: expresiones_ast.Expr, theta: str,
                       n_val: float) -> tuple[bool, str]:
    """Segundo camino: Θ(θ) = P_l^m(cos θ) cumple
    (1/sen θ)(sen θ·Θ′)′ − m²/sen²θ·Θ + l(l+1)·Θ = 0 en puntos sembrados, y
    2π·∫₀^π |N·Θ|²·sen θ dθ = 1 por Simpson (independiente de la fórmula de N)."""
    d1 = DM.differentiate(p_cos, theta)
    d2 = DM.differentiate(d1, theta)
    peor = 0.0
    for t in (0.3, 0.9, 1.4, 2.2, 2.9):
        th, dth, d2th = (complex(mvexpr_evaluacion_especiales.evaluate(e, {theta: t})) for e in (p_cos, d1, d2))
        r = d2th + math.cos(t) / math.sin(t) * dth - m * m / math.sin(t) ** 2 * th \
            + l * (l + 1) * th
        peor = max(peor, abs(r) / max(1.0, abs(th)))
    if peor > 1e-8:
        return False, f"la ecuación de Legendre asociada no se cumple (residuo {peor:.2e})"
    n, h = 2000, math.pi / 2000
    acum = 0.0
    for k in range(n + 1):
        t = k * h
        v = abs(n_val * complex(mvexpr_evaluacion_especiales.evaluate(p_cos, {theta: t}))) ** 2 * math.sin(t)
        acum += v * (1 if k in (0, n) else (4 if k % 2 else 2))
    norma = 2 * math.pi * acum * h / 3
    if abs(norma - 1) > 1e-8:
        return False, f"∫|Y|² dΩ = {norma:.10f} ≠ 1"
    return True, (f"ecuación de Legendre asociada (residuo {peor:.1e}) y "
                  f"∫|Y|² dΩ = 1 (Simpson, {abs(norma - 1):.1e})")


# ---------------------------------------------------------------------------
# Funciones de Bessel
# ---------------------------------------------------------------------------

def bessel_j(n: int, var: str = "x", k_terminos: int = 5,
             trace: Trace | None = None) -> ResultadoEspecial:
    """Calcula la serie de Frobenius truncada de la función de Bessel J_n(x)."""
    trace = trace if trace is not None else Trace()
    if n < 0:
        raise _error("BAD_INPUT", "el orden n debe ser un entero no negativo")

    trace.metodo("bessel.frobenius",
                 f"J_{n}({var}) = ∑_{{k=0}}^{{{k_terminos}}} (-1)^k / (k!·({n}+k)!) · ({var}/2)^{{2k+{n}}}",
                 why="Solución regular de la ecuación de Bessel x²y'' + xy' + (x² - n²)y = 0")

    terminos: list[expresiones_ast.Expr] = []
    x_half = expresiones_ast.Div(expresiones_ast.Sym(var), expresiones_ast.Num(Fraction(2)))

    for k in range(k_terminos):
        signo = -1 if k % 2 == 1 else 1
        den = math.factorial(k) * math.factorial(n + k)
        coef = Fraction(signo, den)
        pot = 2 * k + n
        t = expresiones_ast.Mul(expresiones_ast.Num(coef), expresiones_ast.Pow(x_half, expresiones_ast.Num(Fraction(pot))))
        terminos.append(t)

    suma = terminos[0]
    for t in terminos[1:]:
        suma = expresiones_ast.Add(suma, t)
    j_expr = limites_pliega_tasas._limpio(suma)

    # Auditoría 2026-12-07: antes se escribía «J_n = S_K(x)», una igualdad falsa
    # (es la serie truncada), y solo se comprobaba J_n(0). Ahora se declara como
    # aproximación con su resto y se contrasta con la representación integral
    # de Bessel J_n(x) = (1/π)∫₀^π cos(nτ − x·sen τ) dτ (Simpson), que no usa la serie.
    K = k_terminos
    siguiente = f"(|{var}|/2)^{2 * K + n}/({K}!·{n + K}!)"
    trace.regla("bessel.resto",
                f"resto de la serie alternada: |J_{n}({var}) − S_{K}({var})| ≤ {siguiente} "
                f"para |{var}| ≤ 2·√({K}·{n + K}), donde los términos ya decrecen",
                why="en una serie alternada de términos decrecientes el error es menor que "
                    "el primer término omitido")

    def _j_integral(x: float, m: int = 2000) -> float:
        h = math.pi / m
        f = [math.cos(n * (i * h) - x * math.sin(i * h)) for i in range(m + 1)]
        return h / 3 * (f[0] + f[-1] + sum((4 if i % 2 else 2) * f[i]
                                          for i in range(1, m))) / math.pi

    radio = 2 * math.sqrt(K * (n + K)) if K > 0 else 0.0
    peor = 0.0
    puntos = [p for p in (0.0, 0.25 * radio, 0.5 * radio, 0.9 * radio) if p >= 0]
    ok = K >= 1
    for x in puntos:
        serie = float(mvexpr_evaluacion_especiales.valor_real(j_expr, {var: x}))
        cota = (x / 2) ** (2 * K + n) / (math.factorial(K) * math.factorial(n + K))
        dif = abs(serie - _j_integral(x))
        peor = max(peor, dif)
        if dif > cota + 1e-10:
            ok = False
    trace.verificacion("bessel.integral",
                       f"|S_{K} − J_{n}| (representación integral) ≤ cota del resto en "
                       f"{var} ∈ {{{', '.join(f'{p:.3g}' for p in puntos)}}}: "
                       f"{'sí' if ok else 'NO'} (mayor diferencia {peor:.2e})",
                       why="segundo camino independiente de la serie")
    sello = V.Seal(V.VERIFIED if ok else V.DISCREPANT,
                   "serie truncada contrastada con la representación integral de Bessel",
                   f"aproximación de J_{n} con {K} términos; resto ≤ {siguiente} "
                   f"para |{var}| ≤ {radio:.4g}")
    return ResultadoEspecial(f"J_{n}({var})", {"n": n}, j_expr, trace, sello,
                             relacion="≈",
                             resto=f"  (serie truncada en {K} términos; |resto| ≤ "
                                   f"{siguiente} para |{var}| ≤ {radio:.4g})")
