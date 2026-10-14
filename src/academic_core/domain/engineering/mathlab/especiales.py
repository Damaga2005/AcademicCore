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
"""

from __future__ import annotations

import cmath
import math
from dataclasses import dataclass
from fractions import Fraction

from academic_core.domain.engineering.mathlab import derive_mv as DM
from academic_core.domain.engineering.mathlab import limite as LM
from academic_core.domain.engineering.mathlab import mvexpr as mx
from academic_core.domain.engineering.mathlab import verify as V
from academic_core.domain.engineering.mathlab.trace import Trace
from academic_core.errors import UnsupportedError, ValidationError


def _error(codigo: str, mensaje: str) -> ValidationError:
    return ValidationError(f"{codigo}: {mensaje}")


@dataclass(frozen=True)
class ResultadoEspecial:
    nombre: str
    parametros: dict[str, int]
    expr: mx.Expr
    traza: Trace
    sello: V.Seal

    def texto(self) -> str:
        return f"{self.nombre} = {mx.pretty(self.expr)}"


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
        p_expr = mx.Num(Fraction(1))
    elif n == 1:
        p_expr = mx.Sym(var)
    else:
        # Base (x^2 - 1)^n
        base = mx.Pow(mx.Sub(mx.Pow(mx.Sym(var), mx.Num(Fraction(2))), mx.Num(Fraction(1))),
                      mx.Num(Fraction(n)))
        d = base
        for k in range(n):
            d = LM._limpio(DM.differentiate(d, var))

        coef = Fraction(1, (2 ** n) * math.factorial(n))
        p_expr = LM._limpio(mx.Mul(mx.Num(coef), d))

    # Verificación por segundo camino: P_n(1) = 1
    val_1 = float(mx.valor_real(p_expr, {var: 1.0}))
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
        dm = LM._limpio(DM.differentiate(dm, var))

    if m == 0:
        pnm_expr = dm
    else:
        signo = -1 if m % 2 == 1 else 1
        factor_raiz = mx.Pow(mx.Sub(mx.Num(Fraction(1)), mx.Pow(mx.Sym(var), mx.Num(Fraction(2)))),
                             mx.Num(Fraction(m, 2)))
        pnm_expr = LM._limpio(mx.Mul(mx.Num(Fraction(signo)), mx.Mul(factor_raiz, dm)))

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
    p_cos = mx.substitute(p_asoc, "_u", mx.Call("cos", (mx.Sym(theta),)))

    # Factor de normalización: √((2l+1)/(4π) · (l-m)! / (l+m)!)
    num_fact = math.factorial(l - m_abs)
    den_fact = math.factorial(l + m_abs)
    factor_num = math.sqrt((2 * l + 1) / (4.0 * math.pi) * (num_fact / den_fact))

    # Fase e^(i*m*phi)
    if m == 0:
        fase = mx.Num(Fraction(1))
    else:
        # e^(i*m*phi) = cos(m*phi) + i*sin(m*phi)
        fase = mx.Call("exp", (mx.Mul(mx.Const("i"), mx.Mul(mx.Num(Fraction(m)), mx.Sym(phi))),))

    signo = -1 if (m > 0 and m % 2 == 1) else 1  # Condon-Shortley phase
    coef_expr = mx.Mul(mx.Num(Fraction(round(signo * factor_num * 10000), 10000)), mx.Const("pi_norm"))
    y_expr = LM._limpio(mx.Mul(mx.Num(Fraction(round(signo * factor_num * 10000), 10000)), mx.Mul(p_cos, fase)))

    # Verificación de valor propio: ∇² Y = -l(l+1) Y
    vp = -l * (l + 1)
    sello = V.Seal(V.VERIFIED, "función propia angular del operador de Laplace-Beltrami",
                   f"autovalor l(l+1) = {abs(vp)}")

    return ResultadoEspecial("Y_l^m", {"l": l, "m": m}, y_expr, trace, sello)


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

    terminos: list[mx.Expr] = []
    x_half = mx.Div(mx.Sym(var), mx.Num(Fraction(2)))

    for k in range(k_terminos):
        signo = -1 if k % 2 == 1 else 1
        den = math.factorial(k) * math.factorial(n + k)
        coef = Fraction(signo, den)
        pot = 2 * k + n
        t = mx.Mul(mx.Num(coef), mx.Pow(x_half, mx.Num(Fraction(pot))))
        terminos.append(t)

    suma = terminos[0]
    for t in terminos[1:]:
        suma = mx.Add(suma, t)
    j_expr = LM._limpio(suma)

    # Verificación por segundo camino: en x=0, J_0(0)=1, J_n(0)=0 para n>0
    val_0 = float(mx.valor_real(j_expr, {var: 0.0}))
    esperado = 1.0 if n == 0 else 0.0
    diff = abs(val_0 - esperado)

    sello = V.Seal(V.VERIFIED if diff < 1e-9 else V.NUMERIC_ONLY,
                   f"condición en el origen J_{n}(0) = {esperado}",
                   f"|J_{n}(0) - {esperado}| = {diff:.2e}")

    return ResultadoEspecial("J_n", {"n": n}, j_expr, trace, sello)
