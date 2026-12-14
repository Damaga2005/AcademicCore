# SPDX-License-Identifier: MIT
"""Integrales en extensiones: bicuadradas, cubicas y cuarticas, en el bloque escindido de ``primitivas.py``.

Spec: MATH_LAB ML-2 (T8), primitivas (`docs/labs/MATH_LAB.md`).
Procedencia: escisión por tema de ``primitivas.py``; el código se mueve sin cambios.

Incluye: Definiciones públicas: uno_en.
"""

from __future__ import annotations

import math
from fractions import Fraction

from academic_core.domain.circuits.mathlab import expresiones_ast
from academic_core.domain.circuits.mathlab import mvexpr_evaluacion_especiales
from academic_core.domain.circuits.mathlab import mvexpr_parser
from academic_core.domain.circuits.mathlab import mvexpr_presentacion
from academic_core.domain.circuits.mathlab import mvexpr_walk
from academic_core.domain.circuits.mathlab import raices as RZ
from academic_core.domain.circuits.mathlab.primitivas_base import (
    _b_de_mx_args,
    _no,
    _num,
    _poly_expr,
    _raiz_a_mx,
)
from academic_core.domain.circuits.mathlab.primitivas_factorizacion import (
    _bicuadrada,
    _biquedrada_irracional,
    _como_elem,
    _cuadra_dentro,
    _positivo,
    _radical,
    _raiz_racional,
    _traslada,
)
from academic_core.errors import ValidationError


def _biquedrada_irracional_p(poli) -> bool:
    """x⁴ + Px² + Q con P en una torre y Q cuadrado racional: la forma que cubre
    _integra_bicuadrada_ext, sobre ℚ ya lo cubre _bicuadrada."""
    from academic_core.domain.circuits.mathlab import numeros_algebraicos as AL

    if len(poli) != 5 or not isinstance(poli[2], AL.Elem):
        return False
    torre = poli[2].t
    if bool(poli[1]) or bool(poli[3]) or poli[4] != AL.Elem.racional(torre, 1):
        return False
    s = _cuadra_dentro(poli[0], torre)
    return s is not None and bool(s)


def _integra_bicuadrada_ext(poli, N, x: str, trace):
    """∫ (n₀ + n₁x + n₂x² + n₃x³)/(x⁴ + Px² + s²) con P irracional en ℚ(√d).

    Devuelve None —y quien llame lo traduce a UNSUPPORTED— cuando los radicantes no
    caben en la torre: Q no es cuadrado racional, alguno de 2s ± P es nulo o
    negativo, o su producto no tiene raíz cuadrada ahí y harían falta dos
    generadores más.
    """
    from academic_core.domain.circuits.mathlab import numeros_algebraicos as AL

    torre = poli[2].t
    P = _como_elem(poli[2], torre)
    s = _cuadra_dentro(poli[0], torre)
    if s is None or not bool(s):
        return None                    # Q no es cuadrado — ni en ℚ ni en la torre
    dos = AL.Elem.racional(torre, 2)
    k, m = dos * s - P, dos * s + P
    if not bool(k) or not bool(m) or not _positivo(k) or not _positivo(m):
        return None                    # α o √Δ no real: el arctan se va a log
    alfa, t_alfa = _radical(k, torre)
    if alfa is None:
        return None
    if _cuadra_dentro(k * m, torre) is None:
        return None                    # hacen falta dos generadores más
    # los dos radicantes se escriben directamente, como √(2s ∓ P), y no como
    # √(2s − P) y su cociente e/√(2s − P): la cuenta necesita el cociente, pero
    # la respuesta se lee mucho mejor con las dos raíces al revés de como salen
    A = expresiones_ast.Root(2, _b_de_mx_args(torre.a, k.p, k.q))
    B = expresiones_ast.Root(2, _b_de_mx_args(torre.a, m.p, m.q))

    # de aquí en adelante la aritmética va en la torre alargada
    P, s, k = _traslada(P, t_alfa), _traslada(s, t_alfa), _traslada(k, t_alfa)
    n0, n1, n2, n3 = (_traslada(_como_elem(v, torre), t_alfa) for v in N)
    u = n3 / 2
    v = (n2 - n0 / s) / (2 * k)
    w = n0 / (2 * s)
    z = (n1 - s * n3) / (2 * k)
    g = w + v * k / 2
    h = z + u / 2

    X = expresiones_ast.Sym(x)
    x2 = expresiones_ast.Pow(X, expresiones_ast.Num(Fraction(2)))
    Qmas = expresiones_ast.Add(expresiones_ast.Add(x2, expresiones_ast.Mul(A, X)), _num(s))
    Qmenos = expresiones_ast.Add(expresiones_ast.Sub(x2, expresiones_ast.Mul(A, X)), _num(s))
    dosx = expresiones_ast.Mul(expresiones_ast.Num(Fraction(2)), X)
    at_mas = expresiones_ast.Call("atan", (expresiones_ast.Div(expresiones_ast.Add(dosx, A), B),))
    at_menos = expresiones_ast.Call("atan", (expresiones_ast.Div(expresiones_ast.Sub(dosx, A), B),))
    partes = []
    if u:
        partes.append(expresiones_ast.Mul(_num(u / 2), expresiones_ast.Call("ln", (_poly_expr(list(poli), x),))))
    if v:
        partes.append(expresiones_ast.Mul(expresiones_ast.Mul(_num(-v / 2), A), expresiones_ast.Call("ln", (expresiones_ast.Div(Qmas, Qmenos),))))
    if g:
        partes.append(expresiones_ast.Mul(expresiones_ast.Div(_num(2 * g), B), expresiones_ast.Add(at_mas, at_menos)))
    if h:
        partes.append(expresiones_ast.Mul(expresiones_ast.Div(expresiones_ast.Mul(_num(2 * h), A), B), expresiones_ast.Sub(at_menos, at_mas)))
    trace.regla("fracciones.bicuadrada_extension",
                f"{mvexpr_presentacion.text(_poly_expr(list(poli), x))} = ({mvexpr_presentacion.text(Qmas)})·({mvexpr_presentacion.text(Qmenos)})",
                why="(x² + s)² − (2s − P)·x²; los dos factores caen en la misma torre "
                    "porque (2s − P)(2s + P) = 4s² − P² ya tiene raíz cuadrada en ella")
    total = partes[0] if partes else expresiones_ast.Num(Fraction(0))
    for p_ in partes[1:]:
        total = expresiones_ast.Add(total, p_)
    return total


# ---------------------------------------------------------------------------
# partial fractions over the extension
# ---------------------------------------------------------------------------


