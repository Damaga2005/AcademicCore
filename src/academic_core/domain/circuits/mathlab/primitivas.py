# SPDX-License-Identifier: MIT
"""ML-2 (T8): primitives done the way the exam writes them.

Partial fractions (exam type 9)
-------------------------------

N/D with rational coefficients: polynomial division first; then D is factored
over ℚ — rational roots with multiplicity, and what is left must be a product of
irreducible quadratics (degree 2 left: irreducible by its discriminant; degree 4:
tried as a product of two monic quadratics with rational coefficients). The
ansatz

    Σ Aᵢⱼ/(x − rᵢ)ʲ + Σ (Bₖ·x + Cₖ)/qₖ(x)

is turned into a LINEAR SYSTEM for the unknowns by equating coefficients, solved
exactly by the ℚ-linear engine, and every piece integrated by its table formula:

    ∫ A/(x − r) = A·ln|x − r|,   ∫ A/(x − r)ʲ = −A/((j − 1)(x − r)^(j−1)),
    ∫ (Bx + C)/(x² + px + q) = (B/2)·ln(x² + px + q)
                               + (C − Bp/2)·(2/√Δ)·atan((2x + p)/√Δ),  Δ = 4q − p².

Trigonometric/hyperbolic substitution (exam type 10)
----------------------------------------------------

k·(a·x² + b·x + c)^(±1/2): completing the square, u = x + b/(2a), it is one of
√(m² − u²), √(u² + m²), √(u² − m²) (times √|a|), and the substitution
u = m·sen t, u = m·senh t or u = m·cosh t is written, with why it removes the root.

Every result is verified by differentiating it back (numerically, at seeded points
of its domain).
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from fractions import Fraction

from academic_core.domain.circuits.mathlab import latex_expr as LX
from academic_core.domain.circuits.mathlab import limite as LM
from academic_core.domain.circuits.mathlab import mvexpr as mx
from academic_core.domain.circuits.mathlab import raices as RZ
from academic_core.domain.circuits.mathlab.trace import Trace
from academic_core.errors import UnsupportedError, ValidationError



def _integrando(entera, N, D, x: str) -> mx.Expr:
    """``entera + N/D``: el integrando que las fracciones simples descomponen."""
    f = mx.Div(_poly_expr(list(N), x), _poly_expr(list(D), x))
    if entera is not None and any(entera):
        f = mx.Add(_poly_expr(list(entera), x), f)
    return f


def _tex_frac(entera, N, D, x: str, primitiva) -> str:
    """``∫ (entera + N/D) dx = F + C`` (todo o nada)."""
    try:
        f = _integrando(entera, N, D, x)
    except Exception:  # noqa: BLE001 - coeficientes que no caben en una expresión
        return ""
    return LX.integral_igual(f, x, primitiva, mas_c=True)


def _tex_desc(entera, N, D, x: str, desc: str) -> str:
    """``entera + N/D = descomposición`` (todo o nada)."""
    try:
        f = LX.latex_o_vacio(_integrando(entera, N, D, x))
    except Exception:  # noqa: BLE001
        return ""
    return LX.une(f, LX.de_texto(desc))


def _tex_division(N0, D, entera, resto, x: str) -> str:
    """``N/D = cociente + resto/D`` (todo o nada)."""
    try:
        izq = LX.latex_o_vacio(mx.Div(_poly_expr(list(N0), x), _poly_expr(list(D), x)))
        der = LX.latex_o_vacio(_integrando(entera, resto, D, x))
    except Exception:  # noqa: BLE001
        return ""
    return LX.une(izq, der)


def _tex_fact(D, x: str, lider, texto_fact: str) -> str:
    """``D(x) = líder·(factores)`` (todo o nada)."""
    try:
        d = LX.latex_o_vacio(_poly_expr(list(D), x))
    except Exception:  # noqa: BLE001
        return ""
    return LX.une(d, LX.de_texto(f"{lider}*" + texto_fact.replace(" · ", "*")))

def _no(m: str) -> UnsupportedError:
    return UnsupportedError(f"UNSUPPORTED: {m}")


def _num(q) -> mx.Expr:
    """Un coeficiente como expresión: los racionales con su signo, y los
    elementos de una torre con sus generadores sin desarrollar."""
    if hasattr(q, "t"):                       # Elem de algebraico
        return _raiz_a_mx(q, q.t)
    q = Fraction(q)
    return mx.Num(q) if q >= 0 else mx.Neg(mx.Num(-q))


def _desplaza(X: mx.Expr, r: Fraction) -> mx.Expr:
    """x − r written as x, x − r or x + |r|."""
    if r == 0:
        return X
    return mx.Sub(X, mx.Num(r)) if r > 0 else mx.Add(X, mx.Num(-r))


def _poly_expr(c, x: str) -> mx.Expr:
    """El polinomio de coeficientes c como expresión, tolerando coeficientes
    algebraicos: sobre la extensión no todo cabe en un mx.Num.

    Los racionales entran con su signo de fuera, como «a − b». Los algebraicos no:
    un elemento de la torre no tiene orden con el que decidir eso, y _num ya
    escribe el signo dentro, así que se suman tal cual.
    """
    total = None
    for k in range(len(c) - 1, -1, -1):
        if c[k] == 0:
            continue
        pot = mx.Num(Fraction(1)) if k == 0 else (mx.Sym(x) if k == 1 else
                                                  mx.Pow(mx.Sym(x), mx.Num(Fraction(k))))
        if hasattr(c[k], "t"):
            # algebraico: no hay orden con el que decidir entre + y −, pero _num
            # deja el signo de fuera cuando lo hay, y eso basta para restarlo
            coef = _num(c[k])
            negativo = isinstance(coef, mx.Neg)
            coef = coef.arg if negativo else coef
            t = coef if k == 0 else (pot if coef == mx.Num(Fraction(1)) else mx.Mul(coef, pot))
            if total is None:
                total = mx.Neg(t) if negativo else t
            else:
                total = mx.Sub(total, t) if negativo else mx.Add(total, t)
            continue
        t = mx.Num(abs(c[k])) if k == 0 else (pot if abs(c[k]) == 1 else
                                              mx.Mul(mx.Num(abs(c[k])), pot))
        if total is None:
            total = t if c[k] > 0 else mx.Neg(t)
        else:
            total = mx.Add(total, t) if c[k] > 0 else mx.Sub(total, t)
    return total if total is not None else mx.Num(Fraction(0))


def _fracciones_extension_externa(entera, N, D, x: str, trace) -> "Fracciones":
    """El camino sobre ℚ(√d), envuelto en el mismo tipo que el de ℚ para que quien
    llama no tenga que saber por dónde se resolvió."""
    integral = [Fraction(0)] + [c / (k + 1) for k, c in enumerate(entera)]
    base = _poly_expr(integral, x) if any(integral) else mx.Num(Fraction(0))
    bloques, ext = _fracciones_extension(N, D, x, trace)
    primitiva = mx.Add(base, ext) if any(integral) else ext
    frac = Fracciones(entera, [("ext", tuple(poli), tuple(num)) for poli, num in bloques],
                      primitiva)
    trace.regla("fracciones.primitiva", f"∫ = {mx.text(primitiva)} + C",
                latex=_tex_frac(entera, N, D, x, primitiva),
                why="cada fracción tiene primitiva de tabla, con los coeficientes "
                    "algebraicos 그대로 sobre la torre")
    return frac


def _resta(a, b):
    """Resta de polinomios sobre el cuerpo de los coeficientes, sin quitar ceros."""
    n = max(len(a), len(b))
    return [(a[k] if k < len(a) else a[0] * 0) - (b[k] if k < len(b) else b[0] * 0)
            for k in range(n)]


def _mul(a, b):
    r = [Fraction(0)] * (len(a) + len(b) - 1)
    for i, x in enumerate(a):
        for j, y in enumerate(b):
            r[i + j] += x * y
    return r


def _pow(a, k):
    r = [Fraction(1)]
    for _ in range(k):
        r = _mul(r, a)
    return r


# ---------------------------------------------------------------------------
# factoring over ℚ
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Factor:
    poli: tuple[Fraction, ...]      # monic, degree 1 or 2
    multiplicidad: int


def factoriza(D: list[Fraction]) -> tuple[Fraction, list[Factor]]:
    D = RZ._recorta(list(D))
    lider = D[-1]
    p = [c / lider for c in D]
    return lider, _factores_con_multiplicidad(p)


def _factores_con_multiplicidad(p):
    """Los factores irreducibles de p con su multiplicidad.

    Antes de factorizar nada se separa la parte repetida: con g = mcd(p, p′) se
    tiene p = g·(p/g), y p/g es libre de repeticiones. Factorizar p entero a pelo
    solo funcionaba para el caso p = q^k con q cuadrática —el único que estaba
    escrito— y cualquier otra potencia, como (x⁴+1)², se quedaba sin factorizar.
    """
    g = RZ._mcd(p, RZ._deriv(p))
    if len(g) <= 1:
        return _factoriza_mono(p)
    h, resto = RZ._divmod(p, g)
    if any(resto):
        return _factoriza_mono(p)
    salida = _factores_con_multiplicidad(list(h))
    for f in _factores_con_multiplicidad(list(g)):
        salida = _fusiona(f, salida)
    return salida


def _fusiona(f: "Factor", salida: list["Factor"]) -> list["Factor"]:
    for i, g in enumerate(salida):
        if g.poli == f.poli:
            return salida[:i] + [Factor(g.poli, g.multiplicidad + f.multiplicidad)] + salida[i + 1:]
    return salida + [f]


def _factoriza_mono(p):
    """Factoriza un polinomio que ya se sabe libre de repeticiones.

    Devuelve solo la lista de factores, todos mónicos: el coeficiente líder se
    queda en factoriza, que es quien lo compone con el denominador entero.
    """
    p = [c / p[-1] for c in p]
    factores: list[Factor] = []
    raices = RZ.raices_polinomio(p).raices
    for r in raices:
        q = mx.exact_value(r.valor) if r.exacta else None
        if q is None:
            continue
        m = 0
        while len(p) > 1 and RZ._eval(p, q) == 0:
            p, _ = RZ._divmod(p, [-q, Fraction(1)])
            m += 1
        if m:
            factores.append(Factor((-q, Fraction(1)), m))
    p = [c / p[-1] for c in p]
    if len(p) == 1:
        return factores
    if len(p) == 3:
        return factores + [Factor(tuple(p), 1)]
    if len(p) == 5:
        # x⁴ + … = (x² + a x + b)(x² + c x + d) sobre ℚ: la búsqueda está en
        # _split_cuadratico_Q, y aquí solo se acepta si los dos cuadráticos no
        # tienen raíces reales —los de raíces reales van por otro camino—.
        split = _split_cuadratico_Q(p)
        if split is not None:
            q1, q2 = split
            if all(x[1] ** 2 - 4 * x[0] < 0 for x in (q1, q2)):
                return factores + [Factor(q1, 1), Factor(q2, 1)]
    return factores + _sin_raices_racionales(p, ya_hay=bool(factores))


def _raiz_racional(q: Fraction) -> Fraction | None:
    if q < 0:
        return None
    n, d = math.isqrt(q.numerator), math.isqrt(q.denominator)
    return Fraction(n, d) if n * n == q.numerator and d * d == q.denominator else None


def _divide(p: list[Fraction], q) -> list[Fraction] | None:
    cociente, r = RZ._divmod(p, list(q))
    return None if any(r) else cociente


def _bicuadrada(p) -> bool:
    """x⁴ + P·x² + s² con s ∈ ℚ⁺ y |P| < 2s: irreducible sobre ℚ (si no, ya se habría
    partido), pero x⁴ + P·x² + s² = (x² + s)² − (2s − P)·x² = (x² + αx + s)(x² − αx + s)
    con α = √(2s − P) sobre ℝ, y los dos factores sin raíces reales (Δ = 2s + P > 0).

    También acepta Q = s² con s irracional (Q racional positivo que no es cuadrado
    racional) cuando P = 0: entonces k = Δ = 2s y sale un solo radical anidado,
    √(2√Q), que cabe en ℚ(√Q, √(2√Q)). Con P ≠ 0 haría falta además √(2s + P), un
    tercer generador, y eso no está.
    """
    if len(p) != 5 or p[1] or p[3] or p[4] != 1:
        return False
    Q = p[0]
    s = _raiz_racional(Q)
    if s is not None:
        return s > 0 and abs(p[2]) < 2 * s
    # s irracional: solo con P = 0, y Q > 0 para que √Q sea real
    return Q > 0 and p[2] == 0


def _biquedrada_irracional(p) -> bool:
    """El caso que necesita aritmética algebraica: Q no es cuadrado racional."""
    return (len(p) == 5 and not p[1] and not p[3] and p[4] == 1
            and p[0] > 0 and p[2] == 0 and _raiz_racional(p[0]) is None)


def _sin_raices_racionales(p: list[Fraction], ya_hay: bool = False) -> list[Factor]:
    """Lo que queda sin raíces racionales, partido en cuadráticos sobre ℚ y, a lo
    sumo, cuárticos bicuadrados x⁴ + Px² + s². Las raíces complejas (Durand-Kerner)
    solo PROPONEN los factores, x² − 2Re(z)·x + |z|² por cada par conjugado y sus
    productos dos a dos; cada uno se acepta solo si divide EXACTAMENTE en ℚ.

    ``ya_hay`` dice si _factoriza_mono ya encontró factores lineales o
    cuadráticos antes de llamar: el resto grande solo se acepta como factor
    «raíces» cuando es mixto. El puro (x⁸+1) tiene que seguir levantando para
    que lo coja la extensión, que lo parte bonito sobre ℚ(√2); si se aceptara
    aquí saldría opaco por RootSum siendo correcto, que es peor.
    """
    from academic_core.domain.circuits.mathlab import algebra as AL

    falla = _no("el denominador no se factoriza sobre ℚ en lineales, cuadráticos "
                "irreducibles y cuárticos x⁴ + px² + s²")
    if len(RZ._mcd(p, [c * k for k, c in enumerate(p)][1:])) > 1:
        raise falla          # factores repetidos: fuera de este camino
    if len(p) == 5 and p[4] == 1 and _split_cuadratico_Q(p) is None:
        # Cuártico mónico irreducible sobre ℚ: sin raíces racionales —ya
        # extraídas— y sin parte cuadrática sobre ℚ, que es lo que
        # _split_cuadratico_Q acaba de comprobar. Se acepta como factor y lo
        # integra Ferrari. Las raíces reales NO se rechazan aquí: Ferrari no
        # parte cuadrática sobre ℚ, que es lo que _split_cuadratico_Q acaba de
        # comprobar. Se acepta como factor y lo integra Ferrari. Las raíces reales
        # NO se rechazan aquí: Ferrari no necesita cuadráticos sobre ℚ, y con dos
        # raíces reales irracionales el cuártico sigue siendo irreducible.
        # Lo que sí se rechaza es el reducible con cuadráticas de raíces reales,
        # como (x²−2)(x²−3): ese tiene split y sigue yendo por la extensión.
        # Se devuelve antes de Durand-Kerner, que aquí no hace falta para nada.
        return [Factor(tuple(p), 1)]
    zs = AL.raices_complejas(p)
    if len(p) < 7 and any(abs(z.imag) <= 1e-9 for z in zs):
        raise falla          # raíz real irracional: no da un cuadrático sobre ℚ
        # (con grado ≥ 6 no se rechaza: la suma sobre raíces no necesita
        # cuadráticos sobre ℚ y vale igual con raíces reales)
    pares = [(-2 * z.real, abs(z) ** 2) for z in zs if z.imag > 0]

    def q(*c):
        return tuple(Fraction(v).limit_denominator(10 ** 6) for v in c)
    factores: list[Factor] = []
    restantes = []
    for b, c in pares:
        cand = q(c, b, 1)
        if len(p) == 3 and cand == tuple(p):
            factores.append(Factor(cand, 1))
            p = [Fraction(1)]
            continue
        cociente = _divide(p, cand) if len(p) > 3 else None
        if cociente is not None:
            factores.append(Factor(cand, 1))
            p = cociente
        else:
            restantes.append((b, c))
    usados: set[int] = set()
    for i, (b1, c1) in enumerate(restantes):
        for j in range(i + 1, len(restantes)):
            if len(p) <= 5 or i in usados or j in usados:
                continue
            b2, c2 = restantes[j]
            cand = q(c1 * c2, b1 * c2 + b2 * c1, c1 + c2 + b1 * b2, b1 + b2, 1)
            cociente = _divide(p, cand) if _bicuadrada(list(cand)) else None
            if cociente is not None:
                factores.append(Factor(cand, 1))
                usados |= {i, j}
                p = cociente
    if len(p) == 5 and _bicuadrada(p):
        factores.append(Factor(tuple(p), 1))
        p = [Fraction(1)]
    if len(p) >= 7 and p[-1] == 1 and (ya_hay or factores):
        # Resto grande (grado ≥ 6) en denominador MIXTO —ya salió algo por
        # lineales o por pares exactos— que integra la suma sobre sus raíces.
        # Da igual si es irreducible o si trae cuadráticas con raíces reales:
        # los residuos no lo miran. El puro no se acepta aquí aunque cumpla
        # todo lo demás: x⁸+1 lo parte la extensión y x⁶+x+1 lo coge el fallback,
        # y en los dos casos opacarlo por RootSum sería correcto y peor.
        factores.append(Factor(tuple(p), 1))
        p = [Fraction(1)]
    if len(p) != 1:
        raise falla
    return factores


def _coef_txt(a: Fraction) -> str:
    return str(a) if a.denominator == 1 and a >= 0 else f"({a})"


def _candidatos(c0: Fraction) -> list[Fraction]:
    num, den = abs(c0.numerator), c0.denominator
    salida = set()
    for a in RZ._divisores(num):
        for b in RZ._divisores(den):
            salida.update((Fraction(a, b), Fraction(-a, b)))
    return sorted(salida)


# ---------------------------------------------------------------------------
# factorization over a quadratic extension
# ---------------------------------------------------------------------------
#
# Some denominators are irreducible over ℚ but not over ℚ(√d): x⁸+1 is the
# clearest, since x⁸+1 = (x⁴+√2·x²+1)(x⁴−√2·x²+1) and neither factor has rational
# coefficients. There is no general algorithm here — this is a search for factors
# of the shapes that actually occur, with coefficients of the form
# (rational + rational·√d) and rationals drawn from the divisors of the constant
# term, exactly as the ℚ search does. If nothing divides exactly, it gives up and
# says so: a factorization that is wrong is worse than none.

#: d tried, in order. Small radicands first: √2, √3 and friends are the ones that
#: show up in real polynomials.
_D_EXTENSION = (2, 3, 5, 6, 7, 10, 11, 13, 14, 15)


def _candidatos_extension(torre, c0: Fraction) -> list:
    """r + s·√d, con r entre los divisores del término independiente y s en {0,±1}.

    El 0 va incluido a propósito aunque no sea divisor: en x⁸+1 el coeficiente
    que hace falta es b = √2 = 0 + 1·√2, y con solo divisores se quedaba fuera
    justamente el candidato bueno.
    """
    from academic_core.domain.circuits.mathlab import algebraico as AL

    salida = []
    for r in (Fraction(0),) + tuple(_candidatos(c0)):
        for s in (Fraction(0), Fraction(1), Fraction(-1)):
            salida.append(AL.Elem(torre, r, s))
    return salida


def _candidato_bicuadrado(grado: int, b, constante):
    """x^grado + b·x^(grado−2) + constante, en el cuerpo de b.

    Mónico y con el mismo término independiente que el polinomio que se quiere
    partir —en x⁸+1, los dos factores son mónicos y de término independiente 1—.
    None si el grado es impar.
    """
    if grado % 2 or grado < 2:
        return None
    cero = b * 0
    f = [cero] * (grado + 1)
    f[0] = cero + constante
    f[grado - 2] = b
    f[grado] = cero + 1
    return f


def _es_monica(p) -> bool:
    from academic_core.domain.circuits.mathlab import algebraico as AL
    return bool(p) and p[-1] == AL.Elem.racional(p[-1].t, 1)


def _grado_mcd(a, b) -> int:
    return len(RZ._mcd(a, b)) - 1


def _factoriza_extension(p: list[Fraction]):
    """Parte p sobre ℚ(√d) para los d pequeños. Devuelve la lista de factores,
    o None si no encuentra ninguna partición exacta."""
    from academic_core.domain.circuits.mathlab import algebraico as AL

    n = len(p) - 1
    if n < 2 or n % 2 or n > 8:
        return None
    for d in _D_EXTENSION:
        torre = AL.Torre(Fraction(d))
        for medio in range(2, n // 2 + 1):
            for b in _candidatos_extension(torre, p[0]):
                f = _candidato_bicuadrado(medio, b, p[0])
                if f is None:
                    continue
                cociente, resto = RZ._divmod(p, f)
                if resto or len(cociente) - 1 != n - medio:
                    continue
                # mcd de grado 0 = constante = coprimos, que es lo que exige una
                # descomposición en fracciones parciales simples
                if not _es_monica(cociente) or _grado_mcd(cociente, f) != 0:
                    continue
                return [Factor(tuple(f), 1), Factor(tuple(cociente), 1)]
    return None


# ---------------------------------------------------------------------------
# partial fractions over ℚ(√d)
# ---------------------------------------------------------------------------
#
# Con los factores de _factoriza_extension en la mano, queda el sistema lineal.
# No se puede reutilizar lineal.resolver_sistema: sus incógnitas son racionales y
# aquí son elementos de la torre. Por eso la eliminación va aquí, sobre la misma
# aritmética que ya usa el resto del camino.


def _como_elem(v, torre):
    """Un coeficiente como elemento de la torre, venga de donde venga."""
    from academic_core.domain.circuits.mathlab import algebraico as AL

    return v if isinstance(v, AL.Elem) else AL.Elem.racional(torre, v)


def _traslada(e, torre):
    """El mismo elemento, llevarlo a una torre que lo contenga.

    Las bases van anidadas por construcción —cada torre empieza por los generadores
    de la anterior—, así que basta con rellenar con ceros. Un elemento de ℚ(√d) es
    el mismo antes y después de añadir √(2 − √d), pero la torre que se guarda sí
    cambia, y Elem no se deja cambiar solo.
    """
    from academic_core.domain.circuits.mathlab import algebraico as AL

    if e.t == torre:
        return e
    comunes = min(len(torre.radicandos), len(e.t.radicandos))
    if torre.radicandos[:comunes] != e.t.radicandos[:comunes]:
        raise ValueError("las torres no están encajadas")
    return AL.Elem(torre, *e.v)


def _resuelve_campo(filas, b, torre):
    """Eliminación gaussiana sobre la torre. Solución única, o None si no la hay.

    Devuelve None también cuando hay infinitas soluciones, no solo cuando no hay
    ninguna: una descomposición en fracciones parciales no está determinada si el
    sistema no lo está, y devolver una cualquiera daría una respuesta que parece
    buena y no lo es.
    """
    n = len(filas)
    if n == 0:
        return []
    if n != len(filas[0]) or len(b) != n:
        return None
    A = [[_como_elem(v, torre) for v in fila] for fila in filas]
    c = [_como_elem(v, torre) for v in b]
    for col in range(n):
        pivote = next((r for r in range(col, n) if bool(A[r][col])), None)
        if pivote is None:
            return None                    # columna nula: no hay solución única
        A[col], A[pivote] = A[pivote], A[col]
        c[col], c[pivote] = c[pivote], c[col]
        inv = A[col][col].inversa()
        A[col] = [v * inv for v in A[col]]
        c[col] = c[col] * inv
        for r in range(n):
            if r == col or not bool(A[r][col]):
                continue
            f = A[r][col]
            A[r] = [u - f * v for u, v in zip(A[r], A[col])]
            c[r] = c[r] - f * c[col]
    return c


def _cuadra_dentro(e, torre):
    """La raíz cuadrada exacta de e dentro de la torre, o None.

    Se recorre la base en orden inverso —empezando por los generadores altos y
    acabando en el 1— para que, cuando hay más de una raíz, salga la que tiene menos
    generadores: para √Q basta con el 1 de la base, y es lo que se busca primero.
    """
    from academic_core.domain.circuits.mathlab import algebraico as AL

    e = _como_elem(e, torre)
    grado = torre.grado
    for r in reversed(range(grado)):
        v = [Fraction(0)] * grado
        v[r] = Fraction(1)
        cand = AL.Elem(torre, *v)
        if cand * cand == e:
            return cand
    return None


def _radical(e, torre):
    """√e en una torre que la contenga, con los menos generadores posible.

    Primero dentro de la torre de partida —si e ya es un cuadrado ahí, no hace
    falta alargar nada— y si no, con un generador más.
    """
    from academic_core.domain.circuits.mathlab import algebraico as AL

    raiz = _cuadra_dentro(e, torre)
    if raiz is not None:
        return raiz, torre
    if torre.profundidad != 1:
        return None, torre
    e = _como_elem(e, torre)
    alargada = AL.con_segundo(torre.a, e.p, e.q)
    return AL.Elem(alargada, 0, 0, 1, 0), alargada


def _positivo(e) -> bool:
    """e > 0 en ℝ para e ∈ ℚ(√d), sin comparar contra cero.

    Un elemento de la torre no admite el «>» de Python —no hay orden compatible con
    las dos operaciones—, así que el signo se saca de p + q√d con d > 0. Cuando p
    y q emparejan el signo no hay nada que decidir; cuando se oponen, la pregunta
    es si |p|gana o pierde contra |q|·√d, y como los dos lados son no negativos
    eso sí se responde elevando al cuadrado.
    """
    e = _como_elem(e, e.t)
    if e.q == 0:
        return e.p > 0
    if e.p == 0:
        return e.q > 0
    if e.p > 0 and e.q > 0:
        return True
    if e.p < 0 and e.q < 0:
        return False
    if e.p > 0:
        return e.p * e.p > e.q * e.q * e.t.a
    return e.q * e.q * e.t.a > e.p * e.p


# ---------------------------------------------------------------------------
# the biquadratic with an irrational P
# ---------------------------------------------------------------------------
#
# x⁴ + Px² + s² con P irracional (en ℚ(√d)) y s racional. La fórmula de
# _integra_bicuadrada sigue valiendo palabra por palabra —α = √(2s − P),
# √Δ = √(2s + P)— pero los dos radicantes ya no son racionales. Lo que los salva
# es que su producto es 4s² − P², y si ese producto tiene raíz cuadrada en la
# torre, un solo generador más basta para los dos: √(2s + P) = e/√(2s − P).
# Es lo que pasa con x⁸ + 1, donde 4 − 2 = 2 y e = √2 ya estaba.


def _biquedrada_irracional_p(poli) -> bool:
    """x⁴ + Px² + Q con P en una torre y Q cuadrado racional: la forma que cubre
    _integra_bicuadrada_ext, sobre ℚ ya lo cubre _bicuadrada."""
    from academic_core.domain.circuits.mathlab import algebraico as AL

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
    from academic_core.domain.circuits.mathlab import algebraico as AL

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
    A = mx.Root(2, _b_de_mx_args(torre.a, k.p, k.q))
    B = mx.Root(2, _b_de_mx_args(torre.a, m.p, m.q))

    # de aquí en adelante la aritmética va en la torre alargada
    P, s, k = _traslada(P, t_alfa), _traslada(s, t_alfa), _traslada(k, t_alfa)
    n0, n1, n2, n3 = (_traslada(_como_elem(v, torre), t_alfa) for v in N)
    u = n3 / 2
    v = (n2 - n0 / s) / (2 * k)
    w = n0 / (2 * s)
    z = (n1 - s * n3) / (2 * k)
    g = w + v * k / 2
    h = z + u / 2

    X = mx.Sym(x)
    x2 = mx.Pow(X, mx.Num(Fraction(2)))
    Qmas = mx.Add(mx.Add(x2, mx.Mul(A, X)), _num(s))
    Qmenos = mx.Add(mx.Sub(x2, mx.Mul(A, X)), _num(s))
    dosx = mx.Mul(mx.Num(Fraction(2)), X)
    at_mas = mx.Call("atan", (mx.Div(mx.Add(dosx, A), B),))
    at_menos = mx.Call("atan", (mx.Div(mx.Sub(dosx, A), B),))
    partes = []
    if u:
        partes.append(mx.Mul(_num(u / 2), mx.Call("ln", (_poly_expr(list(poli), x),))))
    if v:
        partes.append(mx.Mul(mx.Mul(_num(-v / 2), A), mx.Call("ln", (mx.Div(Qmas, Qmenos),))))
    if g:
        partes.append(mx.Mul(mx.Div(_num(2 * g), B), mx.Add(at_mas, at_menos)))
    if h:
        partes.append(mx.Mul(mx.Div(mx.Mul(_num(2 * h), A), B), mx.Sub(at_menos, at_mas)))
    trace.regla("fracciones.bicuadrada_extension",
                f"{mx.text(_poly_expr(list(poli), x))} = ({mx.text(Qmas)})·({mx.text(Qmenos)})",
                why="(x² + s)² − (2s − P)·x²; los dos factores caen en la misma torre "
                    "porque (2s − P)(2s + P) = 4s² − P² ya tiene raíz cuadrada en ella")
    total = partes[0] if partes else mx.Num(Fraction(0))
    for p_ in partes[1:]:
        total = mx.Add(total, p_)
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
    uno = mx.Num(Fraction(1))
    acc = None
    for coef, expr in partes:
        if coef == 0:
            continue
        if abs(coef) == 1 and expr != uno:
            term = expr
        elif expr == uno:
            term = _num(abs(coef))
        else:
            term = mx.Mul(_num(abs(coef)), expr)
        if acc is None:
            acc = mx.Neg(term) if coef < 0 else term
        else:
            acc = mx.Add(acc, term) if coef > 0 else mx.Sub(acc, term)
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
            return mx.Num(Fraction(0))
        potencias = [mx.Num(Fraction(1)), r] + \
            [mx.Pow(r, mx.Num(Fraction(j))) for j in range(2, len(self.v))]
        partes = []
        for coef, base in zip(self.v, potencias):
            if not coef:
                continue
            if base == mx.Num(Fraction(1)):
                partes.append(mx.Num(coef))
            elif coef == 1:
                partes.append(base)
            elif coef == -1:
                partes.append(mx.Neg(base))
            else:
                partes.append(mx.Mul(mx.Num(coef), base))
        if not partes:
            return mx.Num(Fraction(0))
        total = partes[0]
        for p in partes[1:]:
            total = mx.Add(total, p)
        return total


def _raiz_cubica_real(a: Fraction, b: Fraction, c: Fraction):
    """Una raíz real de x³ + a·x² + b·x + c, como expresión de mx. (La forma, el
    discriminante y el motivo, en el comentario de bloque de arriba.)

    Se deprime con x = t − a/3, queda t³ + pt + q con p = b − a²/3 y
    q = 2a³/27 − ab/3 + c, y de ahí:

    · Δ = (q/2)² + (p/3)³ ≥ 0 — una sola raíz real — se escribe con radicales
      reales, t = ∛(−q/2 + √Δ) + ∛(−q/2 − √Δ). Los dos ∛ son de argumento real y
      mx.Root da la raíz cúbica REAL también para negativos, que es justo lo que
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
    dos, tres = mx.Num(Fraction(2)), mx.Num(Fraction(3))
    if delta >= 0:
        sd = mx.raiz(2, mx.Num(delta))
        # −q/2 ya plegado: Neg(Div(Num, Num)) escribía «−(−979/27)/2», diez nodos
        # de ruido por cada aparición de la raíz, y la raíz sale una decena de
        # veces en el cuártico.
        medio = mx.Num(-q / 2)
        t = mx.Add(mx.Root(3, mx.Add(medio, sd)), mx.Root(3, mx.Sub(medio, sd)))
        forma = "radicales"
    else:
        m = -p / Fraction(3)                     # m > 0 en esta rama
        raiz_m = mx.raiz(2, mx.Num(m))
        # √m casi siempre es un irracional y casi nunca un número, pero cuando lo es
        # —m = 1 sale en todos los depressed con p = −3— los factores se multiplican
        # aquí en vez de dejar «2·1·cos» y «2·1³» en la respuesta.
        if isinstance(raiz_m, mx.Num):
            escala, divisor = mx.Num(2 * raiz_m.value), mx.Num(2 * raiz_m.value ** 3)
        else:
            escala = mx.Mul(dos, raiz_m)
            divisor = mx.Mul(dos, mx.Pow(raiz_m, tres))
        arg = mx.Div(_neg(mx.Num(q)), divisor)
        theta = mx.Div(mx.Call("acos", (arg,)), tres)
        t = mx.Mul(escala, mx.Call("cos", (theta,)))
        forma = "trigonometrica"
    r = mx.Sub(t, mx.Num(a / 3)) if a else t
    valor = mx.evaluate(r)
    if valor is None:
        return None
    return r, complex(valor).real, forma


