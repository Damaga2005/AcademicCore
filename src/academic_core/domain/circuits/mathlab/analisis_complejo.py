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

Spec: MATH_LAB §17 (`docs/labs/MATH_LAB.md`).
Incluye: Definiciones públicas: ResultadoResiduo, TerminoLaurent, ResultadoLaurent, ResultadoContorno, residuo, serie_laurent, integral_contorno.
"""

from __future__ import annotations

import cmath
import math
from dataclasses import dataclass
from fractions import Fraction

from academic_core.domain.circuits.mathlab import limites_base
from academic_core.domain.circuits.mathlab import limites_motor
from academic_core.domain.circuits.mathlab import mvexpr as mx
from academic_core.domain.circuits.mathlab import verify as V
from academic_core.domain.circuits.mathlab.trace import Trace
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
        """−1/z − 1 − z − z²: con el signo entre términos y sin «^1» ni «1·»."""
        z = mx.Sym(self.var)
        base = z if mx.exact_value(self.centro) == 0 else mx.Add(z, self.centro.arg) if isinstance(self.centro, mx.Neg) else mx.Sub(z, self.centro)
        salida = ""
        for t in [*self.parte_principal, *self.parte_analitica]:
            c, k = t.coeficiente, abs(t.potencia)
            v = mx.exact_value(c)
            menos = v < 0 if v is not None else isinstance(c, mx.Neg)
            c = mx.Num(abs(v)) if v is not None else c.arg if isinstance(c, mx.Neg) else c
            potencia = base if k == 1 else mx.Pow(base, mx.Num(Fraction(k)))
            if t.potencia < 0:
                e = mx.Div(mx.Num(Fraction(v.numerator if v >= 0 else -v.numerator)), potencia if v.denominator == 1 else mx.Mul(mx.Num(Fraction(v.denominator)), potencia)) if v is not None else mx.Div(c, potencia)
            else:
                e = c if not k else potencia if v is not None and abs(v) == 1 else mx.Mul(c, potencia)
            texto = mx.pretty(e)
            if isinstance(e, (mx.Add, mx.Sub)) and menos:
                texto = f"({texto})"
            salida += (" - " if menos else " + ") + texto if salida else ("-" if menos else "") + texto
        return salida or "0"


@dataclass(frozen=True)
class ResultadoContorno:
    expr: mx.Expr
    var: str
    curva_tipo: str
    polos_interiores: list[tuple[mx.Expr, mx.Expr]]  # (polo, residuo)
    integral: mx.Expr | None
    integral_num: complex
    traza: Trace
    sello: V.Seal
    error: float | None = None      # cota del error si el valor es solo numérico

    def texto(self) -> str:
        if self.integral is None:
            return f"∮ {mx.pretty(self.expr)} d{self.var} ≈ {self.integral_num:.12g}"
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


# ---------------------------------------------------------------------------
# Serie de Laurent exacta (auditoría 2026-12-07)
#
# Antes la serie se sacaba de «f = P/(z − z0)^m» reconociendo la forma del
# denominador por estructura: con z^2, z·(z − 1) o z^4 no se reconocía nada y
# se derivaba P/Q en el polo, con divisiones entre 0 y sello «verificado» fijo.
# Ahora la serie la da el motor de series del límite (``limite._laurent``,
# coeficientes exactos) tras el cambio z = z0 + u, y cada coeficiente se
# comprueba por un segundo camino: la fórmula integral de Cauchy evaluada
# numéricamente en un círculo pequeño.
# ---------------------------------------------------------------------------

_ENTERAS = frozenset({"exp", "sin", "sen", "cos", "sinh", "senh", "cosh"})


def _pliega_i(e: mx.Expr) -> mx.Expr:
    """i² = −1 en las potencias enteras de i, y plegado exacto."""
    from academic_core.domain.circuits.mathlab import numeros_complejos_base

    def baja(n: mx.Expr) -> mx.Expr:
        if isinstance(n, mx.Pow) and n.base == mx.Const("i"):
            k = mx.exact_value(n.exponent)
            if k is not None and Fraction(k).denominator == 1:
                k = int(k) % 4
                return (mx.Num(Fraction(1)), mx.Const("i"), mx.Num(Fraction(-1)),
                        mx.Neg(mx.Const("i")))[k]
        for campo in ("left", "right", "base", "exponent", "arg"):
            if hasattr(n, campo):
                n = type(n)(**{**n.__dict__, campo: baja(getattr(n, campo))})
        if isinstance(n, mx.Call):
            n = mx.Call(n.name, tuple(baja(a) for a in n.args))
        return n

    for _ in range(3):
        e = numeros_complejos_base._fuerte(baja(e))
    return e


class _Gi:
    """a + b·i con a, b racionales: aritmética exacta en ℚ(i)."""

    __slots__ = ("re", "im")

    def __init__(self, re, im=Fraction(0)):
        self.re, self.im = Fraction(re), Fraction(im)

    def __add__(self, o):
        return _Gi(self.re + o.re, self.im + o.im)

    def __mul__(self, o):
        return _Gi(self.re * o.re - self.im * o.im, self.re * o.im + self.im * o.re)

    def __truediv__(self, o):
        d = o.re * o.re + o.im * o.im
        return _Gi((self.re * o.re + self.im * o.im) / d, (self.im * o.re - self.re * o.im) / d)

    def es_cero(self) -> bool:
        return self.re == 0 and self.im == 0

    def a_mx(self) -> mx.Expr:
        if self.im == 0:
            return mx.Num(self.re)
        im = mx.Mul(mx.Num(self.im), mx.Const("i"))
        return im if self.re == 0 else mx.Add(mx.Num(self.re), im)


def _en_q_i(e: mx.Expr) -> _Gi | None:
    """El valor exacto de una constante a + b·i con a, b ∈ ℚ, o None."""
    def cambia(n: mx.Expr) -> mx.Expr:
        if isinstance(n, mx.Const) and n.name in ("i", "j"):
            return mx.Sym("_i")
        for campo in ("left", "right", "base", "exponent", "arg"):
            if hasattr(n, campo):
                n = type(n)(**{**n.__dict__, campo: cambia(getattr(n, campo))})
        return n

    c = mx._coeficientes(cambia(e), "_i")
    if c is None:
        return None
    re = sum((v * (1, 0, -1, 0)[k % 4] for k, v in enumerate(c)), Fraction(0))
    im = sum((v * (0, 1, 0, -1)[k % 4] for k, v in enumerate(c)), Fraction(0))
    return _Gi(re, im)


def _desplaza(coefs: list[Fraction], z0: _Gi) -> list[_Gi]:
    """Coeficientes de p(z0 + u) en u (binomio exacto)."""
    from math import comb

    n = len(coefs)
    sal = [_Gi(0) for _ in range(n)]
    pot = [_Gi(1)]
    for _ in range(n):
        pot.append(pot[-1] * z0)
    for k, c in enumerate(coefs):
        for j in range(k + 1):
            sal[j] = sal[j] + _Gi(c * comb(k, j)) * pot[k - j]
    return sal


def _laurent_racional(f: mx.Expr, var: str, z0: _Gi, hasta: int
                      ) -> tuple[int, list[mx.Expr]] | None:
    """Serie exacta de P/Q (polinomios racionales) en z0 ∈ ℚ(i), o None si f no
    es de esa forma."""
    P, Q = _extrae_num_den(f, var)
    cp, cq = mx._coeficientes(P, var), mx._coeficientes(Q, var)
    if cp is None or cq is None or not any(cq):
        return None
    a, b = _desplaza(cp, z0), _desplaza(cq, z0)
    p0 = next((k for k, v in enumerate(a) if not v.es_cero()), None)
    if p0 is None:
        return 0, []
    q0 = next(k for k, v in enumerate(b) if not v.es_cero())
    a, b = a[p0:], b[q0:]
    m = p0 - q0
    n = max(1, hasta - m + 1)
    serie: list[_Gi] = []
    for k in range(n):
        acum = a[k] if k < len(a) else _Gi(0)
        for j in range(1, min(k, len(b) - 1) + 1):
            acum = acum + _Gi(-1) * b[j] * serie[k - j]
        serie.append(acum / b[0])
    return m, [c.a_mx() for c in serie]


def _coeficientes_laurent(f: mx.Expr, var: str, z0: mx.Expr,
                          hasta: int) -> tuple[int, list[mx.Expr]]:
    """(m, [c₀, c₁, …]) con f(z0 + u) = u^m·(c₀ + c₁u + …), al menos hasta u^hasta."""
    z0q = _en_q_i(z0)
    if z0q is not None:
        racional = _laurent_racional(f, var, z0q, hasta)
        if racional is not None:
            return racional
    else:
        algebraica = _laurent_algebraica(f, var, z0, hasta)
        if algebraica is not None:
            return algebraica
    try:
        return _laurent_general(f, var, z0, hasta)
    except ValidationError as exc:
        if "EXPRESSION_LIMIT" not in str(exc):
            raise
        raise _no(f"la serie de {mx.text(f)} en {mx.text(z0)} crece sin plegarse "
                  "(coeficientes fuera de ℚ(i)): sin forma exacta") from None


def _laurent_general(f: mx.Expr, var: str, z0: mx.Expr,
                     hasta: int) -> tuple[int, list[mx.Expr]]:
    g = mx.substitute(f, var, mx.Add(z0, mx.Sym(limites_base.U)))
    n = max(4, hasta + 4)
    for _ in range(4):
        try:
            serie = limites_motor._laurent(g, n)
        except UnsupportedError as exc:
            raise _no(f"sin serie de Laurent de {mx.text(f)} en {mx.text(z0)}: {exc}") from None
        except ValidationError as exc:
            if "EXPRESSION_LIMIT" not in str(exc):
                raise
            raise _no(f"la serie de {mx.text(f)} en {mx.text(z0)} crece sin plegarse "
                      "(coeficientes fuera de ℚ(i)): sin forma exacta") from None
        if serie is None:        # f ≡ 0 cerca de z0
            return 0, []
        # ``limite._laurent`` devuelve n coeficientes exactos (ya no rellena el
        # último con 0: corregido en origen el 2026-12-07)
        util = max(hasta - serie.m + 1, 1)
        if len(serie.c) >= util:
            return serie.m, [_pliega_i(c) for c in serie.c[:util]]
        n = util
    raise _no("la serie de Laurent no alcanza el orden pedido")


def _coef_cauchy(f: mx.Expr, var: str, z0c: complex, k: int, radio: float,
                 puntos: int = 256) -> complex | None:
    """a_k = 1/(2πi) ∮ f(z)/(z − z0)^(k+1) dz por trapecios (exponencial para
    integrandos periódicos analíticos): segundo camino independiente de la serie."""
    total = 0j
    for j in range(puntos):
        w = radio * cmath.exp(2j * math.pi * j / puntos)
        try:
            v = mx.evaluate(f, {var: z0c + w})
        except Exception:  # noqa: BLE001
            return None
        if v is None:
            return None
        total += complex(v) / w ** k
    return total / puntos


def _radio_seguro(f: mx.Expr, var: str, z0c: complex) -> float:
    """Un radio que no encierre otra singularidad conocida del denominador."""
    _, Q = _extrae_num_den(f, var)
    coefs = mx._coeficientes(Q, var)
    radio = 0.25
    if coefs is not None and len(coefs) > 1:
        from academic_core.domain.circuits.mathlab import autovalores_exactos

        monico = [c / coefs[-1] for c in coefs]
        for r in autovalores_exactos.raices_complejas(monico):
            # las raíces múltiples salen dispersas en Durand-Kerner (z⁴: cuatro
            # raíces a ~1e-4 de 0): no son otros polos
            d = abs(complex(r) - z0c)
            if d > 1e-3:
                radio = min(radio, d / 3)
    return radio


def _comprueba_coeficientes(f, var, z0, m, coefs, trace) -> tuple[bool, str]:
    z0c = complex(mx.evaluate(z0, {}))
    radio = _radio_seguro(f, var, z0c)
    peor = 0.0
    for i, c in enumerate(coefs):
        k = m + i
        numerico = _coef_cauchy(f, var, z0c, k, radio)
        exacto = mx.evaluate(c, {})
        if numerico is None or exacto is None:
            return False, f"no se pudo evaluar el coeficiente de grado {k}"
        dif = abs(complex(exacto) - numerico)
        peor = max(peor, dif)
        if dif > 1e-7 * max(1.0, abs(complex(exacto))):
            return False, (f"coeficiente de grado {k}: serie {mx.text(c)} ≈ "
                           f"{complex(exacto):.6g}, Cauchy ≈ {numerico:.6g}")
    trace.verificacion("laurent.cauchy",
                       f"{len(coefs)} coeficientes coinciden con 1/(2πi)∮ f/(z−z0)^(k+1) "
                       f"(radio {radio:.3g}, desviación máxima {peor:.1e})")
    return True, f"{len(coefs)} coeficientes, desviación máxima {peor:.1e}"


def residuo(expr: mx.Expr | str, var: str = "z", polo: mx.Expr | str = "0",
            orden: int | None = None, trace: Trace | None = None) -> ResultadoResiduo:
    """Res(f, z0) = coeficiente de (z − z0)^(−1) de la serie de Laurent exacta.

    El orden del polo se **calcula** (−m de la serie); si se da ``orden`` y no
    coincide, se rechaza en vez de usar una fórmula que no aplica."""
    trace = trace if trace is not None else Trace()
    f = _a_expr(expr)
    z0 = _a_expr(polo)
    if orden is not None and orden < 1:
        raise _error("BAD_INPUT", "el orden del polo debe ser un entero ≥ 1")
    trace.metodo("residuo.cauchy",
                 f"Res({mx.text(f)}, {var} = {mx.text(z0)})",
                 why="el residuo es el coeficiente c₋₁ de la serie de Laurent en el polo")
    m, coefs = _coeficientes_laurent(f, var, z0, 0)
    orden_real = -m if m < 0 else 0
    if orden is not None and orden_real and orden != orden_real:
        raise _error("BAD_INPUT", f"el polo en {mx.text(z0)} es de orden {orden_real}, "
                                  f"no {orden}")
    if orden_real == 0:
        trace.regla("residuo.evitable", f"{mx.text(z0)} no es un polo (singularidad "
                    "evitable o punto regular): el residuo es 0")
    res_final = coefs[-1 - m] if m <= -1 and len(coefs) > -1 - m else mx.ZERO
    trace.regla("residuo.resultado", f"polo de orden {orden_real}; Res = {mx.text(res_final)}")
    ok, detalle = _comprueba_coeficientes(f, var, z0, -1, [res_final], trace)
    sello = (V.Seal(V.VERIFIED, "integral de Cauchy numérica en un círculo pequeño", detalle)
             if ok else V.Seal(V.DISCREPANT, "integral de Cauchy numérica", detalle))
    num = complex(mx.evaluate(res_final, {}) or 0)
    return ResultadoResiduo(f, var, z0, orden_real, res_final, num, trace, sello)


def serie_laurent(expr: mx.Expr | str, var: str = "z", centro: mx.Expr | str = "0",
                  orden_neg: int | None = 2, orden_pos: int = 3,
                  trace: Trace | None = None) -> ResultadoLaurent:
    """Términos de la serie de Laurent de f en torno a ``centro``, de grado
    −orden_neg a +orden_pos, exactos y comprobados por la fórmula de Cauchy."""
    trace = trace if trace is not None else Trace()
    f = _a_expr(expr)
    z0 = _a_expr(centro)
    trace.regla("laurent.planteamiento",
                f"Serie de Laurent de {mx.text(f)} en {var}₀ = {mx.text(z0)} "
                + (f"[-{orden_neg} .. +{orden_pos}]" if orden_neg is not None else f"hasta el grado {orden_pos}"),
                why="Desarrollo de singularidades aisladas en corona circular")
    trace.metodo("laurent.desarrollo", f"cambio {var} = {mx.text(z0)} + u y serie exacta en u",
                 why="la serie se compone con las de las funciones elementales; no "
                     "depende de que el denominador tenga una forma concreta")
    m, coefs = _coeficientes_laurent(f, var, z0, orden_pos)
    if orden_neg is not None and m < -orden_neg:
        raise _no(f"el polo es de orden {-m} > orden_neg = {orden_neg}: la parte "
                  f"principal quedaría truncada; pide orden_neg ≥ {-m}")
    principal: list[TerminoLaurent] = []
    analitica: list[TerminoLaurent] = []
    usados = []
    res_c_minus_1 = mx.ZERO
    for i, c in enumerate(coefs):
        k = m + i
        if k > orden_pos:
            break
        usados.append(c)
        if mx.evaluate(c, {}) == 0:
            continue
        (principal if k < 0 else analitica).append(TerminoLaurent(k, c))
        if k == -1:
            res_c_minus_1 = c
    ok, detalle = _comprueba_coeficientes(f, var, z0, m, usados, trace)
    sello = (V.Seal(V.VERIFIED, "coeficientes comprobados con la fórmula integral de Cauchy",
                    detalle) if ok
             else V.Seal(V.DISCREPANT, "fórmula integral de Cauchy", detalle))
    return ResultadoLaurent(f, var, z0, principal, analitica, res_c_minus_1, trace, sello)


# ---------------------------------------------------------------------------
# Integrales de Contorno por Teorema de los Residuos
# ---------------------------------------------------------------------------

# ---------------------------------------------------------------------------
# Polos algebraicos: aritmética exacta en ℚ[x]/(s) (auditoría 2026-12-07)
# ---------------------------------------------------------------------------

def _numerador_entero(P: mx.Expr, var: str) -> None:
    for nodo in mx._walk(P):
        if isinstance(nodo, mx.Call) and mx.depends(nodo, var) and nodo.name not in _ENTERAS:
            raise _no(f"«{nodo.name}» en el numerador puede tener singularidades propias: "
                      "solo se aceptan numeradores enteros (polinomios, exp, sen, cos, senh, cosh)")
        if isinstance(nodo, (mx.Div, mx.Root)) and mx.depends(nodo, var):
            raise _no("el numerador no es una función entera: escribe f como P/Q")


def _raiz_exacta(polo) -> mx.Expr | None:
    """La raíz como expresión exacta si su factor racional mínimo hallado es de
    grado ≤ 2; None si no (raíz de un factor irreducible de grado ≥ 3)."""
    from academic_core.domain.circuits.mathlab import autovalores_exactos
    from academic_core.domain.circuits.mathlab import polos_algebraicos as PA

    g = polo.menor
    if g is None:
        return None
    if len(g) == 2:
        return mx.Num(-g[0] / g[1])
    mejor, dist = None, None
    for v in autovalores_exactos._cuadratica_exacta(list(g)):
        if isinstance(v, tuple):
            re, im = v
            re = mx.Num(re) if isinstance(re, Fraction) else re
            im = mx.Num(im) if isinstance(im, Fraction) else im
            e = mx.Add(re, mx.Mul(im, mx.Const("i")))
        else:
            e = mx.Num(v) if isinstance(v, Fraction) else v
        d = abs(complex(mx.evaluate(e, {})) - polo.numerico)
        if dist is None or d < dist:
            mejor, dist = e, d
    return mejor if dist is not None and PA.cerca(polo.numerico,
                                                  complex(mx.evaluate(mejor, {}))) else None


def _en_raiz(A, polo, r: mx.Expr) -> mx.Expr:
    """A(r) exacto y plegado (A se reduce antes módulo el factor mínimo)."""
    from academic_core.domain.circuits.mathlab import polos_algebraicos as PA

    A = PA.mod(A, polo.menor) if polo.menor is not None else A
    total: mx.Expr = mx.ZERO
    for j, c in enumerate(A):
        if c:
            total = mx.Add(total, mx.Mul(mx.Num(c), mx.Pow(r, mx.Num(Fraction(j)))
                                          if j else mx.Num(Fraction(1))))
    return _pliega_i(total)


def _derivadas(P: mx.Expr, var: str, n: int) -> list[mx.Expr]:
    from academic_core.domain.circuits.mathlab import derive_mv as DM

    out, d = [], P
    for j in range(n):
        if j:
            d = DM.differentiate(d, var)
        out.append(mx.Div(d, mx.Num(Fraction(math.factorial(j)))))
    return out


def _laurent_algebraica(f: mx.Expr, var: str, z0: mx.Expr, hasta: int
                        ) -> tuple[int, list[mx.Expr]] | None:
    """Serie exacta de P/Q (Q ∈ ℚ[z]) en un polo z0 algebraico fuera de ℚ(i),
    o None si f no es de esa forma o z0 no es un polo de f."""
    from academic_core.domain.circuits.mathlab import polos_algebraicos as PA

    P, Q = _extrae_num_den(f, var)
    cq = mx._coeficientes(Q, var)
    if cq is None or len(PA.norm(cq)) < 2:
        return None
    try:
        z0c = complex(mx.evaluate(z0, {}))
    except Exception:  # noqa: BLE001
        return None
    polo = next((p for p in PA.polos_de(PA.norm(cq)) if PA.cerca(p.numerico, z0c)), None)
    if polo is None:
        return None
    _numerador_entero(P, var)
    cp = mx._coeficientes(P, var)
    k = polo.k
    n = max(1, hasta + k + 1)
    if cp is not None:
        anillo = PA.coeficientes_laurent(PA.norm(cp), PA.norm(cq), polo.s, k, n)
        coefs = [_en_raiz(c, polo, z0) for c in anillo]
    else:
        b = PA.coeficientes_laurent([Fraction(1)], PA.norm(cq), polo.s, k, n)
        bz = [_en_raiz(c, polo, z0) for c in b]
        pz = [mx.substitute(d, var, z0) for d in _derivadas(P, var, n)]
        coefs = []
        for m_ in range(n):
            t: mx.Expr = mx.ZERO
            for j in range(m_ + 1):
                t = mx.Add(t, mx.Mul(pz[j], bz[m_ - j]))
            coefs.append(_pliega_i(t))
    # recortar ceros iniciales (numerador que se anula en z0)
    m = -k
    while coefs and mx.evaluate(coefs[0], {}) is not None and abs(
            complex(mx.evaluate(coefs[0], {}))) < 1e-14 and mx.exact_value(coefs[0]) == 0:
        coefs.pop(0)
        m += 1
    util = max(hasta - m + 1, 1)
    return m, coefs[:util]


def _contorno_algebraico(f: mx.Expr, var: str, zc: complex, radio: float, trace: Trace):
    """(interiores, exacta | None, numérica, error) por residuos en ℚ[x]/(s).

    Para P polinómico, la suma de residuos sobre un grupo de polos interiores
    que forma un factor racional g de s es la traza Tr(A mod g): exacta aunque
    las raíces no tengan expresión (z³ − 2). Si no forman factor racional, o P
    no es polinómico y la raíz no tiene expresión exacta, el valor es numérico
    y se declara así. None si f no es P/Q con Q ∈ ℚ[z]."""
    from academic_core.domain.circuits.mathlab import polos_algebraicos as PA

    P, Q = _extrae_num_den(f, var)
    cq = mx._coeficientes(Q, var)
    if cq is None:
        return None
    _numerador_entero(P, var)
    cq = PA.norm(cq)
    if len(cq) < 2:
        return [], mx.ZERO, 0j, None
    cp = mx._coeficientes(P, var)
    cp = PA.norm(cp) if cp is not None else None
    polos = PA.polos_de(cq)
    trace.regla("contorno.polos", "polos (ceros de " + mx.text(Q) + "): " + ", ".join(
        f"{p.numerico.real:.6g}{p.numerico.imag:+.6g}i (orden {p.k})" for p in polos),
        why="descomposición libre de cuadrados del denominador (Yun) y raíces pulidas; "
            "los residuos se calculan en ℚ[x]/(s), sin aproximar")
    interiores: list[tuple[mx.Expr, mx.Expr]] = []
    exacta: mx.Expr | None = mx.ZERO
    numerica, error = 0j, 0.0
    grupos: dict[tuple, list] = {}
    for p in polos:
        d = abs(p.numerico - zc)
        if abs(d - radio) < 1e-9 * max(1.0, radio):
            raise _error("SINGULARITY_ON_CONTOUR",
                         f"el polo ≈ {p.numerico:.10g} cae sobre el contorno")
        if d < radio:
            grupos.setdefault((tuple(p.s), p.k), []).append(p)
        else:
            trace.regla("contorno.polo_exterior",
                        f"polo ≈ {p.numerico:.6g} exterior (|z − c| = {d:.4g} ≥ {radio})")
    for (s_, k), ps in grupos.items():
        s_ = list(s_)
        if cp is not None:
            A = PA.residuo_en_anillo(cp, cq, s_, k)
            g = PA.factor_de([p.numerico for p in ps], s_)
            exprs = [_raiz_exacta(p) for p in ps]
            for p, r in zip(ps, exprs):
                rn = PA.evalua(A, p.numerico)
                interiores.append((r if r is not None else mx.Sym(f"≈{p.numerico:.10g}"),
                                   _en_raiz(A, p, r) if r is not None else
                                   mx.Sym(f"≈{rn:.10g}")))
            if g is not None:
                t = PA.traza(A, g)
                trace.regla("contorno.traza",
                            f"Σ Res sobre las {len(ps)} raíces interiores de "
                            f"{_texto_pol(g, var)} = Tr(A mod g) = {t}",
                            why="la suma de A(r) sobre todas las raíces de un factor "
                                "racional g es la traza: identidades de Newton, exacta")
                if exacta is not None:
                    exacta = mx.Add(exacta, mx.Num(t))
                numerica += complex(float(t))
            elif all(r is not None for r in exprs):
                # sin factor racional común, pero cada raíz tiene forma exacta
                # (p. ej. solo i·√2 dentro): suma de los residuos exactos
                parcial: mx.Expr = mx.ZERO
                for p, r in zip(ps, exprs):
                    parcial = mx.Add(parcial, _en_raiz(A, p, r))
                parcial = _pliega_i(parcial)
                if exacta is not None:
                    exacta = mx.Add(exacta, parcial)
                numerica += complex(mx.evaluate(parcial, {}))
            else:
                v = sum((PA.evalua(A, p.numerico) for p in ps), 0j)
                trace.regla("contorno.numerico",
                            f"los polos interiores de {_texto_pol(s_, var)} no forman un "
                            f"factor racional: Σ Res ≈ {v:.12g} (A exacto, raíces numéricas)",
                            why="sin factor racional no hay forma cerrada en ℚ; se evalúa el "
                                "residuo exacto A(x) en las raíces pulidas")
                exacta = None
                numerica += v
                error += 1e-12 * max(1.0, abs(v)) * len(ps)
        else:
            b = PA.coeficientes_laurent([Fraction(1)], cq, s_, k, k)
            ders = _derivadas(P, var, k)
            for p in ps:
                r = _raiz_exacta(p)
                if r is not None:
                    t: mx.Expr = mx.ZERO
                    for j in range(k):
                        t = mx.Add(t, mx.Mul(mx.substitute(ders[j], var, r),
                                             _en_raiz(b[k - 1 - j], p, r)))
                    res = _pliega_i(t)
                    interiores.append((r, res))
                    if exacta is not None:
                        exacta = mx.Add(exacta, res)
                    numerica += complex(mx.evaluate(res, {}))
                else:
                    v = sum((complex(mx.evaluate(ders[j], {var: p.numerico}))
                             * PA.evalua(b[k - 1 - j], p.numerico) for j in range(k)), 0j)
                    interiores.append((mx.Sym(f"≈{p.numerico:.10g}"), mx.Sym(f"≈{v:.10g}")))
                    exacta = None
                    numerica += v
                    error += 1e-12 * max(1.0, abs(v))
    for polo_e, res_e in interiores:
        trace.regla("contorno.polo_interior",
                    f"polo interior {mx.text(polo_e)}: Res = {mx.text(res_e)}")
    if exacta is not None:
        exacta = _pliega_i(exacta)
    return interiores, exacta, numerica, (error if exacta is None else None)


def _texto_pol(c, var: str) -> str:
    partes = []
    for j in range(len(c) - 1, -1, -1):
        if c[j]:
            partes.append(f"{c[j]}·{var}^{j}" if j > 1 else (f"{c[j]}·{var}" if j == 1
                                                              else f"{c[j]}"))
    return " + ".join(partes).replace("1·", "") or "0"


def _polos(f: mx.Expr, var: str) -> list[mx.Expr]:
    """Ceros exactos del denominador polinómico (racionales, ℚ(√d) y pares
    complejos). Otra forma (denominador no polinómico, numerador con
    singularidades, factor irreducible de grado ≥ 3) se rechaza con motivo:
    antes los polos se buscaban por **texto** («z^2 + 1» in …) y cualquier otro
    denominador daba integral 0."""
    from academic_core.domain.circuits.mathlab import autovalores_exactos

    P, Q = _extrae_num_den(f, var)
    for nodo in mx._walk(P):
        if isinstance(nodo, mx.Call) and mx.depends(nodo, var) and nodo.name not in _ENTERAS:
            raise _no(f"«{nodo.name}» en el numerador puede tener singularidades propias: "
                      "solo se aceptan numeradores enteros (polinomios, exp, sen, cos, senh, cosh)")
        if isinstance(nodo, (mx.Div, mx.Root)) and mx.depends(nodo, var):
            raise _no("el numerador no es una función entera: escribe f como P/Q")
    coefs = mx._coeficientes(Q, var)
    if coefs is None:
        raise _no(f"el denominador {mx.text(Q)} no es un polinomio en {var}: no sé "
                  "localizar sus polos con exactitud")
    while len(coefs) > 1 and coefs[-1] == 0:
        coefs.pop()
    if len(coefs) <= 1:
        return []
    racionales, resto = autovalores_exactos._quitar_racionales(list(coefs))
    polos: list[mx.Expr] = [mx.Num(r) for r in dict.fromkeys(racionales)]
    if len(resto) > 1:
        from academic_core.domain.circuits.mathlab import raices as RZ

        g = RZ._mcd(resto, RZ._deriv(resto)) if len(resto) > 2 else [Fraction(1)]
        libre = RZ._divmod(resto, g)[0] if len(g) > 1 else resto
        if len(libre) != 3:
            raise _no(f"factor irreducible de grado {len(libre) - 1} en el denominador: "
                      "sin polos exactos")
        for v in autovalores_exactos._cuadratica_exacta([x / libre[-1] for x in libre]):
            if isinstance(v, tuple):
                re, im = v
                re = mx.Num(re) if isinstance(re, Fraction) else re
                im = mx.Num(im) if isinstance(im, Fraction) else im
                polos.append(_pliega_i(mx.Add(re, mx.Mul(im, mx.Const("i")))))
            else:
                polos.append(mx.Num(v) if isinstance(v, Fraction) else v)
    return polos


def _con_polos_en_fila(f: mx.Expr, var: str) -> bool:
    """¿Hay algo que no sea un polinomio donde se puede anular: sen, cos, e^z − 1, tan…, o un cociente dentro de una función?"""
    P, Q = _extrae_num_den(f, var)
    if mx._coeficientes(Q, var) is None:
        return True
    return any(mx.depends(n, var) and (isinstance(n, mx.Call) and n.name not in _ENTERAS or isinstance(n, mx.Div)) for n in mx._walk(P)) and not any(isinstance(n, mx.Root) for n in mx._walk(P))


def _residuo_en(f: mx.Expr, var: str, p: mx.Expr, en_fila: bool, trace: Trace) -> mx.Expr:
    if not en_fila:
        return residuo(f, var=var, polo=p, trace=trace).residuo
    from academic_core.domain.circuits.mathlab import polos_de_cocientes, singularidad_esencial

    if (r := singularidad_esencial.desarrolla(f, var, p, Trace())) is not None:
        trace.regla("contorno.esencial", f"En {mx.text(p)} la singularidad es esencial: el residuo sale de la serie", after=str(r.residuo))
        return mx.Num(r.residuo)
    return polos_de_cocientes.limpia(residuo(f, var=var, polo=p, trace=trace).residuo)


def integral_contorno(expr: mx.Expr | str, var: str = "z",
                      curva: dict | str = "circulo",
                      centro: mx.Expr | str = "0",
                      radio: float = 1.0,
                      polos: list[tuple[mx.Expr | str, int]] | None = None,
                      trace: Trace | None = None) -> ResultadoContorno:
    """∮_{|z − c| = R} f(z) dz = 2πi·Σ Res(f, z_k) sobre los polos interiores."""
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
    con_infinitos = polos is None and _con_polos_en_fila(f, var)
    if polos is None and not con_infinitos:
        algebraico = _contorno_algebraico(f, var, zc_num, r_val, trace)
        if algebraico is not None:
            interiores_a, exacta_a, numerica_a, error_a = algebraico
            return _cierra_contorno(f, var, zc, zc_num, r_val, interiores_a, exacta_a,
                                    numerica_a, error_a, trace)
    if con_infinitos:
        from academic_core.domain.circuits.mathlab import polos_de_cocientes

        candidatos = polos_de_cocientes.polos(f, var, zc_num, r_val)
        trace.regla("contorno.infinitos", f"Los ceros del denominador son infinitos y están en fila; dentro del círculo caen {len(candidatos)}")
    else:
        candidatos = [_a_expr(p) for p, _ in polos] if polos is not None else _polos(f, var)
    trace.regla("contorno.polos", "polos: " + (", ".join(mx.text(p) for p in candidatos) or "ninguno"),
                why="ceros exactos del denominador")
    interiores: list[tuple[mx.Expr, mx.Expr]] = []
    for p_expr in candidatos:
        p_num = complex(mx.evaluate(p_expr, {}))
        dist = abs(p_num - zc_num)
        if abs(dist - r_val) < 1e-9:
            raise _error("SINGULARITY_ON_CONTOUR",
                         f"Polo {mx.text(p_expr)} cae exactamente sobre el contorno")
        if dist < r_val:
            valor_res = _residuo_en(f, var, p_expr, con_infinitos, trace)
            interiores.append((p_expr, valor_res))
            trace.regla("contorno.polo_interior",
                        f"Polo interior {mx.text(p_expr)} con Res = {mx.text(valor_res)} "
                        f"(dist={dist:.3f} < {r_val})")
        else:
            trace.regla("contorno.polo_exterior",
                        f"Polo exterior {mx.text(p_expr)} descartado (dist={dist:.3f} ≥ {r_val})")
    if not interiores:
        integral_exacta = mx.ZERO
        trace.regla("contorno.sin_polos",
                    "No hay polos interiores: integral = 0 por Teorema de Cauchy-Goursat")
    else:
        suma_res = interiores[0][1]
        for _, res_val in interiores[1:]:
            suma_res = mx.Add(suma_res, res_val)
        dos_pi_i = mx.Mul(mx.Mul(mx.Num(Fraction(2)), mx.Const("pi")), mx.Const("i"))
        integral_exacta = _pliega_i(mx.Mul(dos_pi_i, suma_res))
        if con_infinitos:
            from academic_core.domain.circuits.mathlab import polos_de_cocientes

            integral_exacta = polos_de_cocientes.limpia(integral_exacta)
    integral_num = complex(mx.evaluate(integral_exacta, {}) or 0)
    return _cierra_contorno(f, var, zc, zc_num, r_val, interiores, integral_exacta,
                            integral_num, None, trace, sumar=False)


def _cierra_contorno(f, var, zc, zc_num, r_val, interiores, suma_o_integral, numerica,
                     error, trace, sumar=True) -> ResultadoContorno:
    """2πi·Σ Res y el segundo camino: la integral directa sobre el círculo."""
    if sumar:
        dos_pi_i = mx.Mul(mx.Mul(mx.Num(Fraction(2)), mx.Const("pi")), mx.Const("i"))
        integral_exacta = (_pliega_i(mx.Mul(dos_pi_i, suma_o_integral))
                           if suma_o_integral is not None else None)
        integral_num = 2j * math.pi * numerica
        if not interiores:
            trace.regla("contorno.sin_polos",
                        "no hay polos interiores: integral = 0 (Cauchy-Goursat)")
    else:
        integral_exacta, integral_num = suma_o_integral, numerica
    # Segundo camino: la integral directa sobre el círculo (trapecios)
    n_puntos = 2048
    suma_num = 0j
    for k in range(n_puntos):
        w = r_val * cmath.exp(2j * math.pi * k / n_puntos)
        fk = mx.evaluate(f, {var: zc_num + w})
        if fk is None:
            raise _no("no se pudo evaluar f sobre el contorno")
        suma_num += complex(fk) * 1j * w * (2.0 * math.pi / n_puntos)
    diff = abs(integral_num - suma_num)
    if diff < 1e-6 * max(1.0, abs(integral_num)) and integral_exacta is None:
        trace.aviso("contorno.solo_numerico", "la suma de residuos no tiene forma cerrada "
                    "en ℚ (los polos interiores no forman un factor racional)")
        sello = V.Seal(V.NUMERIC_ONLY, "residuos exactos en ℚ[x]/(s) evaluados en raíces "
                       "numéricas; cuadratura de contorno coincide",
                       f"discrepancia con la cuadratura {diff:.2e}")
    elif diff < 1e-6 * max(1.0, abs(integral_num)):
        sello = V.Seal(V.VERIFIED, "verificado por cuadratura numérica de contorno",
                       f"coincidencia con {len(interiores)} polos; discrepancia {diff:.2e}")
    else:
        sello = V.Seal(V.DISCREPANT, "cuadratura numérica de contorno",
                       f"suma de residuos {integral_num:.6g} frente a cuadratura "
                       f"{suma_num:.6g}")
    return ResultadoContorno(f, var, f"circulo(centro={mx.text(zc)}, radio={r_val})",
                             interiores, integral_exacta, integral_num, trace, sello,
                             error=(max(error, diff) if integral_exacta is None else None))