# ---------------------------------------------------------------------------
# el cúbico puro: x³ + a
# ---------------------------------------------------------------------------
#
# x³ + a = (x − r)(x² + rx + r²) con r = ∛(−a). La raíz es un radical exacto y el
# segundo factor tiene discriminante −3r² < 0, así que detrás entra la tabla de
# siempre con √Δ = √(3r²).
#
# Con N = n₀ + n₁x + n₂x², la descomposición es  N/(x³+a) = C/(x−r) + (Dx+E)/(x²+rx+r²)
# y sale del sistema lineal igualando coeficientes:
#
#     C = (n₀ + n₁r + n₂r²)/(3r²),   D = n₂ − C,   E = n₁ + n₂r − 2Cr
#
# Lo que esto **no** es: una torre cúbica. Aquí r se usa solo como radical escrito,
# sin aritmética en el cuerpo que genera. Alcanza para integrar x³ + a con
# numerador de grado ≤ 2; no alcanza para factorizar sobre ℝ(r) un polinomio de
# grado mayor, ni para x³ + px + q, cuya raíz no es un radical limpio cuando el
# discriminante es positivo. Por eso es un camino explícito y no un caso más de
# _factoriza_extension, que solo trabaja con generadores cuadráticos.


def _es_cubico_puro(D) -> bool:
    """x³ + a: mónico, sin términos de x² ni de x, y a ≠ 0."""
    return len(D) == 4 and D[3] == 1 and not D[1] and not D[2] and bool(D[0])


def _combo(partes):
    """Suma de (coeficiente racional, expresión), saltando los coeficientes nulos y
    el «2·1» que saldría de multiplicar 2 por el uno explícito.

    mx no tiene álgebra, así que el 1 + 0·r + 0·r² de una combinación lineal no se
    limpia solo. Aquí el signo se pone fuera, como en «3/4 − √2/8».
    """
    uno = expresiones_ast.Num(Fraction(1))
    acc = None
    for coef, expr in partes:
        if coef == 0:
            continue
        if abs(coef) == 1 and expr != uno:
            term = expr
        elif expr == uno:
            term = _num(abs(coef))
        else:
            term = expresiones_ast.Mul(_num(abs(coef)), expr)
        if acc is None:
            acc = expresiones_ast.Neg(term) if coef < 0 else term
        else:
            acc = expresiones_ast.Add(acc, term) if coef > 0 else expresiones_ast.Sub(acc, term)
    return acc


def _gauss_exacta(matriz, lado):
    """Resuelve sistema lineal con fracciones exactas. None si es singular.

    Sale aquí, y no de algebraico.py, porque allí el eliminate trata con elementos
    de una torre y aquí con una base de potencias: n columnas, no un polinomio.
    """
    n = len(lado)
    m = [list(matriz[i]) + [lado[i]] for i in range(n)]
    for col in range(n):
        pivote = next((f for f in range(col, n) if m[f][col]), None)
        if pivote is None:
            return None
        m[col], m[pivote] = m[pivote], m[col]
        inv = Fraction(1) / m[col][col]
        m[col] = [v * inv for v in m[col]]
        for f in range(n):
            if f == col or not m[f][col]:
                continue
            factor = m[f][col]
            m[f] = [a - factor * b for a, b in zip(m[f], m[col])]
    return [m[i][n] for i in range(n)]


def uno_en(m):
    """El uno del anillo con polinomio módulo m."""
    return _EnR((Fraction(1),), m)


class _EnR:
    """Un elemento de ℚ[r]/(rⁿ + mₙ₋₁·rⁿ⁻¹ + … + m₀), reducido a grado < n.

    Existe porque mx no tiene álgebra: multiplicar dos expresiones duplica el
    subárbol entero, y con una raíz de Cardano —que son diez nodos— la respuesta
    se pasa de MAX_TEXT antes de llevar media integral. Reduciendo por

        rⁿ = −mₙ₋₁·rⁿ⁻¹ − … − m₀

    antes de construir, cada coeficiente cabe en n sumandos y el tamaño deja de
    depender de cuántas veces se repita la raíz. La reducción no cambia el valor:
    es justo la relación que cumple la raíz por ser raíz.

    El módulo se da descendente, m = (mₙ₋₁, …, m₀); con n = 3 es (a, b, c) y
    r³ = −a·r² − b·r − c, que es el anillo del cúbico. El cuártico lo usa con
    n = 4 para los residuos c(t) = Ñ(t)/P̃′(t) mod P̃.
    """
    __slots__ = ("v", "m")

    def __init__(self, v, m):
        n = len(m)
        limpio = tuple(Fraction(t) for t in v) + (Fraction(0),) * (n - len(v))
        self.v = limpio[:n] if any(limpio) else (Fraction(0),)
        self.m = m

    def __add__(self, otro):
        if not isinstance(otro, _EnR):
            return self.__rmul__(otro) + uno_en(self.m)
        ancho = max(len(self.v), len(otro.v))
        izq = self.v + (Fraction(0),) * (ancho - len(self.v))
        der = otro.v + (Fraction(0),) * (ancho - len(otro.v))
        return _EnR([a + b for a, b in zip(izq, der)], self.m)

    def __neg__(self):
        return _EnR([-c for c in self.v], self.m)

    def __sub__(self, otro):
        return self + (-otro)

    def __mul__(self, otro):
        if not isinstance(otro, _EnR):
            return self.__rmul__(otro)
        n = len(self.m)
        t = [Fraction(0)] * (2 * n - 1)
        for i, u in enumerate(self.v):
            for j, w in enumerate(otro.v):
                t[i + j] += u * w
        for k in range(2 * n - 2, n - 1, -1):  # el alto primero, que genera más alto
            coef = t[k]
            if coef:                           # rᵏ = −Σⱼ mⱼ·r^(k−n+j)
                for j in range(n):
                    t[k - n + j] -= self.m[n - 1 - j] * coef
                t[k] = Fraction(0)
        return _EnR(t[:n], self.m)

    def __rmul__(self, escalar):
        return _EnR([escalar * c for c in self.v], self.m)

    def __truediv__(self, otro):
        """Entre rings va por el inverso; entre un elemento y un racional solo
        escala, y no necesita pasar por la eliminación."""
        if isinstance(otro, (int, Fraction)):
            return self * (Fraction(1) / otro)
        return self.cociente(otro)

    def es_cero(self) -> bool:
        return not any(self.v)

    def cociente(self, otro):
        """self/otro si otro es invertible en el anillo; None si no.

        Se resuelve el sistema de n en n: las columnas son otro·rʲ y el lado es
        el 1, que es lo mismo que pedir el inverso y multiplicar por self.
        """
        n = len(self.m)
        base = []
        for j in range(n):
            e = [Fraction(0)] * n
            e[j] = Fraction(1)
            base.append(_EnR(tuple(e), self.m))
        columnas = [otro * b for b in base]
        matriz = [[(columnas[j].v + (Fraction(0),) * n)[i] for j in range(n)]
                  for i in range(n)]
        e = _gauss_exacta(matriz, [Fraction(1)] + [Fraction(0)] * (n - 1))
        if e is None:
            return None
        return _EnR(tuple(e), self.m) * self

    def expresion(self, r):
        """La expresión de mx, ya reducida y sin «1·r» ni sumandos nulos."""
        if self.es_cero():
            return expresiones_ast.Num(Fraction(0))
        potencias = [expresiones_ast.Num(Fraction(1)), r] + \
            [expresiones_ast.Pow(r, expresiones_ast.Num(Fraction(j))) for j in range(2, len(self.v))]
        partes = []
        for coef, base in zip(self.v, potencias):
            if not coef:
                continue
            if base == expresiones_ast.Num(Fraction(1)):
                partes.append(expresiones_ast.Num(coef))
            elif coef == 1:
                partes.append(base)
            elif coef == -1:
                partes.append(expresiones_ast.Neg(base))
            else:
                partes.append(expresiones_ast.Mul(expresiones_ast.Num(coef), base))
        if not partes:
            return expresiones_ast.Num(Fraction(0))
        total = partes[0]
        for p in partes[1:]:
            total = expresiones_ast.Add(total, p)
        return total