def _integra_cubico(poli, N, x: str, trace) -> mx.Expr | None:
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

    X = mx.Sym(x)
    x2 = mx.Pow(X, mx.Num(dos))
    dos_mx = mx.Num(dos)
    quad = mx.Add(mx.Add(x2, mx.Mul(u.expresion(r), X)), v.expresion(r))
    total = mx.Mul(C.expresion(r), mx.Call("ln", (mx.Call("abs", (mx.Sub(X, r),)),)))
    if D.es_cero():
        trace.regla("fracciones.cubico",
                    f"{mx.text(_poly_expr(list(poli), x))} = (x − {mx.text(r)})·{mx.text(quad)}",
                    why=f"raíz real exacta por Cardano en forma {forma}, y el resto del "
                        "numero se anula contra la derivada")
        return total
    total = mx.Add(total, mx.Mul((D / E0(dos)).expresion(r),
                                 mx.Call("ln", (quad,))))
    if resto.es_cero():
        return total
    if discriminante > 0:
        # ∫dx/(x²+ux+v) = (2/√(4v−u²))·atan((2x+u)/√(4v−u²)); el 2 sale de
        # completar el cuadrado, x²+ux+v = (x+u/2)² + (4v−u²)/4.
        raiz_d = mx.Root(2, (E0(Fraction(4)) * v - u * u).expresion(r))
        total = mx.Add(total,
                       mx.Mul(mx.Div(mx.Mul(dos_mx, resto.expresion(r)), raiz_d),
                               mx.Call("atan", (mx.Div(mx.Add(mx.Mul(dos_mx, X),
                                                            u.expresion(r)),
                                                    raiz_d),))))
    else:
        # con raíces reales propias sale un log, no un arctan, y el coeficiente ya
        # no lleva el 2: es 1/√(u²−4v).
        raiz_d = mx.Root(2, (u * u - E0(Fraction(4)) * v).expresion(r))
        dos_x_u = mx.Add(mx.Mul(dos_mx, X), u.expresion(r))
        cociente = mx.Div(mx.Sub(dos_x_u, raiz_d), mx.Add(dos_x_u, raiz_d))
        total = mx.Add(total, mx.Mul(mx.Div(resto.expresion(r), raiz_d),
                                     mx.Call("ln", (mx.Call("abs", (cociente,)),))))
    trace.regla("fracciones.cubico",
                f"{mx.text(_poly_expr(list(poli), x))} = (x − {mx.text(r)})·{mx.text(quad)}",
                why=f"raíz real exacta por Cardano en forma {forma}; el segundo factor "
                    "va a ln y arctan si su discriminante es positivo, y a ln y ln si "
                    "tiene raíces reales propias")
    return total


