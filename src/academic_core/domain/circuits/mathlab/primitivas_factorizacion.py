# SPDX-License-Identifier: MIT
"""Factorizacion del denominador, en el bloque escindido de ``primitivas.py``.

Spec: MATH_LAB ML-2 (T8), primitivas (`docs/labs/MATH_LAB.md`).
Procedencia: escisión por tema de ``primitivas.py``; el código se mueve sin cambios.

Incluye: Definiciones públicas: Factor, factoriza.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from fractions import Fraction

from academic_core.domain.circuits.mathlab import mvexpr_valor_exacto
from academic_core.domain.circuits.mathlab import raices as RZ
from academic_core.domain.circuits.mathlab.primitivas_base import _no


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
        q = mvexpr_valor_exacto.exact_value(r.valor) if r.exacta else None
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
    from academic_core.domain.circuits.mathlab import algebra_lineal as AL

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
    from academic_core.domain.circuits.mathlab import numeros_algebraicos as AL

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
    from academic_core.domain.circuits.mathlab import numeros_algebraicos as AL
    return bool(p) and p[-1] == AL.Elem.racional(p[-1].t, 1)


def _grado_mcd(a, b) -> int:
    return len(RZ._mcd(a, b)) - 1


def _factoriza_extension(p: list[Fraction]):
    """Parte p sobre ℚ(√d) para los d pequeños. Devuelve la lista de factores,
    o None si no encuentra ninguna partición exacta."""
    from academic_core.domain.circuits.mathlab import numeros_algebraicos as AL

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
    from academic_core.domain.circuits.mathlab import numeros_algebraicos as AL

    return v if isinstance(v, AL.Elem) else AL.Elem.racional(torre, v)


def _traslada(e, torre):
    """El mismo elemento, llevarlo a una torre que lo contenga.

    Las bases van anidadas por construcción —cada torre empieza por los generadores
    de la anterior—, así que basta con rellenar con ceros. Un elemento de ℚ(√d) es
    el mismo antes y después de añadir √(2 − √d), pero la torre que se guarda sí
    cambia, y Elem no se deja cambiar solo.
    """
    from academic_core.domain.circuits.mathlab import numeros_algebraicos as AL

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
    from academic_core.domain.circuits.mathlab import numeros_algebraicos as AL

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
    from academic_core.domain.circuits.mathlab import numeros_algebraicos as AL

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