def _raiz_cubica_real(a: Fraction, b: Fraction, c: Fraction):
    """Una raíz real de x³ + a·x² + b·x + c, como expresión de mx. (La forma, el
    discriminante y el motivo, en el comentario de bloque de arriba.)

    Se deprime con x = t − a/3, queda t³ + pt + q con p = b − a²/3 y
    q = 2a³/27 − ab/3 + c, y de ahí:

    · Δ = (q/2)² + (p/3)³ ≥ 0 — una sola raíz real — se escribe con radicales
      reales, t = ∛(−q/2 + √Δ) + ∛(−q/2 − √Δ). Los dos ∛ son de argumento real y
      expresiones_ast.Root da la raíz cúbica REAL también para negativos, que es justo lo que
      hace falta aquí.

    · Δ < 0 — tres raíces reales, el *casus irreducibilis* de Cardano — cualquier
      fórmula con radicales tendría que pasar por números complejos para dar una
      raíz real. Se usa la forma trigonométrica, que es real:
      t = 2√(−p/3)·cos( (1/3)·acos( −q / (2·√(−(p/3)³)) ) ).

    Devuelve (expresión, valor numérico, forma). El valor numérico no es para
    escribir: es para decidir el signo del discriminante del cuadrático que queda,
    que es la única decisión de signo que hace falta y no se puede tomar sobre una
    expresión.
    """
    p = b - a * a / Fraction(3)
    q = Fraction(2) * a ** 3 / Fraction(27) - a * b / Fraction(3) + c
    delta = (q / 2) ** 2 + (p / Fraction(3)) ** 3
    dos, tres = expresiones_ast.Num(Fraction(2)), expresiones_ast.Num(Fraction(3))
    if delta >= 0:
        sd = mvexpr_parser.raiz(2, expresiones_ast.Num(delta))
        # −q/2 ya plegado: Neg(Div(Num, Num)) escribía «−(−979/27)/2», diez nodos
        # de ruido por cada aparición de la raíz, y la raíz sale una decena de
        # veces en el cuártico.
        medio = expresiones_ast.Num(-q / 2)
        t = expresiones_ast.Add(expresiones_ast.Root(3, expresiones_ast.Add(medio, sd)), expresiones_ast.Root(3, expresiones_ast.Sub(medio, sd)))
        forma = "radicales"
    else:
        m = -p / Fraction(3)                     # m > 0 en esta rama
        raiz_m = mvexpr_parser.raiz(2, expresiones_ast.Num(m))
        # √m casi siempre es un irracional y casi nunca un número, pero cuando lo es
        # —m = 1 sale en todos los depressed con p = −3— los factores se multiplican
        # aquí en vez de dejar «2·1·cos» y «2·1³» en la respuesta.
        if isinstance(raiz_m, expresiones_ast.Num):
            escala, divisor = expresiones_ast.Num(2 * raiz_m.value), expresiones_ast.Num(2 * raiz_m.value ** 3)
        else:
            escala = expresiones_ast.Mul(dos, raiz_m)
            divisor = expresiones_ast.Mul(dos, expresiones_ast.Pow(raiz_m, tres))
        arg = expresiones_ast.Div(_neg(expresiones_ast.Num(q)), divisor)
        theta = expresiones_ast.Div(expresiones_ast.Call("acos", (arg,)), tres)
        t = expresiones_ast.Mul(escala, expresiones_ast.Call("cos", (theta,)))
        forma = "trigonometrica"
    r = expresiones_ast.Sub(t, expresiones_ast.Num(a / 3)) if a else t
    valor = mvexpr_evaluacion_especiales.evaluate(r)
    if valor is None:
        return None
    return r, complex(valor).real, forma