def _integra_cubico_puro(poli, N, x: str, trace) -> mx.Expr:
    """∫ (n₀ + n₁x + n₂x²)/(x³ + a) con a el término independiente del denominador."""
    a = poli[0]
    r = mx.Root(3, mx.Num(-a))
    r2 = mx.Pow(r, mx.Num(Fraction(2)))
    X = mx.Sym(x)
    x2 = mx.Pow(X, mx.Num(Fraction(2)))
    dos, tres = mx.Num(Fraction(2)), mx.Num(Fraction(3))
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
    num_c = _combo(((n0, mx.Num(Fraction(1))), (n1, r), (n2, r2)))
    num_ln = _combo(((-n0, mx.Num(Fraction(1))), (-n1, r), (2 * n2, r2)))
    num_atan = _combo(((-n0, mx.Num(Fraction(1))), (n1, r)))
    delta = mx.Root(2, mx.Mul(tres, r2))          # √(3r²) = √Δ del cuadrático
    quad = mx.Add(mx.Add(x2, mx.Mul(r, X)), r2)
    arctan = mx.Call("atan", (mx.Div(mx.Add(mx.Mul(dos, X), r), delta),))

    total = mx.Mul(mx.Div(num_c, mx.Mul(tres, r2)), mx.Call("ln", (mx.Call("abs", (mx.Sub(X, r),)),)))
    if num_ln is not None:
        total = mx.Add(total, mx.Mul(mx.Div(num_ln, mx.Mul(mx.Num(Fraction(6)), r2)),
                                     mx.Call("ln", (quad,))))
    if num_atan is not None:
        total = mx.Add(total, mx.Mul(mx.Div(num_atan, mx.Mul(r, delta)), arctan))
    trace.regla("fracciones.cubico",
                f"{mx.text(_poly_expr(list(poli), x))} = (x − {mx.text(r)})·{mx.text(quad)}",
                why="la raíz de x³ + a es ∛(−a) exacta; el otro factor tiene "
                    "discriminante −3r² < 0 y va a ln y arctan")
    return total


def _potencia_mx(base, k: int):
    """base^k como expresión, con los casos 0 y 1 sin nodo de más."""
    if k == 0:
        return mx.Num(Fraction(1))
    if k == 1:
        return base
    return mx.Pow(base, mx.Num(Fraction(k)))


def _con_signo(su: int, e):
    """su·e con el signo fuera: −u y no (−1)·u."""
    return e if su > 0 else mx.Neg(e)


def _neg(e):
    """−e sin dobles negaciones ni −(negativo): −(−1) es 1, no un nodo Neg."""
    if isinstance(e, mx.Neg):
        return e.arg
    if isinstance(e, mx.Num) and e.value < 0:
        return mx.Num(-e.value)
    return mx.Neg(e)


