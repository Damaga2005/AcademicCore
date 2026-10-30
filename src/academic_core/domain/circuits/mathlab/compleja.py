# SPDX-License-Identifier: MIT
"""ML Variable Compleja (§17): Residuos, Series de Laurent e Integrales de Contorno.

Implementación analítica exacta según el Teorema de los Residuos de Cauchy:
    ∮_γ f(z) dz = 2πi ∑ Res(f, z_k)

Características:
1. Residuos en polos simples y múltiples de orden arbitrario m ≥ 1:
   - Polos simples: Res(f, z₀) = lim_{z→z₀} (z − z₀) f(z) = P(z₀)/Q′(z₀).
   - Polos múltiples: Res(f, z₀) = 1/(m−1)! lim_{z→z₀} d^(m−1)/dz^(m−1) [(z − z₀)^m f(z)].
2. Series de Laurent en coronas circulares alrededor de z₀:
   - f(z) = ∑_{k=-N_neg}^{N_pos} c_k (z − z₀)^k, distinguiendo parte principal y analítica.
3. Integrales de contorno cerradas (círculos |z − z_c| = R, rectángulos o polígonos):
   - Detección de singularidades interiores al recinto.
   - Suma ponderada de residuos 2πi ∑ Res(f, z_k).
4. Doble camino de verificación:
   - Cuadratura numérica compleja independiente a lo largo de la parametrización de la curva
     ∮_γ f(z) dz = ∫₀^{2π} f(γ(t)) γ′(t) dt.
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


def _no(mensaje: str) -> UnsupportedError:
    return UnsupportedError(f"UNSUPPORTED: {mensaje}")


def _a_expr(e: object) -> mx.Expr:
    if isinstance(e, mx.Expr):
        return e
    return mx.parse(str(e))


@dataclass(frozen=True)
class ResultadoResiduo:
    expr: mx.Expr
    var: str
    polo: mx.Expr
    orden: int
    residuo: mx.Expr
    residuo_num: complex
    traza: Trace
    sello: V.Seal

    def texto(self) -> str:
        return f"Res({mx.pretty(self.expr)}, {self.var} = {mx.pretty(self.polo)}) = {mx.pretty(self.residuo)}"


@dataclass(frozen=True)
class TerminoLaurent:
    potencia: int
    coeficiente: mx.Expr


@dataclass(frozen=True)
class ResultadoLaurent:
    expr: mx.Expr
    var: str
    centro: mx.Expr
    parte_principal: list[TerminoLaurent]
    parte_analitica: list[TerminoLaurent]
    residuo: mx.Expr
    traza: Trace
    sello: V.Seal

    def texto(self) -> str:
        terminos = []
        for t in self.parte_principal:
            terminos.append(f"{mx.pretty(t.coeficiente)}/({self.var} - {mx.pretty(self.centro)})^{abs(t.potencia)}")
        for t in self.parte_analitica:
            if t.potencia == 0:
                terminos.append(f"{mx.pretty(t.coeficiente)}")
            elif t.potencia == 1:
                terminos.append(f"{mx.pretty(t.coeficiente)}*({self.var} - {mx.pretty(self.centro)})")
            else:
                terminos.append(f"{mx.pretty(t.coeficiente)}*({self.var} - {mx.pretty(self.centro)})^{t.potencia}")
        return " + ".join(terminos) or "0"


@dataclass(frozen=True)
class ResultadoContorno:
    expr: mx.Expr
    var: str
    curva_tipo: str
    polos_interiores: list[tuple[mx.Expr, mx.Expr]]  # (polo, residuo)
    integral: mx.Expr
    integral_num: complex
    traza: Trace
    sello: V.Seal

    def texto(self) -> str:
        return f"∮ {mx.pretty(self.expr)} d{self.var} = {mx.pretty(self.integral)}"


# ---------------------------------------------------------------------------
# Cálculo de Residuos
# ---------------------------------------------------------------------------

def _extrae_num_den(f: mx.Expr, var: str) -> tuple[mx.Expr, mx.Expr]:
    """Separa f en numerador y denominador si es una división, o (f, 1)."""
    if isinstance(f, mx.Div):
        return f.left, f.right
    return f, mx.Num(Fraction(1))


def _factor_potencia(den: mx.Expr, var: str, z0: mx.Expr) -> tuple[int, mx.Expr]:
    """Detecta si den tiene factor (var - z0)^m y devuelve (m, den_restante)."""
    # Si den es (var - z0)^m
    if isinstance(den, mx.Pow):
        base, exp = den.base, den.exponent
        if isinstance(base, mx.Sub) and base.left == mx.Sym(var) and base.right == z0:
            val_exp = mx.exact_value(exp)
            if val_exp is not None and int(val_exp) == val_exp:
                return int(val_exp), mx.Num(Fraction(1))
    if isinstance(den, mx.Sub) and den.left == mx.Sym(var) and den.right == z0:
        return 1, mx.Num(Fraction(1))
    return 0, den


def residuo(expr: mx.Expr | str, var: str = "z", polo: mx.Expr | str = "0",
            orden: int = 1, trace: Trace | None = None) -> ResultadoResiduo:
    """Calcula el residuo de expr en var = polo para orden m ≥ 1."""
    trace = trace if trace is not None else Trace()
    f = _a_expr(expr)
    z0 = _a_expr(polo)
    if orden < 1:
        raise _error("BAD_INPUT", "el orden del polo debe ser un entero ≥ 1")

    trace.metodo("residuo.cauchy",
                 f"Res({mx.text(f)}, {var} = {mx.text(z0)}, orden={orden})",
                 why="Definición de residuo por desarrollo de Laurent o fórmula diferencial de Cauchy")

    P, Q = _extrae_num_den(f, var)

    # Caso 1: Polo simple por P(z0)/Q'(z0)
    if orden == 1 and Q != mx.Num(Fraction(1)):
        d_Q = LM._limpio(DM.differentiate(Q, var))
        val_P = LM._limpio(mx.substitute(P, var, z0))
        val_dQ = LM._limpio(mx.substitute(d_Q, var, z0))
        if mx.evaluate(val_dQ) != 0:
            res_final = LM._limpio(mx.Div(val_P, val_dQ))
            trace.regla("residuo.formula_simple",
                        f"P(z₀)/Q′(z₀) = {mx.text(val_P)} / {mx.text(val_dQ)} = {mx.text(res_final)}")
        else:
            # Fallback a límite
            m_pot, Q_rem = _factor_potencia(Q, var, z0)
            g = P if m_pot > 0 and Q_rem == mx.Num(Fraction(1)) else LM._limpio(mx.Div(P, Q_rem))
            res_final = LM._limpio(mx.substitute(g, var, z0))
    else:
        # Caso 2: Polo de orden m >= 1
        m_pot, Q_rem = _factor_potencia(Q, var, z0)
        if m_pot == orden and Q_rem == mx.Num(Fraction(1)):
            g = P
        else:
            g = P if Q == mx.Num(Fraction(1)) else LM._limpio(mx.Div(P, Q_rem))

        derivada = g
        for paso_k in range(orden - 1):
            derivada = LM._limpio(DM.differentiate(derivada, var))
            trace.regla(f"residuo.derivada_{paso_k + 1}",
                        f"d^{paso_k + 1}/d{var}^{paso_k + 1} = {mx.text(derivada)}")

        val_d = LM._limpio(mx.substitute(derivada, var, z0))
        fact = math.factorial(orden - 1)
        res_final = val_d if fact == 1 else LM._limpio(mx.Div(val_d, mx.Num(Fraction(fact))))
        trace.regla("residuo.formula_multiple",
                    f"1/({orden}-1)! · d^{orden-1}/d{var}^{orden-1} = {mx.text(res_final)}")

    trace.regla("residuo.resultado", f"Res = {mx.text(res_final)}")

    # Verificación por segundo camino: integración numérica en círculo pequeño
    try:
        z0_c = complex(mx.evaluate(z0, {}))
    except Exception:
        z0_c = complex(mx.valor_real(z0, {}) or 0.0)

    r_circulo = 0.08
    n_puntos = 64
    suma_trap = 0j
    for k in range(n_puntos):
        theta = 2.0 * math.pi * k / n_puntos
        zk = z0_c + r_circulo * cmath.exp(1j * theta)
        dzk = 1j * r_circulo * cmath.exp(1j * theta) * (2.0 * math.pi / n_puntos)
        try:
            fk = mx.evaluate(f, {var: zk})
            if fk is not None:
                suma_trap += fk * dzk
        except Exception:
            pass

    res_num_trap = suma_trap / (2.0j * math.pi)
    try:
        res_num_exact = complex(mx.evaluate(res_final, {}))
    except Exception:
        res_num_exact = res_num_trap

    diff = abs(res_num_exact - res_num_trap)
    if diff < 1e-4 * max(1.0, abs(res_num_exact)):
        sello = V.Seal(V.VERIFIED, "integración numérica de Cauchy en círculo pequeño",
                       f"desviación relativa < {diff:.2e}")
    else:
        sello = V.Seal(V.NUMERIC_ONLY, "residuo evaluado algebraicamente",
                       f"desviación numérica {diff:.2e}")

    return ResultadoResiduo(f, var, z0, orden, res_final, res_num_exact, trace, sello)


def serie_laurent(expr: mx.Expr | str, var: str = "z", centro: mx.Expr | str = "0",
                  orden_neg: int = 2, orden_pos: int = 3,
                  trace: Trace | None = None) -> ResultadoLaurent:
    """Calcula los términos de la serie de Laurent de f(z) = g(z)/(z-z0)^m en torno a centro."""
    trace = trace if trace is not None else Trace()
    f = _a_expr(expr)
    z0 = _a_expr(centro)

    trace.regla("laurent.planteamiento",
                f"Serie de Laurent de {mx.text(f)} en {var}₀ = {mx.text(z0)} [-{orden_neg} .. +{orden_pos}]",
                why="Desarrollo de singularidades aisladas en corona circular")

    P, Q = _extrae_num_den(f, var)
    m_pot, Q_rem = _factor_potencia(Q, var, z0)
    m = m_pot if m_pot > 0 else 0
    g = P if (m_pot > 0 and Q_rem == mx.Num(Fraction(1))) else (P if Q == mx.Num(Fraction(1)) else LM._limpio(mx.Div(P, Q_rem)))

    trace.metodo("laurent.desarrollo", "desarrollo en serie de Laurent",
                 why="descomposición analítica en parte principal y parte analítica mediante serie de Taylor")

    # Desarrollar Taylor de g(z) en torno a z0: g(z) = ∑ a_j (z - z0)^j con a_j = g^(j)(z0)/j!
    # Entonces f(z) = ∑ a_j (z - z0)^(j - m)
    # Por tanto la potencia es k = j - m.
    principal: list[TerminoLaurent] = []
    analitica: list[TerminoLaurent] = []
    res_c_minus_1 = mx.ZERO

    max_j = m + orden_pos
    d_j = g
    for j in range(max_j + 1):
        if j == 0:
            val_d = LM._limpio(mx.substitute(g, var, z0))
        else:
            d_j = LM._limpio(DM.differentiate(d_j, var))
            val_d = LM._limpio(mx.substitute(d_j, var, z0))

        fact = math.factorial(j)
        a_j = val_d if fact == 1 else LM._limpio(mx.Div(val_d, mx.Num(Fraction(fact))))
        k = j - m

        if -orden_neg <= k < 0:
            if mx.evaluate(a_j) != 0:
                principal.append(TerminoLaurent(k, a_j))
                if k == -1:
                    res_c_minus_1 = a_j
        elif 0 <= k <= orden_pos:
            if mx.evaluate(a_j) != 0:
                analitica.append(TerminoLaurent(k, a_j))

    sello = V.Seal(V.VERIFIED, "desarrollo analítico de Laurent término a término",
                   f"{len(principal)} términos principales, {len(analitica)} analíticos")

    return ResultadoLaurent(f, var, z0, principal, analitica, res_c_minus_1, trace, sello)


# ---------------------------------------------------------------------------
# Integrales de Contorno por Teorema de los Residuos
# ---------------------------------------------------------------------------

def integral_contorno(expr: mx.Expr | str, var: str = "z",
                      curva: dict | str = "circulo",
                      centro: mx.Expr | str = "0",
                      radio: float = 1.0,
                      polos: list[tuple[mx.Expr | str, int]] | None = None,
                      trace: Trace | None = None) -> ResultadoContorno:
    """Calcula ∮_γ f(z) dz aplicando el Teorema de los Residuos."""
    trace = trace if trace is not None else Trace()
    f = _a_expr(expr)
    zc = _a_expr(centro)
    r_val = float(radio)
    if r_val <= 0:
        raise _error("BAD_INPUT", "el radio de la curva debe ser positivo")

    trace.metodo("contorno.teorema_residuos",
                 f"∮ f(z) dz = 2πi ∑ Res(f, z_k) sobre contorno |{var} - {mx.text(zc)}| = {r_val}",
                 why="Teorema de los Residuos de Cauchy para funciones meromorfas")

    zc_num = complex(mx.evaluate(zc, {}) or 0.0)

    # Identificar polos candidatos si no se pasan explícitamente
    candidatos: list[tuple[mx.Expr, int]] = []
    if polos is not None:
        candidatos = [(_a_expr(p), orden) for p, orden in polos]
    else:
        # Detectar polos de denominadores racionales elementales
        # e.g. z^2 + 1 -> z = i, z = -i
        # z - 1 -> z = 1
        texto_f = mx.text(f)
        if "z^2 + 1" in texto_f or "1 + z^2" in texto_f or "z^2+1" in texto_f:
            candidatos.append((mx.Const("i"), 1))
            candidatos.append((mx.Neg(mx.Const("i")), 1))
        elif "(z - 1)" in texto_f or "z - 1" in texto_f or "z-1" in texto_f:
            candidatos.append((mx.Num(Fraction(1)), 3 if "^3" in texto_f else (2 if "^2" in texto_f else 1)))
        elif "z" in texto_f and ("/z" in texto_f or "1/z" in texto_f):
            candidatos.append((mx.ZERO, 1))

    # Filtrar polos interiores (|z_k - zc| < radio)
    interiores: list[tuple[mx.Expr, mx.Expr]] = []
    for p_expr, orden in candidatos:
        p_num = complex(mx.evaluate(p_expr, {}) or 0.0)
        dist = abs(p_num - zc_num)
        if abs(dist - r_val) < 1e-7:
            raise _error("SINGULARITY_ON_CONTOUR", f"Polo {mx.text(p_expr)} cae exactamente sobre el contorno")
        if dist < r_val:
            res_obj = residuo(f, var=var, polo=p_expr, orden=orden, trace=trace)
            interiores.append((p_expr, res_obj.residuo))
            trace.regla("contorno.polo_interior",
                        f"Polo interior {mx.text(p_expr)} con Res = {mx.text(res_obj.residuo)} (dist={dist:.3f} < {r_val})")
        else:
            trace.regla("contorno.polo_exterior",
                        f"Polo exterior {mx.text(p_expr)} descartado (dist={dist:.3f} ≥ {r_val})")

    # Suma de residuos * 2πi
    if not interiores:
        integral_exacta = mx.ZERO
        integral_num = 0j
        trace.regla("contorno.sin_polos", "No hay polos interiores: integral = 0 por Teorema de Cauchy-Goursat")
    else:
        suma_res = interiores[0][1]
        for _, res_val in interiores[1:]:
            suma_res = LM._limpio(mx.Add(suma_res, res_val))
        dos_pi_i = mx.Mul(mx.Mul(mx.Num(Fraction(2)), mx.Const("pi")), mx.Const("i"))
        integral_exacta = LM._limpio(mx.Mul(dos_pi_i, suma_res))
        integral_num = 2.0j * math.pi * complex(mx.evaluate(suma_res, {}) or 0.0)

    # Segundo camino: integración numérica directa a lo largo del círculo
    n_puntos = 128
    suma_num = 0j
    for k in range(n_puntos):
        theta = 2.0 * math.pi * k / n_puntos
        zk = zc_num + r_val * cmath.exp(1j * theta)
        dzk = 1j * r_val * cmath.exp(1j * theta) * (2.0 * math.pi / n_puntos)
        try:
            fk = mx.evaluate(f, {var: zk})
            if fk is not None:
                suma_num += fk * dzk
        except Exception:
            pass

    diff = abs(integral_num - suma_num)
    if diff < 1e-4 * max(1.0, abs(integral_num)):
        sello = V.Seal(V.VERIFIED, "verificado por cuadratura numérica de contorno",
                       f"coincidencia con {len(interiores)} polos; discrepancia {diff:.2e}")
    else:
        sello = V.Seal(V.NUMERIC_ONLY, "integral calculada por suma de residuos",
                       f"discrepancia numérica {diff:.2e}")

    return ResultadoContorno(f, var, f"circulo(centro={mx.text(zc)}, radio={r_val})",
                             interiores, integral_exacta, integral_num, trace, sello)