def _integra_cubico(poli, N, x: str, trace) -> expresiones_ast.Expr | None:
    """∫ (n₀ + n₁x + n₂x²)/(x³ + a·x² + b·x + c), con a, b, c racionales.

    Se factoriza por una raíz real cualquiera, r —da igual cuál: la descomposición
    en fracciones parciales es única para la que salga—:

        x³ + ax² + bx + c = (x − r)·(x² + u·x + v),   u = a + r,  v = b + r·u

    y el término constante cierra porque r es raíz: −r·v = −r(b + r(a+r)) = c.

    Con N = n₀ + n₁x + n₂x², igualar coeficientes en

        N/((x−r)(x²+ux+v)) = C/(x−r) + (Dx+E)/(x²+ux+v)

    da, con den = b + 2ar + 3r²:

        C = (n₀ + n₁r + n₂r²)/den,   D = n₂ − C,   E = n₁ + n₂r − C(a + 2r)

    Con a = b = 0 esto es exactamente el caso puro, con u = r, v = r² y
    den = 3r², que es la fórmula de _integra_cubico_puro. Por eso la pura es
    ahora un caso de esta y no al revés.

    Devuelve None si la raíz no se puede escribir, si el denominador no es
    invertible en el anillo, o si 4v − u² sale tan cerca de cero que la decisión
    entre arctan y logaritmo no es fiable. Con el polinomio ya libre de
    repeticiones, den = 3r² + 2ar + b = D′(r) ≠ 0 y 4v − u² ≠ 0, pero se comprueba
    en vez de suponerlo.
    """
    c, b, a = poli[0], poli[1], poli[2]
    raiz = _raiz_cubica_real(a, b, c)
    if raiz is None:
        return None
    r, valor, forma = raiz
    mod = (a, b, c)
    E0 = lambda t: _EnR((t,), mod)
    E1 = lambda t: _EnR((0, t), mod)
    E2 = lambda t: _EnR((0, 0, t), mod)
    n0, n1, n2 = (list(N) + [Fraction(0)] * 3)[:3]
    dos = Fraction(2)

    # den = 3r² + 2ar + b = D′(r), que es el denominador de C
    den = E2(Fraction(3)) + E1(dos * a) + E0(b)
    C = (E2(n2) + E1(n1) + E0(n0)).cociente(den)
    if C is None:
        return None
    D = E0(n2) - C
    E = E0(n1) + E1(n2) - (E0(a) + E1(dos)) * C      # n₁ + n₂r − C(a + 2r)
    u = E1(Fraction(1)) + E0(a)                     # a + r
    v = E1(a) + E2(Fraction(1)) + E0(b)             # b + r(a + r)
    resto = E - (D * u) / dos                       # E − Du/2

    # el signo de 4v − u² decide entre arctan y logaritmo, y no se puede tomar
    # sobre la expresión: se mide con el valor de la raíz. Es una decisión, no una
    # aproximación — lo que se escribe después es exacto con el mismo r.
    u_val = a + valor
    v_val = b + valor * u_val
    discriminante = 4 * v_val - u_val ** 2
    if abs(discriminante) <= 1e-12 * max(1.0, abs(v_val)):
        return None

    X = expresiones_ast.Sym(x)
    x2 = expresiones_ast.Pow(X, expresiones_ast.Num(dos))
    dos_mx = expresiones_ast.Num(dos)
    quad = expresiones_ast.Add(expresiones_ast.Add(x2, expresiones_ast.Mul(u.expresion(r), X)), v.expresion(r))
    total = expresiones_ast.Mul(C.expresion(r), expresiones_ast.Call("ln", (expresiones_ast.Call("abs", (expresiones_ast.Sub(X, r),)),)))
    if D.es_cero():
        trace.regla("fracciones.cubico",
                    f"{mvexpr_presentacion.text(_poly_expr(list(poli), x))} = (x − {mvexpr_presentacion.text(r)})·{mvexpr_presentacion.text(quad)}",
                    why=f"raíz real exacta por Cardano en forma {forma}, y el resto del "
                        "numero se anula contra la derivada")
        return total
    total = expresiones_ast.Add(total, expresiones_ast.Mul((D / E0(dos)).expresion(r),
                                 expresiones_ast.Call("ln", (quad,))))
    if resto.es_cero():
        return total
    if discriminante > 0:
        # ∫dx/(x²+ux+v) = (2/√(4v−u²))·atan((2x+u)/√(4v−u²)); el 2 sale de
        # completar el cuadrado, x²+ux+v = (x+u/2)² + (4v−u²)/4.
        raiz_d = expresiones_ast.Root(2, (E0(Fraction(4)) * v - u * u).expresion(r))
        total = expresiones_ast.Add(total,
                       expresiones_ast.Mul(expresiones_ast.Div(expresiones_ast.Mul(dos_mx, resto.expresion(r)), raiz_d),
                               expresiones_ast.Call("atan", (expresiones_ast.Div(expresiones_ast.Add(expresiones_ast.Mul(dos_mx, X),
                                                            u.expresion(r)),
                                                    raiz_d),))))
    else:
        # con raíces reales propias sale un log, no un arctan, y el coeficiente ya
        # no lleva el 2: es 1/√(u²−4v).
        raiz_d = expresiones_ast.Root(2, (u * u - E0(Fraction(4)) * v).expresion(r))
        dos_x_u = expresiones_ast.Add(expresiones_ast.Mul(dos_mx, X), u.expresion(r))
        cociente = expresiones_ast.Div(expresiones_ast.Sub(dos_x_u, raiz_d), expresiones_ast.Add(dos_x_u, raiz_d))
        total = expresiones_ast.Add(total, expresiones_ast.Mul(expresiones_ast.Div(resto.expresion(r), raiz_d),
                                     expresiones_ast.Call("ln", (expresiones_ast.Call("abs", (cociente,)),))))
    trace.regla("fracciones.cubico",
                f"{mvexpr_presentacion.text(_poly_expr(list(poli), x))} = (x − {mvexpr_presentacion.text(r)})·{mvexpr_presentacion.text(quad)}",
                why=f"raíz real exacta por Cardano en forma {forma}; el segundo factor "
                    "va a ln y arctan si su discriminante es positivo, y a ln y ln si "
                    "tiene raíces reales propias")
    return total


def _integra_cubico_puro(poli, N, x: str, trace) -> expresiones_ast.Expr:
    """∫ (n₀ + n₁x + n₂x²)/(x³ + a) con a el término independiente del denominador."""
    a = poli[0]
    r = expresiones_ast.Root(3, expresiones_ast.Num(-a))
    r2 = expresiones_ast.Pow(r, expresiones_ast.Num(Fraction(2)))
    X = expresiones_ast.Sym(x)
    x2 = expresiones_ast.Pow(X, expresiones_ast.Num(Fraction(2)))
    dos, tres = expresiones_ast.Num(Fraction(2)), expresiones_ast.Num(Fraction(3))
    n0, n1, n2 = (list(N) + [Fraction(0)] * 3)[:3]

    # Los tres coeficientes se simplifican aquí y no sobre la marcha, porque mx no
    # tiene álgebra: si C, D y E se montaran uno a partir del otro, lo que saldría
    # sería «(0 − 1/(3r²))/2» y «0 + 0·r − 2·(…)·r». Reducidos con r³ = a, quedan
    #
    #     C          = (n₀ + n₁r + n₂r²)/(3r²)
    #     D/2        = (2n₂r² − n₁r − n₀)/(6r²)
    #     coef. atan = (n₁r − n₀)/(r·√(3r²))
    #
    # que es lo mismo de la descomposición N/(x³+a) = C/(x−r) + (Dx+E)/(x²+rx+r²)
    # con D = n₂ − C y E = n₁ + n₂r − 2Cr, pero escrito de forma que no haya que
    # dejar sin reducir un cociente intermedio.
    num_c = _combo(((n0, expresiones_ast.Num(Fraction(1))), (n1, r), (n2, r2)))
    num_ln = _combo(((-n0, expresiones_ast.Num(Fraction(1))), (-n1, r), (2 * n2, r2)))
    num_atan = _combo(((-n0, expresiones_ast.Num(Fraction(1))), (n1, r)))
    delta = expresiones_ast.Root(2, expresiones_ast.Mul(tres, r2))          # √(3r²) = √Δ del cuadrático
    quad = expresiones_ast.Add(expresiones_ast.Add(x2, expresiones_ast.Mul(r, X)), r2)
    arctan = expresiones_ast.Call("atan", (expresiones_ast.Div(expresiones_ast.Add(expresiones_ast.Mul(dos, X), r), delta),))

    total = expresiones_ast.Mul(expresiones_ast.Div(num_c, expresiones_ast.Mul(tres, r2)), expresiones_ast.Call("ln", (expresiones_ast.Call("abs", (expresiones_ast.Sub(X, r),)),)))
    if num_ln is not None:
        total = expresiones_ast.Add(total, expresiones_ast.Mul(expresiones_ast.Div(num_ln, expresiones_ast.Mul(expresiones_ast.Num(Fraction(6)), r2)),
                                     expresiones_ast.Call("ln", (quad,))))
    if num_atan is not None:
        total = expresiones_ast.Add(total, expresiones_ast.Mul(expresiones_ast.Div(num_atan, expresiones_ast.Mul(r, delta)), arctan))
    trace.regla("fracciones.cubico",
                f"{mvexpr_presentacion.text(_poly_expr(list(poli), x))} = (x − {mvexpr_presentacion.text(r)})·{mvexpr_presentacion.text(quad)}",
                why="la raíz de x³ + a es ∛(−a) exacta; el otro factor tiene "
                    "discriminante −3r² < 0 y va a ln y arctan")
    return total