def _mul_lim(*factores):
    """Producto sin «1·x», «(−1)·x» ni «2·−x»: lo que _combo hace con las sumas.

    El signo de los Num negativos sale fuera del todo: (−3)·−x es −(3·x).
    Solo lo usa el camino cuártico, que repite cada átomo radical una decena de
    veces y no se puede permitir ni un «1·» de más.
    """
    signo = 1
    partes = []
    for f in factores:
        while isinstance(f, mx.Neg):
            signo = -signo
            f = f.arg
        if isinstance(f, mx.Num):
            if f.value == 0:
                return mx.Num(Fraction(0))
            if f.value == 1:
                continue
            if f.value < 0:
                signo = -signo
                if f.value != -1:
                    partes.append(mx.Num(-f.value))
                continue
        partes.append(f)
    if not partes:
        return mx.Num(Fraction(signo))
    acc = partes[0]
    for p in partes[1:]:
        acc = mx.Mul(acc, p)
    return acc if signo > 0 else _neg(acc)


def _integra_cuartico(poli, N, x: str, trace) -> mx.Expr | None:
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
    dos = mx.Num(Fraction(2))
    u = mx.raiz(2, z_expr)
    u_val = math.sqrt(z_val)
    medio = mx.Div(mx.Add(mx.Num(p), z_expr), dos)
    sobre_u = mx.Div(mx.Div(mx.Num(q), u), dos)
    v, w = mx.Sub(medio, sobre_u), mx.Add(medio, sobre_u)
    v_val = float((p + z_val) / 2 - (q / u_val) / 2)
    w_val = float((p + z_val) / 2 + (q / u_val) / 2)

    Y = mx.Sym(x)
    y2 = mx.Pow(Y, mx.Num(Fraction(2)))
    Q1 = mx.Add(mx.Add(y2, mx.Mul(u, Y)), v)
    Q2 = mx.Add(mx.Sub(y2, mx.Mul(u, Y)), w)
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
        return mx.Num(Fraction(0))             # N = 0: la integral es 0

    total: mx.Expr | None = None

    def suma(term):
        nonlocal total
        total = term if total is None else mx.Add(total, term)

    qu = mx.Div(mx.Num(q), u)                 # q/u, que sale en cada forma
    for Q, su, cval in ((Q1, -1, v_val), (Q2, 1, w_val)):
        Dval = u_val * u_val - 4 * cval
        usu = _con_signo(su, u)
        suqu = _mul_lim(mx.Num(Fraction(su)), qu)   # su·(q/u), con el signo fuera
        if Dval > 0:
            sigma = mx.raiz(2, mx.Sub(mx.Pow(u, dos),
                                      mx.Mul(mx.Num(Fraction(4)),
                                             v if su < 0 else w)))
            for sgn in (1, -1):
                yi = mx.Div(mx.Add(usu, _con_signo(sgn, sigma)), dos)
                ci = _combo([(coef[k], _potencia_mx(yi, k)) for k in range(4)])
                if ci is None:
                    continue
                suma(_mul_lim(ci, mx.Call("ln", (mx.Call("abs", (mx.Sub(Y, yi),)),))))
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
            S = mx.Add(mx.Add(mx.Num(2 * p), z_expr),
                       _mul_lim(mx.Num(Fraction(2)), suqu))
            sigma = mx.raiz(2, S)
            alfa = mx.Div(usu, dos)
            beta = mx.Div(sigma, dos)
            re2 = mx.Div(_neg(mx.Add(mx.Num(p), suqu)), dos)
            j3 = mx.Div(_neg(mx.Add(mx.Add(z_expr, mx.Num(3 * p)),
                                            _mul_lim(mx.Num(Fraction(3)), suqu))), dos)
            im3 = mx.Div(mx.Sub(mx.Sub(z_expr, mx.Num(p)), suqu), dos)
            base_g = _combo([(coef[0], mx.Num(Fraction(1))), (coef[2], re2)])
            k = _combo([(coef[1], mx.Num(Fraction(1))), (coef[3], j3)])
            alfa_k = None if k is None else _mul_lim(alfa, k)
            if base_g is None:
                gamma = alfa_k
            elif alfa_k is None:
                gamma = base_g
            else:
                gamma = mx.Add(base_g, alfa_k)
            interior = _combo([(coef[1], mx.Num(Fraction(1))),
                               (coef[2], mx.Mul(dos, alfa)), (coef[3], im3)])
            delta = None if interior is None else _mul_lim(beta, interior)
            if gamma is not None:
                suma(_mul_lim(gamma, mx.Call("ln", (Q,))))
            if delta is not None:
                suma(_mul_lim(mx.Mul(dos, delta),
                              mx.Call("atan", (mx.Div(beta, mx.Sub(Y, alfa)),))))
    if total is None:
        return mx.Num(Fraction(0))
    if a:
        # vuelta a x: y = x + a/4. De un solo paso —substitute no reescribe lo
        # que mete— y las raíces no llevan y, así que solo se mueven las cuatro
        # y sueltas de los ln y los atan.
        total = mx.substitute(total, x, mx.Add(Y, mx.Num(a / 4)))
    try:
        mx.text(total)
    except ValidationError:
        # No cabe en MAX_TEXT: mejor un UNSUPPORTED honesto que una respuesta
        # truncada. Solo se captura el límite de tamaño, no fallos de
        # construcción —esos tienen que verse—.
        return None
    trace.regla("fracciones.cuartico",
                f"{mx.text(_poly_expr(list(poli), x))} = ({mx.text(Q1)})·({mx.text(Q2)})",
                why=f"Ferrari con z la raíz real mayor de la resolvente ({forma}); "
                    "los residuos salen del anillo ℚ[t]/(P̃) y cada raíz real va a "
                    "ln, cada par complejo a ln y atan")
    return total


def _integra_cuartico_factor(poli, N, x: str, trace) -> mx.Expr:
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
    raise _no("el factor " + mx.text(_poly_expr(list(poli), x)) +
              " no es un cuártico mónico")


def _termino_raices(poli, N, x: str, trace) -> mx.Expr:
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
    Y = mx.Sym(x)
    Nt = _poly_expr(Nn, r)
    Pp = _poly_expr([P[k] * k for k in range(1, len(P))], r)
    cuerpo = mx.Mul(mx.Div(Nt, Pp), mx.Call("ln", (mx.Sub(Y, mx.Sym(r)),)))
    nodo = mx.RootSum(_poly_expr(P, r), r, cuerpo)
    trace.regla("fracciones.raices",
                f"Σ sobre las raíces de {mx.text(_poly_expr(P, x))}",
                why="fracciones parciales sobre el cuerpo de descomposición, escritas "
                    "sin desarrollar: cada raíz aporta su residuo por su logaritmo")
    return nodo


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


def _split_cuadratico_Q(p):
    """Parte x⁴ + a·x³ + b·x² + c·x + d en dos cuadráticos mónicos sobre ℚ, o None.

    Es la cuenta de _factoriza_mono —b, d entre divisores del término
    independiente, a de la ecuación lineal— pero SIN el filtro de discriminante:
    aquí sirve para decidir si el cuártico es irreducible sobre ℚ, y un split con
    raíces reales también cuenta como split. Quien usa el resultado para integrar
    por el camino de ℚ sigue pidiendo cuadráticos sin raíces reales; eso no cambia.
    """
    if len(p) != 5 or p[4] != 1:
        return None
    for b in _candidatos(p[0]):
        if b == 0:
            continue
        d = p[0] / b
        s = p[3]
        if d != b:
            pares = [(p[1] - b * s) / (d - b)]
        elif p[1] == b * s:
            r = _raiz_racional(s * s - 4 * (p[2] - 2 * b))
            pares = [(s + r) / 2] if r is not None else []
        else:
            pares = []
        for a in pares:
            c = s - a
            if b + d + a * c == p[2]:
                return (b, a, Fraction(1)), (d, c, Fraction(1))
    return None


def _mas_entera(entera, primitiva, x: str):
    """Le suma a una primitiva la de la parte entera de la división.

    Hace falta porque quien llama divide N/D antes de elegir camino, y los caminos
    de Hermite y del cúbico recibían solo el resto: la parte entera se perdía y la
    respuesta salía con un término de menos. El camino de la extensión externa ya
    la sumaba por su cuenta; este es el mismo cálculo para los otros dos.
    """
    if not any(entera):
        return primitiva
    integral = [Fraction(0)] + [c / (k + 1) for k, c in enumerate(entera)]
    return mx.Add(_poly_expr(integral, x), primitiva)


def _fracciones_cubico(entera, N, D, x: str, trace) -> "Fracciones":
    """N/D con D un cúbico mónico irreducible sobre ℚ, envuelto en el mismo tipo
    que el camino de ℚ.

    Primero se prueban las potencias (x³+a)^m, que solo tienen la forma cerrada
    cuando ∛(−a) es radical —casi siempre—; y si no, el cúbico general, que
    cubre x³+x+1 y el *casus irreducibilis* de Cardano con su forma
    trigonométrica.
    """
    cubo = _cubic_puro_de(D)
    if cubo is not None:
        a, m = cubo
        primitiva = _integra_cubico_potencia(a, N, m, x, trace)
        if primitiva is None:
            raise _no("la potencia " + str(m) + " de " +
                      mx.text(_poly_expr([a, Fraction(0), Fraction(0), Fraction(1)], x)) +
                      " no se deja reducir por Hermite")
        desc = f"({mx.text(_poly_expr(N, x))})/({mx.text(_poly_expr(D, x))})"
        trace.regla("fracciones.descomposicion", f"integrando = {desc}",
                    latex=_tex_desc(entera, N, D, x, desc))
        primitiva = _mas_entera(entera, primitiva, x)
        trace.regla("fracciones.primitiva", f"∫ = {mx.text(primitiva)} + C",
                    latex=_tex_frac(entera, N, D, x, primitiva),
                    why="una raíz cúbica exacta y la tabla del cuadrático que queda")
        return Fracciones(list(entera), [("cubico", list(D), list(N), m)], primitiva)
    if not _es_cubico(D):
        return None
    primitiva = _integra_cubico(D, N, x, trace)
    if primitiva is None:
        return None
    desc = f"({mx.text(_poly_expr(N, x))})/({mx.text(_poly_expr(D, x))})"
    trace.regla("fracciones.descomposicion", f"integrando = {desc}",
                latex=_tex_desc(entera, N, D, x, desc))
    primitiva = _mas_entera(entera, primitiva, x)
    trace.regla("fracciones.primitiva", f"∫ = {mx.text(primitiva)} + C",
                latex=_tex_frac(entera, N, D, x, primitiva),
                why="una raíz real exacta del cúbico y la tabla del cuadrático que queda")
    return Fracciones(list(entera), [("cubico", list(D), list(N), 1)], primitiva)


def _inv_mod(a: list[Fraction], m: list[Fraction]) -> list[Fraction] | None:
    """a⁻¹ módulo m sobre ℚ (Euclides extendido); None si no son coprimos."""
    r0, r1 = RZ._recorta(list(m)), RZ._recorta(list(a))
    s0, s1 = [Fraction(0)], [Fraction(1)]
    while any(r1):
        q, r = RZ._divmod(r0, r1)
        r0, r1 = r1, RZ._recorta(r)
        prod = _mul(q, s1)
        n = max(len(s0), len(prod))
        s0, s1 = s1, RZ._recorta([(s0[k] if k < len(s0) else 0) - (prod[k] if k < len(prod) else 0)
                                  for k in range(n)])
    if len(RZ._recorta(r0)) != 1:
        return None
    c = r0[0]
    _, inv = RZ._divmod([v / c for v in s0], m)
    return RZ._recorta(inv)