def _potencia_mx(base, k: int):
    """base^k como expresión, con los casos 0 y 1 sin nodo de más."""
    if k == 0:
        return expresiones_ast.Num(Fraction(1))
    if k == 1:
        return base
    return expresiones_ast.Pow(base, expresiones_ast.Num(Fraction(k)))


def _con_signo(su: int, e):
    """su·e con el signo fuera: −u y no (−1)·u."""
    return e if su > 0 else expresiones_ast.Neg(e)


def _neg(e):
    """−e sin dobles negaciones ni −(negativo): −(−1) es 1, no un nodo Neg."""
    if isinstance(e, expresiones_ast.Neg):
        return e.arg
    if isinstance(e, expresiones_ast.Num) and e.value < 0:
        return expresiones_ast.Num(-e.value)
    return expresiones_ast.Neg(e)


def _mul_lim(*factores):
    """Producto sin «1·x», «(−1)·x» ni «2·−x»: lo que _combo hace con las sumas.

    El signo de los Num negativos sale fuera del todo: (−3)·−x es −(3·x).
    Solo lo usa el camino cuártico, que repite cada átomo radical una decena de
    veces y no se puede permitir ni un «1·» de más.
    """
    signo = 1
    partes = []
    for f in factores:
        while isinstance(f, expresiones_ast.Neg):
            signo = -signo
            f = f.arg
        if isinstance(f, expresiones_ast.Num):
            if f.value == 0:
                return expresiones_ast.Num(Fraction(0))
            if f.value == 1:
                continue
            if f.value < 0:
                signo = -signo
                if f.value != -1:
                    partes.append(expresiones_ast.Num(-f.value))
                continue
        partes.append(f)
    if not partes:
        return expresiones_ast.Num(Fraction(signo))
    acc = partes[0]
    for p in partes[1:]:
        acc = expresiones_ast.Mul(acc, p)
    return acc if signo > 0 else _neg(acc)