def _fracciones_mixtas(entera, N, D, x: str, trace) -> "Fracciones | None":
    """D libre de repeticiones con factores irreducibles sobre ℚ de grado ≤ 3 y al
    menos un cúbico: (x − 1)(x³ + x² − 2x − 1).

    factoriza() se niega porque no sabe qué hacer con el cúbico, y el camino del
    cúbico solo acepta un cúbico solo. Aquí se parte N/D = Σ Nᵢ/Fᵢ sobre ℚ con
    Bézout (Nᵢ = N·(D/Fᵢ)⁻¹ mod Fᵢ, única porque los Fᵢ son coprimos) y cada
    pieza se integra con su camino: logaritmo, la tabla del cuadrático o Cardano.
    """
    from academic_core.domain.circuits.mathlab import algebra as AL

    lider = D[-1]
    Dm = [c / lider for c in D]
    Nm = [c / lider for c in N]
    try:
        factores = AL.factores_irreducibles(Dm)
    except Exception:  # noqa: BLE001
        return None
    if any(m != 1 for _, m in factores):
        return None
    fs = [[Fraction(c) / Fraction(q[-1]) for c in q] for q, _ in factores]
    grados = [len(f) - 1 for f in fs]
    if len(fs) < 2 or 3 not in grados or max(grados) > 3:
        return None
    primitiva: mx.Expr | None = None
    terminos: list[tuple] = []
    for f in fs:
        resto, _ = RZ._divmod(Dm, f)
        inv = _inv_mod(resto, f)
        if inv is None:
            return None
        _, Ni = RZ._divmod(_mul(Nm, inv), f)
        Ni = RZ._recorta(Ni) or [Fraction(0)]
        if not any(Ni):
            continue
        if len(f) == 2:
            r = -f[0]
            A = Ni[0]
            term = mx.Mul(_num(A), mx.Call("ln", (mx.Call("abs", (_desplaza(mx.Sym(x), r),)),)))
            terminos.append(("lineal", r, 1, A))
        elif len(f) == 3:
            sub = fracciones_simples(Ni, f, x, Trace())
            term = sub.primitiva
            terminos.extend(sub.terminos)
        else:
            term = _integra_cubico(f, Ni + [Fraction(0)] * (3 - len(Ni)), x, trace)
            if term is None:
                return None
            terminos.append(("cubico", list(f), list(Ni), 1))
        primitiva = term if primitiva is None else mx.Add(primitiva, term)
    if primitiva is None:
        return None
    desc = " + ".join(f"({mx.text(_poly_expr(list(t[2]), x))})/({mx.text(_poly_expr(list(t[1]), x))})"
                      if t[0] == "cubico" else t[0] for t in terminos)
    trace.regla("fracciones.mixtas",
                "denominador = " + " · ".join(f"({mx.text(_poly_expr(f, x))})" for f in fs),
                after=desc,
                why="factores coprimos sobre ℚ: N/D = Σ Nᵢ/Fᵢ con Nᵢ = N·(D/Fᵢ)⁻¹ mod Fᵢ "
                    "(Bézout); cada pieza por su camino, el cúbico por Cardano")
    primitiva = _mas_entera(entera, primitiva, x)
    trace.regla("fracciones.primitiva", f"∫ = {mx.text(primitiva)} + C",
                latex=_tex_frac(entera, N, D, x, primitiva),
                why="suma de las primitivas de cada factor")
    return Fracciones(list(entera), terminos, primitiva)


def _fracciones_raices(entera, N, D, x: str, trace) -> "Fracciones":
    """N/D con D libre de repeticiones que nadie sabe partir, envuelto en el mismo
    tipo que el camino de ℚ.

    Es el último recurso del fallback: factoriza no lo parte (o lo parte con un
    resto grande), no es cúbico, no tiene repeticiones que quitar y la extensión
    tampoco lo parte. La suma sobre las raíces no necesita partir nada, así que
    aquí sale lo que en todos los demás caminos es imposible por forma.
    """
    primitiva = _termino_raices(D, N, x, trace)
    desc = f"({mx.text(_poly_expr(N, x))})/({mx.text(_poly_expr(D, x))})"
    trace.regla("fracciones.descomposicion", f"integrando = {desc}",
                latex=_tex_desc(entera, N, D, x, desc))
    primitiva = _mas_entera(entera, primitiva, x)
    trace.regla("fracciones.primitiva", f"∫ = {mx.text(primitiva)} + C",
                latex=_tex_frac(entera, N, D, x, primitiva),
                why="cada raíz aporta su residuo por su logaritmo, sin desarrollar")
    return Fracciones(list(entera), [("raices", list(D), 1, *N)], primitiva)


def _fracciones_hermite_extension(entera, N, D, x: str, trace) -> "Fracciones":
    """Denominador repetido cuya parte libre de repeticiones solo se parte sobre una
    extensión: (x⁸+1)² es el caso.

    Se reduce **sobre ℚ** antes de factorizar, y aquí está el motivo: con D = (x⁸+1)²
    sale D_s = D_r = x⁸+1, así que

        N/D = (X/D_s)′ + Y/D_r,   y por tanto  ∫N/D = X/D_s + ∫Y/D_r

    y lo que queda, Y/(x⁸+1), es un denominador libre de repeticiones que el camino
    de la extensión ya resuelve. No hace falta descomponer un factor repetido sobre
    ℚ(√d), que es lo caro: basta con quitar la repetición antes.

    X/D_s entra en la respuesta **sin integrar**, por el mismo motivo que en
    _integra_cubico_potencia: integrarlo cambiaría (X/D_s)′ por X/D_s.

    Devuelve None si D no tiene repeticiones o si la parte reducida tampoco se sabe
    integrar; quien llama sigue con su camino.
    """
    reducto = _hermite(list(N), list(D))
    if reducto is None:
        return None
    X, Ds, Y, Dr = reducto
    try:
        resto = fracciones_simples(Y, Dr, x, trace)
    except UnsupportedError:
        return None
    dX = mx.Div(_poly_expr(X, x), _poly_expr(Ds, x)) if any(X) else None
    primitiva = resto.primitiva if dX is None else mx.Add(dX, resto.primitiva)
    primitiva = _mas_entera(entera, primitiva, x)
    trace.regla("fracciones.hermite_extension",
                f"∫ {mx.text(_poly_expr(N, x))}/({mx.text(_poly_expr(D, x))}) = "
                f"{mx.text(dX) if dX is not None else '0'} + "
                f"∫ {mx.text(_poly_expr(Y, x))}/({mx.text(_poly_expr(Dr, x))})",
                why="la repetición se quita antes de factorizar: lo que queda es un "
                    "denominador libre de repeticiones, que es lo que sabe integrar "
                    "el camino de la extensión. X/D_s entra sin integrar, porque es la "
                    "parte que ya es una derivada exacta")
    frac = Fracciones(list(entera), [("hermite_ext", list(X), list(Ds), list(Y), list(Dr))],
                      primitiva)
    trace.regla("fracciones.primitiva", f"∫ = {mx.text(primitiva)} + C",
                latex=_tex_frac(entera, N, D, x, primitiva),
                why="una derivada exacta más la parte libre de repeticiones")
    return frac


def _cubic_puro_de(D):
    """(a, m) si D = (x³ + a)^m con a racional, a ≠ 0 y la raíz ∛(−a) irracional.

    El a se estima en coma flotante y se **verifica exacto**: se compara
    (x³ + a)^m contra DEntero, así que una estimación perdida no da un resultado
    raro, da None. El signo no sale de D[0] —con (x³−2)² el término independiente
    es +4, no −4—, así que se prueban los dos y gana el que cuadra. Y si
    ∛(−a) sale racional se devuelve None, porque ese caso ya lo cubre el camino
    normal de raíz racional.
    """
    n = len(D) - 1
    if n == 0 or n % 3 or n // 3 > 4:
        return None                      # cota de trabajo: (x³+2)⁵ no entra
    m = n // 3
    if D[0] == 0:
        return None
    objetivo = RZ._recorta(list(D))
    magnitud = Fraction(abs(D[0]) ** (1.0 / m)).limit_denominator(10 ** 6)
    for a in (magnitud, -magnitud):
        if _pow([a, Fraction(0), Fraction(0), Fraction(1)], m) != objetivo:
            continue
        if _raiz_racional(-a) is not None:
            return None                  # raíz racional: lo cubre el camino normal
        return a, m
    return None


def _integra_cubico_potencia(a, N, m: int, x: str, trace):
    """∫ N/(x³ + a)^m. Para m = 1 va por la tabla; para m > 1, por Hermite.

    La reducción de Hermite da, con D = (x³+a)^m, que D_s = (x³+a)^(m−1) y
    D_r = x³+a — el **mismo** cúbico en las dos mitades—, así que

        N/(x³+a)^m = X/D_s + [Y/(x³+a)]′  … no:  = (X/D_s)′ + Y/D_r

    y por tanto

        ∫ N/(x³+a)^m dx = X/D_s + ∫ Y/(x³+a) dx

    Ojo al primer término: en la respuesta entra **X/D_s tal cual**, no su
    integral. Integrarlo también —que es lo primero que se le ocurre— cambia la
    derivada de X/D_s por X/D_s y el resultado discrepa, sin que ninguna de las
    dos mitades se vea mal por separado. Es la misma razón por la que
    _integra_repetido devuelve el cociente sin integrar.

    No hace falta una torre cúbica: la raíz entra como radical escrito y lo que
    queda, Y/(x³+a), lo integra _integra_cubico_puro, que ya lo sabe hacer.
    """
    cubo = [a, Fraction(0), Fraction(0), Fraction(1)]
    if m == 1:
        return _integra_cubico_puro(cubo, N, x, trace)
    reducto = _hermite(list(N), _pow(cubo, m))
    if reducto is None:
        return None
    X, Ds, Y, Dr = reducto
    if RZ._recorta(list(Dr)) != cubo:
        return None                      # la reducción no salió como se esperaba
    dX = mx.Div(_poly_expr(X, x), _poly_expr(Ds, x)) if any(X) else None
    resto = _integra_cubico_potencia(a, Y, 1, x, trace)
    if resto is None:
        return None
    total = resto if dX is None else mx.Add(dX, resto)
    trace.regla("fracciones.hermite_cubico",
                f"∫ {mx.text(_poly_expr(list(N), x))}/({mx.text(_poly_expr(cubo, x))})^{m} = "
                f"{mx.text(dX) if dX is not None else '0'} + "
                f"∫ {mx.text(_poly_expr(Y, x))}/({mx.text(_poly_expr(Dr, x))})",
                why="una potencia mayor que uno no tiene tabla propia: la parte que es "
                    "derivada exacta se separa como derivada de un cociente —y ese "
                    "cociente entra en la respuesta sin integrar— y lo que queda es el "
                    "mismo cúbico con la tabla de siempre")
    return total


def _fracciones_cubico_puro(N, D, x: str, trace) -> "Fracciones":
    """N/D con D = (x³ + a)^m, envuelto en el mismo tipo que el camino de ℚ."""
    cubic = _cubic_puro_de(D)
    if cubic is None:
        return None
    a, m = cubic
    primitiva = _integra_cubico_potencia(a, N, m, x, trace)
    if primitiva is None:
        raise _no("la potencia " + str(m) + " de " +
                  mx.text(_poly_expr([a, Fraction(0), Fraction(0), Fraction(1)], x)) +
                  " no se deja reducir por Hermite")
    desc = (f"({mx.text(_poly_expr(N, x))})/({mx.text(_poly_expr(D, x))})")
    trace.regla("fracciones.descomposicion", f"integrando = {desc}",
                latex=_tex_desc(None, N, D, x, desc))
    trace.regla("fracciones.primitiva", f"∫ = {mx.text(primitiva)} + C",
                latex=_tex_frac(None, N, D, x, primitiva),
                why="una raíz cúbica exacta y la tabla del cuadrático que queda")
    return Fracciones([Fraction(0)], [("cubico", list(D), list(N), m)], primitiva)


def _fracciones_extension(N, D, x: str, trace):
    """Descompone N/D en fracciones parciales simples sobre ℚ(√d), y las integra.

    Solo cubre lo que _factoriza_extension sabe encontrar, y solo integra factores
    de grado 4, que es donde el camino algebraico está escrito. El resto —parte
    entera, factores repetidos, grados 2, 6 y 8— dice que no, en vez de devolver
    algo a medias.
    """
    from academic_core.domain.circuits.mathlab import algebraico as AL

    n = len(D) - 1
    if len(N) >= len(D):
        raise _no("la parte entera todavía no está cubierta sobre la extensión")
    Dm = [c / D[-1] for c in D]
    Nm = [c / D[-1] for c in N]
    partes = _factoriza_extension(Dm)
    if partes is None:
        # No es solo que no se encuentre la partición: aunque se encontrara, el
        # camino de integración de aquí abajo solo cubre cuárticos, así que un
        # factor de grado 3 o más no saldría igual. Decir las dos cosas evita que
        # el mensaje sugiera que basta con ampliar la búsqueda.
        raise _no("el denominador no se parte sobre las extensiones cuadráticas que "
                  "se prueban, y su integral además necesitaría las raíces de un "
                  "factor de grado 3 o más, que aquí no hay")
    torre = partes[0].poli[0].t
    # que el producto de los factores sea justo D: si no, la descomposición de abajo
    # no representa la misma función y la respuesta saldría verificada sólo en el papel
    producto = [AL.Elem.racional(torre, 1)]
    for f in partes:
        producto = _mul(producto, list(f.poli))
    if len(producto) != len(Dm) or any(
            producto[k] != _como_elem(Dm[k], torre) for k in range(len(Dm))):
        raise _no("los factores encontrados no reproducen el denominador")
    for f in partes:
        if len(f.poli) != 5:
            raise _no("la integración sobre la extensión cubre cuárticos, y este "
                      f"factor es de grado {len(f.poli) - 1}")

    texto = " · ".join(f"({mx.text(_poly_expr(list(f.poli), x))})" for f in partes)
    trace.regla("fracciones.factorizacion_extension", f"denominador = {texto}",
                why="irreducible sobre ℚ, pero no sobre una extensión cuadrática")

    incognitas = [(f, j) for f in partes for j in range(4)]
    columnas = []
    for f, j in incognitas:
        resto, _ = RZ._divmod(Dm, list(f.poli))
        col = _mul(resto, [Fraction(0)] * j + [Fraction(1)])
        columnas.append((col + [Fraction(0)] * n)[:n])
    filas = [[columnas[c][k] for c in range(len(incognitas))] for k in range(n)]
    b = (Nm + [Fraction(0)] * n)[:n]
    valores = _resuelve_campo(filas, b, torre)
    if valores is None:
        raise _no("el sistema de coeficientes sobre la extensión no tiene solución única")
    trace.regla("fracciones.sistema_extension",
                f"igualando coeficientes: sistema lineal de {len(incognitas)} incógnitas "
                f"en {torre}, resuelto exacto",
                why="dos polinomios son iguales si lo son sus coeficientes")

    bloques = []
    i = 0
    for f in partes:
        num = valores[i:i + 4]
        i += 4
        if any(num):
            bloques.append((list(f.poli), num))
    if not bloques:
        raise _no("la descomposición sobre la extensión salió nula, que no puede ser")
    sumas = []
    for poli, num in bloques:
        term = _integra_bicuadrada_ext(poli, num, x, trace)
        if term is None:
            raise _no("el factor " + mx.text(_poly_expr(list(poli), x)) +
                      " se sale del camino algebraico: sus discriminantes no caben "
                      "en la torre")
        sumas.append(term)
    primitiva = sumas[0]
    for t in sumas[1:]:
        primitiva = mx.Add(primitiva, t)
    desc = " + ".join(f"({mx.text(_poly_expr(num, x))})/({mx.text(_poly_expr(poli, x))})"
                      for poli, num in bloques)
    trace.regla("fracciones.descomposicion_extension", f"integrando = {desc}")
    return bloques, primitiva