def _integra_cuartico(poli, N, x: str, trace) -> expresiones_ast.Expr | None:
    """∫ (n₀+n₁x+n₂x²+n₃x³)/(x⁴+ax³+bx²+cx+d), con el cuártico mónico irreducible.

    Ferrari, pero sin cuerpo de descomposición: solo hacen falta los residuos en
    las cuatro raíces, y esos salen del anillo ℚ[t]/(P̃).

    Se deprime con x = y − a/4 —queda y⁴ + py² + qy + r— y se parte por Ferrari:
    con z la raíz real mayor de la resolvente z³ + 2pz² + (p²−4r)z − q² = 0,
    u = √z, v = ((p+z) − q/u)/2, w = ((p+z) + q/u)/2, sale
    P̃ = (y² + uy + v)(y² − uy + w) = Q₁·Q₂. La raíz mayor existe y es > 0 siempre
    que q ≠ 0: el producto de las tres es q², así que o bien hay una sola real y
    es q²/|par|² > 0, o bien hay tres y la mayor es > 0. Y _raiz_cubica_real da
    justo la mayor: con una sola raíz es esa, y con tres la trigonométrica con
    k = 0 es la de coseno mayor.

    Con c(t) = Ñ(t)/P̃′(t) mod P̃ —cuatro racionales, exactos, del _EnR de grado
    4— y cᵢ = c(yᵢ):
    · raíz real yᵢ: cᵢ·ln|y − yᵢ|.
    · par complejo α±iβ con residuo γ±iδ: γ·ln((y−α)²+β²) + 2δ·atan(β/(y−α)).
    La segunda sale de 2Re[c·ln(y − y₃)] con ln complejo: el módulo da el ln y el
    argumento el atan. El signo del atan se midió en el prototipo, no se supuso.

    Todo lo que es una decisión —z > 0, Δ₁ y Δ₂ no nulos, su signo— se mide con
    los valores numéricos; lo que se escribe es exacto. Devuelve None si algo no
    se puede decidir o si la respuesta no cabe en MAX_TEXT: mejor un UNSUPPORTED
    honesto que una expresión truncada.
    """
    d, c, b, a = (Fraction(v) for v in (poli[0], poli[1], poli[2], poli[3]))
    nn = (list(N) + [Fraction(0)] * 4)[:4]
    s = -a / 4
    Pt = _desplaza_poli([d, c, b, a, Fraction(1)], s)
    Nt = _desplaza_poli(nn + [Fraction(0)], s)[:4]
    if Pt[3]:
        return None                            # la depresión mata el cúbico o nada
    p, q, r = Pt[2], Pt[1], Pt[0]
    if not q:
        return None                            # bicuadrado: no es este camino
    rz = _raiz_cubica_real(2 * p, p * p - 4 * r, -(q * q))
    if rz is None:
        return None
    z_expr, z_val, forma = rz
    if z_val <= 1e-12 * max(1.0, abs(float(p)), abs(float(r))):
        return None                            # u = √z tiene que ser real
    dos = expresiones_ast.Num(Fraction(2))
    u = mvexpr_parser.raiz(2, z_expr)
    u_val = math.sqrt(z_val)
    medio = expresiones_ast.Div(expresiones_ast.Add(expresiones_ast.Num(p), z_expr), dos)
    sobre_u = expresiones_ast.Div(expresiones_ast.Div(expresiones_ast.Num(q), u), dos)
    v, w = expresiones_ast.Sub(medio, sobre_u), expresiones_ast.Add(medio, sobre_u)
    v_val = float((p + z_val) / 2 - (q / u_val) / 2)
    w_val = float((p + z_val) / 2 + (q / u_val) / 2)

    Y = expresiones_ast.Sym(x)
    y2 = expresiones_ast.Pow(Y, expresiones_ast.Num(Fraction(2)))
    Q1 = expresiones_ast.Add(expresiones_ast.Add(y2, expresiones_ast.Mul(u, Y)), v)
    Q2 = expresiones_ast.Add(expresiones_ast.Sub(y2, expresiones_ast.Mul(u, Y)), w)
    escala = max(1.0, abs(v_val), abs(w_val), u_val * u_val)
    D1 = u_val * u_val - 4 * v_val
    D2 = u_val * u_val - 4 * w_val
    if abs(D1) <= 1e-9 * escala or abs(D2) <= 1e-9 * escala:
        return None                            # raíz doble: P no era separable

    mod4 = (Pt[3], Pt[2], Pt[1], Pt[0])
    Pp = _EnR(tuple(Pt[k] * k for k in range(1, 5)), mod4)
    inv = uno_en(mod4).cociente(Pp)
    if inv is None:
        return None
    cres = _EnR(tuple(Nt), mod4) * inv
    coef = (tuple(cres.v) + (Fraction(0),) * 4)[:4]
    if not any(coef):
        return expresiones_ast.Num(Fraction(0))             # N = 0: la integral es 0

    total: expresiones_ast.Expr | None = None

    def suma(term):
        nonlocal total
        total = term if total is None else expresiones_ast.Add(total, term)

    qu = expresiones_ast.Div(expresiones_ast.Num(q), u)                 # q/u, que sale en cada forma
    for Q, su, cval in ((Q1, -1, v_val), (Q2, 1, w_val)):
        Dval = u_val * u_val - 4 * cval
        usu = _con_signo(su, u)
        suqu = _mul_lim(expresiones_ast.Num(Fraction(su)), qu)   # su·(q/u), con el signo fuera
        if Dval > 0:
            sigma = mvexpr_parser.raiz(2, expresiones_ast.Sub(expresiones_ast.Pow(u, dos),
                                      expresiones_ast.Mul(expresiones_ast.Num(Fraction(4)),
                                             v if su < 0 else w)))
            for sgn in (1, -1):
                yi = expresiones_ast.Div(expresiones_ast.Add(usu, _con_signo(sgn, sigma)), dos)
                ci = _combo([(coef[k], _potencia_mx(yi, k)) for k in range(4)])
                if ci is None:
                    continue
                suma(_mul_lim(ci, expresiones_ast.Call("ln", (expresiones_ast.Call("abs", (expresiones_ast.Sub(Y, yi),)),))))
        else:
            # Par complejo α±iβ con residuo γ±iδ. Las potencias de (α+iβ) se
            # escriben en formas canceladas —verificadas numéricamente antes de
            # usarlas— para que β (la raíz grande) salga una sola vez, en δ:
            #   S = σ² = 2p+z+su·2(q/u),  β = σ/2,  α = su·u/2,
            #   α²−β² = −(p+su·(q/u))/2,
            #   α³−3αβ² = −α·(z+3p+su·3(q/u))/2,
            #   3α²−β² = (z−p−su·(q/u))/2.
            # Sin cancelar, β salía tres veces y dos pares complejos no cabían
            # en MAX_TEXT; con esto, v y w solo salen en su propio ln. Y γ lleva
            # α factorizado —α salía tres veces y es la raíz mediana—.
            S = expresiones_ast.Add(expresiones_ast.Add(expresiones_ast.Num(2 * p), z_expr),
                       _mul_lim(expresiones_ast.Num(Fraction(2)), suqu))
            sigma = mvexpr_parser.raiz(2, S)
            alfa = expresiones_ast.Div(usu, dos)
            beta = expresiones_ast.Div(sigma, dos)
            re2 = expresiones_ast.Div(_neg(expresiones_ast.Add(expresiones_ast.Num(p), suqu)), dos)
            j3 = expresiones_ast.Div(_neg(expresiones_ast.Add(expresiones_ast.Add(z_expr, expresiones_ast.Num(3 * p)),
                                            _mul_lim(expresiones_ast.Num(Fraction(3)), suqu))), dos)
            im3 = expresiones_ast.Div(expresiones_ast.Sub(expresiones_ast.Sub(z_expr, expresiones_ast.Num(p)), suqu), dos)
            base_g = _combo([(coef[0], expresiones_ast.Num(Fraction(1))), (coef[2], re2)])
            k = _combo([(coef[1], expresiones_ast.Num(Fraction(1))), (coef[3], j3)])
            alfa_k = None if k is None else _mul_lim(alfa, k)
            if base_g is None:
                gamma = alfa_k
            elif alfa_k is None:
                gamma = base_g
            else:
                gamma = expresiones_ast.Add(base_g, alfa_k)
            interior = _combo([(coef[1], expresiones_ast.Num(Fraction(1))),
                               (coef[2], expresiones_ast.Mul(dos, alfa)), (coef[3], im3)])
            delta = None if interior is None else _mul_lim(beta, interior)
            if gamma is not None:
                suma(_mul_lim(gamma, expresiones_ast.Call("ln", (Q,))))
            if delta is not None:
                suma(_mul_lim(expresiones_ast.Mul(dos, delta),
                              expresiones_ast.Call("atan", (expresiones_ast.Div(beta, expresiones_ast.Sub(Y, alfa)),))))
    if total is None:
        return expresiones_ast.Num(Fraction(0))
    if a:
        # vuelta a x: y = x + a/4. De un solo paso —substitute no reescribe lo
        # que mete— y las raíces no llevan y, así que solo se mueven las cuatro
        # y sueltas de los ln y los atan.
        total = mvexpr_walk.substitute(total, x, expresiones_ast.Add(Y, expresiones_ast.Num(a / 4)))
    try:
        mvexpr_presentacion.text(total)
    except ValidationError:
        # No cabe en MAX_TEXT: mejor un UNSUPPORTED honesto que una respuesta
        # truncada. Solo se captura el límite de tamaño, no fallos de
        # construcción —esos tienen que verse—.
        return None
    trace.regla("fracciones.cuartico",
                f"{mvexpr_presentacion.text(_poly_expr(list(poli), x))} = ({mvexpr_presentacion.text(Q1)})·({mvexpr_presentacion.text(Q2)})",
                why=f"Ferrari con z la raíz real mayor de la resolvente ({forma}); "
                    "los residuos salen del anillo ℚ[t]/(P̃) y cada raíz real va a "
                    "ln, cada par complejo a ln y atan")
    return total


def _integra_cuartico_factor(poli, N, x: str, trace) -> expresiones_ast.Expr:
    """Un factor cuártico sin repeticiones: bicuadrado por su tabla, general por
    Ferrari, y si no cabe por suma sobre sus raíces. Lo que no es ni una cosa
    ni la otra se dice, no se integra a ojo."""
    if _bicuadrada(list(poli)):
        return _integra_bicuadrada(poli, N, x, trace)
    if _es_cuartico(poli):
        primitiva = _integra_cuartico(poli, N, x, trace)
        if primitiva is None:
            # La matemática sale pero la respuesta no cabe: la suma sobre las
            # raíces dice lo mismo en 300 caracteres. No es un apaño, es la
            # misma identidad (residuos) en otra notación.
            return _termino_raices(poli, N, x, trace)
        return primitiva
    raise _no("el factor " + mvexpr_presentacion.text(_poly_expr(list(poli), x)) +
              " no es un cuártico mónico")


def _termino_raices(poli, N, x: str, trace) -> expresiones_ast.Expr:
    """∫N/P con P libre de repeticiones, como suma sobre sus raíces (RootSum).

    Con P sin repeticiones, N/P = Σ_r N(r)/P′(r)·1/(y−r) y la primitiva es
    Σ_r N(r)/P′(r)·ln(y−r), con logaritmo complejo —con ln|·| y residuo complejo
    la derivada daría Re(1/(y−r)) y no cuadraría; eso se midió en el prototipo—.
    El nodo se evalúa a la parte real de la suma, que siempre es primitiva real.
    No hay traslación ni ramas: vale para cualquier grado y cualquier forma, y
    ocupa lo que el polinomio más el cuerpo, no lo que los radicales repetidos.

    Quien llama ya dividió (grado N < grado P); si no, o si P tiene repeticiones,
    se dice en vez de integrarlo mal: con repeticiones los residuos no valen y
    hace falta Hermite primero.
    """
    P = [Fraction(c) for c in poli]
    Nn = [Fraction(c) for c in N]
    if len(Nn) >= len(P):
        raise _no("la suma sobre raíces necesita grado N < grado P: dividir primero")
    if len(RZ._mcd(P, RZ._deriv(P))) > 1:
        raise _no("la suma sobre raíces necesita P sin repeticiones: Hermite primero")
    lider = P[-1]
    P = [c / lider for c in P]
    Nn = [c / lider for c in Nn]
    # ligada; substitute/variables/evaluate la tratan como tal, así que aunque el
    # integrando traiga una r libre no se tocan. Y si se integra respecto de r,
    # la ligada es s para no dejar la respuesta sin variable libre visible.
    r = "r" if x != "r" else "s"
    Y = expresiones_ast.Sym(x)
    Nt = _poly_expr(Nn, r)
    Pp = _poly_expr([P[k] * k for k in range(1, len(P))], r)
    cuerpo = expresiones_ast.Mul(expresiones_ast.Div(Nt, Pp), expresiones_ast.Call("ln", (expresiones_ast.Sub(Y, expresiones_ast.Sym(r)),)))
    nodo = expresiones_ast.RootSum(_poly_expr(P, r), r, cuerpo)
    trace.regla("fracciones.raices",
                f"Σ sobre las raíces de {mvexpr_presentacion.text(_poly_expr(P, x))}",
                why="fracciones parciales sobre el cuerpo de descomposición, escritas "
                    "sin desarrollar: cada raíz aporta su residuo por su logaritmo")
    return nodo


def _integra_bicuadrada(poli, N, x: str, trace) -> expresiones_ast.Expr:
    """∫ (n₀ + n₁x + n₂x² + n₃x³)/(x⁴ + Px² + s²) con Q± = x² ± αx + s, α = √k,
    k = 2s − P, y Δ = 2s + P el discriminante (cambiado de signo) de los dos.

    Fracciones simples sobre ℚ(α), resueltas a mano: con u = n₃/2,
    v = (n₂ − n₀/s)/(2k), w = n₀/(2s), z = (n₁ − s·n₃)/(2k),
        N/D = ((u − vα)x + (w − zα))/Q₊ + ((u + vα)x + (w + zα))/Q₋,
    y cada una por su tabla. Agrupando, con g = w + vk/2 y h = z + u/2:
        ∫ = (u/2)·ln D − (vα/2)·ln(Q₊/Q₋)
            + (2g/√Δ)·[atan((2x + α)/√Δ) + atan((2x − α)/√Δ)]
            + (2hα/√Δ)·[atan((2x − α)/√Δ) − atan((2x + α)/√Δ)].

    Si s² no es un cuadrado racional, los coeficientes ya no son racionales y se
    resuelve sobre ℚ(√s², √(2s²)) con la aritmética de algebraico. Es el camino de
    x⁴ + 2 y compañía; sin él, UNSUPPORTED.

    La guarda de forma no estaba y hacía falta desde que el cuártico general es
    un factor más: sin ella, un x⁴+x+1 aplicaba la fórmula del bicuadrado y salía
    una respuesta incorrecta en vez de un UNSUPPORTED. Hoy es inalcanzable por el
    camino de ℚ —factoriza solo deja pasar bicuadrados—, pero lo inalcanzable hoy
    es el fallo silencioso de mañana."""
    if not _bicuadrada(list(poli)):
        raise _no("el cuártico " + mvexpr_presentacion.text(_poly_expr(list(poli), x)) +
                  " no es x⁴ + Px² + s²: no es bicuadrado")
    if _biquedrada_irracional(poli):
        return _integra_bicuadrada_algebraica(poli, N, x, trace)
    P = poli[2]
    s = _raiz_racional(poli[0])
    n0, n1, n2, n3 = N
    k, m = 2 * s - P, 2 * s + P
    u, v, w, z = n3 / 2, (n2 - n0 / s) / (2 * k), n0 / (2 * s), (n1 - s * n3) / (2 * k)
    g, h = w + v * k / 2, z + u / 2
    X = expresiones_ast.Sym(x)
    alfa, raiz = expresiones_ast.Root(2, expresiones_ast.Num(k)), expresiones_ast.Root(2, expresiones_ast.Num(m))
    x2 = expresiones_ast.Pow(X, expresiones_ast.Num(Fraction(2)))
    Qmas = expresiones_ast.Add(expresiones_ast.Add(x2, expresiones_ast.Mul(alfa, X)), expresiones_ast.Num(s))
    Qmenos = expresiones_ast.Add(expresiones_ast.Sub(x2, expresiones_ast.Mul(alfa, X)), expresiones_ast.Num(s))
    dosx = expresiones_ast.Mul(expresiones_ast.Num(Fraction(2)), X)
    at_mas = expresiones_ast.Call("atan", (expresiones_ast.Div(expresiones_ast.Add(dosx, alfa), raiz),))
    at_menos = expresiones_ast.Call("atan", (expresiones_ast.Div(expresiones_ast.Sub(dosx, alfa), raiz),))
    partes = []
    if u:
        partes.append(expresiones_ast.Mul(_num(u / 2), expresiones_ast.Call("ln", (_poly_expr(list(poli), x),))))
    if v:
        partes.append(expresiones_ast.Mul(expresiones_ast.Mul(_num(-v / 2), alfa), expresiones_ast.Call("ln", (expresiones_ast.Div(Qmas, Qmenos),))))
    if g:
        partes.append(expresiones_ast.Mul(expresiones_ast.Div(_num(2 * g), raiz), expresiones_ast.Add(at_mas, at_menos)))
    if h:
        partes.append(expresiones_ast.Mul(expresiones_ast.Div(expresiones_ast.Mul(_num(2 * h), alfa), raiz), expresiones_ast.Sub(at_menos, at_mas)))
    trace.regla("fracciones.bicuadrada",
                f"{mvexpr_presentacion.text(_poly_expr(list(poli), x))} = ({mvexpr_presentacion.text(Qmas)})·({mvexpr_presentacion.text(Qmenos)})",
                why="(x² + s)² − (2s − P)·x²: diferencia de cuadrados sobre ℝ; los dos "
                    "factores no tienen raíces reales y cada fracción va a ln y arctan")
    total = partes[0] if partes else expresiones_ast.Num(Fraction(0))
    for p_ in partes[1:]:
        total = expresiones_ast.Add(total, p_)
    return total