# ---------------------------------------------------------------------------
# partial fractions
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Fracciones:
    entera: list[Fraction]
    terminos: list[tuple]           # ("lineal", r, j, A) or ("cuadratico", (q0, q1), j, B, C)
    primitiva: mx.Expr

    def descomposicion(self, x: str) -> str:
        partes = []
        if any(self.entera):
            partes.append(mx.text(_poly_expr(self.entera, x)))
        for t in self.terminos:
            if t[0] == "lineal":
                _, r, j, A = t
                base = x if r == 0 else (f"({x} − {r})" if r > 0 else f"({x} + {-r})")
                partes.append(f"{_coef_txt(A)}/{base}" + (f"^{j}" if j > 1 else ""))
            elif t[0] == "cuartico":
                partes.append(f"({mx.text(_poly_expr(list(t[3:]), x))})/"
                              f"({mx.text(_poly_expr(list(t[1]), x))})")
            elif t[0] == "raices":
                partes.append(f"({mx.text(_poly_expr(list(t[3:]), x))})/"
                              f"({mx.text(_poly_expr(list(t[1]), x))})")
            elif t[0] == "ext":
                partes.append(f"({mx.text(_poly_expr(list(t[2]), x))})/"
                              f"({mx.text(_poly_expr(list(t[1]), x))})")
            elif t[0] == "cubico":
                partes.append(f"({mx.text(_poly_expr(list(t[2]), x))})/"
                              f"({mx.text(_poly_expr(list(t[1]), x))})")
            elif t[0] == "hermite_ext":
                _, X, Ds, Y, Dr = t
                partes.append(f"d/dx[({mx.text(_poly_expr(X, x))})/"
                              f"({mx.text(_poly_expr(Ds, x))})] + "
                              f"({mx.text(_poly_expr(Y, x))})/"
                              f"({mx.text(_poly_expr(Dr, x))})")
            else:
                _, q, j, B, C = t
                quad = mx.text(_poly_expr(list(q) + [Fraction(1)], x))
                num = mx.text(_poly_expr([C, B], x))
                num = num if B == 0 and C.denominator == 1 and C >= 0 else f"({num})"
                partes.append(f"{num}/({quad})" + (f"^{j}" if j > 1 else ""))
        return " + ".join(partes)


def fracciones_simples(N: list[Fraction], D: list[Fraction], x: str,
                       trace: Trace | None = None) -> Fracciones:
    from academic_core.domain.circuits.mathlab import lineal as L

    trace = trace if trace is not None else Trace()
    N, D = RZ._recorta(list(N)), RZ._recorta(list(D))
    entera: list[Fraction] = [Fraction(0)]
    if len(N) >= len(D):
        N_original = list(N)
        entera, N = RZ._divmod(N, D)
        trace.regla("fracciones.division", f"división: cociente {mx.text(_poly_expr(entera, x))}, "
                                           f"resto {mx.text(_poly_expr(N, x))}",
                    why="el grado del numerador tiene que ser menor que el del denominador",
                    latex=_tex_division(N_original, D, entera, N, x))
    try:
        lider, factores = factoriza(D)
    except UnsupportedError:
        # irreducible sobre ℚ no significa irreducible en todas partes: x⁸+1 se
        # parte sobre ℚ(√2) y x³+2 tiene la raíz exacta ∛2. Y un factor repetido
        # puede no impedir nada si la repetición se quita antes. Se prueban las
        # cosas de la más específica a la más general, y lo último es la suma
        # sobre las raíces: vale para cualquier grado porque no necesita forma.
        cubico = _fracciones_cubico(entera, N, D, x, trace)
        if cubico is not None:
            return cubico
        mixtas = _fracciones_mixtas(entera, N, D, x, trace)
        if mixtas is not None:
            return mixtas
        con_repetidos = _fracciones_hermite_extension(entera, N, D, x, trace)
        if con_repetidos is not None:
            return con_repetidos
        try:
            return _fracciones_extension_externa(entera, N, D, x, trace)
        except UnsupportedError:
            return _fracciones_raices(entera, N, D, x, trace)
    texto_fact = " · ".join(
        f"({mx.text(_poly_expr(list(f.poli), x))})" + (f"^{f.multiplicidad}" if f.multiplicidad > 1 else "")
        for f in factores)
    trace.regla("fracciones.factorizacion", f"denominador = {lider}·{texto_fact}",
                latex=_tex_fact(D, x, lider, texto_fact),
                why="raíces racionales con su multiplicidad; el resto, cuadráticos sin raíces reales")
    # unknowns
    incognitas = []      # (kind, factor, potencia j, índice del numerador k)
    for f in factores:
        for j in range(1, f.multiplicidad + 1):
            if len(f.poli) == 2:
                incognitas.append(("A", f, j, 0))
            elif len(f.poli) == 5:
                # un numerador de grado < deg f por cada potencia, no uno solo: con
                # multiplicidad > 1 las columnas de dos potencias salían idénticas
                # —las dos usaban D/f— y el sistema quedaba singular sin motivo
                incognitas.extend(("Q", f, j, k) for k in range(4))
            elif len(f.poli) >= 7:
                # el resto grande (grado ≥ 6) que integra la suma sobre raíces:
                # d incógnitas, una por coeficiente del numerador sobre el factor
                incognitas.extend(("R", f, j, k) for k in range(len(f.poli) - 1))
            else:
                incognitas.append(("B", f, j, 0))
                incognitas.append(("C", f, j, 0))
    n = len(D) - 1
    columnas = []
    Dm = [c / lider for c in D]
    for kind, f, j, k in incognitas:
        resto, _ = RZ._divmod(Dm, _pow(list(f.poli), j))
        if kind in ("Q", "R"):
            col = _mul(resto, [Fraction(0)] * k + [Fraction(1)])
        else:
            col = _mul(resto, [Fraction(0), Fraction(1)]) if kind == "B" else resto
        col = col + [Fraction(0)] * (n - len(col))
        columnas.append(col[:n])
    filas = [[columnas[c][k] for c in range(len(incognitas))] for k in range(n)]
    Nm = [c / lider for c in N] + [Fraction(0)] * n
    Q = L.cuerpo("Q")
    sistema = L.resolver_sistema(filas, Nm[:n], Q, Trace())
    if sistema.particular is None or sistema.nucleo:
        raise _no("el sistema de coeficientes no tiene solución única")
    valores = sistema.particular
    trace.regla("fracciones.sistema", "igualando coeficientes: sistema lineal de "
                                      f"{len(incognitas)} incógnitas, resuelto exacto",
                why="dos polinomios son iguales si lo son sus coeficientes")
    terminos = []
    i = 0
    for kind, f, j, k in incognitas:
        if kind == "A":
            terminos.append(("lineal", -f.poli[0], j, valores[i]))
            i += 1
        elif kind == "B":
            terminos.append(("cuadratico", (f.poli[0], f.poli[1]), j, valores[i], valores[i + 1]))
            i += 2
        elif kind == "Q" and k == 0:
            terminos.append(("cuartico", list(f.poli), j, *valores[i:i + 4]))
            i += 4
        elif kind == "R" and k == 0:
            d = len(f.poli) - 1
            terminos.append(("raices", list(f.poli), j, *valores[i:i + d]))
            i += d
    terminos = [t for t in terminos if any(v != 0 for v in t[3:])]
    primitiva = _integra(entera, terminos, x, trace)
    frac = Fracciones(entera, terminos, primitiva)
    trace.regla("fracciones.descomposicion", f"integrando = {frac.descomposicion(x)}",
                latex=_tex_desc(entera, N, D, x, frac.descomposicion(x)))
    trace.regla("fracciones.primitiva", f"∫ = {mx.text(primitiva)} + C",
                latex=_tex_frac(entera, N, D, x, primitiva),
                why="cada fracción tiene primitiva de tabla: ln|x − r|, potencia, ln y arctan")
    return frac


# ---------------------------------------------------------------------------
# reducción de Hermite
# ---------------------------------------------------------------------------
#
# Un denominador con factores repetidos no se descompone en fracciones parciales
# simples —no hay solución única— pero sí se separa en dos: una derivada de un
# cociente y una fracción con denominador libre de repeticiones.
#
# Con D = ∏Pᵢ^mᵢ se pone  D_s = ∏Pᵢ^(mᵢ−1)  y  D_r = ∏Pᵢ = D / D_s, y se
# buscan X (grado < deg D_s) e Y (grado < deg D_r) tales que
#
#     N/D = (X/D_s)′ + Y/D_r
#
# que, multiplicando por D·D_s, es el sistema lineal
#
#     N·D_s = X′·D − X·D_s′·D_r + Y·D_s²
#
# con deg X + deg Y = deg D incógnitas. Para 1/(x⁴+1)² sale lo de siempre:
# D_s = D_r = x⁴+1, y todo tiene un factor x⁴+1 que se puede quitar de una vez.


def _resuelve_hermite(filas, b):
    """Resuelve un sistema con más ecuaciones que incógnitas, sobre ℚ.

    Devuelve la solución solo si satisface *todas* las ecuaciones. Un sistema
    sobredeterminado que se resuelve por la vía corta puede no tener solución
    ninguna, y dar la que salga de las primeras filas sin comprobarla devuelve
    una respuesta que parece buena y no lo es. Por eso la vuelta comprueba.
    """
    n = len(filas[0]) if filas else 0
    m = len(filas)
    if n == 0 or m < n or len(b) != m:
        return None
    A = [list(fila) for fila in filas]
    c = list(b)
    for col in range(n):
        pivote = next((r for r in range(col, m) if A[r][col] != 0), None)
        if pivote is None:
            return None                    # sin pivote: el sistema no fija la incógnita
        A[col], A[pivote] = A[pivote], A[col]
        c[col], c[pivote] = c[pivote], c[col]
        inv = A[col][col]
        A[col] = [v / inv for v in A[col]]
        c[col] = c[col] / inv
        for r in range(m):
            if r == col or A[r][col] == 0:
                continue
            f = A[r][col]
            A[r] = [u - f * v for u, v in zip(A[r], A[col])]
            c[r] = c[r] - f * c[col]
    sol = [Fraction(0)] * n
    for col in range(n):
        sol[col] = c[col]
    # la vuelta: toda fila, no solo las n que se pivaron
    for r in range(m):
        if sum(A[r][k] * sol[k] for k in range(n)) != c[r]:
            return None
    return sol