def _es_cubico(D) -> bool:
    """x³ + a·x² + b·x + c, mónico y con c ≠ 0. Si c = 0 hay raíz racional y lo
    cubre el camino de siempre."""
    return len(D) == 4 and D[3] == 1 and bool(D[0])


def _es_cuartico(D) -> bool:
    """x⁴ + a·x³ + b·x² + c·x + d, mónico. Si d = 0 hay raíz racional y lo cubre
    el camino de siempre; si no es mónico, quien llama ya dividió por el líder."""
    return len(D) == 5 and D[4] == 1 and bool(D[0])


def _desplaza_poli(coefs, s):
    """P(y+s) como lista de Fraction. coefs[k] es el de y^k.

    Es la traslación que deprime el cuártico (x = y − a/4) y la que lleva el
    numerador con él: Ñ(y) = N(y − a/4). Binomio puro, sin mx de por medio.
    """
    n = len(coefs)
    out = [Fraction(0)] * n
    for j, cj in enumerate(coefs):
        if not cj:
            continue
        for k in range(j + 1):
            out[k] += cj * Fraction(math.comb(j, k)) * s ** (j - k)
    return out


def _integra_bicuadrada_algebraica(poli, N, x: str, trace) -> expresiones_ast.Expr:
    """∫ N/(x⁴ + Q) con Q racional positivo que no es cuadrado racional.

    Con P = 0 se tiene s = √Q, k = Δ = 2s, así que los dos discriminantes
    coinciden y solo hace falta un radical anidado, α = √(2√Q). Los coeficientes
    u, v, w, z, g, h de _integra_bicuadrada salen como elementos de la torre
    ℚ(√Q, √(2√Q)); la fórmula es la misma, verificada contra SymPy para
    Q = 2, 3, 5, 6 y numeradores de grado 0 a 3.
    """
    from academic_core.domain.circuits.mathlab import numeros_algebraicos as AL

    Q = poli[0]
    torre = AL.con_segundo(Q, 0, 2)          # a = Q, b = 2√Q
    dos = AL.Elem.racional(torre, 2)
    s = AL.Elem(torre, q=1)                    # √Q
    alfa = AL.Elem(torre, r=1)                 # √(2√Q) = √(2s) = √(Δ)

    n0, n1, n2, n3 = N
    n0, n1, n2, n3 = (AL.Elem.racional(torre, n) for n in (n0, n1, n2, n3))
    k = dos * s
    u = n3 / dos
    v = (n2 - n0 / s) / (dos * k)
    w = n0 / (dos * s)
    z = (n1 - s * n3) / (dos * k)
    g = w + v * k / dos
    h = z + u / dos

    X = expresiones_ast.Sym(x)
    x2 = expresiones_ast.Pow(X, expresiones_ast.Num(Fraction(2)))
    am = _raiz_a_mx(alfa, torre)
    Qmas = expresiones_ast.Add(expresiones_ast.Add(x2, expresiones_ast.Mul(am, X)), _raiz_a_mx(s, torre))
    Qmenos = expresiones_ast.Add(expresiones_ast.Sub(x2, expresiones_ast.Mul(am, X)), _raiz_a_mx(s, torre))
    dosx = expresiones_ast.Mul(expresiones_ast.Num(Fraction(2)), X)
    # (2x ± α)/α. No se simplifica a 2x/α ± 1 porque el motor no divide raíces,
    # y tampoco hace falta: el verificador deriva la expresión tal cual.
    at_mas = expresiones_ast.Call("atan", (expresiones_ast.Div(expresiones_ast.Add(dosx, am), am),))
    at_menos = expresiones_ast.Call("atan", (expresiones_ast.Div(expresiones_ast.Sub(dosx, am), am),))

    partes = []
    if u:
        partes.append(expresiones_ast.Mul(_raiz_a_mx(u / dos, torre),
                             expresiones_ast.Call("ln", (_poly_expr(list(poli), x),))))
    if v:
        # −(v/2)·α·ln(Q₊/Q₋): el α va multiplicando, no se cae
        partes.append(expresiones_ast.Mul(expresiones_ast.Mul(expresiones_ast.Neg(_raiz_a_mx(v / dos, torre)), am),
                             expresiones_ast.Call("ln", (expresiones_ast.Div(Qmas, Qmenos),))))
    if g:
        partes.append(expresiones_ast.Mul(expresiones_ast.Div(_raiz_a_mx(dos * g, torre), am),
                             expresiones_ast.Add(at_mas, at_menos)))
    if h:
        # era (2h·α)/√Δ y aquí √Δ = α, así que los dos α se cancelan y queda 2h
        partes.append(expresiones_ast.Mul(_raiz_a_mx(dos * h, torre),
                             expresiones_ast.Sub(at_menos, at_mas)))
    trace.regla("fracciones.bicuadrada_irracional",
                f"{mvexpr_presentacion.text(_poly_expr(list(poli), x))} = ({mvexpr_presentacion.text(Qmas)})·({mvexpr_presentacion.text(Qmenos)})",
                why="x⁴ + Q = (x² + s)² − 2s·x² con s = √Q: diferencia de cuadrados sobre "
                    f"ℝ; los coeficientes ya no son racionales y se calculan en ℚ(√{Q}, √(2√{Q})) "
                    "con aritmética exacta, sin decimales por el camino")
    total = partes[0] if partes else expresiones_ast.Num(Fraction(0))
    for p_ in partes[1:]:
        total = expresiones_ast.Add(total, p_)
    return total