def _hermite(N, D):
    """N/D = (X/D_s)′ + Y/D_r, o None si D no tiene factores repetidos.

    Devuelve (X, D_s, Y, D_r) con X, Y listas de coeficientes sobre ℚ. Si el
    sistema no tiene solución única devuelve None, y quien llama sigue por su
    camino: una reducción a medias dejaría el denominador sin resolver y la
    primitiva mal.
    """
    Ds = RZ._mcd(D, RZ._deriv(D))
    if len(Ds) <= 1:
        return None                        # D libre de repeticiones: nada que hacer
    Dr, resto = RZ._divmod(D, Ds)
    if any(resto):
        return None
    nDs, nDr, n = len(Ds) - 1, len(Dr) - 1, len(D) - 1
    if nDs + nDr != n:
        return None                        # la cuenta no cuadra; no se fuerza
    Ds2 = _mul(Ds, Ds)
    Ds_prima_por_Dr = _mul(RZ._deriv(Ds), Dr)
    # columnas: una por cada monomio de X, luego una por cada monomio de Y
    columnas = []
    for k in range(nDs):
        X = [Fraction(0)] * nDs
        X[k] = Fraction(1)
        columnas.append(_resta(_mul(RZ._deriv(X), D), _mul(X, Ds_prima_por_Dr)))
    for k in range(nDr):
        Y = [Fraction(0)] * nDr
        Y[k] = Fraction(1)
        columnas.append(_mul(Y, Ds2))
    b = _mul(N, Ds)
    ancho = max(len(col) for col in columnas)
    for col in columnas:
        col.extend([Fraction(0)] * (ancho - len(col)))
    b = b + [Fraction(0)] * (ancho - len(b))
    filas = [[columnas[c][k] for c in range(len(columnas))] for k in range(ancho)]
    sol = _resuelve_hermite(filas, b)
    if sol is None:
        return None
    return sol[:nDs], Ds, sol[nDs:], Dr


def _integra_repetido(poli, N, exponente: int, x: str, trace) -> mx.Expr:
    """∫ N/poli^m con m ≥ 2, por la reducción de Hermite.

    La descomposición en fracciones parciales de este término sí es única —por eso
    se puede mostrar tal cual—, lo que no es único es su integración. Lo que hace
    Hermite es sacar la parte que es una derivada exacta: ∫N/poli^m = X/D_s +
    ∫Y/D_r, y lo que queda ya no tiene repeticiones.

    Si la reducción no sale, se devuelve None. Probar la tabla con j ≥ 2 a ciegas
    daría una respuesta que parece primitiva y no lo es.
    """
    reducto = _hermite(list(N), _pow(list(poli), exponente))
    if reducto is None:
        return None
    X, Ds, Y, Dr = reducto
    dX = mx.Div(_poly_expr(X, x), _poly_expr(Ds, x)) if any(X) else None
    trace.regla("fracciones.hermite",
                f"∫ {mx.text(_poly_expr(list(N), x))}/"
                f"({mx.text(_poly_expr(list(poli), x))})^{exponente} = "
                f"{mx.text(dX) if dX is not None else '0'} + "
                f"∫ {mx.text(_poly_expr(Y, x))}/({mx.text(_poly_expr(Dr, x))})",
                why="un factor repetido no se integra con la tabla de fracciones "
                    "parciales: la parte derivable se separa como derivada de un "
                    "cociente y lo que queda ya no tiene repeticiones")
    resto = fracciones_simples(Y, Dr, x, trace)
    return resto.primitiva if dX is None else mx.Add(dX, resto.primitiva)



def _integra(entera, terminos, x: str, trace=None) -> mx.Expr:
    from academic_core.domain.circuits.mathlab.trace import Trace as _Trace

    trace = trace if trace is not None else _Trace()
    X = mx.Sym(x)
    total: mx.Expr | None = None
    # polynomial part
    integral = [Fraction(0)] + [c / (k + 1) for k, c in enumerate(entera)]
    if any(integral):
        total = _poly_expr(integral, x)
    for t in terminos:
        if t[0] == "raices":
            _, poli, j, *N = t
            if j == 1:
                term = _termino_raices(poli, N, x, trace)
            else:
                term = _integra_repetido(poli, N, j, x, trace)
                if term is None:
                    raise _no("el factor repetido " + mx.text(_poly_expr(list(poli), x)) +
                              " no se deja reducir por Hermite")
        elif t[0] == "cuartico":
            _, poli, j, *N = t
            if j == 1:
                term = _integra_cuartico_factor(poli, N, x, trace)
            else:
                term = _integra_repetido(poli, N, j, x, trace)
                if term is None:
                    raise _no("el factor repetido " + mx.text(_poly_expr(list(poli), x)) +
                              " no se deja reducir por Hermite")
        elif t[0] == "lineal":
            _, r, j, A = t
            base = _desplaza(X, r)
            if j == 1:
                term = mx.Mul(_num(A), mx.Call("ln", (mx.Call("abs", (base,)),)))
            else:
                term = mx.Div(_num(-A / (j - 1)), base if j == 2 else
                              mx.Pow(base, mx.Num(Fraction(j - 1))))
        else:
            _, (q0, q1), j, B, C = t
            if j != 1:
                if 4 * q0 - q1 * q1 > 0:
                    term = _integra_cuadratico_repetido(q0, q1, j, B, C, x, trace)
                else:
                    # raíces reales irracionales (x² − 2)²: la cadena con arctan no
                    # vale porque el denominador no es irreducible sobre ℝ, pero la
                    # reducción de Hermite sí — lo que sobra es una derivada exacta
                    term = _integra_repetido([q0, q1, Fraction(1)], [C, B], j, x, trace)
                    if term is None:
                        raise _no("la potencia " + str(j) + " de " +
                                  mx.text(_poly_expr([q0, q1, Fraction(1)], x)) +
                                  " no se deja reducir por Hermite")
            else:
                quad = _poly_expr([q0, q1, Fraction(1)], x)
                delta = 4 * q0 - q1 * q1
                k = C - B * q1 / 2
                r = _raiz_racional(abs(delta))
                if delta < 0:
                    # raíces reales irracionales (x² − 2): no es un cuadrático irreducible,
                    # (C − Bp/2)/√Δ′·ln|(2x + p − √Δ′)/(2x + p + √Δ′)|
                    parte_ln = mx.Mul(_num(B / 2), mx.Call("ln", (mx.Call("abs", (quad,)),)))
                    rd = mx.Root(2, mx.Num(-delta))
                    dos_x_p = _desplaza(mx.Mul(mx.Num(Fraction(2)), X), -q1)
                    atan = mx.Mul(mx.Div(_num(k), rd), mx.Call("ln", (mx.Call("abs", (
                        mx.Div(mx.Sub(dos_x_p, rd), mx.Add(dos_x_p, rd)),)),)))
                elif r is not None:
                    # Δ cuadrado perfecto: atan((2x + p)/r) escrito ya simplificado
                    parte_ln = mx.Mul(_num(B / 2), mx.Call("ln", (quad,)))
                    atan = mx.Mul(_num(2 * k / r),
                                  mx.Call("atan", (_poly_expr([q1 / r, 2 / r], x),)))
                else:
                    raiz = mx.Root(2, mx.Num(delta))
                    parte_ln = mx.Mul(_num(B / 2), mx.Call("ln", (quad,)))
                    atan = mx.Mul(mx.Mul(_num(2 * k), mx.Div(mx.Num(Fraction(1)), raiz)),
                                  mx.Call("atan", (mx.Div(_desplaza(mx.Mul(mx.Num(Fraction(2)), X),
                                                                    -q1), raiz),)))
                term = mx.Add(parte_ln, atan) if k != 0 else parte_ln
                if B == 0:
                    term = atan
        total = term if total is None else mx.Add(total, term)
    return LM._limpio(total) if total is not None else mx.Num(Fraction(0))


def _integra_bicuadrada(poli, N, x: str, trace) -> mx.Expr:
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
        raise _no("el cuártico " + mx.text(_poly_expr(list(poli), x)) +
                  " no es x⁴ + Px² + s²: no es bicuadrado")
    if _biquedrada_irracional(poli):
        return _integra_bicuadrada_algebraica(poli, N, x, trace)
    P = poli[2]
    s = _raiz_racional(poli[0])
    n0, n1, n2, n3 = N
    k, m = 2 * s - P, 2 * s + P
    u, v, w, z = n3 / 2, (n2 - n0 / s) / (2 * k), n0 / (2 * s), (n1 - s * n3) / (2 * k)
    g, h = w + v * k / 2, z + u / 2
    X = mx.Sym(x)
    alfa, raiz = mx.Root(2, mx.Num(k)), mx.Root(2, mx.Num(m))
    x2 = mx.Pow(X, mx.Num(Fraction(2)))
    Qmas = mx.Add(mx.Add(x2, mx.Mul(alfa, X)), mx.Num(s))
    Qmenos = mx.Add(mx.Sub(x2, mx.Mul(alfa, X)), mx.Num(s))
    dosx = mx.Mul(mx.Num(Fraction(2)), X)
    at_mas = mx.Call("atan", (mx.Div(mx.Add(dosx, alfa), raiz),))
    at_menos = mx.Call("atan", (mx.Div(mx.Sub(dosx, alfa), raiz),))
    partes = []
    if u:
        partes.append(mx.Mul(_num(u / 2), mx.Call("ln", (_poly_expr(list(poli), x),))))
    if v:
        partes.append(mx.Mul(mx.Mul(_num(-v / 2), alfa), mx.Call("ln", (mx.Div(Qmas, Qmenos),))))
    if g:
        partes.append(mx.Mul(mx.Div(_num(2 * g), raiz), mx.Add(at_mas, at_menos)))
    if h:
        partes.append(mx.Mul(mx.Div(mx.Mul(_num(2 * h), alfa), raiz), mx.Sub(at_menos, at_mas)))
    trace.regla("fracciones.bicuadrada",
                f"{mx.text(_poly_expr(list(poli), x))} = ({mx.text(Qmas)})·({mx.text(Qmenos)})",
                why="(x² + s)² − (2s − P)·x²: diferencia de cuadrados sobre ℝ; los dos "
                    "factores no tienen raíces reales y cada fracción va a ln y arctan")
    total = partes[0] if partes else mx.Num(Fraction(0))
    for p_ in partes[1:]:
        total = mx.Add(total, p_)
    return total


def _raiz_a_mx(e, torre) -> mx.Expr:
    """Un Elem de la torre como expresión de mx.Expr.

    Los cuatro coeficientes racionales salen como Fraction y los generadores
    como raíces: √a, √b y √a·√b. El motor sabe escribirlas y derivarlas aunque
    no las simplifique, y por eso el resultado sale con las raíces sin
    desarrollar.

    El signo va fuera, como en «3/4 − √2/8» y no «3/4 + −√2/8». Eso no es
    estética: una suma con un término negativo explícito se lee mal y cualquier
    copiarla-pegaría al usuario arrastra el signo suelto.
    """
    a = mx.Root(2, mx.Num(torre.a))
    if torre.b0 is None:
        generadores = (None, a, None, None)
    else:
        b = mx.Root(2, _b_de_mx(torre))
        generadores = (None, a, b, mx.Mul(a, b))
    total: mx.Expr | None = None
    for coef, gen in zip((e.p, e.q, e.r, e.s), generadores):
        if coef == 0:
            continue
        pos = abs(coef)
        if gen is None:
            base = _num(pos)
        elif pos == 1:
            base = gen
        else:
            base = mx.Mul(_num(pos), gen)
        if total is None:
            total = mx.Neg(base) if coef < 0 else base
        else:
            total = mx.Sub(total, base) if coef < 0 else mx.Add(total, base)
    return mx.Num(Fraction(0)) if total is None else total


def _b_de_mx(torre) -> mx.Expr:
    """b = b₀ + b₁√a, como expresión: el radicando del segundo generador."""
    if torre.b0 is None:
        raise ValueError("la torre no tiene segundo generador")
    return _b_de_mx_args(torre.a, torre.b0, torre.b1)


def _b_de_mx_args(a, b0, b1) -> mx.Expr:
    """b₀ + b₁√a escrito con el signo fuera: «2 − √2» y no «2 + (-1)·√2».

    Los dos sumandos llevan su propio signo y el operador se elige a partir de
    ellos, que es lo único que evita las dos formas raras a la vez.
    """
    raiz_a = mx.Root(2, mx.Num(a))
    if b1 == 0:
        return mx.Num(b0)
    if b0 == 0:
        return mx.Mul(mx.Num(abs(b1)), raiz_a) if b1 > 0 \
            else mx.Neg(mx.Mul(mx.Num(-b1), raiz_a))
    racional = mx.Num(b0) if b0 > 0 else mx.Neg(mx.Num(-b0))
    radical = raiz_a if abs(b1) == 1 else mx.Mul(mx.Num(abs(b1)), raiz_a)
    if b1 > 0:
        return mx.Add(racional, radical) if b0 > 0 else mx.Sub(racional, radical)
    return mx.Sub(racional, radical) if b0 > 0 else mx.Add(racional, radical)


def _integra_bicuadrada_algebraica(poli, N, x: str, trace) -> mx.Expr:
    """∫ N/(x⁴ + Q) con Q racional positivo que no es cuadrado racional.

    Con P = 0 se tiene s = √Q, k = Δ = 2s, así que los dos discriminantes
    coinciden y solo hace falta un radical anidado, α = √(2√Q). Los coeficientes
    u, v, w, z, g, h de _integra_bicuadrada salen como elementos de la torre
    ℚ(√Q, √(2√Q)); la fórmula es la misma, verificada contra SymPy para
    Q = 2, 3, 5, 6 y numeradores de grado 0 a 3.
    """
    from academic_core.domain.circuits.mathlab import algebraico as AL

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

    X = mx.Sym(x)
    x2 = mx.Pow(X, mx.Num(Fraction(2)))
    am = _raiz_a_mx(alfa, torre)
    Qmas = mx.Add(mx.Add(x2, mx.Mul(am, X)), _raiz_a_mx(s, torre))
    Qmenos = mx.Add(mx.Sub(x2, mx.Mul(am, X)), _raiz_a_mx(s, torre))
    dosx = mx.Mul(mx.Num(Fraction(2)), X)
    # (2x ± α)/α. No se simplifica a 2x/α ± 1 porque el motor no divide raíces,
    # y tampoco hace falta: el verificador deriva la expresión tal cual.
    at_mas = mx.Call("atan", (mx.Div(mx.Add(dosx, am), am),))
    at_menos = mx.Call("atan", (mx.Div(mx.Sub(dosx, am), am),))

    partes = []
    if u:
        partes.append(mx.Mul(_raiz_a_mx(u / dos, torre),
                             mx.Call("ln", (_poly_expr(list(poli), x),))))
    if v:
        # −(v/2)·α·ln(Q₊/Q₋): el α va multiplicando, no se cae
        partes.append(mx.Mul(mx.Mul(mx.Neg(_raiz_a_mx(v / dos, torre)), am),
                             mx.Call("ln", (mx.Div(Qmas, Qmenos),))))
    if g:
        partes.append(mx.Mul(mx.Div(_raiz_a_mx(dos * g, torre), am),
                             mx.Add(at_mas, at_menos)))
    if h:
        # era (2h·α)/√Δ y aquí √Δ = α, así que los dos α se cancelan y queda 2h
        partes.append(mx.Mul(_raiz_a_mx(dos * h, torre),
                             mx.Sub(at_menos, at_mas)))
    trace.regla("fracciones.bicuadrada_irracional",
                f"{mx.text(_poly_expr(list(poli), x))} = ({mx.text(Qmas)})·({mx.text(Qmenos)})",
                why="x⁴ + Q = (x² + s)² − 2s·x² con s = √Q: diferencia de cuadrados sobre "
                    f"ℝ; los coeficientes ya no son racionales y se calculan en ℚ(√{Q}, √(2√{Q})) "
                    "con aritmética exacta, sin decimales por el camino")
    total = partes[0] if partes else mx.Num(Fraction(0))
    for p_ in partes[1:]:
        total = mx.Add(total, p_)
    return total


# ---------------------------------------------------------------------------
# trigonometric / hyperbolic substitution for √(quadratic)
# ---------------------------------------------------------------------------


def _forma_raiz(e: mx.Expr, x: str) -> tuple[Fraction, list[Fraction], int] | None:
    """k·(quadratic)^(±1/2) → (k, quadratic coefficients, ±1)."""
    k = Fraction(1)
    while True:
        if isinstance(e, mx.Neg):
            k, e = -k, e.arg
            continue
        if isinstance(e, mx.Mul) and mx.exact_value(e.left) is not None:
            k, e = k * mx.exact_value(e.left), e.right
            continue
        if isinstance(e, mx.Div) and mx.exact_value(e.right) is not None and \
                mx.exact_value(e.left) is None:
            k, e = k / mx.exact_value(e.right), e.left
            continue
        break
    signo = 1
    if isinstance(e, mx.Div) and mx.exact_value(e.left) is not None:
        k, e, signo = k * mx.exact_value(e.left), e.right, -1
    base = None
    if isinstance(e, mx.Root) and e.degree == 2:
        base = e.radicand
    elif isinstance(e, mx.Pow) and mx.exact_value(e.exponent) in (Fraction(1, 2), Fraction(-1, 2)):
        base = e.base
        if mx.exact_value(e.exponent) < 0:
            signo = -signo
    elif isinstance(e, mx.Call) and e.name in ("sqrt", "raiz", "raiz2"):
        base = e.args[0]
    if base is None:
        return None
    q = RZ._polinomio_de(base, x)
    if q is None or len(RZ._recorta(q)) != 3:
        return None
    return k, RZ._recorta(q), signo


def sustitucion_trigonometrica(f: mx.Expr, x: str, trace: Trace | None = None) -> mx.Expr:
    trace = trace if trace is not None else Trace()
    forma = _forma_raiz(f, x)
    if forma is None:
        raise _no("no es k·√(ax² + bx + c) ni k/√(ax² + bx + c)")
    k, (c, b, a), signo = forma
    h = b / (2 * a)
    resto = c - b * b / (4 * a)                  # a·(x + h)² + resto
    u = _desplaza(mx.Sym(x), -h)
    X = mx.Sym(x)
    trace.regla("sustitucion.completar", f"{mx.text(_poly_expr([c, b, a], x))} = "
                                         f"{a}·({mx.text(u)})² + {resto}",
                why="completar el cuadrado deja una de las tres formas estándar")
    m2 = abs(resto / a)
    m = mx.Root(2, mx.Num(m2)) if m2 else mx.Num(Fraction(0))
    sa = mx.Root(2, mx.Num(abs(a)))
    if a < 0 and resto > 0:
        tipo = "√(m² − u²)"
        cambio = "u = m·sen t (cos t ≥ 0 en [−π/2, π/2]: √(m² − m²sen²t) = m·cos t)"
        uq = mx.Div(u, m)
        if signo > 0:
            base = mx.Mul(mx.Num(Fraction(1, 2)), mx.Add(
                mx.Mul(u, mx.Root(2, mx.Sub(mx.Num(m2), mx.Pow(u, mx.Num(Fraction(2)))))),
                mx.Mul(mx.Num(m2), mx.Call("asin", (uq,)))))
            prim = mx.Mul(sa, base)
        else:
            prim = mx.Div(mx.Call("asin", (uq,)), sa)
    elif a > 0 and resto > 0:
        tipo = "√(u² + m²)"
        cambio = "u = m·senh t (cosh t > 0: √(m²senh²t + m²) = m·cosh t)"
        raiz = mx.Root(2, mx.Add(mx.Pow(u, mx.Num(Fraction(2))), mx.Num(m2)))
        if signo > 0:
            prim = mx.Mul(sa, mx.Mul(mx.Num(Fraction(1, 2)), mx.Add(
                mx.Mul(u, raiz), mx.Mul(mx.Num(m2), mx.Call("ln", (mx.Add(u, raiz),))))))
        else:
            prim = mx.Div(mx.Call("ln", (mx.Add(u, raiz),)), sa)
    elif a > 0 and resto < 0:
        tipo = "√(u² − m²)"
        cambio = "u = m·cosh t (t ≥ 0, senh t ≥ 0: √(m²cosh²t − m²) = m·senh t)"
        raiz = mx.Root(2, mx.Sub(mx.Pow(u, mx.Num(Fraction(2))), mx.Num(m2)))
        if signo > 0:
            prim = mx.Mul(sa, mx.Mul(mx.Num(Fraction(1, 2)), mx.Sub(
                mx.Mul(u, raiz), mx.Mul(mx.Num(m2), mx.Call("ln", (mx.Call("abs", (mx.Add(u, raiz),)),))))))
        else:
            prim = mx.Div(mx.Call("ln", (mx.Call("abs", (mx.Add(u, raiz),)),)), sa)
    else:
        raise _no("el radicando no es positivo en ningún intervalo")
    trace.metodo("sustitucion.trigonometrica", f"forma {tipo}: {cambio}",
                 why="la identidad pitagórica (trigonométrica o hiperbólica) convierte la raíz "
                     "en una función sin raíz")
    resultado = LM._limpio(mx.Mul(_num(k), prim))
    trace.regla("sustitucion.resultado", f"∫ = {mx.text(resultado)} + C",
                why="se deshace el cambio con t = arcsen(u/m), argsenh(u/m) o argcosh(u/m)")
    del X
    return resultado


def _integra_cuadratico_repetido(q0: Fraction, q1: Fraction, j: int, B: Fraction,
                                  C: Fraction, x: str, trace) -> mx.Expr:
    """∫(Bx+C)/(x²+q1·x+q0)^j con j > 1 y discriminante negativo.

    Bx+C = (B/2)(2x+q1) + (C−Bq1/2): la primera parte es inmediata
    −(B/2)/((j−1)·quad^{j−1}); la segunda usa la reducción
    J_j = u/(2m²(j−1)·quad^{j−1}) + (2j−3)/(2m²(j−1))·J_{j−1} con
    u = x+q1/2, m² = Δ/4, hasta J_1 = (2/√Δ)·atan((2x+q1)/√Δ).
    Con Δ ≤ 0 se rechaza con su motivo (no es irreducible sobre ℝ).
    """
    delta = 4 * q0 - q1 * q1
    if delta <= 0:
        raise _no("potencia de una cuadrática con discriminante ≤ 0: no es irreducible "
                  "sobre ℝ y la reducción con atan no vale")
    quad = _poly_expr([q0, q1, Fraction(1)], x)
    total: mx.Expr = mx.Num(Fraction(0))
    if B != 0:
        total = mx.Div(mx.Mul(_num(B / 2), mx.Num(Fraction(-1))),
                       mx.Mul(mx.Num(Fraction(j - 1)),
                              mx.Pow(quad, mx.Num(Fraction(j - 1)))))
        trace.regla("fracciones.reduccion_directa",
                    f"∫(B/2)(2x+q1)/quad^{j} = {mx.text(total)}",
                    why="el numerador es la derivada del denominador salvo constante")
    k2 = C - B * q1 / 2
    if k2 != 0:
        total = mx.Add(total, mx.Mul(_num(k2), _cadena_j(q0, q1, j, x, trace)))
    return LM._limpio(total)


def _cadena_j(q0: Fraction, q1: Fraction, j: int, x: str, trace) -> mx.Expr:
    """J_j = ∫dx/quad^j por reducción hasta J_1 (atan).

    J_nivel = a·u/quad^{nivel−1} + b·J_{nivel−1} con a = 1/(2m²(nivel−1)),
    b = (2nivel−3)/(2m²(nivel−1)): se despliega de j hacia abajo acumulando
    el producto de los b superiores.
    """
    X = mx.Sym(x)
    delta = 4 * q0 - q1 * q1
    m2 = delta / 4
    raiz = mx.Root(2, mx.Num(delta))
    u = _desplaza(X, -q1 / 2)
    quad = _poly_expr([q0, q1, Fraction(1)], x)
    j1 = mx.Mul(mx.Mul(_num(Fraction(2)), mx.Div(mx.Num(Fraction(1)), raiz)),
                mx.Call("atan", (mx.Div(_desplaza(mx.Mul(mx.Num(Fraction(2)), X), -q1),
                                                raiz),)))
    if j == 1:
        return j1
    resto: mx.Expr = mx.Num(Fraction(0))
    coef = Fraction(1)
    for nivel in range(j, 1, -1):
        a = Fraction(1, 2 * m2 * (nivel - 1))
        b = Fraction(2 * nivel - 3, 2 * m2 * (nivel - 1))
        termino_u = mx.Mul(_num(a * coef),
                           mx.Div(u, mx.Pow(quad, mx.Num(Fraction(nivel - 1)))))
        resto = mx.Add(resto, termino_u)
        coef = coef * b
    resultado = mx.Add(resto, mx.Mul(_num(coef), j1))
    trace.regla("fracciones.reduccion", f"J_{j} reducido a J_1 con Δ = {delta}",
                why="J_j = u/(2m²(j−1)·quad^{j−1}) + (2j−3)/(2m²(j−1))·J_{j−1}, "
                    "exacto por derivación del producto")
    return LM._limpio(resultado)


def comprueba(primitiva: mx.Expr, integrando: mx.Expr, x: str) -> tuple[bool, str]:
    """Differentiate back (central differences) at points where both are defined."""
    from academic_core.domain.circuits.mathlab import verify as V

    malos, buenos = 0, 0
    for p in V.sample_values(count=24):
        h = 1e-6 * max(1.0, abs(p))
        try:
            a = mx.valor_real(primitiva, {x: p + h})
            b = mx.valor_real(primitiva, {x: p - h})
            f = mx.valor_real(integrando, {x: p})
        except (OverflowError, ValueError, ZeroDivisionError):
            continue
        if None in (a, b, f):
            continue
        d = (a - b) / (2 * h)
        if abs(d - f) > 1e-5 * max(1.0, abs(f)):
            malos += 1
        else:
            buenos += 1
    return malos == 0 and buenos >= 4, f"F′ = f en {buenos} puntos" + (
        f", falla en {malos}" if malos else "")
